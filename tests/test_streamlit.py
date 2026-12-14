import importlib.util
import unittest
from pathlib import Path

HAS_STREAMLIT = importlib.util.find_spec("streamlit") is not None


@unittest.skipUnless(HAS_STREAMLIT, "Install requirements.txt to run the Streamlit smoke test.")
class StreamlitTests(unittest.TestCase):
    def test_offline_combined_question_shows_count_and_source(self):
        from streamlit.testing.v1 import AppTest

        app = Path(__file__).resolve().parents[1] / "app.py"
        view = AppTest.from_file(str(app)).run()
        view.button[0].click().run()
        self.assertFalse(view.exception)
        self.assertTrue(any("Failed runs: 1" in item.value for item in view.markdown))
        self.assertTrue(any(item.label == "Orders Pipeline Runbook" for item in view.expander))


if __name__ == "__main__":
    unittest.main()
