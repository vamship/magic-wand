"""The `models` and `replay` commands (design section 5.3)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TextIO

from wand_core.settings import SettingsError, resolve_settings
from wand_core.sources import FrameSourceError, VideoFileSource
from wand_infer.catalog import Catalog, ModelNotUsableError
from wand_infer.detector import Detector
from wand_infer.recognizer import Recognizer
from wand_infer.settings import load_actions, load_inference_settings


def make_catalog(config: Path) -> Catalog:
    settings = load_inference_settings(config)
    location = Path(settings.models_location)
    if not location.is_absolute():
        location = config.parent / location
    return Catalog(config, location)


def models(config: Path, out: TextIO | None = None) -> int:
    """List the models and whether each is usable."""
    out = out or sys.stdout
    try:
        listed = make_catalog(config).models()
    except (SettingsError, ValueError) as error:
        print(f"wand-infer: {error}", file=sys.stderr)
        return 1
    for info in listed:
        status = "usable" if info.usable else f"unusable: {info.reason}"
        accuracy = (
            f"{info.accuracy:.1%}" if info.accuracy is not None else "unknown"
        )
        kind = " (mock)" if info.mock else ""
        print(
            f"{info.id}{kind}\t{info.family}\t{len(info.labels)} spells\t"
            f"accuracy {accuracy}\t{status}",
            file=out,
        )
    return 0


def replay(
    video: Path,
    config: Path,
    model: str,
    profile: str,
    strictness: float | None = None,
    as_json: bool = False,
    out: TextIO | None = None,
) -> int:
    """Run the pipeline on a video file, printing one line per result."""
    out = out or sys.stdout
    try:
        actions = load_actions(config)
        threshold = actions.threshold_for(
            actions.strictness if strictness is None else strictness
        )
        working = resolve_settings(config, profile)
        classifier = make_catalog(config).load_model(model)
        source = VideoFileSource(video)
        source.open()
    except (
        SettingsError,
        ModelNotUsableError,
        FrameSourceError,
        ValueError,
    ) as e:
        print(f"wand-infer: {e}", file=sys.stderr)
        return 1

    def emit(time_s: float, kind: str, **fields) -> None:
        if as_json:
            print(
                json.dumps({"timeS": round(time_s, 3), "kind": kind, **fields}),
                file=out,
            )
        else:
            detail = " ".join(f"{v}" for v in fields.values())
            print(f"{time_s:8.2f}  {kind:<10} {detail}".rstrip(), file=out)

    try:
        detector = Detector(
            working.vision, working.motion, source.frame_size, detect=True
        )
        recognizer = Recognizer(classifier)
        while (frame := source.read()) is not None:
            output = detector.process(frame.image, frame.timestamp_s)
            if output.discard is not None:
                emit(
                    output.discard.timestamp_s,
                    "discarded",
                    reason=output.discard.reason.value,
                )
            if output.gesture is None:
                continue
            gesture = output.gesture
            time_s = gesture.positions[-1].time_s
            outcome = recognizer.recognize(gesture)
            if outcome.prediction is None:
                emit(time_s, "failed", reason=outcome.failure)
                continue
            prediction = outcome.prediction
            kind = (
                "recognized"
                if prediction.confidence >= threshold
                else "ignored"
            )
            emit(
                time_s,
                kind,
                spell=prediction.label,
                confidence=round(float(prediction.confidence), 4),
            )
    finally:
        source.close()
    return 0
