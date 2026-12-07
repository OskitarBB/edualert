"""Validación y reglas académicas independientes de la interfaz."""
import pandas as pd

REQUIRED = ['estudiante_id', 'nombre', 'nota', 'asistencia']


def validate(data):
    missing = set(REQUIRED) - set(data.columns)
    if missing:
        raise ValueError('Faltan columnas: ' + ', '.join(sorted(missing)))
    if data.empty:
        raise ValueError('El archivo no contiene estudiantes.')
    result = data[REQUIRED].copy()
    for field in ['estudiante_id', 'nombre']:
        result[field] = result[field].astype('string').str.strip()
        if result[field].isna().any() or result[field].eq('').any():
            raise ValueError(f'La columna {field} contiene valores vacíos.')
    if result.estudiante_id.duplicated().any():
        raise ValueError('Los identificadores de estudiante deben ser únicos.')
    for field, maximum in [('nota', 20), ('asistencia', 100)]:
        result[field] = pd.to_numeric(result[field], errors='coerce')
        invalid = result[field].isna() | ~result[field].between(0, maximum)
        if invalid.any():
            rows = ', '.join(str(i + 2) for i, bad in enumerate(invalid) if bad)
            raise ValueError(f'{field}: se esperan números entre 0 y {maximum}. Filas CSV: {rows}.')
    return result


def analyze(data, min_grade=11, min_attendance=70):
    if not 0 <= min_grade <= 20 or not 0 <= min_attendance <= 100:
        raise ValueError('Los umbrales están fuera del rango permitido.')
    result = validate(data)
    grade = result.nota.lt(min_grade)
    attendance = result.asistencia.lt(min_attendance)
    result['estado'] = 'Sin alerta'
    result.loc[grade | attendance, 'estado'] = 'Seguimiento'
    result.loc[grade & attendance, 'estado'] = 'Prioritario'
    result['motivo'] = [
        'Nota y asistencia por debajo del umbral' if g and a else
        'Nota por debajo del umbral' if g else
        'Asistencia por debajo del umbral' if a else 'Cumple ambos umbrales'
        for g, a in zip(grade, attendance)
    ]
    return result
