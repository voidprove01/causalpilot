import unittest

from causal_agent.integrations.common import OptionalIntegrationError, require_module


class OptionalIntegrationTest(unittest.TestCase):
    def test_missing_optional_dependency_error_is_actionable(self):
        with self.assertRaises(OptionalIntegrationError) as ctx:
            require_module("definitely_missing_causalpilot_dependency", "causal")
        self.assertIn("pip install -e", str(ctx.exception))
        self.assertIn("[causal]", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
