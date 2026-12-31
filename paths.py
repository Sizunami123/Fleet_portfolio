import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
PARAMETER_DIR = PROJECT_ROOT / "parameter"
RESULT_DIR = PROJECT_ROOT / "result"
MATPLOTLIB_CONFIG_DIR = PROJECT_ROOT / ".matplotlib"
WORKSHOP_DB = PROJECT_ROOT / "workshop.sqlite3"


def parameter_file(name):
    return PARAMETER_DIR / name


def result_file(name):
    return RESULT_DIR / name


def ensure_result_dir():
    RESULT_DIR.mkdir(exist_ok=True)
    return RESULT_DIR


def configure_matplotlib_cache():
    MATPLOTLIB_CONFIG_DIR.mkdir(exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(MATPLOTLIB_CONFIG_DIR))
