import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def lines():
    """Real PaddleOCR output, saved so tests don't need to run the models."""
    return lambda name: json.loads((ROOT / "tests" / "ocr" / f"{name}.json").read_text())
