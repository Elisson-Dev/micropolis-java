"""Testes de equivalência com a implementação Java.

Os valores de referência foram obtidos executando o MicropolisJ original
(Java 25) de forma headless, com as mesmas sementes.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from micropolisj.engine.map_generator import MapGenerator  # noqa: E402
from micropolisj.engine.micropolis import Micropolis  # noqa: E402
from micropolisj.engine.micropolis_tool import MicropolisTool  # noqa: E402
from micropolisj.engine.rng import JavaRandom  # noqa: E402
from micropolisj.engine.tile_constants import DIRT  # noqa: E402


def _signed64(value: int) -> int:
    value &= (1 << 64) - 1
    return value - (1 << 64) if value >= (1 << 63) else value


def _map_hash(engine: Micropolis) -> int:
    h = 1125899906842597
    for y in range(engine.getHeight()):
        for x in range(engine.getWidth()):
            h = (31 * h + engine.getTile(x, y)) & ((1 << 64) - 1)
    return _signed64(h)


class JavaRandomTest(unittest.TestCase):
    def test_sequence_matches_java(self) -> None:
        rng = JavaRandom(42)
        self.assertEqual(
            [rng.nextInt() for _ in range(5)],
            [-1170105035, 234785527, -1360544799, 205897768, 1325939940],
        )

        rng = JavaRandom(42)
        self.assertEqual([rng.nextInt(100) for _ in range(5)], [30, 63, 48, 84, 70])

        rng = JavaRandom(42)
        self.assertAlmostEqual(rng.nextDouble(), 0.7275636800328681, places=15)

        rng = JavaRandom(42)
        self.assertEqual(
            [rng.nextLong() for _ in range(3)],
            [-5025562857975149833, -5843495416241995736, 5694868678511409995],
        )


class MapGenerationTest(unittest.TestCase):
    # Hashes produzidos pelo MicropolisJ original para as mesmas sementes.
    EXPECTED = {
        1234: -531799168374111874,
        42: 2576973234160464213,
        999: 1403537351149624342,
        777777: 8407275824098385049,
    }

    def test_maps_match_java(self) -> None:
        for seed, expected in self.EXPECTED.items():
            with self.subTest(seed=seed):
                engine = Micropolis()
                MapGenerator(engine).generateSomeCity(seed)
                self.assertEqual(_map_hash(engine), expected)


class SimulationTest(unittest.TestCase):
    def _make_city(self) -> Micropolis:
        Micropolis.DEFAULT_PRNG.setSeed(987654321)
        engine = Micropolis()
        MapGenerator(engine).generateSomeCity(1234)
        engine.setGameLevel(0)
        engine.setFunds(200000)

        for y in range(5, 40):
            for x in range(5, 60):
                engine.setTile(x, y, DIRT)

        for tool, x, y in (
            (MicropolisTool.POWERPLANT, 10, 10),
            (MicropolisTool.RESIDENTIAL, 20, 20),
            (MicropolisTool.COMMERCIAL, 26, 20),
            (MicropolisTool.INDUSTRIAL, 32, 20),
        ):
            tool.apply(engine, x, y)

        for x in range(18, 35):
            MicropolisTool.ROADS.apply(engine, x, 22)
        for y in range(13, 22):
            MicropolisTool.WIRE.apply(engine, 18, y)
        for x in range(12, 19):
            MicropolisTool.WIRE.apply(engine, x, 12)
        return engine

    def test_simulation_matches_java_500_ticks(self) -> None:
        engine = self._make_city()
        for _ in range(500):
            engine.animate()

        self.assertEqual(engine.cityTime, 15)
        self.assertEqual(engine.totalPop, 0)
        self.assertEqual(engine.resPop, 3)
        self.assertEqual(engine.budget.totalFunds, 196455)
        self.assertEqual(_map_hash(engine), 5352500079027717214)


class SaveLoadTest(unittest.TestCase):
    def test_classic_cty_size(self) -> None:
        engine = Micropolis()
        MapGenerator(engine).generateSomeCity(1234)
        engine.setFunds(12345)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cidade.cty"
            engine.save(path)
            self.assertEqual(path.stat().st_size, 27120)

            loaded = Micropolis()
            loaded.load(path)
            self.assertEqual(loaded.budget.totalFunds, 12345)
            self.assertEqual(_map_hash(loaded), _map_hash(engine))


if __name__ == "__main__":
    unittest.main()
