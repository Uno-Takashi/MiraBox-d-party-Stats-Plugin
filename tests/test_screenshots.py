"""docs/images is what the code draws now (scripts/screenshots.py). The committed pictures are rendered on Linux, like
CI's test job; the check that only compares a fresh render with itself runs everywhere."""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("screenshots", ROOT / "scripts" / "screenshots.py")
screenshots = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screenshots)


@pytest.mark.skipif(
    not sys.platform.startswith("linux"),
    reason="docs/images is rendered on Linux (as CI's test job does); Pillow's text rendering differs by platform, so "
    "the byte comparison only holds there",
)
def test_docs_images_are_up_to_date():
    assert screenshots.main(["--check"]) == 0


def test_check_reports_stale_pictures(tmp_path, capsys):
    assert screenshots.main(["--check", "--out", str(tmp_path)]) == 1
    assert "out of date" in capsys.readouterr().err
    assert screenshots.main(["--out", str(tmp_path)]) == 0
    assert screenshots.main(["--check", "--out", str(tmp_path)]) == 0
