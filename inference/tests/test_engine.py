import threading
import time
from collections import deque

import numpy as np
import pytest
from support import rest, scene_frames
from test_recognizer import BlockingClassifier

from wand_core.settings import MotionSettings, VisionSettings
from wand_core.sources import CameraOpenError, Frame, FrameSource
from wand_core.testing.synthetic import SceneStyle, line_path
from wand_infer.engine import CaptureEngine, EngineError
from wand_infer.recognizer import Recognizer
from wand_infer.state import ApplicationState, Owner, SettingsState


class QueueSource(FrameSource):
    """Frames are fed by the test; with none waiting, ``read`` gives None."""

    def __init__(self, fail_open=False):
        self.frames = deque()
        self.opened = self.closed = False
        self.fail_open = fail_open

    def feed(self, frames):
        self.frames.extend(Frame(image, t) for image, t in frames)

    def open(self):
        if self.fail_open:
            raise CameraOpenError("cannot open camera 0")
        self.opened = True

    def read(self):
        return self.frames.popleft() if self.frames else None

    def close(self):
        self.closed = True

    @property
    def frame_size(self):
        return (640, 480)

    @property
    def nominal_fps(self):
        return 30.0


def gesture_centers():
    path = [tuple(p) for p in line_path(30, (0.3, 0.5), (0.7, 0.5))]
    return rest((0.3, 0.5), 15) + path + rest(path[-1], 20)


def wait_until(condition, timeout=10):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.005)


@pytest.fixture
def make_engine():
    engines = []

    def make(source=None, mirror=True, detect=True, timeout=5.0, **kwargs):
        state = ApplicationState()
        source = source or QueueSource()
        engine = CaptureEngine(
            state,
            source,
            mirror=mirror,
            detect=detect,
            no_frame_timeout_s=timeout,
            **kwargs,
        )
        engines.append(engine)
        return engine, state, source

    yield make
    for engine in engines:
        engine.stop()


def process(engine, source, frames):
    start = engine.frame_count
    source.feed(frames)
    wait_until(lambda: engine.frame_count >= start + len(frames))


def test_a_gesture_is_delivered_once_from_the_unmirrored_frames(make_engine):
    engine, state, source = make_engine(mirror=True)
    gestures = []
    engine.on_gesture = gestures.append
    engine.start()
    process(engine, source, scene_frames(gesture_centers()))
    assert len(gestures) == 1
    xs = [p.horizontal for p in gestures[0].positions]
    assert xs[0] == pytest.approx(0.3, abs=0.05)
    assert xs[-1] == pytest.approx(0.7, abs=0.05)


def disc_column(picture):
    """The mean column of the orange pixels of a picture, as a fraction."""
    import cv2

    hsv = cv2.cvtColor(picture, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (5, 120, 120), (25, 255, 255))
    return float(np.nonzero(mask)[1].mean()) / picture.shape[1]


@pytest.mark.parametrize("mirror", [True, False])
def test_only_the_published_picture_is_mirrored(make_engine, mirror):
    engine, state, source = make_engine(mirror=mirror, detect=False)
    engine.start()
    frames = scene_frames([(0.8, 0.5)] * 3)
    process(engine, source, frames)
    number, picture = engine.wait_for_frame("camera", 0, 5)
    assert number == 3
    expected = 0.2 if mirror else 0.8
    assert disc_column(picture) == pytest.approx(expected, abs=0.03)
    raw, _ = engine.latest_frame()
    assert disc_column(raw) == pytest.approx(0.8, abs=0.03)
    assert np.array_equal(raw, frames[-1][0])  # unannotated


def test_the_reading_has_view_coordinates(make_engine):
    engine, state, source = make_engine(mirror=True, detect=False)
    readings = []
    engine.add_motion_listener(readings.append)
    engine.start()
    process(engine, source, scene_frames([(0.8, 0.5)] * 2))
    assert readings[-1]["x"] == pytest.approx(0.2, abs=0.02)
    assert readings[-1]["y"] == pytest.approx(0.5, abs=0.02)
    assert {"speed", "moving", "state", "startSpeed", "endSpeed"} <= set(
        readings[-1]
    )


def test_track_mode_gives_no_gesture_and_detect_mode_restores_them(make_engine):
    engine, state, source = make_engine(detect=False)
    gestures = []
    engine.on_gesture = gestures.append
    engine.start()
    process(engine, source, scene_frames(gesture_centers()))
    assert gestures == []
    engine.set_detect(True)
    process(engine, source, scene_frames(gesture_centers(), start_s=10.0))
    assert len(gestures) == 1


def test_discards_and_every_detection_reach_their_hooks(make_engine):
    engine, state, source = make_engine()
    discards, outputs = [], []
    engine.on_discard = discards.append
    engine.frame_hook = lambda output: outputs.append(output) or {"orb": 1}
    readings = []
    engine.add_motion_listener(readings.append)
    engine.start()
    flick = [tuple(p) for p in line_path(5, (0.3, 0.5), (0.7, 0.5))]
    centers = rest((0.3, 0.5), 10) + flick + rest(flick[-1], 20)
    process(engine, source, scene_frames(centers))
    assert [d.reason.value for d in discards] == ["too_short"]
    assert len(outputs) == len(centers)
    assert readings[-1]["orb"] == 1  # the hook's extra is in the reading


def test_changing_the_settings_changes_the_detection(make_engine):
    engine, state, source = make_engine(detect=False)
    found = []
    engine.frame_hook = lambda output: found.append(output.detection.found)
    engine.start()
    green = SceneStyle(disk_hsv=(60, 220, 230))
    process(engine, source, scene_frames([(0.5, 0.5)] * 3, style=green))
    assert found == [False, False, False]
    state.update(
        Owner.INDUCTION_SERVICE,
        settings=SettingsState(
            VisionSettings(hue_center=60, hue_half_width=8), MotionSettings()
        ),
    )
    process(engine, source, scene_frames([(0.5, 0.5)] * 3, style=green))
    assert found[3:] == [True, True, True]


def test_the_camera_that_cannot_open_is_reported(make_engine):
    engine, state, source = make_engine(QueueSource(fail_open=True))
    with pytest.raises(EngineError, match="cannot open camera 0"):
        engine.start()
    assert not engine.running


def test_frames_that_stop_end_the_loop_with_a_reason(make_engine):
    engine, state, source = make_engine(timeout=0.2)
    reasons = []
    engine.on_failure = reasons.append
    engine.start()
    process(engine, source, scene_frames([(0.5, 0.5)] * 2))
    wait_until(lambda: not engine.running)
    assert len(reasons) == 1 and "stopped delivering" in reasons[0]
    assert engine.failure == reasons[0]


def test_the_frame_rate_is_measured_from_the_timestamps(make_engine):
    engine, state, source = make_engine(detect=False)
    engine.start()
    process(engine, source, scene_frames([(0.5, 0.5)] * 70, fps=24.0))
    wait_until(lambda: state.snapshot.fps is not None)
    assert state.snapshot.fps == pytest.approx(24.0, rel=0.05)


def test_the_camera_is_written_to_the_state(make_engine):
    engine, state, source = make_engine(device="index:0", index=0)
    engine.start()
    camera = state.snapshot.camera
    assert (camera.device, camera.index) == ("index:0", 0)
    assert (camera.actual.width, camera.actual.height) == (640, 480)


def test_a_blocked_classifier_does_not_delay_the_loop(make_engine):
    engine, state, source = make_engine()
    classifier = BlockingClassifier()
    recognizer = Recognizer(classifier)
    recognizer.start()
    engine.on_gesture = recognizer.submit
    engine.start()
    centers = gesture_centers() + rest((0.7, 0.5), 60)
    process(engine, source, scene_frames(centers))  # all frames get through
    assert engine.frame_count == len(centers)
    classifier.release.set()
    recognizer.stop()


def test_stopping_ends_the_thread_and_closes_the_source(make_engine):
    engine, state, source = make_engine()
    engine.start()
    assert source.opened and engine.running
    engine.stop()
    assert not engine.running and source.closed
    assert not [t for t in threading.enumerate() if t.name == "capture-engine"]
    engine.stop()  # twice is safe
