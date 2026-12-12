import threading
import time

import numpy as np
import pytest

from wand_core import normalize
from wand_core.classifiers import Classifier
from wand_core.types import Gesture, Position
from wand_infer.recognizer import Recognizer, RecognizerStoppedError

LABELS = ("alohomora", "reparo")
SIZE = (640, 480)


class FakeClassifier(Classifier):
    """Returns fixed probabilities and records what it was given."""

    def __init__(self, probabilities=(0.8, 0.2)):
        super().__init__(LABELS, normalize.DEFAULT_POINTS, {})
        self.fixed = np.asarray(probabilities)
        self.seen = []

    def predict_probabilities(self, gestures):
        self.seen.extend(gestures)
        return np.tile(self.fixed, (len(gestures), 1))


class BlockingClassifier(FakeClassifier):
    def __init__(self):
        super().__init__()
        self.release = threading.Event()

    def predict_probabilities(self, gestures):
        assert self.release.wait(5)
        return super().predict_probabilities(gestures)


def make_gesture(end_x=0.8, frames=20):
    positions = [
        Position(i / 30, 0.2 + (end_x - 0.2) * i / (frames - 1), 0.5)
        for i in range(frames)
    ]
    return Gesture(positions, 0.0, positions[-1].time_s, *SIZE)


def collect():
    outcomes, arrived = [], threading.Condition()

    def on_outcome(outcome):
        with arrived:
            outcomes.append(outcome)
            arrived.notify_all()

    def wait_for(count, timeout=5):
        with arrived:
            assert arrived.wait_for(lambda: len(outcomes) >= count, timeout)

    return outcomes, on_outcome, wait_for


def test_the_step_gives_the_expected_prediction_and_a_time():
    classifier = FakeClassifier()
    outcome = Recognizer(classifier).recognize(make_gesture())
    assert outcome.prediction.label == "alohomora"
    assert outcome.prediction.confidence == pytest.approx(0.8)
    assert outcome.time_ms > 0
    assert outcome.failure is None and not outcome.busy


def test_the_classifier_is_given_the_normalized_gesture():
    classifier = FakeClassifier()
    gesture = make_gesture()
    Recognizer(classifier).recognize(gesture)
    expected = normalize.normalize(
        [p.time_s for p in gesture.positions],
        [p.horizontal for p in gesture.positions],
        [p.vertical for p in gesture.positions],
        SIZE,
    )
    np.testing.assert_allclose(classifier.seen[0], expected)


def test_a_gesture_without_a_frame_size_fails_in_the_outcome():
    gesture = make_gesture()
    gesture = Gesture(gesture.positions, 0.0, 1.0)
    outcome = Recognizer(FakeClassifier()).recognize(gesture)
    assert outcome.prediction is None
    assert "frame size" in outcome.failure


def test_the_thread_answers_in_order_once_each():
    outcomes, on_outcome, wait_for = collect()
    recognizer = Recognizer(FakeClassifier(), on_outcome)
    recognizer.start()
    gestures = [make_gesture(0.3 + 0.1 * i) for i in range(3)]
    for gesture in gestures:
        assert recognizer.submit(gesture)
    wait_for(3)
    recognizer.stop()
    assert [o.gesture for o in outcomes] == gestures
    assert all(o.prediction is not None for o in outcomes)


def test_a_full_queue_returns_at_once_and_reports_busy():
    classifier = BlockingClassifier()
    outcomes, on_outcome, wait_for = collect()
    recognizer = Recognizer(classifier, on_outcome, queue_size=2)
    recognizer.start()
    recognizer.submit(make_gesture())  # taken by the worker, which blocks
    deadline = time.monotonic() + 5
    while recognizer._queue.qsize() and time.monotonic() < deadline:
        time.sleep(0.005)
    assert recognizer.submit(make_gesture())
    assert recognizer.submit(make_gesture())
    started = time.monotonic()
    assert recognizer.submit(make_gesture()) is False
    assert time.monotonic() - started < 0.5
    assert outcomes[0].busy and outcomes[0].prediction is None
    classifier.release.set()
    wait_for(4)
    recognizer.stop()
    assert sum(o.prediction is not None for o in outcomes) == 3


def test_submitting_to_a_stopped_recognizer_is_an_error():
    recognizer = Recognizer(FakeClassifier())
    with pytest.raises(RecognizerStoppedError):
        recognizer.submit(make_gesture())
    recognizer.start()
    assert recognizer.running
    recognizer.stop()
    assert not recognizer.running
    assert not [t for t in threading.enumerate() if t.name == "recognizer"]
    with pytest.raises(RecognizerStoppedError):
        recognizer.submit(make_gesture())


def test_an_exception_in_the_classifier_does_not_end_the_worker():
    class Exploding(FakeClassifier):
        calls = 0

        def predict_probabilities(self, gestures):
            Exploding.calls += 1
            if Exploding.calls == 1:
                raise RuntimeError("boom")
            return super().predict_probabilities(gestures)

    outcomes, on_outcome, wait_for = collect()
    recognizer = Recognizer(Exploding(), on_outcome)
    recognizer.start()
    recognizer.submit(make_gesture())
    recognizer.submit(make_gesture())
    wait_for(2)
    recognizer.stop()
    assert "boom" in outcomes[0].failure and outcomes[0].prediction is None
    assert outcomes[1].prediction is not None


def test_a_failing_callback_does_not_end_the_worker():
    seen = []

    def on_outcome(outcome):
        seen.append(outcome)
        if len(seen) == 1:
            raise RuntimeError("listener failed")

    recognizer = Recognizer(FakeClassifier(), on_outcome)
    recognizer.start()
    recognizer.submit(make_gesture())
    recognizer.submit(make_gesture())
    deadline = time.monotonic() + 5
    while len(seen) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    recognizer.stop()
    assert len(seen) == 2
