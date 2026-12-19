"""共享配置（Info.Base = shared）：owner 解析、播种、物化与备份/恢复。"""

import json
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.config import ConfigCollection, config_manager
from app.core import Config, Plugin
from app.models.config import PluginRecord, PluginRegistryCollection
from app.plugin.calls import CallGate
from app.plugin.types import PluginState

from bettergi_adapter import api_service
from bettergi_adapter.config import BetterGIConfig, BetterGIUserConfig
from bettergi_adapter.plugin import Plugin as Adapter
from bettergi_adapter.tools import backup_archive, config_source, one_dragon


def _user(base: str, uid: str | None = None):
    return SimpleNamespace(uid=uid or str(uuid4()), info=SimpleNamespace(mode=base))


async def _host(monkeypatch):
    """建立宿主配置集合与插件注册（`Config.add_script` 依赖已登记专项）。"""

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
    return scripts


async def _script_with_user(monkeypatch, tmp_path):
    await _host(monkeypatch)
    script_uid, script = await Config.add_script("BetterGI")
    # 与 test_ui 同口径：安装根不能落在 temp（路径策略会拒绝 temp 树内的目录）
    installation = tmp_path.with_name(f"{tmp_path.name}-bgi")
    (installation / "User" / "OneDragon").mkdir(parents=True, exist_ok=True)
    (installation / "BetterGI.exe").touch()
    await script.update(
        BetterGIConfig.model_validate({"Info": {"RootPath": installation}})
    )
    user_uid, user = await Config.add_user(str(script_uid))
    return script, user


def test_config_source_three_states():
    assert config_source.config_base(_user("shared")) == "shared"
    assert config_source.config_base(_user("independent")) == "independent"
    assert config_source.config_base(_user("native")) == "native"
    # 未知值不静默 downgrade 成 native（native 会跳过 MAS 配置）
    assert config_source.config_base(_user("script")) == "independent"
    assert config_source.config_base(SimpleNamespace()) == "independent"

    script = SimpleNamespace(uid=uuid4())
    assert config_source.config_owner(script, _user("shared")) == "Default"
    uid = str(uuid4())
    assert config_source.config_owner(script, _user("independent", uid)) == uid
    assert config_source.config_owner(script, _user("native", uid)) == uid


async def test_shared_account_points_at_default_owner(monkeypatch, tmp_path):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    uid = str(user.uid)
    assert user.info.config_path == str(tmp_path / "data" / str(script.uid) / uid)

    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    assert user.info.config_path == str(tmp_path / "data" / str(script.uid) / "Default")
    # 来源派生开关保持旧语义（shared/independent=开、native=关）
    assert user.info.if_quick_config is True
    assert any(tag["text"] == "一条龙：MAS共享配置" for tag in user.getTags())


async def test_switch_to_shared_seeds_fields_and_files_once(monkeypatch, tmp_path):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)

    await user.update(
        BetterGIUserConfig.model_validate(
            {"OneDragon": {"Plan": '{"steps": []}', "Groups": ["自动秘境"]}}
        ),
        check_visibility=False,
    )
    seed = one_dragon.per_owner_one_dragon_path(sid, uid, one_dragon.launch_slot_name())
    one_dragon.write_file(
        seed, {"TaskDefinitions": {"a": "自动秘境"}, "TaskOrder": ["a"]}
    )

    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))

    shared = script.Shared
    assert shared.Plan == '{"steps": []}'
    assert shared.Groups == ["自动秘境"]
    assert shared.SeededAt
    copied = one_dragon.per_owner_one_dragon_path(
        sid, "Default", one_dragon.launch_slot_name()
    )
    assert copied.is_file()

    # 第二个账号切共享：已播种过 → 不覆盖（各自保留自己的独立字段，切回时还在）
    _, other = await Config.add_user(sid)
    await other.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[1]}'}}),
        check_visibility=False,
    )
    await other.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    assert script.Shared.Plan == '{"steps": []}'
    assert other.OneDragon.Plan == '{"steps":[1]}'


async def test_materialize_shared_uses_default_copy_but_account_prefix(
    monkeypatch, tmp_path
):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    root = tmp_path / "bgi"

    one_dragon.write_file(
        one_dragon.per_owner_script_group_path(sid, "Default", "Group"),
        {"config": {"name": "Group"}, "projects": [{"name": "Group"}]},
    )
    created, queue = one_dragon.write_user_one_dragon(
        root,
        sid,
        uid,
        ["自动秘境"],
        queue=[{"kind": "scriptgroup", "name": "Group", "enabled": True}],
        owner="Default",
    )

    assert [p.name for p in created] == [
        f"MAS-{(uid or '').replace('-', '')[:8]}-自定义配置组1.json"
    ]
    # 运行时槽位与 BGI 侧一律不落 Default 目录概念：槽位仍是脚本级临时文件
    slot = one_dragon.load_one_dragon(root, one_dragon.launch_slot_name())
    assert slot["TaskDefinitions"]


async def test_runtime_backup_annotates_base_and_restores_to_owner(
    monkeypatch, tmp_path
):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    owner_dir = backup_archive.mas_owner_dir(sid, "Default")
    (owner_dir / "GlobalStygian").mkdir(parents=True)
    (owner_dir / "GlobalStygian" / "settings.json").write_text(
        '{"bossNum": 2}', encoding="utf-8"
    )

    backup_archive.archive_mas_runtime_backup(
        sid, uid, {"Plan": "{}"}, owner="Default", base="shared"
    )
    times = backup_archive.list_mas_backups(sid, uid)
    assert times
    backup_dir = backup_archive.get_mas_backup_dir(sid, uid, times[0])
    base_file = backup_dir / "_mas_base"
    assert base_file.read_text(encoding="utf-8") == "shared"

    # 预览必须讲清「恢复会作用到共享配置」
    preview = backup_archive.build_mas_preview(backup_dir, {"Plan": "{}"})
    scope = next(item for item in preview["sections"] if item["name"] == "scope")
    assert "共享" in scope["rows"][0]["value"]

    (owner_dir / "GlobalStygian" / "settings.json").write_text(
        '{"bossNum": 9}', encoding="utf-8"
    )
    overlay = backup_archive.restore_mas_backup(sid, uid, times[0], owner="Default")
    assert overlay is not None
    restored = json.loads(
        (owner_dir / "GlobalStygian" / "settings.json").read_text(encoding="utf-8")
    )
    assert restored == {"bossNum": 2}


async def test_restore_pool_is_tri_state():
    from bettergi_adapter.tools.restore_service import RESTORE_POOLS

    mas = RESTORE_POOLS[0]
    assert mas.key == "mas"
    assert mas.mas_base == "tri_state"
    assert mas.current_base is not None and mas.set_base is not None


async def test_shared_right_pane_settings_write_default_copy(monkeypatch, tmp_path):
    """右栏设置：Plan 写托管 Shared，副本写 Default，账号目录保持干净。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))

    await api_service.save_one_dragon_settings(
        sid,
        uid,
        config_name=one_dragon.launch_slot_name(),
        group_name="自动首领讨伐",
        settings={
            "AutoBossSpecifyRunCount": True,
            "AutoBossTotalRunCountLimit": 5,
        },
    )

    assert "totalRunCountLimit" in script.Shared.Plan
    default_copy = one_dragon.per_owner_one_dragon_path(
        sid, "Default", one_dragon.launch_slot_name()
    )
    account_copy = one_dragon.per_owner_one_dragon_path(
        sid, uid, one_dragon.launch_slot_name()
    )
    assert default_copy.is_file()
    assert not account_copy.exists()


async def test_shared_teapot_purchase_day_is_written_to_default_copy(
    monkeypatch, tmp_path
):
    """尘歌壶购买日期首项与商品顺序原样落到共享副本，非法旧格式不能保存。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    purchase = ["星期四", "须臾树脂", "祝圣精华"]

    await api_service.save_one_dragon_settings(
        sid,
        uid,
        config_name=one_dragon.launch_slot_name(),
        group_name="领取尘歌壶奖励",
        settings={
            "SereniteaPotTpType": "尘歌壶道具",
            "SecretTreasureObjects": purchase,
        },
    )

    default_copy = one_dragon.per_owner_one_dragon_path(
        sid, "Default", one_dragon.launch_slot_name()
    )
    account_copy = one_dragon.per_owner_one_dragon_path(
        sid, uid, one_dragon.launch_slot_name()
    )
    saved = one_dragon.read_file(default_copy)
    assert saved["SereniteaPotTpType"] == "尘歌壶道具"
    assert saved["SecretTreasureObjects"] == purchase
    assert not account_copy.exists()

    # 只有商品没有购买日期的旧 MAS 形状不能经右栏保存继续扩散，也不能
    # 静默改成每天购买；上次有效值保持不变。
    with pytest.raises(ValueError, match="缺少有效的购买日期"):
        await api_service.save_one_dragon_settings(
            sid,
            uid,
            config_name=one_dragon.launch_slot_name(),
            group_name="领取尘歌壶奖励",
            settings={"SecretTreasureObjects": ["须臾树脂"]},
        )
    assert one_dragon.read_file(default_copy)["SecretTreasureObjects"] == purchase


async def test_unchanged_legacy_purchase_does_not_block_plan_or_other_settings(
    monkeypatch, tmp_path
):
    """整份快照带回的旧购物清单未改动时，其他战斗设置仍能写 Plan 和副本。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    legacy = ["须臾树脂"]
    default_copy = one_dragon.per_owner_one_dragon_path(
        sid, "Default", one_dragon.launch_slot_name()
    )
    seed = one_dragon.load_seed_template()
    seed["SecretTreasureObjects"] = legacy
    one_dragon.write_file(default_copy, seed)
    plan_before = script.Shared.Plan

    await api_service.save_one_dragon_settings(
        sid,
        uid,
        config_name=one_dragon.launch_slot_name(),
        group_name="自动首领讨伐",
        settings={
            "AutoBossTotalRunCountLimit": 9,
            "SecretTreasureObjects": legacy,
        },
    )

    assert script.Shared.Plan != plan_before
    assert "totalRunCountLimit" in script.Shared.Plan
    saved = one_dragon.read_file(default_copy)
    assert saved["AutoBossTotalRunCountLimit"] == 9
    assert saved["SecretTreasureObjects"] == legacy


async def test_changed_invalid_purchase_blocks_plan_and_copy_writes(
    monkeypatch, tmp_path
):
    """真正改成非法购物配置时，必须在 Plan 和副本的第一次写入前失败。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    default_copy = one_dragon.per_owner_one_dragon_path(
        sid, "Default", one_dragon.launch_slot_name()
    )
    seed = one_dragon.load_seed_template()
    seed["SecretTreasureObjects"] = ["须臾树脂"]
    one_dragon.write_file(default_copy, seed)
    plan_before = script.Shared.Plan
    copy_before = default_copy.read_bytes()

    with pytest.raises(ValueError, match="缺少有效的购买日期"):
        await api_service.save_one_dragon_settings(
            sid,
            uid,
            config_name=one_dragon.launch_slot_name(),
            group_name="自动首领讨伐",
            settings={
                "AutoBossTotalRunCountLimit": 11,
                # 与旧值不同，且仍无日期首项：不是只读回带的旧值。
                "SecretTreasureObjects": ["祝圣精华"],
            },
        )

    assert script.Shared.Plan == plan_before
    assert default_copy.read_bytes() == copy_before


async def test_save_shared_fields_requires_shared_source(monkeypatch, tmp_path):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)

    with pytest.raises(ValueError):
        await api_service.save_shared_fields(sid, uid, {"Plan": "{}"})

    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    data = await api_service.save_shared_fields(
        sid, uid, {"Plan": '{"steps":[1]}', "BossClaimCounts": "{}"}
    )
    assert script.Shared.Plan == '{"steps":[1]}'
    # 白名单外字段（账号私有计数）不得写进共享配置
    assert "BossClaimCounts" not in data
    assert user.OneDragon.BossClaimCounts == "{}"


async def test_ensure_shared_seed_backfills_unseeded_shared(monkeypatch, tmp_path):
    """存量/手工改成 shared 的配置（加载时钩子不触发）：进入页面/运行前补播种。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[7]}'}}),
        check_visibility=False,
    )
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))

    # 模拟「共享段为空且没有播种标记」的存量配置（如加载时钩子未跑）
    script.Shared.SeededAt = ""
    script.Shared.Plan = ""
    await script.commit()

    await config_source.ensure_shared_seed(script, user)
    assert script.Shared.SeededAt
    assert script.Shared.Plan == '{"steps":[7]}'

    # 幂等：已播种不覆盖
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[8]}'}}),
        check_visibility=False,
    )
    await config_source.ensure_shared_seed(script, user)
    assert script.Shared.Plan == '{"steps":[7]}'


async def test_copy_task_config_both_directions(monkeypatch, tmp_path):
    """「添加到共享/独立配置」：字段与同名副本都复制，覆盖目标侧内容。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)

    # 独立 → 共享
    await user.update(
        BetterGIUserConfig.model_validate(
            {"OneDragon": {"Plan": '{"steps":[9]}', "Groups": ["自动秘境"]}}
        ),
        check_visibility=False,
    )
    account_dir = backup_archive.mas_owner_dir(sid, uid)
    (account_dir / "ScriptGroup").mkdir(parents=True)
    (account_dir / "ScriptGroup" / "g.json").write_text(
        '{"name": "g"}', encoding="utf-8"
    )

    stats = await api_service.copy_task_config(sid, uid)
    assert (
        stats
        == {
            "source": "independent",
            "target": "shared",
            "fields": 13,  # 任务字段含默认高级策略与适配层 AutoFightDefaults，随 owner 一起复制
            "files": 1,
        }
    )
    assert script.Shared.Plan == '{"steps":[9]}'
    assert script.Shared.Groups == ["自动秘境"]
    assert script.Shared.SeededAt
    default_dir = backup_archive.mas_owner_dir(sid, "Default")
    assert (default_dir / "ScriptGroup" / "g.json").is_file()

    # 共享 → 独立（先切来源，再改共享侧内容）
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    script.Shared.Plan = '{"steps":[2]}'
    await script.commit()
    (default_dir / "ScriptGroup" / "g.json").write_text(
        '{"name": "g2"}', encoding="utf-8"
    )

    stats = await api_service.copy_task_config(sid, uid)
    assert stats["source"] == "shared" and stats["target"] == "independent"
    assert user.OneDragon.Plan == '{"steps":[2]}'
    assert json.loads(
        (account_dir / "ScriptGroup" / "g.json").read_text(encoding="utf-8")
    ) == {"name": "g2"}
    # 账号私有计数不参与复制
    assert user.OneDragon.BossClaimCounts == "{}"


async def test_copy_task_config_rejects_native(monkeypatch, tmp_path):
    script, user = await _script_with_user(monkeypatch, tmp_path)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "native"}}))
    with pytest.raises(ValueError):
        await api_service.copy_task_config(str(script.uid), str(user.uid))


async def test_copy_archives_target_side_before_overwrite(monkeypatch, tmp_path):
    """独立 → 共享：存底的是被覆盖的共享侧（旧字段 + 旧副本 + shared 标记）。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await script.update(
        BetterGIConfig.model_validate({"Shared": {"Plan": '{"steps":[3]}'}}),
        check_visibility=False,
    )
    default_dir = backup_archive.mas_owner_dir(sid, "Default")
    (default_dir / "OneDragon").mkdir(parents=True)
    (default_dir / "OneDragon" / "marker.json").write_text(
        '{"old": true}', encoding="utf-8"
    )
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[9]}'}}),
        check_visibility=False,
    )

    await api_service.copy_task_config(sid, uid)

    times = backup_archive.list_mas_backups(sid, uid)
    assert times
    backup_dir = backup_archive.get_mas_backup_dir(sid, uid, times[0])
    overlay = backup_archive.read_overlay_sidecar(backup_dir)
    assert overlay["Plan"] == '{"steps":[3]}'
    assert (backup_dir / "OneDragon" / "marker.json").is_file()
    assert (backup_dir / "_mas_base").read_text(encoding="utf-8") == "shared"
    # 复制完成：共享已被来源覆盖
    assert script.Shared.Plan == '{"steps":[9]}'


async def test_copy_archives_account_side_when_shared_is_source(monkeypatch, tmp_path):
    """共享 → 独立：存底的是被覆盖的账号侧（旧任务字段 + 账号副本 + independent 标记）。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[4]}'}}),
        check_visibility=False,
    )
    account_dir = backup_archive.mas_owner_dir(sid, uid)
    (account_dir / "ScriptGroup").mkdir(parents=True)
    (account_dir / "ScriptGroup" / "old.json").write_text(
        '{"name": "old"}', encoding="utf-8"
    )
    script.Shared.Plan = '{"steps":[7]}'
    await script.commit()

    await api_service.copy_task_config(sid, uid)

    times = backup_archive.list_mas_backups(sid, uid)
    backup_dir = backup_archive.get_mas_backup_dir(sid, uid, times[0])
    overlay = backup_archive.read_overlay_sidecar(backup_dir)
    assert overlay["Plan"] == '{"steps":[4]}'
    assert (backup_dir / "ScriptGroup" / "old.json").is_file()
    assert (backup_dir / "_mas_base").read_text(encoding="utf-8") == "independent"
    assert user.OneDragon.Plan == '{"steps":[7]}'


async def test_copy_backup_restores_overwritten_autofight_defaults(
    monkeypatch, tmp_path
):
    """共享 → 独立覆盖账号时，旧的高级战斗默认值必须可随备份一并恢复。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    account_defaults = {"enabled": True, "lockLostWaitTime": 1.25}
    shared_defaults = {"enabled": True, "lockLostWaitTime": 0.4}
    await user.update(
        BetterGIUserConfig.model_validate(
            {
                "OneDragon": {
                    "AutoFightDefaults": json.dumps(account_defaults),
                    "Plan": '{"steps":[4]}',
                }
            }
        ),
        check_visibility=False,
    )
    await user.update(BetterGIUserConfig.model_validate({"Info": {"Base": "shared"}}))
    script.Shared.AutoFightDefaults = json.dumps(shared_defaults)
    script.Shared.Plan = '{"steps":[7]}'
    await script.commit()

    await api_service.copy_task_config(sid, uid)

    assert json.loads(user.OneDragon.AutoFightDefaults) == shared_defaults
    times = backup_archive.list_mas_backups(sid, uid)
    assert times
    backup_dir = backup_archive.get_mas_backup_dir(sid, uid, times[0])
    overlay = backup_archive.read_overlay_sidecar(backup_dir)
    assert json.loads(overlay["AutoFightDefaults"]) == account_defaults
    assert (backup_dir / "_mas_base").read_text(encoding="utf-8") == "independent"
    preview = backup_archive.build_mas_preview(backup_dir, overlay)
    assert any(
        row["key"] == "共享战斗默认值"
        for section in preview["sections"]
        for row in section["rows"]
    )

    await Config.restore_config_backup(sid, uid, times[0], "mas")

    assert json.loads(user.OneDragon.AutoFightDefaults) == account_defaults
    assert user.OneDragon.Plan == '{"steps":[4]}'


async def test_copy_aborts_when_target_backup_fails(monkeypatch, tmp_path):
    """存底失败就中止：目标侧保持原样，不覆盖。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await script.update(
        BetterGIConfig.model_validate({"Shared": {"Plan": '{"steps":[1]}'}}),
        check_visibility=False,
    )
    await user.update(
        BetterGIUserConfig.model_validate({"OneDragon": {"Plan": '{"steps":[2]}'}}),
        check_visibility=False,
    )

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(backup_archive, "archive_mas_backup", boom)
    with pytest.raises(ValueError, match="存底失败"):
        await api_service.copy_task_config(sid, uid)
    assert script.Shared.Plan == '{"steps":[1]}'


async def test_restore_entry_reads_back_account_server_and_config_name(
    monkeypatch, tmp_path
):
    """恢复入口回填的 Switch.Resource / Task.OneDragonConfigName 必须能读回。"""

    script, user = await _script_with_user(monkeypatch, tmp_path)
    sid, uid = str(script.uid), str(user.uid)
    await user.update(
        BetterGIUserConfig.model_validate(
            {
                "OneDragon": {"Plan": '{"steps":[5]}'},
                "Switch": {"Resource": "B服"},
                "Task": {"OneDragonConfigName": "旧配置"},
            }
        ),
        check_visibility=False,
    )
    await Config.ensure_config_backup(sid, uid, "mas")
    backups = await Config.list_config_backups(sid, uid, "mas")
    assert backups["items"]
    ts = backups["items"][0]["time"]

    await user.update(
        BetterGIUserConfig.model_validate(
            {
                "OneDragon": {"Plan": '{"steps":[6]}'},
                "Switch": {"Resource": "亚服"},
                "Task": {"OneDragonConfigName": "新配置"},
            }
        ),
        check_visibility=False,
    )
    await Config.restore_config_backup(sid, uid, ts, "mas")

    assert user.Switch.Resource == "B服"
    assert user.Task.OneDragonConfigName == "旧配置"
    assert user.OneDragon.Plan == '{"steps":[5]}'
