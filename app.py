from pathlib import Path
import os
import json
import pandas as pd
import streamlit as st
from analysis import analyze
from recommendations import DEFAULT_MODEL, RecommendationError, api_recommendation, demo_recommendation

st.set_page_config(page_title='EduAlert | Seguimiento académico', page_icon='🎓', layout='wide')
SAMPLE = Path(__file__).parent / 'datos_ejemplo.csv'
st.title('🎓 EduAlert')
st.write('Identifica casos de seguimiento a partir de notas y asistencia.')
st.caption('Prototipo académico • Datos de demostración simulados • Etapa 2')
st.session_state.setdefault('recommendation_result', None)
with st.sidebar:
    st.header('Reglas de alerta')
    grade = st.number_input('Nota mínima (0–20)', 0.0, 20.0, 11.0, 0.5)
    attendance = st.number_input('Asistencia mínima (%)', 0.0, 100.0, 70.0, 1.0)
    st.caption('Un valor igual al umbral cumple la regla. Estas reglas son supuestos configurables del prototipo.')
    st.download_button('Descargar CSV de ejemplo', SAMPLE.read_bytes(), 'datos_ejemplo.csv', 'text/csv')

source = st.radio('Origen de datos', ['Usar ejemplo de 30 estudiantes', 'Cargar mi CSV'], horizontal=True)
uploaded = None
if source == 'Cargar mi CSV':
    uploaded = st.file_uploader('Selecciona un CSV en UTF-8, separado por comas', type=['csv'])
    st.caption('Columnas: estudiante_id, nombre, nota, asistencia. Un registro por estudiante.')
    if uploaded is None:
        st.info('Carga un archivo o selecciona el ejemplo para comenzar.')
        st.stop()
try:
    data = pd.read_csv(SAMPLE if source.startswith('Usar') else uploaded, dtype={'estudiante_id': 'string'}, encoding='utf-8-sig')
    results = analyze(data, grade, attendance)
except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
    st.error(f'No se pudo procesar el archivo: {exc}')
    st.stop()

total = len(results)
flagged = results.estado.ne('Sin alerta').sum()
cols = st.columns(4)
for col, label, value in zip(cols, ['Estudiantes', 'Con alerta', 'Prioritarios', 'Nota promedio'],
                              [total, int(flagged), int(results.estado.eq('Prioritario').sum()), f'{results.nota.mean():.1f}/20']):
    col.metric(label, value)
st.subheader('Panorama del grupo')
st.bar_chart(results.estado.value_counts().reindex(['Sin alerta', 'Seguimiento', 'Prioritario'], fill_value=0), alt='Cantidad de estudiantes sin alerta, en seguimiento y prioritarios según las reglas seleccionadas.')
st.subheader('Detalle de estudiantes')
selection = st.multiselect('Mostrar estados', ['Prioritario', 'Seguimiento', 'Sin alerta'], default=['Prioritario', 'Seguimiento', 'Sin alerta'])
visible = results[results.estado.isin(selection)]
st.dataframe(visible, hide_index=True, alt='Estudiantes filtrados con nota, asistencia, estado y motivo de alerta.')
st.caption(f'{len(visible)} de {total} estudiantes visibles. Prioritario: incumple ambas reglas; seguimiento: incumple una.')
st.download_button('Descargar reporte filtrado', visible.to_csv(index=False).encode('utf-8-sig'), 'reporte_edualert.csv', 'text/csv')
st.subheader('Recomendaciones de apoyo')
mode = st.segmented_control('Modo de recomendaciones', ['Demostración', 'OpenAI API'], default='Demostración', key='recommendation_mode')
if mode == 'Demostración':
    st.warning('Modo demostración: utiliza plantillas locales. No genera IA real ni consume créditos.')
elif mode == 'OpenAI API':
    st.info('Cada solicitud utiliza tu saldo API. Solo se envían nota, asistencia y umbrales; no se envía el nombre ni el identificador.')
else:
    st.info('Selecciona un modo para continuar.')
    st.stop()
cases = visible[visible.estado.ne('Sin alerta')]
if cases.empty:
    st.info('No hay estudiantes con alerta entre los filtros seleccionados.')
    st.session_state.recommendation_result = None
    st.stop()
labels = {row.estudiante_id: f'{row.estudiante_id} · {row.nombre} · {row.estado}' for row in cases.itertuples()}
student_id = st.selectbox('Estudiante con alerta', list(labels), format_func=lambda value: labels[value], key='recommendation_student')
student = cases[cases.estudiante_id.eq(student_id)].iloc[0].to_dict()

def setting(name, default=''):
    value = os.environ.get(name)
    if value is not None:
        return value
    try:
        return str(st.secrets.get(name, default))
    except (FileNotFoundError, ValueError):
        return default

model = setting('OPENAI_MODEL', DEFAULT_MODEL) if mode == 'OpenAI API' else 'Plantilla local'
context = json.dumps([student, grade, attendance, mode, model], sort_keys=True, ensure_ascii=False)
saved = st.session_state.recommendation_result
if saved and saved['context'] != context:
    st.session_state.recommendation_result = None
if st.button('Generar recomendación', key='generate_recommendation', type='primary'):
    st.session_state.recommendation_result = None
    try:
        with st.spinner('Preparando sugerencias…'):
            text = (demo_recommendation(student, grade, attendance) if mode == 'Demostración'
                    else api_recommendation(student, grade, attendance, setting('OPENAI_API_KEY'), model))
        report = f"EduAlert | {mode} | {model}\nEstudiante: {student_id}\nNota mínima: {grade:g}; asistencia mínima: {attendance:g} %\n\n{text}"
        st.session_state.recommendation_result = {'context': context, 'text': text, 'report': report}
    except RecommendationError as exc:
        st.error(str(exc))
saved = st.session_state.recommendation_result
if saved:
    st.caption(f'Origen: {mode} · {model}')
    st.text(saved['text'])
    st.download_button('Descargar recomendación', saved['report'].encode('utf-8-sig'), 'recomendacion_edualert.txt', 'text/plain')
st.caption('Las alertas se calculan mediante reglas. Las sugerencias requieren revisión docente.')
