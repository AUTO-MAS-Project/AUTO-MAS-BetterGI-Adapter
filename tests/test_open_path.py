"""验证「打开目录 / 启动 BetterGI」入口只接受固定键，且不会打开不存在的目标。

真实打开动作（os.startfile）在每个用例里都被替换掉，测试期间不会弹出窗口或启动程序。
"""

import json
from pathlib import Path

import pytest
from app.config import ConfigCollection, config_manager
from app.core import Config, Plugin
from app.models.config import PluginRecord, PluginRegistryCollection
from app.plugin.calls import CallGate
from app.plugin.types import PluginState
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from bettergi_adapter import api, api_service
from bettergi_adapter.config import BetterGIConfig
from bettergi_adapter.plugin import Plugin as Adapter

NAME = "bettergi_adapter"


async def register_plugin(monkeypatch) -> None:
    """把插件登记成启用态，否则 Config.add_script("BetterGI") 会判定插件未启用。"""

    registry = PluginRegistryCollection.build()
    await registry.activate()
    record_id = registry.add(
        PluginRecord,
        payload={"info": {"plugin_name": NAME, "state": PluginState.ENABLED}},
    )
    await registry.commit()
    record = registry[record_id]
    record._plugin_cls = Adapter
    record._plugin = Adapter()
    monkeypatch.setattr(Config, "plugin_registry", registry)
    monkeypatch.setattr(Plugin, "script_types", {record.uid: Adapter.decl})
    # 适配器覆盖了生命周期钩子，宿主取 `registered_script` 时会要求该插件有调用门
    monkeypatch.setitem(Plugin._calls, record.uid, CallGate())


async def make_script(monkeypatch, tmp_path) -> tuple[str, Path]:
    """建一个带 RootPath 的 BetterGI 托管：JsScript 目录与主程序存在，其余目录不存在。"""

    await register_plugin(monkeypatch)
    scripts = ConfigCollection.build([BetterGIConfig])
    await scripts.activate()
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    await Adapter().pre_enable()
    script_uid, script = await Config.add_script("BetterGI")
    installation = tmp_path.with_name(f"{tmp_path.name}-installation")
    (installation / "User" / "JsScript").mkdir(parents=True)
    (installation / "BetterGI.exe").touch()
    await script.update(
        BetterGIConfig.model_validate({"Info": {"RootPath": installation}})
    )
    return str(script_uid), installation


def record_opened(monkeypatch) -> list[Path]:
    """替换真实打开动作，返回记录表。"""

    opened: list[Path] = []
    monkeypatch.setattr(api_service, "_open_with_system", opened.append)
    return opened


async def test_opens_known_directory(monkeypatch, tmp_path):
    script_id, installation = await make_script(monkeypatch, tmp_path)
    opened = record_opened(monkeypatch)

    target = api_service.open_script_path(script_id, "jsScript")

    assert Path(target) == (installation / "User" / "JsScript").resolve()
    assert opened == [Path(target)]


async def test_opens_bettergi_executable(monkeypatch, tmp_path):
    script_id, installation = await make_script(monkeypatch, tmp_path)
    opened = record_opened(monkeypatch)

    target = api_service.open_script_path(script_id, "exe")

    assert Path(target) == (installation / "BetterGI.exe").resolve()
    assert opened == [Path(target)]


async def test_rejects_key_outside_whitelist(monkeypatch, tmp_path):
    script_id, _ = await make_script(monkeypatch, tmp_path)
    opened = record_opened(monkeypatch)

    for key in ("", "..", "C:/Windows/System32/cmd.exe", "jsScript/../../evil"):
        with pytest.raises(ValueError):
            api_service.open_script_path(script_id, key)
    assert opened == []


async def test_missing_directory_is_not_opened(monkeypatch, tmp_path):
    script_id, _ = await make_script(monkeypatch, tmp_path)
    opened = record_opened(monkeypatch)

    with pytest.raises(ValueError):
        api_service.open_script_path(script_id, "keyMouseScript")
    assert opened == []


async def test_missing_executable_is_not_opened(monkeypatch, tmp_path):
    script_id, installation = await make_script(monkeypatch, tmp_path)
    (installation / "BetterGI.exe").unlink()
    opened = record_opened(monkeypatch)

    with pytest.raises(ValueError):
        api_service.open_script_path(script_id, "exe")
    assert opened == []


async def test_route_rejects_path_like_key(monkeypatch, tmp_path):
    script_id, _ = await make_script(monkeypatch, tmp_path)
    record_opened(monkeypatch)
    app = FastAPI()
    app.include_router(api.router)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        accepted = await client.post(
            "/bettergi/open-path", json={"scriptId": script_id, "key": "jsScript"}
        )
        assert accepted.status_code == 200
        assert accepted.json()["code"] == 200

        # 键是 Literal 枚举：路径样式入参在模型层就被拒，进不到业务函数
        rejected = await client.post(
            "/bettergi/open-path",
            json={"scriptId": script_id, "key": "C:/Windows/System32/cmd.exe"},
        )
        assert rejected.status_code == 422


def test_non_windows_platform_is_refused(monkeypatch, tmp_path):
    """打开目录依赖 Windows 的 startfile：其他平台应明确报错而不是静默什么都不做。"""

    monkeypatch.setattr(api_service.sys, "platform", "linux")
    with pytest.raises(RuntimeError):
        api_service._open_with_system(tmp_path)


OPEN_BUTTON_KEYS = (
    "bettergiOpenScriptRepo",
    "bettergiOpenScriptDir",
    "bettergiOpenTaskDir",
    "bettergiOpenBgi",
    "bettergiOpenKeyMouseDir",
    "bettergiOpenScriptGroupDir",
)


def test_open_buttons_have_every_locale_string():
    """按钮文案走插件词表：三个语种缺一条，界面上就会直接显示原始 key。"""

    package = Path(api_service.__file__).resolve().parent
    for locale in ("zh-CN", "en-US", "ja-JP"):
        messages = json.loads(
            (package / "i18n" / f"{locale}.json").read_text(encoding="utf-8")
        )
        for key in OPEN_BUTTON_KEYS:
            value = messages.get(f"plugins.bettergi_adapter.panel.editor.{key}")
            assert isinstance(value, str) and value.strip(), f"{locale} 缺少 {key}"
