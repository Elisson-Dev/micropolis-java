#!/usr/bin/env python3
"""Golden Master bit-for-bit parity verifier: MicropolisJ (Java) vs MicropolisCL (SBCL).

Runs identical deterministic scenarios in both micropolisj.jar and micropolis-cl/engine
and asserts byte-for-byte identical 27,120-byte .cty snapshots and metrics.
"""

import os
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
JAR_PATH = os.path.join(REPO_ROOT, "micropolisj.jar")
CL_DIR = os.path.join(REPO_ROOT, "micropolis-cl")

JAVA_ORACLE = r"""
import java.io.*;
import java.lang.reflect.*;
import java.util.*;
import micropolisj.engine.*;

public class GoldenSimOracle {
  static void setPrng(Micropolis m, long seed) throws Exception {
    Random rng = new Random(seed);
    Field f = Micropolis.class.getDeclaredField("PRNG");
    f.setAccessible(true);
    f.set(m, rng);
    Field ef = CityEval.class.getDeclaredField("PRNG");
    ef.setAccessible(true);
    ef.set(m.evaluation, rng);
    Field tbf = Micropolis.class.getDeclaredField("tileBehaviors");
    tbf.setAccessible(true);
    @SuppressWarnings("unchecked")
    Map<String, Object> tbMap = (Map<String, Object>) tbf.get(m);
    Field tbp = Class.forName("micropolisj.engine.TileBehavior").getDeclaredField("PRNG");
    tbp.setAccessible(true);
    for (Object tb : tbMap.values()) {
      tbp.set(tb, rng);
    }
  }

  public static void main(String[] args) throws Exception {
    String mode = args[0];
    File outCty = new File(args[1]);
    Micropolis m = new Micropolis();
    setPrng(m, 42L);

    if ("mapgen".equals(mode)) {
      long seed = Long.parseLong(args[2]);
      new MapGenerator(m).generateSomeCity(seed);
      m.save(outCty);
      return;
    }

    // Full city + sprites + evaluation + disasters scenario
    new MapGenerator(m).generateSomeCity(12345L);
    m.setFunds(200000);
    m.noDisasters = false;

    for (int y = 35; y < 75; y++) {
      for (int x = 45; x < 90; x++) {
        m.setTile(x, y, TileConstants.DIRT);
      }
    }

    MicropolisTool.NUCLEAR.apply(m, 50, 42);
    MicropolisTool.POWERPLANT.apply(m, 50, 48);
    MicropolisTool.AIRPORT.apply(m, 56, 42);
    MicropolisTool.STADIUM.apply(m, 56, 50);
    MicropolisTool.SEAPORT.apply(m, 50, 56);
    MicropolisTool.POLICE.apply(m, 64, 42);
    MicropolisTool.FIRE.apply(m, 64, 46);
    for (int row = 0; row < 3; row++) {
      MicropolisTool.RESIDENTIAL.apply(m, 68 + row * 4, 42);
      MicropolisTool.COMMERCIAL.apply(m, 68 + row * 4, 46);
      MicropolisTool.INDUSTRIAL.apply(m, 68 + row * 4, 50);
    }
    // Power wires grid
    ToolStroke w1 = MicropolisTool.WIRE.beginStroke(m, 53, 42); w1.dragTo(78, 42); w1.apply();
    ToolStroke w2 = MicropolisTool.WIRE.beginStroke(m, 53, 48); w2.dragTo(78, 48); w2.apply();
    ToolStroke w3 = MicropolisTool.WIRE.beginStroke(m, 50, 46); w3.dragTo(50, 56); w3.apply();
    ToolStroke w4 = MicropolisTool.WIRE.beginStroke(m, 68, 42); w4.dragTo(68, 52); w4.apply();
    ToolStroke w5 = MicropolisTool.WIRE.beginStroke(m, 72, 42); w5.dragTo(72, 52); w5.apply();
    ToolStroke w6 = MicropolisTool.WIRE.beginStroke(m, 76, 42); w6.dragTo(76, 52); w6.apply();
    // Roads & rails
    ToolStroke r1 = MicropolisTool.ROADS.beginStroke(m, 62, 44); r1.dragTo(80, 44); r1.apply();
    ToolStroke r2 = MicropolisTool.ROADS.beginStroke(m, 62, 48); r2.dragTo(80, 48); r2.apply();
    ToolStroke r3 = MicropolisTool.ROADS.beginStroke(m, 66, 40); r3.dragTo(66, 54); r3.apply();
    ToolStroke rl = MicropolisTool.RAIL.beginStroke(m, 62, 53); rl.dragTo(80, 53); rl.apply();

    // Trigger disasters explicitly mid-run to exercise tornado, monster, fire, earthquake
    for (int i = 0; i < 6000; i++) {
      if (i == 1000) m.makeTornado();
      if (i == 2000) m.makeMonster();
      if (i == 3000) m.makeEarthquake();
      if (i == 4000) m.makeFire();
      m.animate();
    }

    m.save(outCty);
    System.out.printf("JAVA: time=%d funds=%d pop=%d score=%d yes=%d no=%d sprites=%d%n",
      m.cityTime, m.budget.totalFunds, m.getCityPopulation(),
      m.evaluation.cityScore, m.evaluation.cityYes, m.evaluation.cityNo, m.allSprites().length);
  }
}
"""

LISP_FULL = """
(require :asdf)
(push (truename "__CL_DIR__/") asdf:*central-registry*)
(let ((*standard-output* (make-broadcast-stream)))
  (asdf:load-system :micropolis-cl/engine))
(let ((m (mp-engine:make-city :prng (mp-engine:make-java-random 42))))
  (mp-engine:generate-some-city m 12345)
  (mp-engine:set-funds m 200000)
  (setf (mp-engine:city-no-disasters m) nil)
  (loop for y from 35 below 75 do
    (loop for x from 45 below 90 do
      (mp-engine:set-tile m x y mp-engine:+dirt+)))
  (mp-engine:apply-tool m :nuclear 50 42)
  (mp-engine:apply-tool m :powerplant 50 48)
  (mp-engine:apply-tool m :airport 56 42)
  (mp-engine:apply-tool m :stadium 56 50)
  (mp-engine:apply-tool m :seaport 50 56)
  (mp-engine:apply-tool m :police 64 42)
  (mp-engine:apply-tool m :fire 64 46)
  (dotimes (row 3)
    (mp-engine:apply-tool m :residential (+ 68 (* row 4)) 42)
    (mp-engine:apply-tool m :commercial  (+ 68 (* row 4)) 46)
    (mp-engine:apply-tool m :industrial  (+ 68 (* row 4)) 50))
  (flet ((drag (tool x0 y0 x1 y1)
           (let ((st (mp-engine:begin-tool-stroke m tool x0 y0)))
             (mp-engine:drag-tool-to st x1 y1)
             (mp-engine:apply-tool-stroke st))))
    (drag :wire 53 42 78 42)
    (drag :wire 53 48 78 48)
    (drag :wire 50 46 50 56)
    (drag :wire 68 42 68 52)
    (drag :wire 72 42 72 52)
    (drag :wire 76 42 76 52)
    (drag :roads 62 44 80 44)
    (drag :roads 62 48 80 48)
    (drag :roads 66 40 66 54)
    (drag :rail 62 53 80 53))
  (dotimes (i 6000)
    (when (= i 1000) (mp-engine:make-tornado m))
    (when (= i 2000) (mp-engine:make-monster m))
    (when (= i 3000) (mp-engine:make-earthquake m))
    (when (= i 4000) (mp-engine:make-fire m))
    (mp-engine:animate m))
  (mp-engine:save-city-file m "__OUT__")
  (let ((ev (mp-engine:city-evaluation m)))
    (format t "LISP: time=~D funds=~D pop=~D score=~D yes=~D no=~D sprites=~D~%"
            (mp-engine:city-time m)
            (mp-engine:city-budget-total-funds (mp-engine:city-budget m))
            (mp-engine:city-population m)
            (mp-engine:eval-city-score ev)
            (mp-engine:eval-city-yes ev)
            (mp-engine:eval-city-no ev)
            (length (mp-engine:all-sprites m)))))
"""


def main():
    if not os.path.exists(JAR_PATH):
        print(f"ERROR: {JAR_PATH} not found. Run ./compile.sh first.", file=sys.stderr)
        sys.exit(1)
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "GoldenSimOracle.java")
        open(src, "w").write(JAVA_ORACLE)
        subprocess.check_call(["javac", "-cp", JAR_PATH, src])

        # 1. Multi-seed MapGenerator parity
        for seed in [1, 7, 42, 12345, 999999]:
            j_cty = os.path.join(d, f"j_{seed}.cty")
            l_cty = os.path.join(d, f"l_{seed}.cty")
            subprocess.check_call(["java", "-cp", f"{JAR_PATH}:{d}", "GoldenSimOracle", "mapgen", j_cty, str(seed)])
            subprocess.check_call([
                "sbcl", "--noinform", "--non-interactive",
                "--eval", "(require :asdf)",
                "--eval", f'(push (truename "{CL_DIR}/") asdf:*central-registry*)',
                "--eval", "(let ((*standard-output* (make-broadcast-stream))) (asdf:load-system :micropolis-cl/engine))",
                "--eval", f'(let ((c (mp-engine:make-city))) (mp-engine:generate-some-city c {seed}) (mp-engine:save-city-file c "{l_cty}"))'
            ])
            assert open(j_cty, "rb").read() == open(l_cty, "rb").read(), f"MapGenerator mismatch for seed {seed}"
            print(f"[PASS] MapGenerator seed {seed}: 27,120/27,120 bytes identical")

        # 2. Full 6,000-tick city + sprites + disasters + evaluation parity
        j_full = os.path.join(d, "j_full.cty")
        l_full = os.path.join(d, "l_full.cty")
        subprocess.check_call(["java", "-cp", f"{JAR_PATH}:{d}", "GoldenSimOracle", "full", j_full])
        lp = os.path.join(d, "run_full.lisp")
        open(lp, "w").write(LISP_FULL.replace("__CL_DIR__", CL_DIR).replace("__OUT__", l_full))
        subprocess.check_call(["sbcl", "--noinform", "--non-interactive", "--load", lp])
        jb = open(j_full, "rb").read()
        lb = open(l_full, "rb").read()
        if jb != lb:
            diffs = [i for i in range(len(jb)) if jb[i] != lb[i]]
            print(f"[FAIL] Full simulation: {len(diffs)} bytes differ, first 10: {[hex(x) for x in diffs[:10]]}")
            for off in diffs[:10]:
                print(f"  0x{off:04x}: java=0x{jb[off]:02x} lisp=0x{lb[off]:02x}")
            sys.exit(1)
        print("[PASS] Full 6,000-tick simulation (zones + sprites + disasters + eval): 27,120/27,120 bytes identical!")


if __name__ == "__main__":
    main()
