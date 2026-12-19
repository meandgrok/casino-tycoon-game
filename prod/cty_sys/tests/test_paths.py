"""server.py finds ../math and ../v1/pieces next to the game folder (the folders shipped in prod/)."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

from helpers import ROM, MATH, PIECES
from ct import paths


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


class TestPickDir(unittest.TestCase):
    def setUp(self):
        self.saved = {k: os.environ.pop(k, None) for k in ("CT_MATH_DIR", "CT_PIECES_DIR")}
        self.tmp = Path(tempfile.mkdtemp(prefix="ct-paths-"))

    def tearDown(self):
        for k, v in self.saved.items():
            if v is not None:
                os.environ[k] = v
            else:
                os.environ.pop(k, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sibling_dirs_win_when_they_exist(self):
        (self.tmp / "math").mkdir(); (self.tmp / "v1" / "pieces").mkdir(parents=True); (self.tmp / "rom").mkdir()
        self.assertEqual(paths.math_dir(self.tmp / "rom"), str(self.tmp / "math"))
        self.assertEqual(paths.pieces_dir(self.tmp / "rom"), str(self.tmp / "v1" / "pieces"))

    def test_sibling_paths_are_the_default_even_before_they_exist(self):
        (self.tmp / "rom").mkdir()
        self.assertEqual(paths.math_dir(self.tmp / "rom"), str(self.tmp / "math"))
        self.assertEqual(paths.pieces_dir(self.tmp / "rom"), str(self.tmp / "v1" / "pieces"))

    def test_env_vars_still_win(self):
        (self.tmp / "math").mkdir(); (self.tmp / "rom").mkdir()
        os.environ["CT_MATH_DIR"] = "/somewhere/else"; os.environ["CT_PIECES_DIR"] = "/elsewhere/pieces"
        self.assertEqual(paths.math_dir(self.tmp / "rom"), "/somewhere/else")
        self.assertEqual(paths.pieces_dir(self.tmp / "rom"), "/elsewhere/pieces")

    def test_this_rom_resolves_to_its_sibling_folders(self):
        here = Path(ROM).resolve().parent
        self.assertEqual(paths.math_dir(Path(ROM)), str(here / "math"))
        self.assertEqual(paths.pieces_dir(Path(ROM)), str(here / "v1" / "pieces"))
        self.assertTrue((here / "math").is_dir())
        self.assertTrue((here / "v1" / "pieces").is_dir())


def add_kit(pieces):
    """A deployable pieces folder carries the Upright v1 modular kit and the guest walk sheets (the server checks both at startup)."""
    real = PIECES
    shutil.copytree(os.path.join(real, "modular"), pieces / "modular")
    shutil.copytree(os.path.join(real, "guest-walks"), pieces / "guest-walks")


class TestServerDefaults(unittest.TestCase):
    """Run a copy of the rom inside a throwaway casino-tycoon tree and ask the live server what it picked."""

    def serve(self, tree, env_extra=None):
        port = free_port()
        env = {k: v for k, v in os.environ.items() if k not in ("CT_MATH_DIR", "CT_PIECES_DIR")}
        env.update(CT_QUIET="1", CT_SAVES_DIR=str(tree / "saves"), CT_EXPORTS_DIR=str(tree / "exports"), **(env_extra or {}))
        proc = subprocess.Popen([sys.executable, str(tree / "rom" / "server.py"), "--host", "127.0.0.1", "--port", str(port)],
                                env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (proc.terminate(), proc.wait(5)))
        for _ in range(60):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
                    return port, json.loads(r.read())
            except Exception:
                time.sleep(0.1)
        self.fail("server did not start")

    def tree(self, with_siblings=True):
        t = Path(tempfile.mkdtemp(prefix="ct-deploy-"))
        self.addCleanup(shutil.rmtree, t, True)
        shutil.copytree(ROM, t / "rom", ignore=shutil.ignore_patterns("saves", "exports", "custom-art", "__pycache__", "tests"))
        if with_siblings:
            shutil.copytree(MATH, t / "math")
            (t / "v1" / "pieces").mkdir(parents=True)
            (t / "v1" / "pieces" / "marker.txt").write_text("sibling pieces")
            add_kit(t / "v1" / "pieces")
        return t

    def test_sibling_math_and_pieces_are_used(self):
        t = self.tree()
        port, health = self.serve(t)
        self.assertEqual(os.path.realpath(health["math_dir"]), os.path.realpath(t / "math"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/pieces/marker.txt") as r:
            self.assertEqual(r.read().decode(), "sibling pieces")

    def test_explicit_env_vars_override_the_siblings(self):
        t = self.tree()
        other = Path(tempfile.mkdtemp(prefix="ct-other-")); self.addCleanup(shutil.rmtree, other, True)
        shutil.copytree(MATH, other / "m"); (other / "p").mkdir(); (other / "p" / "marker.txt").write_text("env pieces"); add_kit(other / "p")
        port, health = self.serve(t, {"CT_MATH_DIR": str(other / "m"), "CT_PIECES_DIR": str(other / "p")})
        self.assertEqual(os.path.realpath(health["math_dir"]), os.path.realpath(other / "m"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/pieces/marker.txt") as r:
            self.assertEqual(r.read().decode(), "env pieces")

    def test_sibling_dirs_are_resolved_relative_to_the_game_folder(self):
        # A copy of the game in any folder finds its own ../math and ../v1/pieces, with no env vars set.
        t = self.tree()
        port, health = self.serve(t)
        self.assertEqual(os.path.realpath(health["math_dir"]), os.path.realpath(t / "math"))
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/pieces/marker.txt") as r:
            self.assertEqual(r.read().decode(), "sibling pieces")


if __name__ == "__main__":
    unittest.main()
