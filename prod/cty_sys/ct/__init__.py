"""Casino Tycoon — Operator Demo v1 engine package."""
import os as _os
import sys as _sys

try:  # PyYAML from this machine first; else the bundled pure-Python copy in ../vendor (CS9 has none)
    import yaml as _yaml  # noqa: F401
except ImportError:
    _sys.path.append(_os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "vendor"))
