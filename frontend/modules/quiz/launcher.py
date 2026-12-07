"""Compatibility launcher for MINDSPACE.

The canonical CustomTkinter application entry point is the repository-root
main.py. This module keeps older launch commands working.
"""
import sys
from pathlib import Path


ROOT_DIR = str(Path(__file__).resolve().parents[3])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from main import MindspaceApp


if __name__ == "__main__":
    MindspaceApp().mainloop()
