"""Starting the application: load the configuration and wire the parts."""

from __future__ import annotations

import ipaddress
from pathlib import Path

from fastapi import FastAPI

from wand_core.sources import CameraMode
from wand_infer import api
from wand_infer.catalog import Catalog
from wand_infer.preview import CameraPreview
from wand_infer.run import RunService, SourceFactory, camera_source
from wand_infer.server import STATIC_DIR, EventHub, build_app
from wand_infer.settings import InferenceSettings, load_inference_settings
from wand_infer.state import ApplicationState
from wand_infer.stream import StreamService


def default_config_dir() -> Path:
    """``config/`` in the working folder, else the repository's own."""
    here = Path.cwd() / "config"
    if here.is_dir():
        return here
    return Path(__file__).resolve().parents[3] / "config"


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def create_application(
    config_dir: Path,
    settings: InferenceSettings | None = None,
    source_factory: SourceFactory = camera_source,
    catalog: Catalog | None = None,
    static_dir: Path | None = STATIC_DIR,
) -> tuple[FastAPI, RunService, ApplicationState]:
    config_dir = Path(config_dir)
    settings = settings or load_inference_settings(config_dir)
    location = Path(settings.models_location)
    if not location.is_absolute():
        location = config_dir.parent / location
    catalog = catalog or Catalog(config_dir, location)
    state = ApplicationState()
    hub = EventHub(state)
    run = RunService(
        state,
        config_dir,
        settings,
        catalog,
        on_action=hub.on_action,
        source_factory=source_factory,
    )
    run.on_motion = hub.on_motion
    stream = StreamService(lambda: run.engine)
    preview = CameraPreview(
        source_factory,
        CameraMode(
            settings.camera.width,
            settings.camera.height,
            float(settings.camera.fps),
        ),
        settings.mirror_preview,
        lambda: state.snapshot.journey.active,
    )
    run.before_begin = preview.stop
    router = api.create_router(
        run,
        state,
        catalog,
        config_dir,
        preview,
        {
            "camera": settings.camera.index,
            "model": settings.model,
            "profile": settings.profile,
        },
        settings.mirror_preview,
    )
    router.include_router(stream.router)
    app = build_app(
        state,
        hub,
        [router],
        static_dir=static_dir,
        on_shutdown=lambda: (preview.shutdown(), run.end()),
    )
    app.state.preview = preview
    return app, run, state
