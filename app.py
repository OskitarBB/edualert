from pathlib import Path
import os
import json
import pandas as pd
import streamlit as st
from analysis import analyze
from recommendations import DEFAULT_MODEL, RecommendationError, api_recommendation, demo_recommendation

st.set_page_config(page_title='EduAlert | Seguimiento académico', page_icon=':material/school:', layout='wide')
SAMPLE = Path(__file__).parent / 'datos_ejemplo.csv'
st.caption('EDUALERT / SEGUIMIENTO ACADÉMICO')
st.title('Cada alerta, una oportunidad de apoyo')
st.write('Una vista del grupo para identificar prioridades y preparar el siguiente paso.')
st.session_state.setdefault('recommendation_result', None)
with st.sidebar:
    st.title('EduAlert', icon=':material/school:')
    st.caption('Del dato a la acción docente.')
    st.subheader('Criterios del análisis', icon=':material/tune:')
    grade = st.number_input('Nota mínima (0–20)', 0.0, 20.0, 11.0, 0.5)
    attendance = st.number_input('Asistencia mínima (%)', 0.0, 100.0, 70.0, 1.0)
    st.caption('Un valor igual al umbral cumple la regla. Estas reglas son supuestos configurables del prototipo.')
    st.download_button('Descargar CSV de ejemplo', SAMPLE.read_bytes(), 'datos_ejemplo.csv', 'text/csv', icon=':material/download:', width='stretch')
    with st.expander('Cómo se interpretan las alertas', icon=':material/info:'):
        st.markdown('**Prioritario:** nota y asistencia bajo el mínimo.\n\n**Seguimiento:** solo un indicador bajo el mínimo.\n\n**Sin alerta:** ambos indicadores cumplen el mínimo.')
    st.caption('Prototipo académico · Las sugerencias requieren revisión docente.')

source = st.segmented_control('Origen de datos', ['Usar ejemplo de 30 estudiantes', 'Cargar mi CSV'], default='Usar ejemplo de 30 estudiantes', key='data_source', required=True)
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
priorities = int(results.estado.eq('Prioritario').sum())
with st.container(horizontal=True):
    st.badge('Datos simulados' if source.startswith('Usar') else 'Archivo cargado', icon=':material/database:', color='blue')
    st.badge(f'{total} registros validados', icon=':material/check_circle:', color='green')
st.subheader('El grupo, de un vistazo')
cols = st.columns(4)
for col, label, value in zip(cols, ['Estudiantes', 'Con alerta', 'Prioritarios', 'Nota promedio'],
                              [total, int(flagged), int(results.estado.eq('Prioritario').sum()), f'{results.nota.mean():.1f}/20']):
    col.metric(label, value, border=True)
overview, next_step = st.columns([1.6, 1], gap='large')
with overview, st.container(border=True):
    st.subheader('Distribución de alertas', icon=':material/bar_chart:')
    st.bar_chart(results.estado.value_counts().reindex(['Sin alerta', 'Seguimiento', 'Prioritario'], fill_value=0), height=220, horizontal=True, x_label='Estado', y_label='Estudiantes', color='#0F766E', alt='Cantidad de estudiantes sin alerta, en seguimiento y prioritarios según las reglas seleccionadas.')
with next_step, st.container(border=True):
    st.subheader('Por dónde empezar', icon=':material/flag:')
    st.markdown(f'### {priorities} casos prioritarios')
    st.write('Revisa primero a quienes presentan nota y asistencia por debajo de los criterios.' if priorities else 'No hay casos que incumplan ambos criterios. Revisa las alertas de seguimiento si las hay.')
    st.progress(float(flagged / total), text=f'{flagged / total:.0%} del grupo presenta al menos una alerta')
    st.caption('Este porcentaje describe los datos cargados; no estima la probabilidad de abandono.')
st.subheader('Explora los casos', icon=':material/groups:')
with st.container(horizontal=True):
    st.badge('Verde · 16 a 20', color='green')
    st.badge('Amarillo · 11 a menos de 16', color='orange')
    st.badge('Rojo · menos de 11', color='red')
st.caption('El color describe la nota. El estado de alerta combina nota y asistencia con los criterios de la barra lateral.')
filter_col, search_col = st.columns([1.4, 1], vertical_alignment='bottom')
with filter_col:
    selection = st.multiselect('Mostrar estados', ['Prioritario', 'Seguimiento', 'Sin alerta'], default=['Prioritario', 'Seguimiento', 'Sin alerta'], key='status_filter')
with search_col:
    search = st.text_input('Buscar estudiante', placeholder='Nombre o identificador', key='student_search')
visible = results[results.estado.isin(selection)]
if search.strip():
    term = search.strip()
    visible = visible[visible.nombre.str.contains(term, case=False, regex=False) | visible.estudiante_id.str.contains(term, case=False, regex=False)]
visible = visible.assign(_priority=visible.estado.map({'Prioritario': 0, 'Seguimiento': 1, 'Sin alerta': 2})).sort_values('_priority', kind='stable').drop(columns='_priority')
if visible.empty:
    st.info('No hay coincidencias. Prueba otro nombre o amplía los estados seleccionados.')
def grade_style(value):
    if value >= 16:
        return 'background-color: #DCFCE7; color: #166534; font-weight: 700'
    if value >= 11:
        return 'background-color: #FEF3C7; color: #78350F; font-weight: 700'
    return 'background-color: #FEE2E2; color: #991B1B; font-weight: 700'


styled_students = visible.style.map(grade_style, subset=['nota'])
st.dataframe(styled_students, hide_index=True, height=350, column_config={
    'estudiante_id': st.column_config.TextColumn('ID'),
    'nombre': st.column_config.TextColumn('Estudiante'),
    'nota': st.column_config.NumberColumn('Nota / 20', min_value=0, max_value=20, format='%.1f'),
    'asistencia': st.column_config.ProgressColumn('Asistencia (%)', min_value=0, max_value=100, format='%.0f'),
    'estado': st.column_config.TextColumn('Estado'),
    'motivo': st.column_config.TextColumn('Motivo de alerta', width='large'),
}, alt='Estudiantes filtrados, ordenados por prioridad, con nota, asistencia, estado y motivo de alerta.')
st.caption(f'{len(visible)} de {total} estudiantes visibles. Prioritario: incumple ambas reglas; seguimiento: incumple una.')
st.download_button('Descargar reporte filtrado', visible.to_csv(index=False).encode('utf-8-sig'), 'reporte_edualert.csv', 'text/csv', icon=':material/download:')
st.subheader('De la alerta al acompañamiento', icon=':material/auto_awesome:')
st.caption('Selecciona un caso y prepara una propuesta de apoyo para revisar con el docente.')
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
with st.container(border=True):
    st.markdown(f"**Caso seleccionado · {student_id}**")
    st.badge(student['estado'], color='red' if student['estado'] == 'Prioritario' else 'orange')
    grade_color = 'green' if student['nota'] >= 16 else 'orange' if student['nota'] >= 11 else 'red'
    st.badge(f"Nota: {student['nota']:g}/20", color=grade_color)
    st.write(f"Nota: {student['nota']:g}/20 · Asistencia: {student['asistencia']:g} %")
    st.caption(student['motivo'])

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
if st.button('Generar recomendación', key='generate_recommendation', type='primary', icon=':material/auto_awesome:'):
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
