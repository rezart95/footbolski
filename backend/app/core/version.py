"""The app version, read from backend/pyproject.toml so there is one place to bump.

Releases are tracked in CHANGELOG.md and tagged `vX.Y.Z`; the frontend's
package.json carries the same number.
"""

import tomllib
from pathlib import Path

_PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _read_version() -> str:
    try:
        with _PYPROJECT.open("rb") as handle:
            return tomllib.load(handle)["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "unknown"


APP_VERSION = _read_version()
