"""The HTTP interface (``inference/docs/design.md`` section 5.2).

Commands answer only with success or an error and a reason; the result
shows up in the next ``state`` event.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from wand_core.casing import camel_keys
from wand_core.settings import SettingsError
from wand_infer import spellbook
from wand_infer.catalog import Catalog
from wand_infer.induction.attunement import AttunementError
from wand_infer.induction.service import UnknownSpellError, UnknownWandError
from wand_infer.run import BeginError, JourneyError, RunService
from wand_infer.server import (
    ConflictError,
    InvalidRequestError,
    NotFoundError,
)
from wand_infer.settings import load_actions
from wand_infer.state import ApplicationState, Stage
from wand_infer.trigger import UnknownSpellError as UnknownActionError

OK = {"ok": True}


class BeginRequest(BaseModel):
    camera: int | None = None
    model: str | None = None
    profile: str | None = None


class StageRequest(BaseModel):
    stage: str


class WandRequest(BaseModel):
    id: str


class ClickRequest(BaseModel):
    x: float
    y: float
    kind: str = "include"


class RouteRequest(BaseModel):
    route: str


class NewWandRequest(BaseModel):
    color: str
    name: str


class CameraRequest(BaseModel):
    camera: int


class Tile(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class PicksRequest(BaseModel):
    tiles: list[Tile]


class PracticeRequest(BaseModel):
    spell: str | None = None


class StrictnessRequest(BaseModel):
    strictness: float


def _plain(value: Any) -> Any:
    return camel_keys(dataclasses.asdict(value))


def _jpeg(image: np.ndarray | None, what: str) -> Response:
    if image is None:
        raise NotFoundError(f"there is no {what} yet")
    ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    headers = {"Cache-Control": "no-store"}
    return Response(data.tobytes(), media_type="image/jpeg", headers=headers)


def _as_seen(pattern, mirror: bool):
    """The pattern's points as the wizard sees them: the view is mirrored,
    so a pattern drawn in camera coordinates is flipped across."""
    if pattern is None:
        return None
    points = spellbook.pattern_points(pattern)
    if not mirror:
        return points
    return [(1.0 - x, y) for x, y in points]


def create_router(
    run: RunService,
    state: ApplicationState,
    catalog: Catalog,
    config_dir: Path,
    defaults: dict | None = None,
    mirror: bool = True,
) -> APIRouter:
    router = APIRouter()

    def induction():
        if run.induction is None:
            raise ConflictError("the journey has not begun")
        return run.induction

    @router.get("/defaults")
    def get_defaults() -> dict:
        return defaults or {}

    # --- Lists ---------------------------------------------------------------

    @router.get("/cameras")
    def cameras(refresh: bool = False) -> list:
        return [_plain(c) for c in catalog.cameras(refresh)]

    @router.post("/camera/show")
    def show_camera(body: CameraRequest) -> dict:
        try:
            run.show_camera(body.camera)
        except BeginError as error:
            raise ConflictError(str(error), "camera") from error
        return OK

    @router.get("/models")
    def models() -> list:
        return [_plain(m) for m in catalog.models()]

    @router.get("/profiles")
    def profiles() -> list:
        return catalog.profiles()

    @router.get("/wands")
    def wands() -> list:
        from wand_infer.settings import load_wands

        try:
            shop = load_wands(config_dir)
        except Exception as error:
            raise ConflictError(str(error)) from error
        has = _has_calibration(config_dir)
        return [
            {"id": w.id, "name": w.name, "description": w.description,
             "color": w.color, "hasCalibration": has(w.id)}
            for w in shop.wands
        ]  # fmt: skip

    @router.get("/wands/suggestion")
    def wand_suggestion(color: str) -> dict:
        from wand_infer import wandshop

        try:
            return {"name": wandshop.suggest_name(color)}
        except wandshop.WandError as error:
            raise InvalidRequestError(str(error)) from error

    @router.post("/wands")
    def register_wand(body: NewWandRequest) -> dict:
        from wand_infer import wandshop

        try:
            wand = wandshop.register_wand(config_dir, body.color, body.name)
        except wandshop.NameTakenError as error:
            raise ConflictError(str(error), "name_taken") from error
        except wandshop.WandError as error:
            raise InvalidRequestError(str(error)) from error
        if run.induction is not None:
            run.induction.reload_wands()
        return {
            "id": wand.id,
            "name": wand.name,
            "description": wand.description,
            "color": wand.color,
        }

    @router.get("/spells")
    def spells() -> list:
        labels = state.snapshot.model.labels
        try:
            actions = load_actions(config_dir)
        except Exception:
            actions = None
        try:
            patterns = spellbook.load_patterns(catalog.patterns_path).patterns
        except Exception:
            patterns = {}
        result = []
        for label in labels:
            pattern = patterns.get(label.id)
            result.append(
                {
                    "id": label.id,
                    "name": label.name,
                    "color": actions.action_for(label.id).color
                    if actions
                    else None,
                    "points": _as_seen(pattern, mirror),
                }
            )
        return result

    # --- Journey -------------------------------------------------------------

    @router.post("/journey/begin")
    def begin(body: BeginRequest | None = None) -> dict:
        body = body or BeginRequest()
        try:
            run.begin(body.camera, body.model, body.profile)
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        except BeginError as error:
            raise ConflictError(str(error), "begin_failed") from error
        except SettingsError as error:
            raise NotFoundError(str(error)) from error
        return OK

    @router.post("/journey/stage")
    def go_to(body: StageRequest) -> dict:
        try:
            stage = Stage(body.stage)
        except ValueError as error:
            raise InvalidRequestError(f"unknown stage: {body.stage}") from error
        try:
            run.go_to(stage)
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        return OK

    @router.post("/journey/advance")
    def advance() -> dict:
        try:
            run.advance()
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        return OK

    @router.post("/journey/end")
    def end() -> dict:
        run.end()
        return OK

    @router.put("/wand")
    def choose_wand(body: WandRequest) -> dict:
        try:
            induction().choose_wand(body.id)
        except UnknownWandError as error:
            raise NotFoundError(f"there is no wand {body.id!r}") from error
        run.set_route(None)
        return OK

    @router.put("/wand/settings")
    def keep_wand_settings() -> dict:
        try:
            induction().keep_settings()
        except UnknownWandError as error:
            raise ConflictError("choose a wand first", "journey") from error
        return OK

    @router.post("/journey/route")
    def route(body: RouteRequest) -> dict:
        try:
            run.set_route(body.route)
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        return OK

    # --- Attunement ----------------------------------------------------------

    @router.post("/attunement/pose")
    def pose() -> dict:
        induction().attunement.pose()
        return OK

    @router.post("/attunement/clicks")
    def click(body: ClickRequest) -> dict:
        if body.kind not in ("include", "exclude", "auto"):
            raise InvalidRequestError("kind must be include, exclude or auto")
        attunement = induction().attunement
        try:
            if body.kind == "include":
                attunement.click(body.x, body.y)
            elif body.kind == "exclude":
                attunement.exclude(body.x, body.y)
            else:
                attunement.click_auto(body.x, body.y)
        except AttunementError as error:
            raise ConflictError(str(error), "phase") from error
        except ValueError as error:
            raise InvalidRequestError(str(error)) from error
        return OK

    @router.post("/attunement/picks")
    def picks(body: PicksRequest) -> dict:
        if not body.tiles:
            raise InvalidRequestError("pick at least one tile")
        rects = [(t.x0, t.y0, t.x1, t.y1) for t in body.tiles]
        try:
            induction().attunement.pick(rects)
        except AttunementError as error:
            raise ConflictError(str(error), "phase") from error
        except ValueError as error:
            raise InvalidRequestError(str(error)) from error
        return OK

    @router.get("/attunement/hints")
    def hints(tile: float = 0.04) -> dict:
        try:
            return induction().attunement.hints(tile)
        except AttunementError as error:
            raise ConflictError(str(error), "phase") from error
        except ValueError as error:
            raise InvalidRequestError(str(error)) from error

    @router.get("/attunement/frame")
    def frame() -> Response:
        return _jpeg(induction().attunement.frozen_image(), "frozen frame")

    @router.get("/attunement/mask")
    def mask() -> Response:
        return _jpeg(induction().attunement.mask_overlay(), "mask")

    # --- Training, profiles, practice ----------------------------------------

    @router.post("/training/start")
    def training_start() -> dict:
        induction().training.start()
        return OK

    @router.put("/profiles/{name}")
    def save_profile(name: str) -> dict:
        try:
            induction().save_profile(name)
        except SettingsError as error:
            raise InvalidRequestError(str(error)) from error
        return OK

    @router.put("/practice/spell")
    def practice(body: PracticeRequest) -> dict:
        try:
            induction().choose_practice(body.spell)
        except UnknownSpellError as error:
            raise NotFoundError(f"there is no spell {body.spell!r}") from error
        return OK

    # --- Casting -------------------------------------------------------------

    @router.put("/strictness")
    def strictness(body: StrictnessRequest) -> dict:
        try:
            run.set_strictness(body.strictness)
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        except ValueError as error:
            raise InvalidRequestError(str(error)) from error
        return OK

    @router.post("/run/pause")
    def pause() -> dict:
        try:
            run.pause()
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        return OK

    @router.post("/run/resume")
    def resume() -> dict:
        try:
            run.resume()
        except JourneyError as error:
            raise ConflictError(str(error), "journey") from error
        return OK

    @router.post("/actions/{label}/preview")
    def preview_action(label: str) -> dict:
        if run.trigger is None:
            raise ConflictError("the journey has not begun", "journey")
        try:
            run.trigger.preview(label)
        except UnknownActionError as error:
            raise NotFoundError(f"there is no spell {label!r}") from error
        return OK

    return router


def _has_calibration(config_dir):
    """A function telling whether a wand has a saved calibration."""
    from wand_core.settings import SettingsError, profile_path

    def has(wand_id: str) -> bool:
        try:
            return profile_path(config_dir, wand_id).exists()
        except SettingsError:
            return False

    return has
