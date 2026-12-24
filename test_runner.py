import unittest

from offline_runner import validate_request


class RunnerContract(unittest.TestCase):
    def test_requires_an_exact_approved_image(self):
        with self.assertRaises(ValueError):
            validate_request(
                {"image": "unknown:latest", "command": ["id"]},
                {"offline-notebook:1.0.0"},
            )

    def test_rejects_host_settings_from_the_request(self):
        with self.assertRaises(ValueError):
            validate_request(
                {"image": "allowed:1", "command": ["id"], "privileged": True},
                {"allowed:1"},
            )

    def test_accepts_literal_arguments(self):
        request = {"image": "allowed:1", "command": ["python", "-c", "print(42)"]}
        self.assertEqual(validate_request(request, {"allowed:1"}), ("allowed:1", request["command"]))
