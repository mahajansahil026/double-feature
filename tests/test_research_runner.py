"""Exercise both research plans without a download or a training run."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

RUNNER = Path(__file__).resolve().parents[1] / "outputs" / "reproduce.py"


class ResearchPlanTest(unittest.TestCase):
    def test_plans_have_all_scripts(self):
        spec = importlib.util.spec_from_file_location("research_runner", RUNNER)
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        for mode in ("demo-data", "all"):
            with self.subTest(mode=mode), patch.object(runner, "prepare_data"), \
                    patch("subprocess.run") as launch:
                runner.main(mode)
                scripts = [call.args[0][2] for call in launch.call_args_list]
                self.assertIn("prepare_evaluation", [s.stem for s in scripts])
                self.assertEqual("final_evaluation" in [s.stem for s in scripts], mode == "all")
                for script in scripts:
                    self.assertTrue(script.is_file(), f"Missing research step: {script.name}")
                    compile(script.read_bytes(), str(script), "exec")
