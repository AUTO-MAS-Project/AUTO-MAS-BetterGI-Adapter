"""AutoFight 高级配置：共享默认投影、快照还原、自定义组组级读写。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from bettergi_adapter.AutoProxy import AutoProxyTask
from bettergi_adapter.tools import autofight, one_dragon, one_dragon_bridge

ROOT = Path(__file__).resolve().parents[1]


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
    assert (
        autofight.apply_shared_defaults(tmp_path, settings, snapshot=snapshot) is True
    )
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
    assert (
        autofight.apply_shared_defaults(tmp_path, settings, snapshot=snapshot) is False
    )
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
    assert (
        autofight.apply_shared_defaults(tmp_path, settings, snapshot=snapshot) is False
    )
    assert _read_json(config_path) == original

    # 总开关关闭的整轮运行里，用户在 BetterGI 原生设置改出的新值不属于本次覆盖，
    # 收尾不能因为快照里原本没有这些键就把它们删掉或写回旧值。
    changed_native = {
        "autoFightConfig": {
            "lockLostWaitTime": 1.75,
            "enableCombatTargeting": True,
            "finishDetectConfig": {"rotaryFactor": 5},
        }
    }
    _write_json(config_path, changed_native)
    one_dragon.restore_global_battle_config(tmp_path, snapshot)
    assert _read_json(config_path) == changed_native


def test_restore_only_captures_shared_fields_actually_injected(tmp_path):
    config_path = tmp_path / "User" / "config.json"
    original = {
        "autoFightConfig": {
            "lockLostWaitTime": 0.8,
            "drawRecognitionResults": True,
            "finishDetectConfig": {"rotaryFactor": 12},
        }
    }
    _write_json(config_path, original)
    snapshot = one_dragon.snapshot_global_battle_config(tmp_path)
    settings = {"enabled": True, "lockLostWaitTime": 0.8}

    assert (
        autofight.apply_shared_defaults(tmp_path, settings, snapshot=snapshot) is True
    )
    # 这三个值已经等于本次期望值，不会写入，也不能进入还原快照。
    untouched = (
        ("autoFightConfig", "lockLostWaitTime"),
        ("autoFightConfig", "drawRecognitionResults"),
        ("autoFightConfig", "finishDetectConfig", "rotaryFactor"),
    )
    assert not any(leaf in snapshot for leaf in untouched)
    assert ("autoFightConfig", "enableCombatTargeting") in snapshot
    assert ("autoLeyLineOutcropConfig", "fightConfig", "swimmingEnabled") in snapshot

    # 运行期间原生设置改动未注入字段；收尾只撤回本次注入，不覆盖原生新值。
    written = _read_json(config_path)
    written["autoFightConfig"]["lockLostWaitTime"] = 1.75
    written["autoFightConfig"]["drawRecognitionResults"] = False
    written["autoFightConfig"]["finishDetectConfig"]["rotaryFactor"] = 5
    _write_json(config_path, written)
    one_dragon.restore_global_battle_config(tmp_path, snapshot)
    restored = _read_json(config_path)
    assert restored["autoFightConfig"]["lockLostWaitTime"] == 1.75
    assert restored["autoFightConfig"]["drawRecognitionResults"] is False
    assert restored["autoFightConfig"]["finishDetectConfig"]["rotaryFactor"] == 5
    assert "enableCombatTargeting" not in restored["autoFightConfig"]
    assert "autoLeyLineOutcropConfig" not in restored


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
    assert len(before) == 38  # autoFightEnabled + 团队视图 + 35 个有效字段
    # 旧组 enabled=false：原生 partyName 当前不生效，不能误报为已选固定队伍。
    assert before["teamMode"] == "native"
    assert before["teamName"] == ""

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
    assert "masTeamSelection" not in owner
    assert owner["config"]["pathingConfig"]["partyName"] == "原生队伍"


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


def test_partial_group_autofight_save_does_not_enable_pathing(tmp_path):
    """只保存修改项时不得顺手打开原本关闭的组级地图追踪配置。"""

    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    native = tmp_path / "User" / "ScriptGroup" / "regular.json"
    group = {
        "name": "regular",
        "config": {
            "pathingConfig": {
                "enabled": False,
                "autoFightEnabled": True,
                "autoFightConfig": {"timeout": 120},
            }
        },
        "projects": [],
    }
    _write_json(native, group)

    saved = autofight.write_group_autofight(
        tmp_path, sid, uid, "regular", {"timeout": 180}
    )
    assert saved["timeout"] == 180
    assert saved["autoFightEnabled"] is True
    owner = _read_json(tmp_path / "data" / sid / uid / "ScriptGroup" / "regular.json")
    pathing = owner["config"]["pathingConfig"]
    assert pathing["enabled"] is False
    assert pathing["autoFightEnabled"] is True
    assert pathing["autoFightConfig"]["timeout"] == 180
    assert _read_json(native) == group

    # 只有显式提交 autoFightEnabled=true 才保留原生「打开组级战斗同时打开地图追踪」联动。
    autofight.write_group_autofight(
        tmp_path, sid, uid, "regular", {"autoFightEnabled": True}
    )
    owner = _read_json(tmp_path / "data" / sid / uid / "ScriptGroup" / "regular.json")
    assert owner["config"]["pathingConfig"]["enabled"] is True


def test_newly_copied_js_instance_first_autofight_save_uses_source_name(tmp_path):
    """复制出的 JS 多实例尚无独立副本时，首次保存须按原脚本名解析并写实例副本。"""

    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    source_name = "Demo-2026"
    instance_name = f"{source_name}-49"
    script = tmp_path / "User" / "JsScript" / source_name / "main.js"
    script.parent.mkdir(parents=True)
    script.write_text("// test script", encoding="utf-8")

    before = autofight.read_group_autofight(
        tmp_path, sid, uid, instance_name, source_name=source_name
    )
    assert before["autoFightEnabled"] is True
    assert before["timeout"] == 120
    assert not one_dragon.per_owner_script_group_path(sid, uid, instance_name).exists()

    saved = autofight.write_group_autofight(
        tmp_path,
        sid,
        uid,
        instance_name,
        {"timeout": 180, "guardianAvatar": "3"},
        source_name=source_name,
    )
    assert saved["timeout"] == 180
    assert saved["guardianAvatar"] == "3"
    copy_path = one_dragon.per_owner_script_group_path(sid, uid, instance_name)
    assert copy_path.is_file()
    owner = _read_json(copy_path)
    assert owner["name"] == instance_name
    assert owner["projects"][0]["type"] == "Javascript"
    assert owner["projects"][0]["folderName"] == source_name
    pathing = owner["config"]["pathingConfig"]
    assert pathing["autoFightConfig"]["timeout"] == 180
    assert not one_dragon.per_owner_script_group_path(sid, uid, source_name).exists()
    assert not (tmp_path / "User" / "ScriptGroup" / f"{instance_name}.json").exists()

    # 已有实例副本后继续局部保存，仍写当前实例，不碰原脚本名对应的副本。
    saved = autofight.write_group_autofight(
        tmp_path, sid, uid, instance_name, {"timeout": 240}, source_name=source_name
    )
    assert saved["timeout"] == 240
    assert saved["guardianAvatar"] == "3"
    assert not one_dragon.per_owner_script_group_path(sid, uid, source_name).exists()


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


def test_custom_group_independent_team_modes_roundtrip_and_preserve_other_fields(
    tmp_path,
):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    native = tmp_path / "User" / "ScriptGroup" / "regular.json"
    original = {
        "name": "regular",
        "index": 1,
        "config": {
            "pathingConfig": {
                "enabled": False,
                "autoFightEnabled": True,
                "autoFightConfig": {"strategyName": "固定策略"},
            },
            "shellConfig": {"timeout": 60},
        },
        "projects": [{"name": "route.json", "folderName": "routes", "type": "Pathing"}],
    }
    _write_json(native, original)
    copy_path = tmp_path / "data" / sid / uid / "ScriptGroup" / "regular.json"

    legacy = autofight.read_group_autofight(tmp_path, sid, uid, "regular")
    assert (legacy["teamMode"], legacy["teamName"]) == ("native", "")

    # 显式选队：只改队伍，不改策略；标准名落原生 partyName，模式在适配层元数据。
    fixed = autofight.write_group_autofight(
        tmp_path, sid, uid, "regular", {"teamMode": "fixed", "teamName": " 主队 "}
    )
    assert (fixed["teamMode"], fixed["teamName"]) == ("fixed", "主队")
    owner = _read_json(copy_path)
    pathing = owner["config"]["pathingConfig"]
    assert pathing["partyName"] == "主队"
    assert pathing["enabled"] is True
    assert pathing["autoFightConfig"]["strategyName"] == "固定策略"
    assert owner["masTeamSelection"] == {"mode": "fixed"}
    assert owner["config"]["shellConfig"] == {"timeout": 60}
    assert _read_json(native) == original

    # 关闭组级自动战斗不丢已选择的队伍；原生 enabled 保持，队伍仍应生效。
    disabled = autofight.write_group_autofight(
        tmp_path, sid, uid, "regular", {"autoFightEnabled": False}
    )
    assert (disabled["teamMode"], disabled["teamName"]) == ("fixed", "主队")
    pathing = _read_json(copy_path)["config"]["pathingConfig"]
    assert pathing["autoFightEnabled"] is False
    assert pathing["enabled"] is True
    assert pathing["partyName"] == "主队"

    # 跟随通用 / 不切换 / 回到旧版原生模式：清掉原生固定队伍，模式分别保存。
    for mode in ("inherit", "keep", "native"):
        saved = autofight.write_group_autofight(
            tmp_path, sid, uid, "regular", {"teamMode": mode}
        )
        assert (saved["teamMode"], saved["teamName"]) == (mode, "")
        owner = _read_json(copy_path)
        assert owner["config"]["pathingConfig"]["partyName"] == ""
        assert (
            owner["config"]["pathingConfig"]["autoFightConfig"]["strategyName"]
            == "固定策略"
        )
        if mode == "native":
            assert "masTeamSelection" not in owner
        else:
            assert owner["masTeamSelection"] == {"mode": mode}
    assert _read_json(native) == original


def test_custom_group_team_validation_is_atomic(tmp_path):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    native = tmp_path / "User" / "ScriptGroup" / "regular.json"
    original = {
        "name": "regular",
        "config": {"pathingConfig": {"partyName": "旧队", "enabled": True}},
        "projects": [],
    }
    _write_json(native, original)
    for bad in (
        {"teamMode": "rainbow"},
        {"teamMode": 1, "teamName": "主队"},
        {"teamMode": "fixed"},
        {"teamMode": "fixed", "teamName": "   "},
        {"teamName": 99},
    ):
        with pytest.raises(ValueError):
            autofight.write_group_autofight(tmp_path, sid, uid, "regular", bad)
        assert _read_json(native) == original
        assert list((tmp_path / "data").rglob("*.json")) == []


def test_custom_group_team_materialization_priority_and_legacy_native():
    def group(pathing, *, meta=None):
        value = {"config": {"pathingConfig": pathing}, "projects": []}
        if meta is not None:
            value["masTeamSelection"] = meta
        return value

    fixed = group(
        {"enabled": False, "partyName": "主队", "autoPickEnabled": False},
        meta={"mode": "fixed"},
    )
    resolved = autofight.materialize_group_team(fixed, "通用队")
    assert resolved["pathingConfig"]["enabled"] is True
    assert resolved["pathingConfig"]["partyName"] == "主队"  # L2 指定队伍 > L3 通用
    assert resolved["pathingConfig"]["autoPickEnabled"] is False  # 其他原生字段不动
    assert fixed["config"]["pathingConfig"]["enabled"] is False  # owner 原对象未改

    inherit = group({"enabled": False, "partyName": "旧残留"}, meta={"mode": "inherit"})
    resolved = autofight.materialize_group_team(inherit, " 通用队 ")
    assert resolved["pathingConfig"]["enabled"] is True
    assert resolved["pathingConfig"]["partyName"] == "通用队"
    resolved = autofight.materialize_group_team(inherit, "")
    assert resolved["pathingConfig"]["enabled"] is True
    assert resolved["pathingConfig"]["partyName"] == ""

    keep = group({"enabled": False, "partyName": "旧残留"}, meta={"mode": "keep"})
    resolved = autofight.materialize_group_team(keep, "通用队")
    assert resolved["pathingConfig"]["enabled"] is True
    assert resolved["pathingConfig"]["partyName"] == ""

    # 旧组无元数据：即使原生已有 partyName，也原样交由 BGI；不能用通用队覆盖或强行启用。
    legacy = group({"enabled": False, "partyName": "原生队伍", "custom": 1})
    resolved = autofight.materialize_group_team(legacy, "通用队")
    assert resolved is legacy["config"]
    assert resolved["pathingConfig"]["enabled"] is False
    assert resolved["pathingConfig"]["partyName"] == "原生队伍"
    assert autofight.group_team_selection(legacy) == {"mode": "native", "teamName": ""}

    # 启用中的旧组原生 partyName 本来就会生效：只读回显为固定队伍，仍不写元数据。
    enabled_legacy = group({"enabled": True, "partyName": "原生队伍"})
    assert (
        autofight.materialize_group_team(enabled_legacy, "通用队")
        is enabled_legacy["config"]
    )
    assert autofight.group_team_selection(enabled_legacy) == {
        "mode": "fixed",
        "teamName": "原生队伍",
    }


def test_execution_segment_materializes_custom_team_with_fixed_priority(tmp_path):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    route = tmp_path / "User" / "AutoPathing" / "myroute.json"
    _write_json(route, {"positions": []})
    queue = [{"kind": "pathing", "name": "myroute", "step": "myroute", "enabled": True}]
    kinds = frozenset({"js", "pathing", "scriptgroup", "keymouse"})
    autofight.write_group_autofight(
        tmp_path,
        sid,
        uid,
        "myroute",
        {"teamMode": "fixed", "teamName": "主队", "strategyName": "保持策略"},
    )
    built = one_dragon_bridge.build_execution_segments(
        tmp_path, sid, uid, queue, [], kinds, general_party_name="通用队"
    )
    pathing = built[0]["config"]["pathingConfig"]
    assert (pathing["enabled"], pathing["partyName"]) == (True, "主队")
    assert pathing["autoFightConfig"]["strategyName"] == "保持策略"
    owner = _read_json(tmp_path / "data" / sid / uid / "ScriptGroup" / "myroute.json")
    assert owner["masTeamSelection"] == {"mode": "fixed"}
    assert owner["config"]["pathingConfig"]["partyName"] == "主队"

    autofight.write_group_autofight(
        tmp_path, sid, uid, "myroute", {"teamMode": "inherit"}
    )
    built = one_dragon_bridge.build_execution_segments(
        tmp_path, sid, uid, queue, [], kinds, general_party_name="通用队"
    )
    assert built[0]["config"]["pathingConfig"]["partyName"] == "通用队"

    autofight.write_group_autofight(tmp_path, sid, uid, "myroute", {"teamMode": "keep"})
    built = one_dragon_bridge.build_execution_segments(
        tmp_path, sid, uid, queue, [], kinds, general_party_name="通用队"
    )
    assert built[0]["config"]["pathingConfig"]["enabled"] is True
    assert built[0]["config"]["pathingConfig"]["partyName"] == ""


def _scope_worker(tmp_path, queue, *, execution_layer, groups=None, plan=None):
    sid, uid = str(uuid.uuid4()), str(uuid.uuid4())
    group = tmp_path / "User" / "ScriptGroup" / "Example.json"
    _write_json(
        group,
        {
            "name": "Example",
            "config": {"pathingConfig": {"enabled": True, "autoFightEnabled": False}},
            "projects": [{"name": "main.js", "type": "Javascript"}],
        },
    )
    worker = object.__new__(AutoProxyTask)
    worker.script_root_path = tmp_path
    worker.script_info = SimpleNamespace(script_id=sid)
    worker.cur_user_item = SimpleNamespace(user_id=uid, name="scope")
    worker.cur_user_config = SimpleNamespace(
        OneDragon=SimpleNamespace(
            PartyName="",
            DailyRewardPartyName="",
            AutoBossStrategyName="",
            AutoFightDefaults='{"enabled":true,"lockLostWaitTime":0.9}',
        )
    )
    worker.od_fields = worker.cur_user_config.OneDragon
    worker.config_owner = uid
    worker.use_mas_config = True
    worker.use_execution_layer = execution_layer
    worker.use_custom_groups = False
    worker.one_dragon_custom_groups = []
    worker.one_dragon_groups = groups or []
    worker.one_dragon_queue = queue
    worker.custom_exec_enabled = execution_layer and any(
        entry.get("enabled", True)
        and entry.get("kind") in {"js", "pathing", "scriptgroup", "keymouse"}
        for entry in queue
    )
    worker.plan_mode = execution_layer and bool(plan)
    worker.plan_combat_bases = {"自动秘境"} if plan else set()
    worker.exec_plan_steps = list(plan or [])
    worker.default_strategy_path = ""
    worker.drop_statistics_enabled = False
    worker._materialized_script_groups = []
    worker._materialized_exec_groups = []
    worker.exec_group_names = []
    worker._write_one_dragon_config()
    return worker


_BUILTIN_QUEUE = [{"kind": "builtin", "name": "自动秘境", "enabled": True}]
_CUSTOM_QUEUE = [{"kind": "js", "name": "Example", "enabled": True}]
_PLAN = [{"uid": "step", "kind": "builtin", "name": "自动秘境", "enabled": True}]


@pytest.mark.parametrize(
    (
        "queue",
        "execution_layer",
        "groups",
        "plan",
        "builtin",
        "custom",
        "exec_batches",
    ),
    [
        (_CUSTOM_QUEUE, True, [], [], False, True, ["custom"]),
        (_BUILTIN_QUEUE, True, ["自动秘境"], _PLAN, True, False, ["builtin"]),
        (
            _BUILTIN_QUEUE + _CUSTOM_QUEUE,
            True,
            ["自动秘境"],
            _PLAN,
            True,
            True,
            ["builtin", "custom"],
        ),
        (_CUSTOM_QUEUE, False, [], [], False, True, []),
        (_BUILTIN_QUEUE, False, ["自动秘境"], [], True, False, []),
        (
            _BUILTIN_QUEUE + _CUSTOM_QUEUE,
            False,
            ["自动秘境"],
            [],
            True,
            True,
            [],
        ),
    ],
)
def test_runtime_scopes_identify_actual_builtin_and_custom_groups(
    tmp_path, queue, execution_layer, groups, plan, builtin, custom, exec_batches
):
    worker = _scope_worker(
        tmp_path, queue, execution_layer=execution_layer, groups=groups, plan=plan
    )

    assert (
        worker._exec_runs_builtin_combat or worker._native_runs_builtin_combat
    ) is builtin
    assert (
        worker._exec_runs_custom_groups or worker._native_runs_custom_groups
    ) is custom
    assert [scope for _, scope in worker._execution_batches()] == exec_batches
    assert worker._shared_autofight_settings_enabled() is True


def test_execution_batches_preserve_mixed_queue_order():
    worker = object.__new__(AutoProxyTask)
    worker._exec_group_scopes = [
        ("custom-a", "custom"),
        ("custom-b", "custom"),
        ("builtin", "builtin"),
        ("custom-c", "custom"),
    ]
    assert worker._execution_batches() == [
        (["custom-a", "custom-b"], "custom"),
        (["builtin"], "builtin"),
        (["custom-c"], "custom"),
    ]


def test_shared_defaults_receipt_restores_before_custom_batch(tmp_path):
    worker = _scope_worker(
        tmp_path,
        _BUILTIN_QUEUE + _CUSTOM_QUEUE,
        execution_layer=True,
        groups=["自动秘境"],
        plan=_PLAN,
    )
    config_path = tmp_path / "User" / "config.json"
    original = {"autoFightConfig": {"lockLostWaitTime": 2.0}}
    _write_json(config_path, original)
    worker._reseed_global_config = one_dragon.snapshot_global_battle_config(tmp_path)
    assert [scope for _, scope in worker._execution_batches()] == [
        "builtin",
        "custom",
    ]

    receipt = worker._apply_shared_autofight_defaults()
    assert _read_json(config_path)["autoFightConfig"]["lockLostWaitTime"] == 0.9
    assert receipt
    worker._restore_shared_autofight_stage(receipt)

    # 进入自定义批次前已还原为原生值，且最终快照不再持有本次已撤回的临时回执。
    assert _read_json(config_path) == original
    assert not any(leaf in worker._reseed_global_config for leaf in receipt)


def test_shareable_model_contains_hidden_defaults_field(tmp_path):
    from bettergi_adapter.config import BetterGIUserConfig
    from bettergi_adapter.tools import config_source

    fields = BetterGIUserConfig.model_fields["OneDragon"].annotation.model_fields
    assert "AutoFightDefaults" in fields
    assert fields["AutoFightDefaults"].default_factory() == "{}"
    assert fields["DefaultAdvancedStrategy"].default_factory() == "默认高级策略"
    assert "DefaultAdvancedStrategy" in config_source.SHARED_TASK_FIELDS


def test_plugin_styles_not_double_scoped():
    """构建器已统一包 @scope；源码再写插件根前缀会在真实宿主里匹配不到自身。"""

    source_root = ROOT / "frontend" / "src"
    style_files = [
        *source_root.rglob("*.css"),
        *source_root.rglob("*.vue"),
    ]
    prefixed = [
        str(path.relative_to(ROOT))
        for path in style_files
        if ".mas-plugin-root[data-plugin-id" in path.read_text(encoding="utf-8")
    ]
    assert prefixed == []

    for name in ("user.css", "script.css"):
        built = (ROOT / "src" / "bettergi_adapter" / "ui" / name).read_text(
            encoding="utf-8"
        )
        header, _, inner = built.partition("\n")
        assert (
            header == '@scope (.mas-plugin-root[data-plugin-id="bettergi_adapter"]) {'
        )
        assert ".mas-plugin-root" not in inner
        if name == "user.css":
            assert ".bgi-number-full{width:100%}" in built
            assert ".bgi-form-label{" in built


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
