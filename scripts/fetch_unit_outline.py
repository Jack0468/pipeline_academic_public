"""Runs pipeline_academic.fetch_unit_outline (the code is in src/pipeline_academic/; docs/REFACTOR_PLAN.md, R1)."""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline_academic import settings  # noqa: E402

settings.start()                        # .env and the run log, once, before any module reads a location
runpy.run_module("pipeline_academic.fetch_unit_outline", run_name="__main__", alter_sys=True)
