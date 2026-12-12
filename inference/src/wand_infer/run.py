"""The Run Service: prepares the camera and model, runs the journey.

It begins and ends the journey, moves the wizard between stages and routes
each prediction by stage (``inference/docs/design.md`` section 4.4).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from wand_core.settings import resolve_settings
from wand_core.sources import (
    CameraMode,
    CameraSource,
    FrameSource,
)
from wand_infer.catalog import Catalog, ModelNotUsableError
from wand_infer.engine import CaptureEngine, EngineError
from wand_infer.induction.service import InductionService
from wand_infer.recognizer import Outcome, Recognizer
from wand_infer.settings import (
    InferenceSettings,
    label_warnings,
    load_actions,
    load_labels,
    load_wands,
)
from wand_infer.state import (
    STAGES,
    ApplicationState,
    JourneyState,
    ModelState,
    Owner,
    SelectionState,
    SpellLabel,
    Stage,
)
from wand_infer.trigger import ActionEvent, ActionTrigger

logger = logging.getLogger(__name__)

# The stages that tune something, and the ones each choice after the Wand Shop
# visits (design section 3.1a).
TUNING = (Stage.ATTUNEMENT, Stage.TRAINING_GROUND)
ROUTES = {
    "use": (),
    "color": (Stage.ATTUNEMENT,),
    "motion": (Stage.TRAINING_GROUND,),
    "both": TUNING,
}

SourceFactory = Callable[[int, CameraMode], FrameSource]


def camera_source(index: int, mode: CameraMode) -> FrameSource:
    return CameraSource(index, mode.width, mode.height, mode.fps)


class JourneyError(RuntimeError):
    """A request that does not fit the state of the journey."""


class BeginError(RuntimeError):
    """The journey could not begin; the message says why."""


class RunService:
    def __init__(
        self,
        state: ApplicationState,
        config_dir: Path,
        settings: InferenceSettings,
        catalog: Catalog,
        on_action: Callable[[ActionEvent], None] | None = None,
        source_factory: SourceFactory = camera_source,
    ) -> None:
        self._state = state
        self._config_dir = Path(config_dir)
        self._settings = settings
        self._catalog = catalog
        self.on_action: Callable[[ActionEvent], None] = on_action or (
            lambda event: None
        )
        self._source_factory = source_factory
        self._lock = threading.RLock()
        self._camera_index: int | None = None
        self.engine: CaptureEngine | None = None
        self.recognizer: Recognizer | None = None
        self.induction: InductionService | None = None
        self.trigger: ActionTrigger | None = None
        self.on_motion: Callable[[dict], None] = lambda reading: None
        self._labels: list[str] = []
        self._strictness: float | None = None

    # --- The camera: opened at the Gate, kept for the journey -----------------

    def show_camera(self, index: int) -> None:
        """Open camera ``index`` for the Gate, and keep it open: the journey
        goes on with the camera already open. Choosing another camera while
        the journey is under way ends the journey."""
        with self._lock:
            if self._engine_open(index):
                return
            if self.active:
                self._drop_journey()
                self._state.update(
                    Owner.RUN_SERVICE, journey=JourneyState(), warnings=[]
                )
            self._open_engine(index)

    def _engine_open(self, index: int) -> bool:
        return (
            self.engine is not None
            and self.engine.running
            and self._camera_index == index
        )

    def _open_engine(self, index: int) -> None:
        self._stop_engine()
        mode = CameraMode(
            self._settings.camera.width,
            self._settings.camera.height,
            float(self._settings.camera.fps),
        )
        device = next(
            (c.device_id for c in self._catalog.cameras() if c.index == index),
            f"index:{index}",
        )
        engine = CaptureEngine(
            self._state,
            self._source_factory(index, mode),
            mirror=self._settings.mirror_preview,
            detect=False,
            device=device,
            index=index,
            requested=mode,
        )
        engine.on_failure = self._camera_failed
        try:
            engine.start()
        except EngineError as error:
            raise BeginError(str(error)) from error
        self.engine = engine
        self._camera_index = index
        logger.info("camera %d opened (%s)", index, device)

    def _stop_engine(self) -> None:
        engine, self.engine = self.engine, None
        self._camera_index = None
        if engine is not None:
            engine.stop()
            logger.info("camera closed")

    # --- Begin and end -------------------------------------------------------

    @property
    def active(self) -> bool:
        return self._state.snapshot.journey.active

    def begin(
        self,
        camera: int | None = None,
        model: str | None = None,
        profile: str | None = None,
    ) -> None:
        """Prepare everything and enter the first stage.

        On failure the reason is recorded and what the journey opened is
        released; the camera stays open.
        """
        with self._lock:
            if self.active:
                raise JourneyError("the journey has begun; end it first")
            camera = self._settings.camera.index if camera is None else camera
            model = model or self._settings.model
            profile = profile or self._settings.profile
            logger.info(
                "journey begins: camera %s, model %s, profile %s",
                camera,
                model,
                profile or "none",
            )
            try:
                self._begin(camera, model, profile)
            except Exception as error:
                self._drop_journey()
                reason = str(error) or type(error).__name__
                logger.warning("the journey could not begin: %s", reason)
                self._state.update(
                    Owner.RUN_SERVICE,
                    journey=JourneyState(failure=reason),
                )
                if isinstance(error, (BeginError, ModelNotUsableError)):
                    raise BeginError(reason) from error
                if isinstance(error, EngineError):
                    raise BeginError(reason) from error
                raise

    def _begin(self, camera: int, model_id: str, profile: str | None) -> None:
        try:
            actions = load_actions(self._config_dir)
            names = load_labels(self._config_dir)
            wands = load_wands(self._config_dir)
            defaults = resolve_settings(self._config_dir, None)
        except Exception as error:
            raise BeginError(
                f"the configuration is invalid: {error}"
            ) from error
        classifier = self._catalog.load_model(model_id)
        info = next(m for m in self._catalog.models() if m.id == model_id)
        labels = list(classifier.labels)
        self._labels = labels
        warnings = label_warnings(actions, labels)

        if not self._engine_open(camera):
            self._open_engine(camera)
        self.trigger = ActionTrigger(
            self._state,
            actions,
            {label: names.get(label, label) for label in labels},
            self._settings.history_size,
            lambda event: self.on_action(event),
            strictness=self._strictness,
        )
        self._state.update(
            Owner.RUN_SERVICE,
            selection=SelectionState(camera, model_id, profile),
            model=ModelState(
                model_id,
                info.family,
                info.mock,
                tuple(SpellLabel(i, names.get(i, i)) for i in labels),
                info.accuracy,
            ),
            warnings=warnings,
        )
        self.recognizer = Recognizer(classifier, self._route)
        self.engine.on_failure = self._camera_failed
        self.engine.on_gesture = self._gesture
        self.engine.add_motion_listener(self._motion)
        width, height = self.engine.frame_size
        self.induction = InductionService(
            self._state,
            self._config_dir,
            wands,
            defaults,
            self.engine.latest_frame,
            width / height,
            labels,
            mirror=self._settings.mirror_preview,
        )
        self.engine.frame_hook = self.induction.on_frame
        self.recognizer.start()
        if profile:
            self.induction.load_profile(profile)
            reached = STAGES[: STAGES.index(Stage.PRACTICE_HALL) + 1]
            self._set_stage(Stage.PRACTICE_HALL, reached)
        else:
            self._set_stage(Stage.WAND_SHOP, STAGES[:2])

    def end(self) -> None:
        """End the journey. The camera stays open for the Gate."""
        with self._lock:
            logger.info("journey ends")
            self._drop_journey()
            self._state.update(
                Owner.RUN_SERVICE,
                journey=JourneyState(),
                warnings=[],
            )

    def shutdown(self) -> None:
        """End the journey and close the camera (the application stops)."""
        with self._lock:
            self._drop_journey()
            self._stop_engine()
            self._state.update(
                Owner.RUN_SERVICE, journey=JourneyState(), warnings=[]
            )

    def _drop_journey(self) -> None:
        if self.recognizer is not None:
            self.recognizer.stop()
        if self.engine is not None:
            self.engine.clear_hooks()
        self.recognizer = self.induction = self.trigger = None

    def _camera_failed(self, reason: str) -> None:
        logger.error("the camera failed: %s", reason)
        self._state.modify(
            Owner.RUN_SERVICE,
            lambda s: {
                "journey": JourneyState(
                    s.journey.stage,
                    s.journey.reached,
                    False,
                    False,
                    f"the camera failed: {reason}",
                    s.journey.route,
                )
            },
        )

    # --- Moving through the stages -------------------------------------------

    @property
    def stage(self) -> Stage:
        return self._state.snapshot.journey.stage

    def _set_stage(
        self, stage: Stage, reached: tuple[Stage, ...], paused: bool = False
    ) -> None:
        logger.info("stage: %s", stage.value)
        if self.induction is not None:
            self.induction.enter(stage.value)
        self._state.update(
            Owner.RUN_SERVICE,
            journey=JourneyState(
                stage,
                tuple(reached),
                True,
                paused,
                None,
                self._state.snapshot.journey.route,
            ),
        )
        self._apply_mode()

    def _apply_mode(self) -> None:
        journey = self._state.snapshot.journey
        if self.engine is not None:
            self.engine.set_detect(
                journey.stage in (Stage.PRACTICE_HALL, Stage.SPELL_CHAMBER)
                and not journey.paused
            )

    def _require_active(self) -> None:
        if not self.active:
            raise JourneyError("the journey has not begun")

    def advance(self) -> Stage:
        """Go on to the next stage, if what this one asks has been done."""
        with self._lock:
            self._require_active()
            current = self.stage
            index = STAGES.index(current)
            if index + 1 >= len(STAGES):
                raise JourneyError("this is the last stage")
            self._check_ready(current)
            route = self._state.snapshot.journey.route
            target = STAGES[index + 1]
            while (
                route is not None and target in TUNING and target not in route
            ):
                target = STAGES[STAGES.index(target) + 1]
            reached = self._state.snapshot.journey.reached
            if target not in reached:
                reached = (*reached, target)
            self._set_stage(target, reached)
            return target

    def _check_ready(self, current: Stage) -> None:
        state = self._state.snapshot
        if current is Stage.WAND_SHOP and state.wand is None:
            raise JourneyError("choose a wand first")
        if current is Stage.ATTUNEMENT and not self.induction.attunement.done:
            raise JourneyError("the attunement is not complete")
        if (
            current is Stage.TRAINING_GROUND
            and self.induction.training.step.value != "done"
        ):
            raise JourneyError("the training is not complete")

    def go_to(self, stage: Stage) -> None:
        """Return to a stage already reached, which starts afresh."""
        with self._lock:
            self._require_active()
            journey = self._state.snapshot.journey
            if stage not in journey.reached:
                raise JourneyError(f"the {stage.value} has not been reached")
            self._set_stage(stage, journey.reached)

    def set_route(self, choice: str | None) -> None:
        """Choose what to do after the Wand Shop: ``use`` the saved
        calibration, tune the ``color``, the ``motion`` or ``both``. None
        forgets the choice (a wand was chosen again)."""
        with self._lock:
            self._require_active()
            if choice is None:
                route = None
            elif choice not in ROUTES:
                raise JourneyError(f"unknown route: {choice}")
            else:
                wand = self._state.snapshot.wand
                if wand is None:
                    raise JourneyError("choose a wand first")
                if choice == "use" and not self.induction.has_calibration(wand):
                    raise JourneyError("this wand has no saved calibration")
                route = ROUTES[choice]
            self._state.modify(
                Owner.RUN_SERVICE,
                lambda s: {"journey": replace(s.journey, route=route)},
            )

    def pause(self) -> None:
        self._set_paused(True)

    def resume(self) -> None:
        self._set_paused(False)

    def _set_paused(self, paused: bool) -> None:
        with self._lock:
            self._require_active()
            journey = self._state.snapshot.journey
            if journey.stage is not Stage.SPELL_CHAMBER:
                raise JourneyError("casting can only be paused in the chamber")
            self._state.update(
                Owner.RUN_SERVICE,
                journey=JourneyState(
                    journey.stage, journey.reached, True, paused, None
                ),
            )
            self._apply_mode()

    # --- Strictness and previews ---------------------------------------------

    def set_strictness(self, strictness: float) -> None:
        with self._lock:
            if self.trigger is None:
                raise JourneyError("the journey has not begun")
            self.trigger.set_strictness(strictness)
            self._strictness = strictness

    # --- Routing -------------------------------------------------------------

    def _gesture(self, gesture) -> None:
        if self.recognizer is not None and self.recognizer.running:
            self.recognizer.submit(gesture)

    def _motion(self, reading: dict) -> None:
        self.on_motion(reading)

    def _route(self, outcome: Outcome) -> None:
        if outcome.prediction is None:
            if outcome.failure:
                logger.warning("recognition failed: %s", outcome.failure)
            return
        prediction = outcome.prediction
        logger.info(
            "recognized %s (%.0f%%) in %.0f ms",
            prediction.label,
            prediction.confidence * 100,
            outcome.time_ms,
        )
        journey = self._state.snapshot.journey
        if journey.stage is Stage.PRACTICE_HALL and self.induction:
            self.induction.on_prediction(outcome.prediction, self._labels)
        elif (
            journey.stage is Stage.SPELL_CHAMBER
            and not journey.paused
            and self.trigger
        ):
            self.trigger.handle(outcome.prediction, outcome.time_ms)
