"""Teste de fumaça headless: gera uma cidade e avança a simulação."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from micropolisj.engine.map_generator import MapGenerator  # noqa: E402
from micropolisj.engine.micropolis import Micropolis  # noqa: E402


class EngineSmokeTest(unittest.TestCase):
    def test_generate_and_animate(self) -> None:
        engine = Micropolis()
        city = MapGenerator(engine)
        city.generateSomeCity(1234)

        self.assertEqual(len(engine.map), engine.getHeight())
        self.assertEqual(len(engine.map[0]), engine.getWidth())

        for _ in range(64):
            engine.animate()

        self.assertGreaterEqual(engine.cityTime, 1)


if __name__ == "__main__":
    unittest.main()
