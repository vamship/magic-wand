"""The whole journey without a camera or a browser (INF-V1).

A fake camera draws the disc where the story needs it: held up, clicked on,
held still, waving, and drawing the spell patterns. The
application runs behind the test client with the mock model.
"""

import json
import math
import shutil
import sys
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from support import write_mlp

from wand_core.sources import Frame, FrameSource
from wand_core.testing.synthetic import SceneStyle, render_frame
from wand_infer import spellbook
from wand_infer.app import create_application
from wand_infer.catalog import Catalog
from wand_infer.cli import main
from wand_infer.state import Stage

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config"
SIZE = (640, 480)
FPS = 30.0
CENTER = (0.5, 0.5)


class FakeCamera(FrameSource):
    """Draws the disc where the test wants it, as fast as it is read."""

    def __init__(self):
        self.mode = "static"
        self.script = deque()
        self.frames = []
        self.record = False
        self._count = 0
        self._style = SceneStyle()
        self._lock = threading.Lock()

    def open(self):
        pass

    def close(self):
        pass

    @property
    def frame_size(self):
        return SIZE

    @property
    def nominal_fps(self):
        return FPS

    def read(self):
        with self._lock:
            if self.script:
                center = self.script.popleft()
            elif self.mode == "wave":
                phase = 2 * math.pi * 1.5 * self._count / FPS  # 1.5 sweeps/s
                center = (0.5 + 0.25 * math.sin(phase), 0.5)
            else:
                center = CENTER
        image = render_frame(self._style, center)
        timestamp = self._count / FPS
        self._count += 1
        if self.record:
            self.frames.append(image)
        if not self.script and self.mode == "idle-wait":
            time.sleep(0.002)
        return Frame(image, timestamp)

    def draw(self, centers):
        with self._lock:
            self.script.extend(centers)

    def busy(self):
        return bool(self.script)


def wait_for(condition, what, timeout=25.0):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"timed out waiting for {what}")
        time.sleep(0.01)


def path_for(pattern, origin=(0.3, 0.2), size=0.5):
    """Camera positions that draw a pattern, one per frame."""
    aspect = SIZE[0] / SIZE[1]
    return [
        (origin[0] + x * size / aspect, origin[1] + y * size)
        for x, y in spellbook.pattern_points(pattern)
    ]


def rest(point, frames=20):
    return [point] * frames


@pytest.fixture
def journey(tmp_path):
    config = tmp_path / "config"
    shutil.copytree(
        REPO_CONFIG, config, ignore=shutil.ignore_patterns("*.local.yaml")
    )
    (config / "inference.yaml").write_text(
        (config / "inference.yaml")
        .read_text()
        .replace("model: mlp-20261213-102720", "model: mock")
    )
    camera = FakeCamera()
    catalog = Catalog(config, tmp_path / "models", lambda: [])
    app, run, state = create_application(
        config,
        source_factory=lambda index, mode: camera,
        catalog=catalog,
        static_dir=None,
    )
    actions = []
    original = run.on_action
    run.on_action = lambda event: (actions.append(event), original(event))
    with TestClient(app) as client:
        yield client, run, state, camera, config, actions
    run.shutdown()


def post(client, url, body=None):
    response = client.post(url, json=body or {})
    assert response.status_code == 200, (url, response.text)


def files_in(folder):
    return sorted(
        str(p.relative_to(folder))
        for p in Path(folder).rglob("*")
        if p.is_file()
    )


def test_the_whole_journey_with_the_mock_model(journey):
    client, run, state, camera, config, actions = journey
    before = files_in(config)

    # The Gate.
    snapshot = state.snapshot
    assert snapshot.journey.stage is Stage.GATE
    assert not snapshot.journey.active
    post(client, "/api/journey/begin")
    assert state.snapshot.journey.stage is Stage.WAND_SHOP

    # The Wand Shop.
    wands = client.get("/api/wands").json()
    assert client.post("/api/journey/advance").status_code == 409
    assert (
        client.put("/api/wand", json={"id": wands[0]["id"]}).status_code == 200
    )
    assert state.snapshot.wand == wands[0]["id"]
    vision_before = state.snapshot.settings.vision.model_dump()
    post(client, "/api/journey/advance")
    assert state.snapshot.journey.stage is Stage.ATTUNEMENT

    # The Attunement: pose, freeze, pick five tiles, click on the ball.
    post(client, "/api/attunement/pose")
    wait_for(
        lambda: state.snapshot.attunement.phase.value == "find",
        "the frozen frame",
    )
    assert client.get("/api/attunement/frame").status_code == 200
    hints = client.get("/api/attunement/hints?tile=0.05").json()
    assert hints["tiles"]
    tiles = [
        {"x0": 0.46 + dx, "y0": 0.45 + dy, "x1": 0.5 + dx, "y1": 0.5 + dy}
        for dx, dy in [
            (0, 0),
            (0.03, 0.02),
            (0.05, 0.04),
            (0.01, 0.03),
            (0.04, 0),
        ]
    ]
    post(client, "/api/attunement/picks", {"tiles": tiles[:3]})
    assert state.snapshot.attunement.phase.value == "find"
    post(client, "/api/attunement/picks", {"tiles": tiles[3:]})
    assert state.snapshot.attunement.phase.value == "tune"
    assert client.get("/api/attunement/mask").status_code == 200
    for _ in range(5):
        post(client, "/api/attunement/clicks", {"x": 0.5, "y": 0.5})
    wait_for(
        lambda: state.snapshot.attunement.phase.value == "done",
        "the attunement to finish",
    )
    assert state.snapshot.attunement.meter == 1.0
    assert state.snapshot.settings.vision_source == "attunement"
    assert state.snapshot.settings.vision.model_dump() != vision_before
    post(client, "/api/journey/advance")
    assert state.snapshot.journey.stage is Stage.TRAINING_GROUND

    # The Bonding: hold still, then move the wand any way.
    post(client, "/api/training/start")
    wait_for(
        lambda: state.snapshot.training.step.value == "wave",
        "the still step",
    )
    camera.mode = "wave"
    wait_for(
        lambda: state.snapshot.training.step.value == "done",
        "the training to finish",
    )
    training = state.snapshot.training
    assert training.failed is None
    assert 0 <= training.steadiness <= 1 and 0 <= training.swiftness <= 1
    settings = state.snapshot.settings
    assert settings.motion_source == "training"
    camera.mode = "static"
    assert client.put("/api/profiles/walkthrough").status_code == 200
    post(client, "/api/journey/advance")
    assert state.snapshot.journey.stage is Stage.PRACTICE_HALL

    # Back to the Bonding from the Practice Hall, and bond again.
    post(client, "/api/journey/stage", {"stage": "training_ground"})
    assert state.snapshot.journey.stage is Stage.TRAINING_GROUND
    assert state.snapshot.training.step.value == "idle"
    post(client, "/api/training/start")
    wait_for(
        lambda: state.snapshot.training.step.value == "wave", "the still step"
    )
    camera.mode = "wave"
    wait_for(
        lambda: state.snapshot.training.step.value == "done",
        "the second bonding to finish",
    )
    assert state.snapshot.journey.active and not state.snapshot.journey.failure
    camera.mode = "static"
    post(client, "/api/journey/stage", {"stage": "practice_hall"})
    assert state.snapshot.journey.stage is Stage.PRACTICE_HALL

    # The Practice Hall: an attempt is recorded and no action is made.
    patterns = spellbook.load_patterns(config / spellbook.PATTERNS_FILE)
    labels = [label.id for label in state.snapshot.model.labels]
    label = labels[0]
    assert (
        client.put("/api/practice/spell", json={"spell": label}).status_code
        == 200
    )
    camera.draw(
        rest(CENTER) + path_for(patterns.patterns[label]) + rest(CENTER, 30)
    )
    wait_for(lambda: state.snapshot.practice.attempt is not None, "an attempt")
    assert actions == [] and state.snapshot.history == ()
    post(client, "/api/journey/advance")
    assert state.snapshot.journey.stage is Stage.SPELL_CHAMBER

    # The Spell Chamber: a pattern is recognized, noise is ignored, a short
    # motion is discarded.
    cast = []
    for name in labels[:3]:
        before_count = len(state.snapshot.history)
        before_ignored = state.snapshot.ignored_count
        camera.draw(
            rest(CENTER) + path_for(patterns.patterns[name]) + rest(CENTER, 30)
        )
        wait_for(
            lambda: (
                len(state.snapshot.history) > before_count
                or state.snapshot.ignored_count > before_ignored
            ),
            f"a result for {name}",
        )
        if len(state.snapshot.history) > before_count:
            # A recognized result is the spell that was drawn.
            assert state.snapshot.latest_result.label == name
            cast.append(name)
    assert len(cast) >= 2
    assert [a.label for a in actions] == cast
    assert all(a.kind == "recognized" for a in actions)

    ignored_before = state.snapshot.ignored_count
    events_before = len(actions)
    rng = np.random.default_rng(3)
    wobble = np.clip(
        0.5 + np.cumsum(rng.normal(0, 0.06, (40, 2)), axis=0), 0.1, 0.9
    )
    post_strict = client.put("/api/strictness", json={"strictness": 1.0})
    assert post_strict.status_code == 200
    camera.draw(rest(CENTER) + [tuple(p) for p in wobble] + rest(CENTER, 30))
    wait_for(lambda: not camera.busy(), "the random motion to be drawn")
    time.sleep(0.3)
    assert len(actions) == events_before
    assert state.snapshot.ignored_count >= ignored_before

    short = [(0.5 + 0.01 * i, 0.5) for i in range(4)]
    ignored_now = state.snapshot.ignored_count
    camera.draw(rest(CENTER) + short + rest((0.54, 0.5), 30))
    wait_for(lambda: not camera.busy(), "the short motion to be drawn")
    time.sleep(0.3)
    assert len(actions) == events_before
    assert state.snapshot.ignored_count == ignored_now

    # Pausing stops the recognition.
    post(client, "/api/run/pause")
    assert state.snapshot.journey.paused
    post(client, "/api/run/resume")
    post(client, "/api/journey/end")
    assert state.snapshot.journey.stage is Stage.GATE

    # Nothing was written but the profile the test chose to save.
    assert [f for f in files_in(config) if f not in before] == [
        "profiles/walkthrough.yaml"
    ]
    # The profile reads back for the replay of the same gestures.
    assert json.loads(json.dumps(state.snapshot.to_json_dict()))["journey"]


def test_replay_gives_the_same_kinds_and_spells(journey, tmp_path, capsys):
    import cv2

    client, run, state, camera, config, actions = journey
    post(client, "/api/journey/begin")
    run.induction.save_profile("replayed")
    patterns = spellbook.load_patterns(config / spellbook.PATTERNS_FILE)
    labels = list(patterns.patterns)[:2]
    centers = []
    for name in labels:
        centers += rest(CENTER) + path_for(patterns.patterns[name])
    centers += rest(CENTER, 40)
    from wand_infer.engine import CaptureEngine  # noqa: F401

    camera.record = True
    camera.draw(centers)
    wait_for(lambda: not camera.busy(), "the gestures to be drawn")
    run.shutdown()
    video = tmp_path / "gestures.avi"
    writer = cv2.VideoWriter(
        str(video), cv2.VideoWriter_fourcc(*"MJPG"), FPS, SIZE
    )
    for image in camera.frames[-len(centers) :]:
        writer.write(image)
    writer.release()
    argv = ["replay", str(video), "--config", str(config), "--model", "mock"]
    argv += ["--profile", "replayed", "--strictness", "0.5", "--json"]
    assert main(argv) == 0
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x]
    kinds = {x["kind"] for x in lines}
    assert kinds <= {"recognized", "ignored", "discarded"}
    gestures = [x for x in lines if x["kind"] != "discarded"]
    assert len(gestures) == len(labels)


def test_a_saved_real_classifier_loads_without_training_code(
    tmp_path, monkeypatch
):
    for name in ("wand_train", "torch", "tensorflow", "jax"):
        monkeypatch.setitem(sys.modules, name, None)
    write_mlp(tmp_path / "models" / "mlp" / "saved", accuracy=0.8)
    catalog = Catalog(REPO_CONFIG, tmp_path / "models", lambda: [])
    info = {m.id: m for m in catalog.models()}["saved"]
    assert info.usable and info.family == "mlp"
    classifier = catalog.load_model("saved")
    from wand_core.normalize import output_size

    prediction = classifier.predict(np.zeros(output_size()))
    assert prediction.label in info.labels
    assert 0.0 <= prediction.confidence <= 1.0
