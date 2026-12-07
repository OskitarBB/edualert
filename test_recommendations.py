import unittest
from unittest.mock import Mock, patch
import requests
from recommendations import RecommendationError, api_recommendation, demo_recommendation

CASE = {'nota': 9, 'asistencia': 60, 'nombre': 'Nombre privado', 'estudiante_id': 'PRIVADO'}


class RecommendationsTest(unittest.TestCase):
    @patch('recommendations.requests.post')
    def test_demo_never_calls_api(self, post):
        text = demo_recommendation(CASE, 11, 70)
        self.assertIn('SIMULADA', text)
        self.assertIn('tutoría', text)
        self.assertIn('asistencia', text)
        post.assert_not_called()

    @patch('recommendations.requests.post')
    def test_missing_key_never_calls_api(self, post):
        with self.assertRaises(RecommendationError):
            api_recommendation(CASE, 11, 70, '')
        post.assert_not_called()

    @patch('recommendations.requests.post')
    def test_api_contract_and_minimal_data(self, post):
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {'status': 'completed', 'output': [
            {'type': 'message', 'content': [{'type': 'output_text', 'text': 'Plan de apoyo.'}]}]}
        self.assertEqual(api_recommendation(CASE, 11, 70, 'test-key'), 'Plan de apoyo.')
        payload = post.call_args.kwargs['json']
        self.assertNotIn('Nombre privado', payload['input'])
        self.assertNotIn('PRIVADO', payload['input'])
        self.assertFalse(payload['store'])
        self.assertEqual(post.call_count, 1)

    @patch('recommendations.requests.post')
    def test_http_failures_are_safe(self, post):
        for status in [401, 403, 404, 429, 500, 302]:
            post.return_value = Mock(status_code=status, text='secret-key')
            with self.subTest(status=status), self.assertRaises(RecommendationError) as error:
                api_recommendation(CASE, 11, 70, 'secret-key')
            self.assertNotIn('secret-key', str(error.exception))

    @patch('recommendations.requests.post')
    def test_timeout_and_incomplete_response(self, post):
        post.side_effect = requests.Timeout()
        with self.assertRaises(RecommendationError):
            api_recommendation(CASE, 11, 70, 'test-key')
        post.side_effect = None
        for body in [{'status': 'incomplete'}, {'status': 'completed', 'output': []}, None]:
            post.return_value = Mock(status_code=200)
            post.return_value.json.return_value = body
            with self.assertRaises(RecommendationError):
                api_recommendation(CASE, 11, 70, 'test-key')
