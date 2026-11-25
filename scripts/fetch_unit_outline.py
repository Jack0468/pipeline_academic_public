"""Runs pipeline_academic.fetch_unit_outline (the code is in src/pipeline_academic/; docs/REFACTOR_PLAN.md, R1)."""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
runpy.run_module("pipeline_academic.fetch_unit_outline", run_name="__main__", alter_sys=True)
