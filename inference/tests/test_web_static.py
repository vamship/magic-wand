import hashlib
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from wand_infer.app import create_application
from wand_infer.catalog import Catalog
from wand_infer.server import STATIC_DIR

REPO_CONFIG = Path(__file__).resolve().parents[2] / "config"
TEXT = [*STATIC_DIR.glob("app/**/*.js"), *STATIC_DIR.glob("*.css")]
TEXT += [*STATIC_DIR.glob("*.html")]


def test_the_shell_is_served(tmp_path):
    catalog = Catalog(REPO_CONFIG, tmp_path, lambda: [])
    app, run, _ = create_application(REPO_CONFIG, catalog=catalog)
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200 and "importmap" in page.text
        assert page.headers["cache-control"] == "no-cache"
        for path in ("/style.css", "/app/main.js", "/vendor/htm.module.js"):
            assert client.get(path).status_code == 200
        assert client.get("/fonts/cinzel-latin-400-normal.woff2").content


@pytest.mark.parametrize("path", TEXT, ids=lambda p: p.name)
def test_no_line_is_longer_than_80_columns(path):
    for number, line in enumerate(path.read_text().splitlines(), 1):
        assert len(line) <= 80, f"{path.name}:{number}"


def test_versions_lists_every_vendored_file_with_its_checksum():
    text = (STATIC_DIR / "VERSIONS.md").read_text()
    files = [*STATIC_DIR.glob("vendor/*.js"), *STATIC_DIR.glob("fonts/*")]
    assert files
    for path in files:
        relative = path.relative_to(STATIC_DIR).as_posix()
        assert f"`{relative}`" in text
        assert hashlib.sha256(path.read_bytes()).hexdigest() in text
    assert "SIL OFL" in text


def luminance(color: str) -> float:
    channels = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_every_text_color_meets_a_contrast_of_4_5_to_1():
    css = (STATIC_DIR / "style.css").read_text()
    colors = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", css))
    backgrounds = ["midnight", "indigo"]
    for text in ("parchment", "mist", "gold", "ember-text"):
        for background in backgrounds:
            ratio = contrast(colors[text], colors[background])
            assert ratio >= 4.5, (text, background, ratio)
    assert contrast(colors["midnight"], colors["gold"]) >= 4.5  # buttons


def test_the_live_view_closes_its_stream_when_it_leaves_the_page():
    source = (STATIC_DIR / "app" / "live.js").read_text()
    assert "image.current.src = NOTHING" in source  # frees a connection
