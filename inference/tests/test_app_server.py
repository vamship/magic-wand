import asyncio
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from support import scene_frames
from test_capture_engine import QueueSource, gesture_centers

from wand_core.settings import WorkingSettings, save_profile
from wand_infer import spellbook
from wand_infer.app import create_application
from wand_infer.catalog import Catalog
from wand_infer.server import EventClient, EventHub
from wand_infer.state import ApplicationState

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config"


@pytest.fixture
def served(tmp_path):
    config = tmp_path / "config"
    shutil.copytree(
        REPO_CONFIG, config, ignore=shutil.ignore_patterns("*.local.yaml")
    )
    save_profile(config, "mine", WorkingSettings())
    source = QueueSource()
    catalog = Catalog(config, tmp_path / "models", lambda: [])
    app, run, state = create_application(
        config,
        source_factory=lambda index, mode: source,
        catalog=catalog,
        static_dir=None,
    )
    with TestClient(app) as client:
        yield client, run, state, source
    run.end()


def error_code(response):
    return response.json()["error"]["code"]


def test_the_lists_are_served(served):
    client, *_ = served
    assert "mine" in client.get("/api/profiles").json()
    assert [m["id"] for m in client.get("/api/models").json()] == ["mock"]
    assert len(client.get("/api/wands").json()) >= 2
    assert client.get("/api/cameras").status_code == 200
    assert client.get("/api/defaults").json()["model"] == "mock"
    assert client.get("/api/state").json()["journey"]["stage"] == "gate"


def test_a_journey_runs_through_the_http_interface(served):
    client, run, state, source = served
    assert client.post("/api/journey/advance").status_code == 409
    assert client.post("/api/journey/begin", json={}).json() == {"ok": True}
    assert client.post("/api/journey/begin", json={}).status_code == 409
    assert state.snapshot.journey.stage.value == "wand_shop"
    spells = client.get("/api/spells").json()
    assert spells and spells[0]["points"] and spells[0]["color"]
    raw = spellbook.load_patterns(run._catalog.patterns_path).patterns
    first = spells[0]
    expected = spellbook.pattern_points(raw[first["id"]])
    assert first["points"][0][0] == pytest.approx(1.0 - expected[0][0])
    assert first["points"][0][1] == pytest.approx(expected[0][1])
    assert client.put("/api/wand", json={"id": "nope"}).status_code == 404
    wand = client.get("/api/wands").json()[0]["id"]
    assert client.put("/api/wand", json={"id": wand}).status_code == 200
    assert client.post("/api/journey/advance").status_code == 200
    assert client.get("/api/attunement/frame").status_code == 404
    assert (
        client.post(
            "/api/attunement/clicks", json={"x": 0.5, "y": 0.5}
        ).status_code
        == 409
    )
    assert client.post("/api/attunement/pose").status_code == 200
    assert (
        client.post("/api/journey/stage", json={"stage": "bogus"}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/journey/stage", json={"stage": "spell_chamber"}
        ).status_code
        == 409
    )
    assert client.post("/api/journey/end").status_code == 200
    assert state.snapshot.journey.stage.value == "gate"


def test_a_profile_begins_in_the_practice_hall_and_previews_work(served):
    client, run, state, _ = served
    events = []
    run.on_action = events.append
    assert (
        client.post("/api/journey/begin", json={"profile": "mine"}).status_code
        == 200
    )
    assert state.snapshot.journey.stage.value == "practice_hall"
    label = state.snapshot.model.labels[0].id
    assert client.post(f"/api/actions/{label}/preview").status_code == 200
    assert events and events[0].kind == "preview"
    assert client.post("/api/actions/zzz/preview").status_code == 404
    assert (
        client.put("/api/practice/spell", json={"spell": label}).status_code
        == 200
    )
    assert (
        client.put("/api/practice/spell", json={"spell": "zzz"}).status_code
        == 404
    )
    assert (
        client.put("/api/strictness", json={"strictness": 2}).status_code == 400
    )
    assert (
        client.put("/api/strictness", json={"strictness": 0.8}).status_code
        == 200
    )
    assert state.snapshot.strictness == 0.8
    assert client.put("/api/profiles/..%2Fx").status_code in (400, 404)
    assert client.put("/api/profiles/saved").status_code == 200
    assert "saved" in client.get("/api/profiles").json()
    assert client.post("/api/run/pause").status_code == 409


def test_begin_failures_are_reported(served):
    client, *_ = served
    response = client.post("/api/journey/begin", json={"model": "nope"})
    assert response.status_code == 409
    assert error_code(response) == "begin_failed"
    assert client.get("/api/state").json()["journey"]["failure"]
    assert (
        client.post(
            "/api/journey/begin", json={"profile": "absent"}
        ).status_code
        == 404
    )


def test_commands_before_the_journey_are_refused(served):
    client, *_ = served
    for method, url, body in [
        ("put", "/api/wand", {"id": "x"}),
        ("post", "/api/attunement/pose", None),
        ("post", "/api/training/start", None),
    ]:
        response = getattr(client, method)(url, json=body)
        assert response.status_code == 409, url


def test_an_unknown_view_is_refused(served):
    client, *_ = served
    assert client.get("/api/stream?view=nope").status_code == 400
    assert error_code(client.get("/api/missing")) == "not_found"


def test_the_attunement_pictures_are_jpegs(served):
    client, run, state, source = served
    client.post("/api/journey/begin", json={})
    source.feed(scene_frames(gesture_centers()[:5]))
    import time

    deadline = time.monotonic() + 5
    while run.engine.latest_frame() is None:
        assert time.monotonic() < deadline
        time.sleep(0.01)
    run.induction.attunement._frozen = run.engine.latest_frame()[0]
    response = client.get("/api/attunement/frame")
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content[:2] == b"\xff\xd8"


def test_a_client_starts_with_the_state_and_keeps_every_action():
    state = ApplicationState()
    hub = EventHub(state)
    client = hub.connect()
    assert len(client) == 1
    client.push("state", "{}")
    assert len(client) == 1  # replaced
    for index in range(60):
        client.push("action", str(index))
        client.push("motion", str(index))
    kinds = [e[0] for e in client._events]
    assert kinds.count("action") == 50 and kinds.count("motion") == 30

    async def drain():
        first = await client.next(0.1)
        return first

    assert asyncio.run(drain())[0] == "state"
    assert asyncio.run(EventClient().next(0.01)) is None


def test_a_camera_preview_is_a_mirrored_picture_before_the_journey(served):
    import cv2
    import numpy as np

    client, run, state, source = served
    source.feed(scene_frames([(0.8, 0.5)] * 10))
    response = client.get("/api/cameras/0/preview")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    picture = cv2.imdecode(
        np.frombuffer(response.content, np.uint8), cv2.IMREAD_COLOR
    )
    hsv = cv2.cvtColor(picture, cv2.COLOR_BGR2HSV)
    columns = np.nonzero(cv2.inRange(hsv, (5, 120, 120), (25, 255, 255)))[1]
    assert columns.mean() / picture.shape[1] == pytest.approx(0.2, abs=0.03)
    assert source.closed  # released again, so the journey can use it


def test_a_preview_is_refused_during_the_journey_and_when_it_fails(served):
    client, run, state, source = served
    client.post("/api/journey/begin", json={})
    response = client.get("/api/cameras/0/preview")
    assert response.status_code == 409
    assert error_code(response) == "journey"
    client.post("/api/journey/end")
    source.fail_open = True
    response = client.get("/api/cameras/0/preview")
    assert response.status_code == 409
    assert error_code(response) == "camera"


def test_the_attunement_endpoints_check_their_input(served):
    client, run, state, source = served
    client.post("/api/journey/begin", json={})
    tile = {"x0": 0.4, "y0": 0.4, "x1": 0.5, "y1": 0.5}
    for url, body in [
        ("/api/attunement/picks", {"tiles": [tile]}),
        ("/api/attunement/clicks", {"x": 0.5, "y": 0.5}),
    ]:
        assert client.post(url, json=body).status_code == 409  # not frozen
    assert client.get("/api/attunement/hints").status_code == 409
    assert (
        client.post("/api/attunement/picks", json={"tiles": []}).status_code
        == 400
    )
    assert (
        client.post(
            "/api/attunement/clicks", json={"x": 0.5, "y": 0.5, "kind": "maybe"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/attunement/picks", json={"tiles": [{"x0": 1}]}
        ).status_code
        == 400
    )
