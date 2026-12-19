"""验证 BetterGI 全页前端产物挂载和分发包。"""

import asyncio
import json
import os
import re
from email.parser import BytesParser
from pathlib import Path
from shutil import copy2, copytree
from threading import Event
from urllib.parse import urlsplit
from zipfile import ZipFile

from app.api import plugin_router
from app.api._config_editors import config_editor_context
from app.api.scripts import router as scripts_router
from app.config import ConfigCollection, config_manager
from app.core import Config, Plugin
from app.core.i18n import I18nManager
from app.models.config import PluginRecord, PluginRegistryCollection
from app.models.config.script import ScriptConfigCollection
from app.plugin.calls import CallGate
from app.plugin.frontend import MountedFrontend
from app.plugin.http import HttpRegistry
from app.plugin.types import PluginState
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

import bettergi_adapter
from bettergi_adapter import api_service
from bettergi_adapter.config import BetterGIConfig
from bettergi_adapter.plugin import Plugin as Adapter

PACKAGE = Path(bettergi_adapter.__file__).resolve().parent
SOURCE = Path(__file__).resolve().parents[1]
NAME = "bettergi_adapter"
LOCALES = ("zh-CN", "en-US", "ja-JP", "zh-TW", "de-DE", "sv-SE")


async def mount_frontend(monkeypatch):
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

    gate = CallGate()
    monkeypatch.setitem(Plugin._calls, record.uid, gate)
    frontend = MountedFrontend.load(PACKAGE, NAME, "BetterGI", None, gate)
    assert frontend is not None
    assert frontend.diagnostics == []
    assert frontend.block_pages == frozenset()
    assert [
        (binding.surface, binding.scriptType, binding.page)
        for binding in frontend.bindings
    ] == [
        ("script", "BetterGI", "script"),
        ("user", "BetterGI", "user"),
    ]

    app = FastAPI()
    app.include_router(plugin_router)
    app.include_router(scripts_router)
    http = HttpRegistry()
    monkeypatch.setattr(Plugin, "http", http)
    http.bind_app(app)
    http.mount(NAME, [], router=Adapter.api_router, frontend=frontend, gate=gate)
    return app, frontend


async def test_recording_preparation_cannot_recreate_deleted_account_data(
    monkeypatch, tmp_path
):
    scripts = ScriptConfigCollection.build(BetterGIConfig)
    await scripts.activate()
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    await mount_frontend(monkeypatch)
    installation = tmp_path.with_name(f"{tmp_path.name}-installation")
    installation.mkdir()
    (installation / "BetterGI.exe").touch()
    script_uid, _ = await Config.add_script(
        "BetterGI", payload={"Info": {"RootPath": str(installation)}}
    )
    script_id = str(script_uid)
    user_uid, user = await Config.add_user(script_id)
    user_id = str(user_uid)
    directory = Config.data_path / script_id / user_id
    directory.mkdir(parents=True)
    scan_started, scanning_done = Event(), Event()

    def prepare(*_args):
        scan_started.set()
        assert scanning_done.wait(5)
        return {directory / "late-recording.json": {"test": True}}

    monkeypatch.setattr(api_service, "prepare_queue_recordings", prepare)
    editing = asyncio.create_task(
        Config.update_user(
            script_id, user_id, {"OneDragon": {"Queue": '[{"name":"recording"}]'}}
        )
    )
    try:
        assert await asyncio.to_thread(scan_started.wait, 5)
        await Config.del_user(script_id, user_id)
        assert user.deleted and not directory.exists()
    finally:
        scanning_done.set()
        await editing
    assert not directory.exists()


async def test_built_panel_served_for_native_mount(monkeypatch):
    app, frontend = await mount_frontend(monkeypatch)
    root = f"/api/plugin/{NAME}/ui/{frontend.revision}"
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        script_page = frontend.pages["script"]["web"]
        assert script_page.panelApi == 2
        assert script_page.entry == "script.js"
        assert script_page.styles == ["script.css"]

        user_page = frontend.pages["user"]["web"]
        assert user_page.panelApi == 2
        assert user_page.entry == "user.js"
        assert user_page.styles == ["user.css"]

        for entry, style in (("script.js", "script.css"), ("user.js", "user.css")):
            js_resp = await client.get(f"{root}/{entry}")
            assert js_resp.status_code == 200
            assert js_resp.headers["Content-Type"].startswith("text/javascript")
            assert js_resp.headers["X-Content-Type-Options"] == "nosniff"
            assert "__AUTO_MAS_PLUGIN_MODULE__" in js_resp.text
            assert "__AUTO_MAS_HOST__" in js_resp.text

            css_resp = await client.get(f"{root}/{style}")
            assert css_resp.status_code == 200
            assert css_resp.headers["Content-Type"].startswith("text/css")
            assert css_resp.headers["X-Content-Type-Options"] == "nosniff"

    manager = I18nManager(Config.resource_path / "i18n")
    manager.set_package_roots({NAME: PACKAGE})
    for locale in LOCALES:
        messages, _ = await manager.get_messages(locale)
        panel = messages["plugins"][NAME]["panel"]["editor"]
        assert (
            panel["queue"]
            and panel["bettergiTeamConfig"]
            and panel["bettergiGameClient"]
        )


async def test_editor_blocks_and_scoped_routes(monkeypatch, tmp_path):
    scripts = ConfigCollection.build([BetterGIConfig])
    await scripts.activate()
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    app, frontend = await mount_frontend(monkeypatch)

    await Adapter().pre_enable()
    script_uid, script = await Config.add_script("BetterGI")
    script_id = str(script_uid)
    installation = tmp_path.with_name(f"{tmp_path.name}-installation")
    root = installation / "User" / "OneDragon"
    root.mkdir(parents=True)
    (installation / "BetterGI.exe").touch()
    await script.update(
        BetterGIConfig.model_validate({"Info": {"RootPath": installation}})
    )
    (root / "默认配置.json").write_text("{}", encoding="utf-8")

    script_ui = config_editor_context(script)
    assert script_ui.blocks is None
    assert script_ui.frontendSurfaces["script"] == frontend.surface_mount(
        name=NAME, page="script"
    )

    user_uid, user = await Config.add_user(script_id)
    user_id = str(user_uid)
    ui = config_editor_context(user)
    assert ui.blocks is None
    assert ui.frontendSurfaces["user"] == frontend.surface_mount(name=NAME, page="user")
    assert [(pool.key, pool.kind) for pool in ui.backupTargets] == [
        ("mas", "user"),
        ("native", "script"),
    ]
    assert "ScriptConfig" in user.info.supported_modes
    assert all(
        hint["field"] != "edit_native"
        for hint in user._get_ui_hints().get("action", [])
    )
    for pool in ui.backupTargets:
        assert (await Config.list_config_backups(script_id, user_id, pool.key))[
            "items"
        ] == []

    headers = {
        "X-Plugin-Ui-Provider": NAME,
        "X-Plugin-Ui-Activation": frontend.activation_id,
        "X-Plugin-Ui-Page": "user",
    }
    ids = {"scriptId": script_id, "userId": user_id}
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        prefix = f"/api/plugin/{NAME}"
        result = await client.get(
            f"{prefix}/bettergi/one-dragon/configs", params=ids, headers=headers
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert result.json()["data"][0]["value"] == "默认配置"
        editor = f"{prefix}/editor/user/{script_id}/{user_id}"
        context = await client.get(editor, headers=headers)
        assert context.json() == {
            "base": "independent",
            "owner": user_id,
            "shared": None,
            "sharedAccounts": 0,
            "rootConfigured": True,
            "gamePath": "",
            "plan": "",
        }

        result = await client.post(
            "/api/scripts/user/update",
            headers=headers,
            json={**ids, "data": {"OneDragon": {"PartyName": "战斗队伍"}}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert user.OneDragon.PartyName == "战斗队伍"
        settings = {
            **ids,
            "configName": "MAS独立配置",
            "groupName": "自动秘境",
        }
        result = await client.post(
            f"{prefix}/bettergi/one-dragon/settings",
            headers=headers,
            json={**settings, "settings": {"DomainName": "测试秘境"}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        reloaded = await client.get(
            f"{prefix}/bettergi/one-dragon/settings", params=settings, headers=headers
        )
        assert reloaded.json()["data"]["DomainName"] == "测试秘境"

        boss_settings = {
            **ids,
            "configName": "MAS独立配置",
            "groupName": "自动首领讨伐",
        }
        result = await client.post(
            f"{prefix}/bettergi/one-dragon/settings",
            headers=headers,
            json={
                **boss_settings,
                "settings": {
                    "AutoBossSpecifyRunCount": True,
                    "AutoBossTotalRunCountLimit": 5,
                },
            },
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        boss_step = next(
            step
            for step in json.loads(user.OneDragon.Plan)["steps"]
            if step["name"] == "自动首领讨伐"
        )
        user.OneDragon.BossClaimCounts = json.dumps({boss_step["uid"]: 2})
        await user.commit()

        claim = await client.get(
            f"{prefix}/bettergi/one-dragon/boss-claim-count",
            params={**ids, "groupName": "自动首领讨伐"},
            headers=headers,
        )
        assert claim.json()["count"] == 2
        assert claim.json()["limit"] == 5

        result = await client.post(
            f"{prefix}/bettergi/one-dragon/boss-claim-count/reset",
            headers=headers,
            json={**ids, "groupName": "自动首领讨伐"},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        claim = await client.get(
            f"{prefix}/bettergi/one-dragon/boss-claim-count",
            params={**ids, "groupName": "自动首领讨伐"},
            headers=headers,
        )
        assert claim.json()["count"] == 0

        result = await client.post(
            "/api/scripts/user/update",
            json={**ids, "data": {"Info": {"Base": "native"}}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert user.info.if_quick_config is False
        assert (await client.get(editor, headers=headers)).json()["base"] == "native"

        # 共享来源：owner 切到 Default，任务字段读写走托管 Shared 段
        result = await client.post(
            "/api/scripts/user/update",
            json={**ids, "data": {"info": {"mode": "shared"}}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert user.info.if_quick_config is True
        context = (await client.get(editor, headers=headers)).json()
        assert context["base"] == "shared"
        assert context["owner"] == "Default"
        assert context["shared"] is not None
        assert context["sharedAccounts"] == 1

        result = await client.post(
            f"{prefix}/bettergi/one-dragon/shared-fields",
            headers=headers,
            json={**ids, "settings": {"Plan": '{"steps": []}'}},
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert script.Shared.Plan == '{"steps": []}'
        got = await client.get(
            f"{prefix}/bettergi/one-dragon/shared-fields", params=ids, headers=headers
        )
        assert got.json()["data"]["Plan"] == '{"steps": []}'

        # 共享 → 独立：账号侧任务字段被共享配置覆盖
        result = await client.post(
            f"{prefix}/bettergi/one-dragon/copy-task-config",
            headers=headers,
            json=ids,
        )
        assert result.status_code == result.json()["code"] == 200, result.text
        assert result.json()["source"] == "shared"
        assert result.json()["target"] == "independent"
        assert result.json()["fields"] == 13  # 含新增共享字段 DefaultAdvancedStrategy
        assert user.OneDragon.Plan == '{"steps": []}'


def _check_market_metadata(archive):
    [path] = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
    info = BytesParser().parsebytes(archive.read(path))
    for item in info.get_all("Project-URL", []):
        _, url = item.split(",", 1)
        parsed = urlsplit(url.strip())
        assert parsed.scheme in {"https", "http"} and parsed.netloc
    body = info.get_payload(decode=True).decode("utf-8")
    match = re.match(r"^\s*<!--\s*auto-mas:i18n\s+(.*?)\s*-->", body, re.DOTALL)
    assert match, "wheel 缺少插件市场多语言展示声明"
    display = json.loads(match[1])
    for locale in ("zh_CN", "en", "ja"):
        for field in ("display_name_i18n", "description_i18n"):
            value = display[field].get(locale)
            assert isinstance(value, str) and value.strip(), (field, locale)
        tags = display["tags_i18n"].get(locale)
        assert (
            isinstance(tags, list)
            and tags
            and all(isinstance(tag, str) and tag.strip() for tag in tags)
        ), locale


def test_wheel_contains_ui_and_locales(tmp_path, monkeypatch):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        [wheel] = (SOURCE / "dist").glob("*.whl")
        assert not PACKAGE.is_relative_to(SOURCE / "src")
    else:
        from setuptools.build_meta import build_wheel

        sources = tmp_path / "sources"
        sources.mkdir()
        for filename in ("pyproject.toml", "README.md", "LICENSE"):
            copy2(SOURCE / filename, sources)
        copytree(SOURCE / "src" / NAME, sources / "src" / NAME)
        monkeypatch.chdir(sources)
        wheel = tmp_path / build_wheel(str(tmp_path))
    with ZipFile(wheel) as archive:
        _check_market_metadata(archive)
        paths = {
            f"{NAME}/ui/manifest.json",
            f"{NAME}/ui/script.js",
            f"{NAME}/ui/script.css",
            f"{NAME}/ui/user.js",
            f"{NAME}/ui/user.css",
            *(f"{NAME}/i18n/{locale}.json" for locale in LOCALES),
        }
        assets = {
            path.relative_to(PACKAGE.parent).as_posix()
            for folder in ("ui", "i18n")
            for path in (PACKAGE / folder).rglob("*")
            if path.is_file()
        }
        assert paths <= assets <= set(archive.namelist())
        for path in assets:
            assert archive.read(path) == (PACKAGE.parent / path).read_bytes()


def test_panel_editor_locales_share_one_key_set():
    """各语种的 `panel.editor.*` 键集必须一致：少一条，界面上就会直接显示原始 key。

    按 i18n 目录里**实际存在的**语种文件对齐，而不是写死三语种——新增语种时
    漏翻译会被这里挡住。
    """

    prefix = "plugins.bettergi_adapter.panel.editor."
    locales = sorted(path.stem for path in (PACKAGE / "i18n").glob("*.json"))
    assert {"zh-CN", "en-US", "ja-JP"} <= set(locales)
    key_sets = {
        locale: {
            key
            for key in json.loads(
                (PACKAGE / "i18n" / f"{locale}.json").read_text(encoding="utf-8")
            )
            if key.startswith(prefix)
        }
        for locale in locales
    }
    base = key_sets["zh-CN"]
    assert base, "词表里没有任何 panel.editor 键"
    for locale, keys in key_sets.items():
        assert keys == base, (
            f"{locale} 与 zh-CN 键集不一致：缺 {sorted(base - keys)}，多 {sorted(keys - base)}"
        )
