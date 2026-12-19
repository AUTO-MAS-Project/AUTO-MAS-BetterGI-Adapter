"""AutoFight 高级配置：共享默认投影、快照还原、自定义组组级读写。"""

from __future__ import annotations

import json
import uuid

import pytest

from bettergi_adapter.tools import autofight, one_dragon, one_dragon_bridge


def _write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_shared_schema_has_expected_scope_and_defaults():
    defaults = autofight.normalize_shared_defaults({})
    assert defaults["enabled"] is False
    assert defaults["enableCombatTargeting"] is False
    assert defaults["swimmingEnabled"] is True
    assert defaults["damageNumberRecognitionMode"] == 2
    assert defaults["finishDetectConfig.rotaryFactor"] == 12
    assert len(autofight.shared_global_leaves()) == 24
    assert len(autofight.shared_leyline_leaves()) == 6
    # 全局 timeout、拾取、策略选择等不应由共享默认接管。
    for excluded in (
        "timeout",
        "strategyName",
        "teamNames",
        "pickDropsAfterFightEnabled",
    ):
        assert excluded not in defaults
    group_defaults = autofight.group_autofight_defaults()
    assert len(group_defaults) == 36  # autoFightEnabled + 35 个有效原生字段
    assert "teamNames" not in group_defaults


def test_shared_validation_normalizes_and_rejects_bad_values():
    normalized = autofight.normalize_shared_defaults(
        {
            "enabled": "true",
            "damageNumberRecognitionMode": "Ocr",
            "guardianAvatar": "3",
            "guardianAvatarHold": 1,
            "finishDetectConfig.skipFightEndCheckWhenEnemyVisible": "false",
            "finishDetectConfig.blockCheckBeforeBattleSeconds": "1.5",
            "unknownNativeField": "ignored",
        },
        strict=True,
    )
    assert normalized["enabled"] is True
    assert normalized["damageNumberRecognitionMode"] == 1
    assert normalized["guardianAvatar"] == "3"
    assert normalized["guardianAvatarHold"] is True
    assert normalized["finishDetectConfig.blockCheckBeforeBattleSeconds"] == 1.5
    assert "unknownNativeField" not in normalized

    for bad in (
        {"damageNumberRecognitionMode": "rainbow"},
        {"targetingDetectionInterval": 0},
        {"guardianAvatar": "9"},
        {"finishDetectConfig.rotaryFactor": 14},
        {"finishDetectConfig.paimonEndCheckDelay": 0.01},
    ):
        with pytest.raises(ValueError):
            autofight.normalize_shared_defaults(bad, strict=True)


def test_shared_defaults_apply_to_native_carriers_and_restore_exactly(tmp_path):
    config_path = tmp_path / "User" / "config.json"
    original = {
        "autoFightConfig": {
            "strategyName": "原生策略",
            "lockLostWaitTime": 9,
            "finishDetectConfig": {
                "rotaryFactor": 7,
                "battleEndProgressBarColor": "#legacy",
            },
            "pickDropsAfterFightEnabled": False,
            "unknownNativeKey": "keep",
        },
        "autoLeyLineOutcropConfig": {
            "fightConfig": {
                "strategyName": "原生策略",
                "swimmingEnabled": False,
                "teamNames": "原生角色",
            }
        },
        "unrelated": {"keep": True},
    }
    _write_json(config_path, original)
    snapshot = one_dragon.snapshot_global_battle_config(tmp_path)

    settings = {
        "enabled": True,
        "enableCombatTargeting": True,
        "lockLostWaitTime": 0.8,
        "targetingDetectionInterval": 70,
        "damageNumberRecognitionMode": "Ocr",
        "drawRecognitionResults": False,
        "swimmingEnabled": False,
        "actionSchedulerByCd": "钟离;白术",
        "guardianAvatar": "4",
        "guardianCombatSkip": True,
        "guardianAvatarHold": True,
        "burstEnabled": True,
        "finishDetectConfig.fastCheckEnabled": True,
        "finishDetectConfig.rotaryFactor": 6,
        "finishDetectConfig.blockCheckBeforeBattleSeconds": 2.5,
    }
    assert autofight.apply_shared_defaults(tmp_path, settings) is True
    written = _read_json(config_path)
    fight = written["autoFightConfig"]
    assert fight["enableCombatTargeting"] is True
    assert fight["lockLostWaitTime"] == 0.8
    assert fight["damageNumberRecognitionMode"] == 1
    assert fight["drawRecognitionResults"] is False
    assert fight["actionSchedulerByCd"] == "钟离;白术"
    assert fight["guardianAvatar"] == "4"
    assert fight["finishDetectConfig"]["fastCheckEnabled"] is True
    assert fight["finishDetectConfig"]["rotaryFactor"] == 6
    assert fight["finishDetectConfig"]["checkEndDelay"] == "0.4;钟离,1.4;"
    # 未纳入共享的原生/旧字段不动。
    assert fight["strategyName"] == "原生策略"
    assert fight["pickDropsAfterFightEnabled"] is False
    assert fight["unknownNativeKey"] == "keep"
    assert fight["finishDetectConfig"]["battleEndProgressBarColor"] == "#legacy"
    # 地花只写自己的 fightConfig，且不写全局 A 档中它不支持的字段。
    leyline = written["autoLeyLineOutcropConfig"]["fightConfig"]
    assert leyline["actionSchedulerByCd"] == "钟离;白术"
    assert leyline["guardianAvatar"] == "4"
    assert leyline["guardianCombatSkip"] is True
    assert leyline["guardianAvatarHold"] is True
    assert leyline["burstEnabled"] is True
    assert leyline["swimmingEnabled"] is False
    assert leyline["teamNames"] == "原生角色"
    assert "enableCombatTargeting" not in leyline
    assert "finishDetectConfig" not in leyline
    # 其他全局字段保持。
    assert written["unrelated"] == {"keep": True}

    # 再写一次幂等。
    assert autofight.apply_shared_defaults(tmp_path, settings) is False
    one_dragon.restore_global_battle_config(tmp_path, snapshot)
    assert _read_json(config_path) == original


def test_disabled_shared_defaults_write_nothing(tmp_path):
    config_path = tmp_path / "User" / "config.json"
    original = {"autoFightConfig": {"lockLostWaitTime": 9}}
    _write_json(config_path, original)
    snapshot = one_dragon.snapshot_global_battle_config(tmp_path)
    settings = autofight.normalize_shared_defaults(
        {"enabled": False, "lockLostWaitTime": 0.2, "swimmingEnabled": False}
    )
    assert autofight.apply_shared_defaults(tmp_path, settings) is False
    assert _read_json(config_path) == original
    one_dragon.restore_global_battle_config(tmp_path, snapshot)
    assert _read_json(config_path) == original


def test_custom_group_autofight_merges_into_owner_copy_not_native(tmp_path):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    native = tmp_path / "User" / "ScriptGroup" / "regular.json"
    group = {
        "name": "regular",
        "index": 1,
        "upstreamExtension": {"keep": True},
        "config": {
            "pathingConfig": {
                "enabled": False,
                "autoFightEnabled": True,
                "partyName": "原生队伍",
                "autoFightConfig": {
                    "strategyName": "根据队伍自动选择",
                    "teamNames": "保留的原生字段",
                    "lockLostWaitTime": 0.5,
                    "finishDetectConfig": {
                        "rotaryFactor": 12,
                        "battleEndProgressBarColor": "#legacy",
                    },
                    "onlyPickEliteDropsMode": "Closed",
                },
            },
            "shellConfig": {"timeout": 60},
            "enableShellConfig": False,
        },
        "projects": [{"name": "route.json", "folderName": "routes", "type": "Pathing"}],
    }
    _write_json(native, group)

    before = autofight.read_group_autofight(tmp_path, sid, uid, "regular")
    assert before["autoFightEnabled"] is True
    assert before["lockLostWaitTime"] == 0.5
    assert len(before) == 36  # autoFightEnabled + 35 个有效字段

    saved = autofight.write_group_autofight(
        tmp_path,
        sid,
        uid,
        "regular",
        {
            "autoFightEnabled": True,
            "strategyName": "我的策略",
            "enableCombatTargeting": True,
            "lockLostWaitTime": 1.2,
            "damageNumberRecognitionMode": "Ocr",
            "guardianAvatar": "2",
            "onlyPickEliteDropsMode": "DisableAutoPickupForNonElite",
            "battleThresholdForLoot": "3",
            "finishDetectConfig.rotaryFactor": 6,
            "finishDetectConfig.fastCheckEnabled": True,
            "timeout": 180,
            "kazuhaPickupEnabled": False,
            "unknownInput": "ignored",
        },
    )
    # 读取结果已经规整。
    assert saved["damageNumberRecognitionMode"] == 1
    assert saved["battleThresholdForLoot"] == 3
    assert saved["lockLostWaitTime"] == 1.2
    assert saved["autoFightEnabled"] is True
    assert "unknownInput" not in saved

    # 原生文件零接触。
    assert _read_json(native) == group
    copy_path = tmp_path / "data" / sid / uid / "ScriptGroup" / "regular.json"
    owner = _read_json(copy_path)
    pathing = owner["config"]["pathingConfig"]
    assert pathing["enabled"] is True
    assert pathing["autoFightEnabled"] is True
    assert pathing["partyName"] == "原生队伍"
    assert owner["projects"] == group["projects"]
    assert owner["upstreamExtension"] == {"keep": True}
    assert owner["config"]["shellConfig"] == {"timeout": 60}
    raw = pathing["autoFightConfig"]
    assert raw["strategyName"] == "我的策略"
    assert raw["enableCombatTargeting"] is True
    assert raw["lockLostWaitTime"] == 1.2
    assert raw["damageNumberRecognitionMode"] == 1
    assert raw["guardianAvatar"] == "2"
    assert raw["battleThresholdForLoot"] == 3
    assert raw["finishDetectConfig"]["rotaryFactor"] == 6
    assert raw["finishDetectConfig"]["fastCheckEnabled"] is True
    assert raw["finishDetectConfig"]["battleEndProgressBarColor"] == "#legacy"
    assert raw["teamNames"] == "保留的原生字段"
    assert raw["timeout"] == 180
    assert raw["kazuhaPickupEnabled"] is False

    # 关闭组级配置只关开关；不清除保存值，也不关闭外层 pathing enabled。
    autofight.write_group_autofight(
        tmp_path, sid, uid, "regular", {"autoFightEnabled": False}
    )
    owner = _read_json(copy_path)
    assert owner["config"]["pathingConfig"]["autoFightEnabled"] is False
    assert owner["config"]["pathingConfig"]["enabled"] is True
    assert owner["config"]["pathingConfig"]["autoFightConfig"]["timeout"] == 180


def test_custom_group_validation_is_atomic(tmp_path):
    native = tmp_path / "User" / "ScriptGroup" / "regular.json"
    group = {"name": "regular", "config": {}, "projects": []}
    _write_json(native, group)
    _copy = tmp_path / "data"
    assert list(_copy.rglob("*.json")) == []
    with pytest.raises(ValueError):
        autofight.write_group_autofight(
            tmp_path,
            str(uuid.uuid4()),
            str(uuid.uuid4()),
            "regular",
            {"lockLostWaitTime": 1.2, "guardianAvatar": "99"},
        )
    # 校验失败不能留下半份 owner 副本。
    assert _read_json(native) == group
    assert list(_copy.rglob("*.json")) == []


def test_pathing_custom_item_keeps_its_own_execution_group_config(tmp_path):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    route = tmp_path / "User" / "AutoPathing" / "myroute.json"
    _write_json(route, {"positions": []})
    queue = [{"kind": "pathing", "name": "myroute", "step": "myroute", "enabled": True}]
    kinds = frozenset({"js", "pathing", "scriptgroup", "keymouse"})
    first = one_dragon_bridge.build_execution_segments(
        tmp_path, sid, uid, queue, [], kinds
    )
    assert len(first) == 1
    assert first[0]["config"]["pathingConfig"]["autoFightConfig"]["timeout"] == 120

    autofight.write_group_autofight(
        tmp_path,
        sid,
        uid,
        "myroute",
        {"lockLostWaitTime": 1.25, "guardianAvatar": "3"},
    )
    second = one_dragon_bridge.build_execution_segments(
        tmp_path, sid, uid, queue, [], kinds
    )
    assert len(second) == 1
    config = second[0]["config"]["pathingConfig"]
    assert config["autoFightEnabled"] is True
    assert config["autoFightConfig"]["lockLostWaitTime"] == 1.25
    assert config["autoFightConfig"]["guardianAvatar"] == "3"


def test_shareable_model_contains_hidden_defaults_field(tmp_path):
    from bettergi_adapter.config import BetterGIUserConfig

    fields = BetterGIUserConfig.model_fields["OneDragon"].annotation.model_fields
    assert "AutoFightDefaults" in fields
    assert fields["AutoFightDefaults"].default_factory() == "{}"


async def test_shared_defaults_roundtrip_through_api_service(monkeypatch, tmp_path):
    """真实 owner 字段：independent 写账号 OneDragon；切换 shared 后读写 Default。"""

    from app.config import ConfigCollection, config_manager
    from app.core import Config, Plugin
    from app.models.config import PluginRecord, PluginRegistryCollection
    from app.plugin.calls import CallGate
    from app.plugin.types import PluginState

    from bettergi_adapter import api_service
    from bettergi_adapter.config import BetterGIConfig, BetterGIUserConfig
    from bettergi_adapter.plugin import Plugin as Adapter

    registry = PluginRegistryCollection.build()
    await registry.activate()
    record_id = registry.add(
        PluginRecord,
        payload={
            "info": {"plugin_name": "bettergi_adapter", "state": PluginState.ENABLED}
        },
    )
    await registry.commit()
    record = registry[record_id]
    record._plugin_cls = Adapter
    record._plugin = Adapter()
    monkeypatch.setattr(Config, "plugin_registry", registry)
    monkeypatch.setattr(Plugin, "script_types", {record.uid: Adapter.decl})
    monkeypatch.setitem(Plugin._calls, record.uid, CallGate())
    scripts = ConfigCollection.build([BetterGIConfig])
    await scripts.activate()
    monkeypatch.setattr(Config, "ScriptConfig", scripts)
    monkeypatch.setitem(config_manager._collections, "ScriptConfig", scripts)
    await Adapter().pre_enable()

    sid, script = await Config.add_script("BetterGI")
    sid = str(sid)
    installation = tmp_path.with_name(f"{tmp_path.name}-bgi")
    (installation / "User" / "OneDragon").mkdir(parents=True)
    (installation / "BetterGI.exe").touch()
    await script.update(
        BetterGIConfig.model_validate({"Info": {"RootPath": str(installation)}})
    )
    uid, user = await Config.add_user(sid)
    uid = str(uid)
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[]}'}}),
        check_visibility=False,
    )

    initial = api_service.read_autofight_defaults(sid, uid)
    assert initial["enabled"] is False
    saved = await api_service.save_autofight_defaults(
        sid,
        uid,
        {
            "enabled": True,
            "lockLostWaitTime": 0.9,
            "damageNumberRecognitionMode": "Ocr",
            "finishDetectConfig.rotaryFactor": 8,
        },
    )
    assert saved["enabled"] is True
    assert saved["lockLostWaitTime"] == 0.9
    assert saved["damageNumberRecognitionMode"] == 1
    assert saved["finishDetectConfig.rotaryFactor"] == 8
    assert api_service.read_autofight_defaults(sid, uid) == saved
    assert user.OneDragon.Plan == '{"steps":[]}'  # 写独立适配层字段，不碰 Plan

    # shared：字段转由托管 Shared 承载，同一份记录供共享账号读取。
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    shared_saved = await api_service.save_autofight_defaults(
        sid, uid, {"enabled": True, "swimmingEnabled": False}
    )
    assert script.Shared.AutoFightDefaults
    assert api_service.read_autofight_defaults(sid, uid)["swimmingEnabled"] is False
    assert shared_saved["swimmingEnabled"] is False
    # 原 independent 字段不被 shared 覆盖时改动。
    assert user.OneDragon.AutoFightDefaults != script.Shared.AutoFightDefaults

    # 非法保存不落盘。
    before = script.Shared.AutoFightDefaults
    with pytest.raises(ValueError):
        await api_service.save_autofight_defaults(
            sid, uid, {"enabled": True, "damageNumberRecognitionMode": "bad"}
        )
    assert script.Shared.AutoFightDefaults == before
