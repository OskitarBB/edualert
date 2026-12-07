import unittest
from io import StringIO
import pandas as pd
from analysis import analyze


class AcademicRulesTest(unittest.TestCase):
    def data(self):
        return pd.DataFrame({'estudiante_id': ['1', '2', '3', '4'], 'nombre': ['A', 'B', 'C', 'D'],
                             'nota': [11, 10, 15, 9], 'asistencia': [70, 80, 69, 50]})

    def test_boundaries_and_all_categories(self):
        self.assertEqual(analyze(self.data()).estado.tolist(), ['Sin alerta', 'Seguimiento', 'Seguimiento', 'Prioritario'])

    def test_custom_thresholds(self):
        self.assertEqual(analyze(self.data(), 9, 50).estado.tolist(), ['Sin alerta'] * 4)

    def test_invalid_inputs(self):
        for field, value in [('nota', -1), ('nota', 21), ('nota', 'abc'), ('nota', float('inf')),
                             ('asistencia', 101), ('asistencia', None), ('nombre', ' '), ('estudiante_id', None)]:
            with self.subTest(field=field, value=value):
                data = self.data().astype(object)
                data.loc[0, field] = value
                with self.assertRaises(ValueError):
                    analyze(data)

    def test_duplicates_missing_and_empty(self):
        duplicate = self.data()
        duplicate.loc[1, 'estudiante_id'] = '1'
        for data in [duplicate, self.data().drop(columns='nota'), self.data().iloc[:0]]:
            with self.assertRaises(ValueError):
                analyze(data)

    def test_sample_and_export(self):
        from pathlib import Path
        data = pd.read_csv(Path(__file__).parent / 'datos_ejemplo.csv')
        result = analyze(data)
        self.assertEqual(len(result), 30)
        self.assertTrue(data.nombre.str.split().str.len().ge(2).all())
        self.assertGreater(data.nota.nunique(), 15)
        self.assertGreater(data.asistencia.nunique(), 20)
        self.assertEqual(result.estado.value_counts().to_dict(), {'Sin alerta': 15, 'Seguimiento': 10, 'Prioritario': 5})
        self.assertEqual(len(pd.read_csv(StringIO(result.to_csv(index=False)))), 30)


if __name__ == '__main__':
    unittest.main()
