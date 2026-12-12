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
        f"console.log(JSON.stringify(await ({script})(m)));\n"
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
          const growing = [t.current.length, t.fading.length];
          t = m.updateTrail(t, {found: true, moving: false}, 1000);
          const stroke = t.fading[0];
          return [growing, t.current.length, stroke.points.length,
            m.strokeOpacity(stroke, 1000), m.strokeOpacity(stroke, 1750),
            m.strokeOpacity(stroke, 2500),
            m.pruneTrail(t, 2500).fading.length];
        }""",
    )
    assert result == [[5, 0], 0, 5, 1, 0.5, 0, 0]


def test_moving_again_does_not_bring_back_a_fading_stroke():
    result = run(
        "trail.js",
        """m => {
          const move = (t, x, now) => m.updateTrail(
            t, {found: true, moving: true, x, y: 0.5}, now);
          let t = m.emptyTrail();
          t = move(move(t, 0.1, 0), 0.2, 10);
          t = m.updateTrail(t, {found: true, moving: false}, 100);
          const before = m.strokeOpacity(t.fading[0], 850);
          t = move(move(t, 0.5, 900), 0.6, 910);  // the wand moves again
          return [before, m.strokeOpacity(t.fading[0], 850),
            m.strokeOpacity(t.fading[0], 1000), t.fading.length,
            t.current.length, t.fading[0].points.length];
        }""",
    )
    # The old stroke went on fading from when it stopped; the new one is
    # separate and starts afresh.
    assert result == [0.5, 0.5, 0.4, 1, 2, 2]


def test_two_strokes_fade_on_their_own_schedules():
    result = run(
        "trail.js",
        """m => {
          const move = (t, now) => m.updateTrail(
            t, {found: true, moving: true, x: 0.5, y: 0.5}, now);
          const stop = (t, now) => m.updateTrail(t, {found: false}, now);
          let t = m.emptyTrail();
          t = stop(move(move(t, 0), 1), 100);
          t = stop(move(move(t, 500), 501), 1000);
          const gone = (now) => m.pruneTrail(t, now).fading.length;
          return [gone(1500), gone(1700), gone(2600)];
        }""",
    )
    assert result == [2, 1, 0]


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
              return m.pruneTrail(t, 5000 + m.FADE_MS).fading.length;
            }}""",
        )
        assert points == 0


def test_the_sigil_path_fits_its_medallion():
    path = run("look.js", "m => m.sigilPath([[0, 0], [1, 1], [0.5, 0.5]])")
    assert path == "M14.0 14.0 L86.0 86.0 L50.0 50.0"
    assert run("look.js", "m => m.sigilPath(null)") == ""


def test_every_sound_preset_ends_within_three_seconds():
    lengths = run(
        "audio.js",
        "m => Object.fromEntries(m.PRESETS.map(n => [n, m.recipeLength(n)]))",
    )
    assert set(lengths) == {"chime", "shimmer", "whoosh", "bell", "spark"}
    assert all(0 < length < 3 for length in lengths.values())
    assert lengths["spark"] < 0.2


def test_a_muted_or_soundless_event_plays_nothing():
    played = run(
        "audio.js",
        """async m => {
          let made = 0;
          class Fake { constructor() { made++; this.state = "running"; } }
          const player = m.createPlayer(Fake);
          player.setMuted(true);
          const a = await player.play("chime");
          player.setMuted(false);
          const b = await player.play(null);
          const c = await player.play("nonsense");
          return [a, b, c, made];
        }""",
    )
    assert played == [False, False, False, 0]


def test_a_locked_browser_reports_the_refusal():
    result = run(
        "audio.js",
        """async m => {
          class Locked {
            constructor() { this.state = "suspended"; }
            async resume() {}
          }
          const player = m.createPlayer(Locked);
          let refused = 0;
          player.onRefused(() => refused++);
          const played = await player.play("bell");
          return [played, refused];
        }""",
    )
    assert result == [False, 1]


def test_each_effect_draws_and_none_draws_nothing():
    result = run(
        "drawings.js",
        """m => {
          const calls = {};
          const context = new Proxy({}, {
            get: (t, name) => name === "globalAlpha" ? 1 :
              (...args) => { calls[name] = (calls[name] || 0) + 1; },
            set: () => true,
          });
          const out = {};
          for (const name of ["sparkle", "flash", "ripple"]) {
            for (const key in calls) delete calls[key];
            m.DRAWINGS[name](context, 640, 480, 0.3, "#fff", m.makeSeeds(5));
            out[name] = Object.keys(calls).length > 0;
          }
          out.none = "none" in m.DRAWINGS;
          out.duration = m.DURATION_MS;
          return out;
        }""",
    )
    assert result == {
        "sparkle": True,
        "flash": True,
        "ripple": True,
        "none": False,
        "duration": 2000,
    }


def test_the_frost_grid_matches_the_servers():
    grid = run("frost.js", "m => m.gridFor(0.04, 640, 480)")
    assert grid == {"rows": 25, "columns": 34}
    assert run("frost.js", "m => m.gridFor(0.1, 640, 480)") == {
        "rows": 10,
        "columns": 14,
    }


def test_a_tile_is_the_average_of_its_pixels():
    colors = run(
        "frost.js",
        """m => {
          // A 4 x 2 image: left half red, right half blue.
          const data = new Uint8ClampedArray(4 * 2 * 4);
          for (let i = 0; i < 8; i++) {
            const red = i % 4 < 2;
            data.set(red ? [200, 0, 0, 255] : [0, 0, 100, 255], i * 4);
          }
          return m.tileColors(data, 4, 2, 2, 1);
        }""",
    )
    assert colors == [[200, 0, 0], [0, 0, 100]]


def test_tiles_are_found_and_turned_into_rectangles():
    result = run(
        "frost.js",
        """m => [m.tileAt(10, 5, 0.55, 0.9), m.tileAt(10, 5, 1, 1),
          m.tileAt(10, 5, 1.2, 0.5), m.tileRect(10, 5, {column: 2, row: 1})]""",
    )
    assert result[0] == {"column": 5, "row": 4}
    assert result[1] == {"column": 9, "row": 4}  # the far edge is inside
    assert result[2] is None
    assert result[3] == pytest.approx(
        {"x0": 0.2, "y0": 0.2, "x1": 0.3, "y1": 0.4}
    )


def test_a_pick_still_shows_when_the_tile_size_changes():
    covered = run(
        "frost.js",
        """m => {
          const rect = m.tileRect(10, 5, {column: 2, row: 1});
          return [m.coversTile(rect, 20, 10, {column: 5, row: 3}),
                  m.coversTile(rect, 20, 10, {column: 9, row: 3})];
        }""",
    )
    assert covered == [True, False]
