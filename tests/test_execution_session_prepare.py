"""Host preparation owns updates; the worker only confirms the installation."""

import asyncio
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from bettergi_adapter import manager


@pytest.mark.asyncio
async def test_host_hook_holds_installation_access_only_during_preparation(
    tmp_path, monkeypatch
):
    active = []

    @contextmanager
    def access(root):
        active.append(root)
        try:
            yield
        finally:
            active.clear()

    async def update(*args, **kwargs):
        assert active == [tmp_path]
        return "ready"

    config = SimpleNamespace(
        Info=SimpleNamespace(RootPath=tmp_path),
        Update=SimpleNamespace(TakeoverEnabled=True),
    )
    script = SimpleNamespace(
        script_id="script",
        set_log=AsyncMock(),
        root=SimpleNamespace(info=SimpleNamespace(mode=manager.TaskMode.AUTO_PROXY)),
    )
    monkeypatch.setattr(manager.script_install, "installation_access", access)
    monkeypatch.setattr(
        manager.program_update, "recover_update_notice", lambda root: None
    )
    monkeypatch.setattr(manager, "run_script_update", update)
    suppress = []
    monkeypatch.setattr(
        manager.program_update, "suppress_update_notice", suppress.append
    )
    await manager.execution_session_prepare(script, config)
    assert active == []
    assert suppress == []


@pytest.mark.asyncio
async def test_worker_confirms_without_repeating_update(tmp_path, monkeypatch):
    import auto_mas_core.execution_session as session

    monkeypatch.setattr(session, "is_worker", lambda: True)
    update = AsyncMock()
    confirm = AsyncMock()
    monkeypatch.setattr(manager, "prepare_program_update", update)
    monkeypatch.setattr(manager.program_update, "confirm_current_install", confirm)
    monkeypatch.setattr(
        manager.program_update, "suppress_update_notice", lambda root: None
    )
    expander = object.__new__(manager.BetterGIExpander)
    expander._update_root = tmp_path
    expander._program_update_prepared = False
    expander.script_config = SimpleNamespace(
        Update=SimpleNamespace(TakeoverEnabled=True)
    )
    await expander._prepare_script_update()
    confirm.assert_awaited_once_with(tmp_path)
    update.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "error",
    [asyncio.CancelledError(), manager.script_install.InstallUnsafeError("unsafe")],
)
async def test_preparation_propagates_cancel_and_unsafe_install(
    tmp_path, monkeypatch, error
):
    config = SimpleNamespace(
        Info=SimpleNamespace(RootPath=tmp_path),
        Update=SimpleNamespace(TakeoverEnabled=True),
    )
    script = SimpleNamespace(
        script_id="script",
        set_log=AsyncMock(),
        root=SimpleNamespace(info=SimpleNamespace(mode=manager.TaskMode.AUTO_PROXY)),
    )
    monkeypatch.setattr(manager, "run_script_update", AsyncMock(side_effect=error))
    with pytest.raises(type(error)):
        await manager.prepare_program_update(script, config)


@pytest.mark.asyncio
async def test_regular_update_failure_confirms_install_before_continuing(
    tmp_path, monkeypatch
):
    config = SimpleNamespace(
        Info=SimpleNamespace(RootPath=tmp_path),
        Update=SimpleNamespace(TakeoverEnabled=True),
    )
    script = SimpleNamespace(script_id="script", set_log=AsyncMock())
    monkeypatch.setattr(
        manager, "run_script_update", AsyncMock(side_effect=RuntimeError("network"))
    )
    confirm = AsyncMock()
    monkeypatch.setattr(manager.program_update, "confirm_current_install", confirm)
    await manager.prepare_program_update(script, config)
    confirm.assert_awaited_once_with(tmp_path)
    assert "沿用当前安装" in script.set_log.call_args.args[0]
