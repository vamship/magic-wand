"""Checks of the browser's plain functions, run with node when it is there.

They need no browser: the functions under test import nothing from the page.
"""

import json
import shutil
import subprocess

import pytest

from wand_infer.server import STATIC_DIR

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run(module: str, script: str):
    source = (
        f'import * as m from "{(STATIC_DIR / "app" / module).as_uri()}";\n'
        f"console.log(JSON.stringify(({script})(m)));\n"
    )
    done = subprocess.run(
        [NODE, "--input-type=module", "-e", source],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(done.stdout)


def test_the_result_look_follows_the_formulas():
    low, high, middle = run(
        "look.js", "m => [0, 1, 0.5].map(p => m.resultLook(p))"
    )
    assert low["scale"] == pytest.approx(0.8)
    assert high["scale"] == pytest.approx(1.4)
    assert low["glow"] == pytest.approx(0.3)
    assert high["glow"] == pytest.approx(1.0)
    assert middle["scale"] == pytest.approx(1.1)
    assert low["color"] == "rgb(184, 115, 51)"
    assert high["color"] == "rgb(255, 224, 138)"


def test_the_look_is_clamped():
    look = run("look.js", "m => m.resultLook(3)")
    assert look["scale"] == pytest.approx(1.4)


def test_the_trail_grows_while_moving_and_fades_after_it_stops():
    result = run(
        "trail.js",
        """m => {
          let t = m.emptyTrail();
          for (let i = 0; i < 5; i++) {
            t = m.updateTrail(t, {found: true, moving: true, x: i / 10,
              y: 0.5}, i * 10);
          }
          const moving = m.trailOpacity(t, 1000);
          t = m.updateTrail(t, {found: true, moving: false}, 1000);
          return [t.points.length, moving, m.trailOpacity(t, 1750),
            m.trailOpacity(t, 2500), m.pruneTrail(t, 2500).points.length];
        }""",
    )
    assert result == [5, 1, 0.5, 0, 0]


def test_the_trail_fades_whatever_its_length():
    for count in (2, 50, 700):
        points = run(
            "trail.js",
            f"""m => {{
              let t = m.emptyTrail();
              for (let i = 0; i < {count}; i++) {{
                t = m.updateTrail(t, {{found: true, moving: true, x: .5,
                  y: .5}}, i);
              }}
              t = m.updateTrail(t, {{found: false}}, 5000);
              return m.pruneTrail(t, 5000 + m.FADE_MS).points.length;
            }}""",
        )
        assert points == 0


def test_the_sigil_path_fits_its_medallion():
    path = run("look.js", "m => m.sigilPath([[0, 0], [1, 1], [0.5, 0.5]])")
    assert path == "M14.0 14.0 L86.0 86.0 L50.0 50.0"
    assert run("look.js", "m => m.sigilPath(null)") == ""
