"""Pytest path setup ensuring backend app and monorepo shared packages resolve."""

from pathlib import Path
import sys

_TEST_FILE = Path(__file__).resolve()
BACKEND_ROOT = _TEST_FILE.parents[1]

# Monorepo layout: apps/<service>/backend/tests/conftest.py -> shared/ at parents[4]
# Container layout: /app/tests/conftest.py -> shared/ at BACKEND_ROOT (/app)
_CANDIDATES = [BACKEND_ROOT]
if len(_TEST_FILE.parents) > 4:
    _CANDIDATES.append(_TEST_FILE.parents[4])

for _candidate in _CANDIDATES:
    if (_candidate / "shared").is_dir():
        _path_str = str(_candidate)
        if _path_str not in sys.path:
            sys.path.insert(0, _path_str)

_backend_str = str(BACKEND_ROOT)
if _backend_str not in sys.path:
    sys.path.insert(0, _backend_str)
