"""Where the math sheets and the art kit's pieces live.

Order: explicit env var (CT_MATH_DIR / CT_PIECES_DIR), then the sibling folder next to the game
folder (../math, ../v1/pieces inside prod/). The sibling folders ship with the repository, so a
fresh clone runs without any environment variables or machine-specific paths.
"""
import os
from pathlib import Path

ROM_DIR = Path(__file__).resolve().parent.parent       # <repo>/prod/cty_sys


def pick_dir(env_name, sibling):
    """Env var wins as-is; otherwise the sibling folder shipped next to the game folder."""
    env = os.environ.get(env_name)
    if env:
        return env
    return str(sibling)


def math_dir(rom_dir=None):
    return pick_dir("CT_MATH_DIR", Path(rom_dir or ROM_DIR).parent / "math")


def pieces_dir(rom_dir=None):
    return pick_dir("CT_PIECES_DIR", Path(rom_dir or ROM_DIR).parent / "v1" / "pieces")
