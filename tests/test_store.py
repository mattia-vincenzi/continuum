from pathlib import Path

import pytest

from continuum.store import Store


def test_persistent_session_and_preferences(tmp_path: Path) -> None:
    state = Store(tmp_path)
    state.initialize()
    session = state.snapshot()["session_id"]
    state.set_provider("claude")
    state.set_model("claude", "sonnet")
    state.set_task("Write integration tests")
    other = Store(tmp_path)
    other.initialize()
    snapshot = other.snapshot()
    assert snapshot["session_id"] == session
    assert snapshot["preferred_provider"] == "claude"
    assert snapshot["model_claude"] == "sonnet"
    assert snapshot["task_status"] == "pending"
    assert "Write integration tests" in other.handoff()
    assert len(other.history()) == 3


def test_validation_and_no_history_for_invalid_data(tmp_path: Path) -> None:
    state = Store(tmp_path)
    state.initialize()
    with pytest.raises(ValueError):
        state.set_provider("unknown")
    with pytest.raises(ValueError):
        state.set_model("codex", "")
    with pytest.raises(ValueError):
        state.set_task(" ")
    assert not state.history()


def test_refuse_symlink(tmp_path: Path) -> None:
    target = tmp_path / "other"
    target.mkdir()
    (tmp_path / ".continuum").symlink_to(target, target_is_directory=True)
    state = Store(tmp_path)
    with pytest.raises(ValueError):
        state.initialize()
    assert not list(target.iterdir())


def test_permissions(tmp_path: Path) -> None:
    state = Store(tmp_path)
    state.initialize()
    assert state.directory.stat().st_mode & 0o777 == 0o700
    assert state.path.stat().st_mode & 0o777 == 0o600
