import importlib.util
import os
from collections.abc import Callable

import pytest

_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "scripts",
    "lint.py",
)
_spec = importlib.util.spec_from_file_location("lint", _SCRIPT)
assert _spec is not None
assert _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


class _FailingProcess:
    exitcode = 1

    def __init__(self, target: Callable[[], None]) -> None:
        pass

    def start(self) -> None:
        pass

    def join(self) -> None:
        pass


def _find_ruff() -> str:
    return "ruff"


def _run(*args: object, **kwargs: object) -> None:
    pass


def test_main_propagates_mypy_exit_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mod, "Process", _FailingProcess)
    monkeypatch.setattr(mod, "find_ruff_bin", _find_ruff)
    monkeypatch.setattr(mod.subprocess, "run", _run)
    with pytest.raises(SystemExit) as exc_info:
        mod.main()
    assert exc_info.value.code == 1
