import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cancer_scraper.config import Settings
from cancer_scraper.storage import Storage

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def storage():
    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
def cfg(tmp_path):
    return Settings(db_path=tmp_path / "t.db", export_dir=tmp_path / "exp", min_domain_interval=0,
                    max_retries=1, respect_robots_txt=False)


@pytest.fixture
def fixture_text():
    return lambda name: (FIXTURES / name).read_text(encoding="utf-8")
