"""Verifica se a hierarquia de pacotes e os módulos principais existem."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "micropolisj"


class StructureTest(unittest.TestCase):
    def test_packages(self) -> None:
        for package in ("engine", "gui", "util", "build_tool"):
            self.assertTrue((SRC / package / "__init__.py").is_file(), package)

    def test_engine_modules(self) -> None:
        expected = [
            "micropolis.py",
            "tile_constants.py",
            "tile_spec.py",
            "tiles.py",
            "map_scanner.py",
            "terrain_behavior.py",
            "traffic_gen.py",
            "map_generator.py",
            "sprite.py",
            "micropolis_tool.py",
            "tool_stroke.py",
            "city_eval.py",
        ]
        for name in expected:
            self.assertTrue((SRC / "engine" / name).is_file(), name)

    def test_assets(self) -> None:
        self.assertTrue((ROOT / "graphics" / "tiles.rc").is_file())
        self.assertTrue((ROOT / "resources" / "sounds").is_dir())
        self.assertTrue((ROOT / "strings" / "GuiStrings.properties").is_file())


if __name__ == "__main__":
    unittest.main()
