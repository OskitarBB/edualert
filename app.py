from pathlib import Path
import pandas as pd
import streamlit as st
from analysis import analyze

st.set_page_config(page_title='EduAlert | Seguimiento académico', page_icon='🎓', layout='wide')
SAMPLE = Path(__file__).parent / 'datos_ejemplo.csv'
st.title('🎓 EduAlert')
st.write('Identifica casos de seguimiento a partir de notas y asistencia.')
st.caption('Prototipo académico • Datos de demostración simulados • Etapa 1')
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
st.bar_chart(results.estado.value_counts().reindex(['Sin alerta', 'Seguimiento', 'Prioritario'], fill_value=0))
st.subheader('Detalle de estudiantes')
selection = st.multiselect('Mostrar estados', ['Prioritario', 'Seguimiento', 'Sin alerta'], default=['Prioritario', 'Seguimiento', 'Sin alerta'])
visible = results[results.estado.isin(selection)]
st.dataframe(visible, hide_index=True)
st.caption(f'{len(visible)} de {total} estudiantes visibles. Prioritario: incumple ambas reglas; seguimiento: incumple una.')
st.download_button('Descargar reporte filtrado', visible.to_csv(index=False).encode('utf-8-sig'), 'reporte_edualert.csv', 'text/csv')
st.info('Próxima etapa: recomendaciones con la API de OpenAI. Las alertas actuales se calculan mediante reglas y requieren revisión docente.')
