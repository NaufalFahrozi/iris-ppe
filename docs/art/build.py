# /// script
# requires-python = ">=3.12"
# dependencies = ["fonttools", "brotli"]
# ///
"""Redraw every animated picture in docs/assets/readme/:   uv run docs/art/build.py"""
import runpy
from pathlib import Path

for name in ("hero", "flowcharts", "panels"):
    runpy.run_path(str(Path(__file__).with_name(f"{name}.py")), run_name="__main__")
