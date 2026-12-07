from pathlib import Path
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from recommendations import RecommendationError


class RecommendationPanelTest(unittest.TestCase):
    def app(self):
        app = AppTest.from_file(str(Path(__file__).parent / 'app.py')).run(timeout=30)
        self.assertFalse(app.exception)
        return app

    @patch('recommendations.requests.post')
    def test_demo_persists_and_clears_on_case_change(self, post):
        app = self.app()
        app.button(key='generate_recommendation').click().run()
        self.assertFalse(app.exception)
        self.assertIn('SIMULADA', app.text[0].value)
        app.run()
        self.assertTrue(app.session_state['recommendation_result'])
        app.selectbox(key='recommendation_student').select('EST017').run()
        self.assertFalse(app.exception)
        self.assertIsNone(app.session_state['recommendation_result'])
        post.assert_not_called()

    @patch('recommendations.api_recommendation', side_effect=RecommendationError('Falta configurar OPENAI_API_KEY.'))
    def test_api_error_is_visible_without_demo_fallback(self, api):
        app = self.app()
        app.segmented_control(key='recommendation_mode').set_value('OpenAI API').run()
        app.button(key='generate_recommendation').click().run()
        self.assertFalse(app.exception)
        self.assertIn('OPENAI_API_KEY', app.error[0].value)
        self.assertIsNone(app.session_state['recommendation_result'])
        api.assert_called_once()

    def test_no_alerts(self):
        app = self.app()
        app.number_input[0].set_value(0.0).run()
        app.number_input[1].set_value(0.0).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.selectbox), 0)

    def test_search_filters_cases_and_resets_recommendation(self):
        app = self.app()
        self.assertEqual(app.dataframe[0].value.iloc[0]['estado'], 'Prioritario')
        app.button(key='generate_recommendation').click().run()
        app.text_input(key='student_search').set_value('est017').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.dataframe[0].value.estudiante_id.tolist(), ['EST017'])
        self.assertIsNone(app.session_state['recommendation_result'])
        app.text_input(key='student_search').set_value('sin coincidencias').run()
        self.assertFalse(app.exception)
        self.assertTrue(app.dataframe[0].value.empty)
        self.assertEqual(len(app.selectbox), 0)
