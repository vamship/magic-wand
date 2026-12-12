"""The Recognizer: the normalizer and a classifier, on a worker thread.

``recognize`` is the synchronous step that the replay command and the tests
call; the worker thread runs the same step for gestures submitted by the
frame loop, which must never wait for the classifier
(``inference/docs/design.md`` section 4.7).
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from wand_core import normalize
from wand_core.classifiers import Classifier, Prediction
from wand_core.types import Gesture

logger = logging.getLogger(__name__)

QUEUE_SIZE = 4
POLL_S = 0.05


class RecognizerStoppedError(RuntimeError):
    """A gesture was submitted to a recognizer that is not running."""


@dataclass(frozen=True)
class Outcome:
    """The answer for one gesture.

    Exactly one of ``prediction``, ``failure`` and ``busy`` describes it:
    the prediction and the time it took, the reason it failed, or that the
    gesture was dropped because the queue was full.
    """

    gesture: Gesture
    prediction: Prediction | None = None
    time_ms: float = 0.0
    failure: str | None = None
    busy: bool = False


class Recognizer:
    def __init__(
        self,
        classifier: Classifier,
        on_outcome: Callable[[Outcome], None] | None = None,
        queue_size: int = QUEUE_SIZE,
    ) -> None:
        self.classifier = classifier
        self._on_outcome = on_outcome or (lambda outcome: None)
        self._queue: queue.Queue[Gesture] = queue.Queue(queue_size)
        self._thread: threading.Thread | None = None
        self._stopping = threading.Event()

    # --- The step ------------------------------------------------------------

    def recognize(self, gesture: Gesture) -> Outcome:
        """Normalize and classify one gesture, and time it."""
        started = time.perf_counter()
        try:
            if gesture.frame_width is None or gesture.frame_height is None:
                raise ValueError("the gesture does not know its frame size")
            values = normalize.normalize(
                [p.time_s for p in gesture.positions],
                [p.horizontal for p in gesture.positions],
                [p.vertical for p in gesture.positions],
                (gesture.frame_width, gesture.frame_height),
            )
            prediction = self.classifier.predict(values)
        except Exception as error:  # noqa: BLE001 - reported, not raised
            return Outcome(gesture, failure=f"{type(error).__name__}: {error}")
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return Outcome(gesture, prediction=prediction, time_ms=elapsed_ms)

    # --- The thread ----------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._stopping.clear()
        self._thread = threading.Thread(
            target=self._work, name="recognizer", daemon=True
        )
        self._thread.start()

    def submit(self, gesture: Gesture) -> bool:
        """Queue a gesture without waiting.

        Returns false, after telling the callback the gesture was dropped as
        ``busy``, when the queue is full.
        """
        if not self.running:
            raise RecognizerStoppedError("the recognizer is not running")
        try:
            self._queue.put_nowait(gesture)
        except queue.Full:
            self._deliver(Outcome(gesture, busy=True))
            return False
        return True

    def stop(self) -> None:
        """Stop the thread and wait for it. Queued gestures are dropped."""
        self._stopping.set()
        thread, self._thread = self._thread, None
        if thread is not None:
            thread.join()
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def _work(self) -> None:
        while not self._stopping.is_set():
            try:
                gesture = self._queue.get(timeout=POLL_S)
            except queue.Empty:
                continue
            self._deliver(self.recognize(gesture))

    def _deliver(self, outcome: Outcome) -> None:
        try:
            self._on_outcome(outcome)
        except Exception:  # noqa: BLE001 - one bad listener must not stop it
            logger.exception("a recognizer callback failed")
