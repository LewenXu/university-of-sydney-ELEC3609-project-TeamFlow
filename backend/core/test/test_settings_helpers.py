import os
from unittest.mock import patch

from django.test import SimpleTestCase

from backend.settings import env_float, env_int


class EnvironmentSettingParserTests(SimpleTestCase):
    def test_numeric_environment_helpers_parse_valid_values(self):
        with patch.dict(os.environ, {"TEST_INT": "120", "TEST_FLOAT": "0.5"}):
            self.assertEqual(env_int("TEST_INT", 60, minimum=60), 120)
            self.assertEqual(env_float("TEST_FLOAT", 1.0, minimum=0.1), 0.5)

    def test_numeric_environment_helpers_reject_malformed_or_too_small_values(self):
        with patch.dict(os.environ, {"BAD_INT": "abc", "BAD_FLOAT": "none", "SMALL": "0"}):
            with self.assertRaises(RuntimeError):
                env_int("BAD_INT", 60)
            with self.assertRaises(RuntimeError):
                env_float("BAD_FLOAT", 1.0)
            with self.assertRaises(RuntimeError):
                env_int("SMALL", 60, minimum=60)
            with self.assertRaises(RuntimeError):
                env_float("SMALL", 1.0, minimum=0.1)
