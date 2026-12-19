#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
#   Copyright © 2024-2025 DLmaster361
#   Copyright © 2025 MoeSnowyFox
#   Copyright © 2025-2026 AUTO-MAS Team
#   This file is part of AUTO-MAS.
#   AUTO-MAS is free software: you can redistribute it and/or modify
#   it under the terms of the GNU Affero General Public License as
#   published by the Free Software Foundation, either version 3 of
#   the License, or (at your option) any later version.
#   AUTO-MAS is distributed in the hope that it will be useful,
#   but WITHOUT ANY WARRANTY; without even the implied warranty
#   of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See
#   the GNU Affero General Public License for more details.
#   You should have received a copy of the GNU Affero General Public License
#   along with AUTO-MAS. If not, see <https://www.gnu.org/licenses/>.
#   Contact: DLmaster_361@163.com
"""BetterGI 编辑业务入口：来源选择、Plan 同步与原生副本读写。"""

import os
import sys
import uuid
from pathlib import Path
from typing import Any, Sequence

from auto_mas_core.host.config import ConfigEntry
from auto_mas_core.host.core import Config

from bettergi_adapter.config import BetterGIConfig as RuntimeBetterGIConfig
from bettergi_adapter.config import BetterGIUserConfig


def _bettergi_script_config(script_id: str) -> RuntimeBetterGIConfig:
    """Resolve a BetterGI script and reject cross-type IDs before domain access."""

    script_config = Config.ScriptConfig[uuid.UUID(script_id)]
    if not isinstance(script_config, RuntimeBetterGIConfig):
        raise TypeError("托管配置类型错误, 不是 BetterGI 类型")
    return script_config


def _bettergi_user_id(script_config: RuntimeBetterGIConfig, user_id: str) -> None:
    """Validate that a BetterGI user exists before domain access."""

    try:
        script_config.users[uuid.UUID(user_id)]
    except KeyError:
        raise ValueError("账号不存在或无权访问该配置")


def _bettergi_root(script_config: RuntimeBetterGIConfig) -> Path:
    """目录选项查询需要已配置的安装目录。"""
    root = script_config.Info.RootPath
    if root is None:
        raise ValueError("请先设置 BetterGI 脚本安装目录")
    return root


def _bettergi_user_config(
    script_config: RuntimeBetterGIConfig, user_id: str
) -> BetterGIUserConfig:
    """Resolve a BetterGI user config and reject unknown IDs before domain access."""

    user_config = script_config.users[uuid.UUID(user_id)]
    return user_config


def _task_entry(
    script_config: RuntimeBetterGIConfig, user_id: str
) -> tuple[ConfigEntry, str]:
    """返回任务字段所在的入口与组名：shared → ``(托管, "Shared")``，否则 ``(账号, "OneDragon")``。

    共享配置下任务字段写在托管级 ``Shared`` 段（所有 shared 账号共用），
    账号私有字段（``BossClaimCounts`` / ``Switch.*``）仍在该账号上。
    """

    from bettergi_adapter.tools import config_source

    user = _bettergi_user_config(script_config, user_id)
    if config_source.is_shared(user):
        return script_config, "Shared"
    return user, "OneDragon"


def _task_group(script_config: RuntimeBetterGIConfig, user_id: str):
    """任务字段配置组（``Shared`` 或 ``OneDragon``，两侧共享同名任务字段）。"""

    from bettergi_adapter.tools import config_source

    return config_source.task_fields(
        script_config, _bettergi_user_config(script_config, user_id)
    )


def _config_owner(script_config: RuntimeBetterGIConfig, user_id: str) -> str:
    """配置存储 owner（shared=``Default``、independent=账号 UUID）。"""

    from bettergi_adapter.tools import config_source

    return config_source.config_owner(
        script_config, _bettergi_user_config(script_config, user_id)
    )


async def _commit_task_fields(
    script_config: RuntimeBetterGIConfig, user_id: str, **fields
) -> None:
    """把任务字段写回来源对应的入口（shared → 托管 ``Shared``，否则账号 ``OneDragon``）。"""

    entry, group = _task_entry(script_config, user_id)
    await entry.update(
        type(entry).model_validate({group: fields}), check_visibility=False
    )


def _read_combat_from_plan(
    script_config: RuntimeBetterGIConfig,
    user_id: str,
    group: str,
    source: str,
    data: dict,
) -> dict:
    """把战斗组 Plan 里的设置反查回右栏键，合并进读取结果（回显）。"""
    from bettergi_adapter.tools import one_dragon_plan

    target_group = _combat_target_group(source, group)
    mapping = one_dragon_plan.RIGHTBAR_TO_PLAN.get(
        one_dragon_plan.resolve_base_name(target_group)
    )
    if not mapping:
        return data
    plan_json = _task_group(script_config, user_id).Plan or ""
    data.update(
        one_dragon_plan.extract_rightbar_from_plan(plan_json, target_group) or {}
    )
    # 还原 weekly 嵌套结构为平铺右栏键（供前端周表回显）
    steps = one_dragon_plan.parse_one_dragon_plan(plan_json) if plan_json else []
    target = next((s for s in steps if s.get("name") == target_group), None)
    if target:
        data.update(
            one_dragon_plan.flatten_weekly_struct(
                target_group, target.get("settings") or {}
            )
        )
    # 「开启每日地脉花」未配置（Plan 无该键，如新账号）时默认开启：与种子模板的
    # 「每日耗尽模式」标准状态一致；用户选过每周模式则 Plan 已有显式 false，不受影响。
    if target_group == "自动地脉花":
        data.setdefault("leyLineDailyEnabled", True)
    return data


def _route_combat_to_plan(
    script_config: RuntimeBetterGIConfig,
    user_id: str,
    group: str,
    settings: dict,
    source: str,
) -> tuple[dict, str | None]:
    """战斗4项右栏设置：可映射字段翻译后写入 OneDragon.Plan（执行层参数源）。

    原生侧**保留全量字段**（双写）：执行层只接管「Plan 中有该组步骤且队列中启用」
    的战斗组，其余战斗组仍走原生一条龙 / 全局 config.json，必须能读到最新值；
    已被接管的组会从一条龙副本剔除，多写的原生值不会被消费。

    返回 ``(原生字段, 新 Plan JSON 或 None)``。非战斗组 / 无可映射键时返回
    ``(settings, None)``，调用方按原逻辑写原生存储即可。
    """
    from bettergi_adapter.tools import one_dragon_plan

    target_group = _combat_target_group(source, group)
    mapping = one_dragon_plan.RIGHTBAR_TO_PLAN.get(
        one_dragon_plan.resolve_base_name(target_group)
    )
    if not mapping or not settings:
        return settings, None
    plan_settings = {k: v for k, v in settings.items() if k in mapping}
    extra = one_dragon_plan.extract_weekly_struct(target_group, settings)
    if not plan_settings and not extra:
        return settings, None
    plan_json = _task_group(script_config, user_id).Plan or ""
    new_plan = one_dragon_plan.merge_rightbar_into_plan(
        plan_json, target_group, plan_settings, extra=extra or None
    )
    return settings, new_plan


async def _commit_combat_settings(
    script_config: RuntimeBetterGIConfig,
    user_id: str,
    *,
    group: str,
    settings: dict,
    source: str,
) -> dict:
    """三类设置共用 Plan 映射与提交，完成后再由所属入口写原生副本。"""
    native_settings, new_plan = _route_combat_to_plan(
        script_config,
        user_id,
        group=group,
        settings=settings,
        source=source,
    )
    if new_plan is not None:
        await _commit_task_fields(script_config, user_id, Plan=new_plan)
    return native_settings


def _combat_target_group(source: str, group: str) -> str:
    """确定右栏设置归属的战斗组（支持同一战斗组的多个独立实例）。

    优先采用前端传入的**实例组名**（形如 ``自动幽境危战-3``、``自动秘境-3``）：
    同一战斗组可配多个实例，各自独立保存/回显设置。未传组名（或组名不是内置
    战斗组）时按 source 固定映射（globalStygian→自动幽境危战、globalDomain→
    自动秘境），兼容不带 groupName 的调用方与旧数据。
    """
    from bettergi_adapter.tools import one_dragon_plan

    if group and one_dragon_plan.resolve_base_name(group):
        return group
    return {"globalStygian": "自动幽境危战", "globalDomain": "自动秘境"}.get(
        source, group
    )


def list_strategies(script_id: str) -> list[str]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    names = one_dragon.list_auto_boss_strategies(root)
    return names


def list_custom_groups(
    script_id: str, *, user_id: str, config_name: str, use_mas_config: bool
) -> list[dict]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    if use_mas_config:
        if not user_id:
            raise ValueError("独立配置下必须提供 userId")
        _bettergi_user_id(script_config, user_id)
        items = one_dragon.list_user_custom_groups(
            root,
            script_id,
            user_id,
            one_dragon.launch_slot_name(),
            owner=_config_owner(script_config, user_id),
        )
    else:
        items = one_dragon.list_custom_groups(
            root, one_dragon.resolve_config_name(config_name)
        )
    return items


def list_one_dragon_configs(script_id: str) -> list[str]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    names = one_dragon.list_one_dragon_configs(root)
    return names


def list_js_scripts(script_id: str) -> list[tuple[str, str]]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    items = one_dragon.list_js_scripts(root)
    return items


def list_key_mouse_scripts(script_id: str) -> list[str]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    names = one_dragon.list_key_mouse_scripts(root)
    return names


def list_script_groups(script_id: str, user_id: str = "") -> list[str]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    names = one_dragon.list_script_groups(root)
    if user_id:
        _bettergi_user_id(script_config, user_id)
        copy_names = one_dragon.list_user_script_group_names(
            script_id, user_id, owner=_config_owner(script_config, user_id)
        )
        merged: list[str] = []
        for name in (*copy_names, *names):
            if name and name not in merged:
                merged.append(name)
        names = merged
    return names


# 编辑页显示这四个 BetterGI 配置组字段；未公开的上游扩展字段在写回时保留。
_GROUP_EDITOR_FIELDS = ("name", "index", "config", "projects")


def read_script_group(script_id: str, user_id: str, *, name: str) -> dict | None:
    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    data = one_dragon.read_user_script_group(
        root, script_id, user_id, name, owner=_config_owner(script_config, user_id)
    )
    if not data or one_dragon.is_switch_group(data.get("name", "")):
        return None
    return {key: data[key] for key in _GROUP_EDITOR_FIELDS if key in data}


def read_script_settings_ui(script_id: str, folder: str) -> list[dict[str, Any]]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    ui = one_dragon.list_script_settings_ui(root, folder)
    return ui


def read_script_readme(script_id: str, folder: str) -> str:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    text = one_dragon.read_script_readme(root, folder)
    return text


def resolve_script_dirs(script_id: str) -> dict[str, str]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    dirs = one_dragon.resolve_script_dirs(root)
    return dirs


# 「打开目录 / 启动 BetterGI」允许的目标：必须是 resolve_script_dirs 的固定键。
# 调用方只能选键、选不了路径——目标一律由该托管的 RootPath 现算，
# 因此这个入口不构成「打开任意路径 / 执行任意程序」的能力。
OPEN_TARGET_KEYS: tuple[str, ...] = (
    "repo",
    "jsScript",
    "autoPathing",
    "oneDragon",
    "scriptGroup",
    "keyMouseScript",
    "autoFight",
    "exe",
)


def _open_with_system(target: Path) -> None:
    """用系统默认方式打开目录（资源管理器）或启动可执行文件。

    插件跑在宿主进程内，沿用宿主的登录会话与权限：宿主以交互式桌面会话运行时
    资源管理器/程序正常显现；以服务或会话 0 运行时调用不报错但用户看不到窗口。
    """

    if sys.platform != "win32":
        raise RuntimeError("打开本地目录仅支持 Windows")
    os.startfile(str(target))  # noqa: S606 - 目标是固定键解析出的目录/本体 exe


def open_script_path(script_id: str, key: str) -> str:
    """打开 BetterGI 的某个常用目录，或启动 BetterGI 主程序。

    Args:
        script_id: BetterGI 托管 ID。
        key: :data:`OPEN_TARGET_KEYS` 中的固定键；``exe`` 表示启动 BetterGI 本体
            （其 GUI 内含调度器/一条龙入口）。

    Returns:
        实际打开的绝对路径。

    Raises:
        ValueError: 键不支持、目录不存在或主程序缺失。
        RuntimeError: 非 Windows 平台。
    """

    if key not in OPEN_TARGET_KEYS:
        raise ValueError(f"不支持的目标: {key}")
    dirs = resolve_script_dirs(script_id)
    target = Path(dirs[key])
    if key == "exe":
        if not target.is_file():
            raise ValueError(f"BetterGI 主程序不存在: {target}")
    elif not target.is_dir():
        raise ValueError(f"目录不存在: {target}")
    _open_with_system(target)
    return str(target)


def read_auto_pathing_tree(script_id: str) -> tuple[str, list[dict]]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    root_dir, tree = one_dragon.build_auto_pathing_tree(root)
    return (root_dir, tree)


def read_one_dragon_settings(
    script_id: str, user_id: str, *, config_name: str, group_name: str
) -> dict:
    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    data = one_dragon.read_user_one_dragon_settings(
        root,
        script_id,
        user_id,
        config_name,
        owner=_config_owner(script_config, user_id),
    )
    # 战斗4项：用 Plan 中的执行层参数回显右栏（Plan 优先于原生副本）。
    # 第三参必须传 group_name（内置组名），传 config_name 会导致 Plan 回显失效。
    data = _read_combat_from_plan(script_config, user_id, group_name, "dragon", data)
    return data


async def save_one_dragon_settings(
    script_id: str, user_id: str, *, config_name: str, group_name: str, settings: dict
) -> None:
    """先预检本次设置，再提交 Plan、写一条龙副本；外部文件不参与配置事务。"""

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    owner = _config_owner(script_config, user_id)
    # 任何持久化前先做形状/值校验：非法的新尘歌壶购买配置不能出现
    # 「Plan 已写入、副本才报 400」的半提交。未改动的旧格式通过并原样保留。
    prepared = one_dragon.prepare_user_one_dragon_settings(
        root, script_id, user_id, config_name, settings, owner=owner
    )
    # 战斗4项：可映射字段同步到 Plan，全量设置仍写入原生副本。
    # 注意第三参是「右栏当前编辑的内置组名」（前端 group_name），绝不能传 config_name——
    # RIGHTBAR_TO_PLAN 按组名（自动秘境/自动地脉花…）查映射，传配置名会导致
    # Plan 路由静默失效，周表/每日行等白名单外键（StrategyName/leyLineDailyEnabled/
    # team/country/LeyLineDefault* 等）全部丢弃。
    native_leftover = await _commit_combat_settings(
        script_config, user_id, group=group_name, settings=prepared, source="dragon"
    )
    if native_leftover:
        one_dragon.write_user_one_dragon_settings(
            root,
            script_id,
            user_id,
            config_name,
            native_leftover,
            owner=owner,
        )


def read_autofight_defaults(script_id: str, user_id: str) -> dict:
    """读取四个内置战斗专项共享的 AutoFight 高级默认值（owner 字段视图）。"""

    from bettergi_adapter.tools import autofight

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    # shared → script.Shared；independent → user.OneDragon。
    fields = _task_group(script_config, user_id)
    raw = fields.AutoFightDefaults if hasattr(fields, "AutoFightDefaults") else "{}"
    return autofight.normalize_shared_defaults(raw, strict=False)


async def save_autofight_defaults(script_id: str, user_id: str, settings: dict) -> dict:
    """校验并保存共享 AutoFight 高级默认值；不直接写 BGI 原生配置。"""

    from bettergi_adapter.tools import autofight

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    normalized = autofight.normalize_shared_defaults(settings, strict=True)
    await _commit_task_fields(
        script_config,
        user_id,
        AutoFightDefaults=autofight.dump_shared_defaults(normalized),
    )
    return normalized


def read_script_group_autofight(
    script_id: str, user_id: str, *, name: str, source_name: str | None = None
) -> dict:
    """读取自定义 ScriptGroup 的组级 AutoFight 高级字段。"""

    from bettergi_adapter.tools import autofight

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    return autofight.read_group_autofight(
        root,
        script_id,
        user_id,
        name,
        owner=_config_owner(script_config, user_id),
        source_name=source_name or None,
    )


def save_script_group_autofight(
    script_id: str,
    user_id: str,
    *,
    name: str,
    settings: dict,
    source_name: str | None = None,
) -> dict:
    """把组级 AutoFight 高级字段写回 owner 配置组副本并返回规整结果。"""

    from bettergi_adapter.tools import autofight, one_dragon

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    if one_dragon.is_switch_group(name):
        raise ValueError("切号配置组由 MAS 临时管理")
    root = _bettergi_root(script_config)
    return autofight.write_group_autofight(
        root,
        script_id,
        user_id,
        name,
        settings,
        owner=_config_owner(script_config, user_id),
        source_name=source_name or None,
    )


def read_boss_claim_count(
    script_id: str, user_id: str, *, group_name: str
) -> dict[str, int]:
    """读取某首领实例的「已累计成功领奖次数」与「累计上限」。

    计数由 MAS 维护（``OneDragon.BossClaimCounts``，键为 Plan 步骤 uid）；
    上限按实例从 Plan settings 回显，找不到步骤时返回 0/0。
    """

    from bettergi_adapter.tools import boss_claim, one_dragon_plan

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    user_config = _bettergi_user_config(script_config, user_id)
    plan = _task_group(script_config, user_id).Plan or ""
    uid = one_dragon_plan.resolve_step_uid(plan, group_name)
    counts = boss_claim.decode_claim_counts(user_config.OneDragon.BossClaimCounts)
    limit = 0
    if uid:
        raw = one_dragon_plan.extract_rightbar_from_plan(plan, group_name).get(
            "AutoBossTotalRunCountLimit"
        )
        try:
            limit = int(raw or 0)
        except (TypeError, ValueError):
            limit = 0
    return {"count": counts.get(uid, 0) if uid else 0, "limit": max(0, limit)}


async def reset_boss_claim_count(
    script_id: str, user_id: str, *, group_name: str
) -> int:
    """清空某首领实例的累计成功领奖次数，返回清空前的值（幂等）。"""

    from bettergi_adapter.tools import boss_claim, one_dragon_plan

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    user_config = _bettergi_user_config(script_config, user_id)
    plan = _task_group(script_config, user_id).Plan or ""
    uid = one_dragon_plan.resolve_step_uid(plan, group_name)
    if not uid:
        return 0
    counts = boss_claim.decode_claim_counts(user_config.OneDragon.BossClaimCounts)
    previous = counts.pop(uid, 0)
    user_config.OneDragon.BossClaimCounts = boss_claim.encode_claim_counts(counts)
    await user_config.commit()
    return previous


async def set_plan_steps_enabled(
    script_id: str, user_id: str, steps: Sequence[tuple[str, bool]]
) -> int:
    """批量设置步骤启用状态：整批合并成一次 Plan 写入。

    批量启停必须**单次提交**：逐条写会在中途失败时留下「界面已回滚、磁盘上一半已生效」
    的状态。这里先把所有步骤改完，再一次性 ``user_config.update``，要么全生效要么全不生效。

    返回本次真正写入的步骤数（同名步骤以最后一次为准）。
    """

    if not steps:
        return 0

    from bettergi_adapter.tools import one_dragon_plan

    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    plan = one_dragon_plan.parse_one_dragon_plan(
        _task_group(script_config, user_id).Plan or ""
    )
    index = {str(step.get("name") or ""): step for step in plan}
    desired: dict[str, bool] = {}
    for name, enabled in steps:
        desired[str(name)] = bool(enabled)
    for name, enabled in desired.items():
        target = index.get(name)
        if target is None:
            step = {
                "uid": uuid.uuid4().hex[:12],
                "kind": "builtin",
                "name": name,
                "enabled": enabled,
                "settings": {},
            }
            plan.append(step)
            index[name] = step
        else:
            target["enabled"] = enabled
    await _commit_task_fields(
        script_config, user_id, Plan=one_dragon_plan.plan_to_json(plan)
    )
    return len(desired)


async def set_plan_step_enabled(
    script_id: str, user_id: str, *, name: str, enabled: bool
) -> None:
    """单步入口：复用批量写入，保证两条路径的行为完全一致。"""

    await set_plan_steps_enabled(script_id, user_id, [(name, enabled)])


def read_global_domain_settings(
    script_id: str, user_id: str, *, group_name: str
) -> dict:
    script_config = _bettergi_script_config(script_id)
    if user_id:
        _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    data = (
        one_dragon.read_user_global_domain_settings(
            root, script_id, user_id, owner=_config_owner(script_config, user_id)
        )
        if user_id
        else one_dragon.read_global_domain_settings(root)
    )
    # 战斗4项（自动秘境）的可映射字段（领奖树脂/分解圣遗物/奖励识别等）在 Plan 中回显
    if user_id:
        data = _read_combat_from_plan(
            script_config, user_id, group_name, "globalDomain", data
        )
    return data


async def save_global_domain_settings(
    script_id: str, user_id: str | None, *, group_name: str, settings: dict
) -> None:
    """保存秘境设置，保留账号副本与原生来源的分流顺序。"""

    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    # 前端下拉可能把 int 枚举发成字符串；在任何持久化前按原生 setter 语义规整，
    # 保证 OneDragon.Plan 与 owner 副本拿到同一份规范值（Plan 不能存字符串枚举）。
    settings = one_dragon.normalize_global_domain_settings(settings)
    if user_id:
        _bettergi_user_id(script_config, user_id)
        # 战斗4项（自动秘境）可映射字段同步到 Plan，全量设置仍写入副本
        native_leftover = await _commit_combat_settings(
            script_config,
            user_id,
            group=group_name,
            settings=settings,
            source="globalDomain",
        )
        if native_leftover:
            one_dragon.write_user_global_domain_settings(
                script_id,
                user_id,
                native_leftover,
                owner=_config_owner(script_config, user_id),
            )
    else:
        one_dragon.write_global_domain_settings(root, settings)


def read_global_stygian_settings(
    script_id: str, user_id: str, *, group_name: str
) -> dict:
    script_config = _bettergi_script_config(script_id)
    if user_id:
        _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    data = (
        one_dragon.read_user_global_stygian_settings(
            root, script_id, user_id, owner=_config_owner(script_config, user_id)
        )
        if user_id
        else one_dragon.read_global_stygian_settings(root)
    )
    # 战斗4项（自动幽境危战）全部字段在 Plan 中回显
    if user_id:
        data = _read_combat_from_plan(
            script_config, user_id, group_name, "globalStygian", data
        )
    return data


async def save_global_stygian_settings(
    script_id: str, user_id: str | None, *, group_name: str, settings: dict
) -> None:
    """保存幽境设置，保留账号副本与原生来源的分流顺序。"""

    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    if user_id:
        _bettergi_user_id(script_config, user_id)
        # 战斗4项（自动幽境危战）设置同步到 Plan，全量设置仍写入副本
        native_leftover = await _commit_combat_settings(
            script_config,
            user_id,
            group=group_name,
            settings=settings,
            source="globalStygian",
        )
        if native_leftover:
            one_dragon.write_user_global_stygian_settings(
                script_id,
                user_id,
                native_leftover,
                owner=_config_owner(script_config, user_id),
            )
    else:
        one_dragon.write_global_stygian_settings(root, settings)


def read_domain_catalog(script_id: str) -> tuple[str, list[dict[str, Any]]]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    source, items = one_dragon.scan_domain_catalog(root)
    return (source, items)


def read_auto_boss_catalog(script_id: str) -> tuple[str, list[dict[str, str]]]:
    """首领候选不依赖安装目录：未配置时由扫描函数回落内置清单。

    路径资产只是增强项；旧行为允许先选首领、之后才配置目录，所以这里不能走
    ``_bettergi_root`` 的「必须先设置目录」校验。
    """

    script_config = _bettergi_script_config(script_id)
    root = script_config.Info.RootPath
    from bettergi_adapter.tools import one_dragon

    return one_dragon.scan_auto_boss_catalog(root)


def save_script_group(
    script_id: str, user_id: str, *, name: str, data: dict
) -> tuple[Path | None, int]:
    script_config = _bettergi_script_config(script_id)
    _bettergi_user_id(script_config, user_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import one_dragon

    projects = (data or {}).get("projects")
    if not isinstance(projects, list):
        raise ValueError("projects 必须为数组（按执行顺序的项目列表）")
    existing = one_dragon.read_user_script_group(
        root, script_id, user_id, name, owner=_config_owner(script_config, user_id)
    )
    if one_dragon.is_switch_group(name) or one_dragon.is_switch_group(
        existing.get("name", "")
    ):
        raise ValueError("切号配置组由 MAS 临时管理")
    preserved = {
        key: value for key, value in existing.items() if key not in _GROUP_EDITOR_FIELDS
    }
    out = one_dragon.write_user_script_group(
        root,
        script_id,
        user_id,
        name,
        {**preserved, **data},
        owner=_config_owner(script_config, user_id),
    )
    return (out, len(projects))


def _apply_queue_side_effects(
    script_config: RuntimeBetterGIConfig,
    user: BetterGIUserConfig,
    patch: dict[str, Any],
    *,
    current_plan: str,
    current_groups: list[str],
) -> None:
    """队列（``Queue``）变更的保存侧效果：清理 Plan 孤儿实例 + 生成录制配置组副本。

    队列是唯一真相源：落盘 ``Queue`` 时，Plan 中不再被引用的战斗实例会残留成孤儿，
    这里顺手剪掉；队列里的录制（KeyMouse）需要提前生成 owner 配置组副本，右栏才能
    读到内容、运行时才能物化。**仅在 patch 含 Queue 时触发**，避免其它字段保存误伤；
    被关闭（enabled=false）但仍在队列的行其实例保留。

    两步都是尽力而为：失败只记日志，绝不阻断保存。
    """

    if "Queue" not in patch:
        return
    try:
        from bettergi_adapter.tools import one_dragon_plan

        plan = patch.get("Plan", current_plan) or ""
        groups = patch.get("Groups", current_groups) or []
        new_plan = one_dragon_plan.prune_plan_to_queue(plan, patch["Queue"], groups)
        if new_plan != plan:
            patch["Plan"] = new_plan
    except Exception as e:  # pragma: no cover - 兜底：同步失败不应阻断保存
        import logging

        logging.getLogger(__name__).warning(
            "队列变更同步清理 Plan 孤儿实例失败（已忽略）: %s", e
        )
    try:
        from bettergi_adapter.tools import config_source
        from bettergi_adapter.tools import one_dragon as _od

        root = Path(str(script_config.Info.RootPath or "")).expanduser()
        queue = _od.parse_one_dragon_queue(patch["Queue"])
        _od.ensure_keymouse_groups(
            root,
            str(script_config.uid),
            str(user.uid),
            [e.get("name") for e in queue if isinstance(e, dict)],
            owner=config_source.config_owner(script_config, user),
        )
    except Exception:  # pragma: no cover - 兜底：生成失败不应阻断保存
        import logging

        logging.getLogger(__name__).warning(
            "为队列中的录制生成配置组副本失败（已忽略）", exc_info=True
        )


def read_shared_fields(script_id: str, user_id: str) -> dict[str, Any]:
    """读取托管共享配置字段（账号页在 shared 来源下用它做视图投影）。"""

    from bettergi_adapter.tools import config_source

    script_config = _bettergi_script_config(script_id)
    user = _bettergi_user_config(script_config, user_id)
    if not config_source.is_shared(user):
        raise ValueError("该账号未使用托管共享配置")
    return config_source.shared_field_payload(script_config.Shared)


async def save_shared_fields(
    script_id: str, user_id: str, settings: dict[str, Any]
) -> dict[str, Any]:
    """写入托管共享配置字段（只接受共享白名单，账号必须处于 shared 来源）。

    共享配置是**单一权威源**：这里直接改 ``script.Shared``，所有 shared 账号立即生效；
    账号侧 ``OneDragon`` 保留不动（切回独立时仍回到自己原来的配置）。
    """

    from bettergi_adapter.tools import config_source

    script_config = _bettergi_script_config(script_id)
    user = _bettergi_user_config(script_config, user_id)
    if not config_source.is_shared(user):
        raise ValueError("该账号未使用托管共享配置")
    # 直接调用（未先打开页面）时也补一次播种，保证第一次保存不丢账号原有配置
    await config_source.ensure_shared_seed(script_config, user)
    payload = {
        key: value
        for key, value in (settings or {}).items()
        if key in config_source.SHARED_TASK_FIELDS
    }
    if not payload:
        return config_source.shared_field_payload(script_config.Shared)
    shared = script_config.Shared
    _apply_queue_side_effects(
        script_config,
        user,
        payload,
        current_plan=str(shared.Plan or ""),
        current_groups=list(shared.Groups or []),
    )
    await script_config.update(
        type(script_config).model_validate({"Shared": payload}),
        check_visibility=False,
    )
    return config_source.shared_field_payload(script_config.Shared)


async def copy_task_config(script_id: str, user_id: str) -> dict[str, Any]:
    """把当前来源的任务配置复制到另一来源（shared ⇄ independent）。

    复制覆盖的是**另一侧（目标）**：先给目标侧存底（目标字段 + 目标副本 + 目标来源
    标注），存底失败就中止、不覆盖；成功后可经「配置恢复」找回目标旧值。
    ``BossClaimCounts`` 等账号私有字段不参与复制。
    """

    from bettergi_adapter.tools import backup_archive, config_source

    script_config = _bettergi_script_config(script_id)
    user = _bettergi_user_config(script_config, user_id)
    if config_source.config_base(user) == config_source.BASE_NATIVE:
        raise ValueError("原生来源没有可复制的 MAS 配置，请先切换到共享或独立配置")
    backup_archive.archive_copy_target_backup(script_id, user_id, script_config, user)
    return await config_source.copy_task_config(script_config, user)


def read_game_info(script_id: str, detect_path: str) -> dict[str, str | None]:
    script_config = _bettergi_script_config(script_id)
    root = _bettergi_root(script_config)
    from bettergi_adapter.tools import game_info

    data = game_info.read_game_info(root, detect_path)
    return data


def normalize_user_queue(user: BetterGIUserConfig, patch: dict[str, Any]) -> None:
    """保存队列时清除计划里不再被引用的战斗实例。"""
    from bettergi_adapter.tools import one_dragon_plan

    # 队列是唯一真相源；已关闭但仍在队列里的行保留其实例。
    plan = patch.get("Plan", user.OneDragon.Plan) or ""
    groups = patch.get("Groups", user.OneDragon.Groups) or []
    normalized = one_dragon_plan.prune_plan_to_queue(plan, patch["Queue"], groups)
    if normalized != plan:
        patch["Plan"] = normalized


def prepare_queue_recordings(
    root: Path, script_id: str, user_id: str, queue: Any
) -> dict[Path, dict[str, Any]]:
    """为已提交队列中的录制准备账号配置组，供编辑和运行时复用。"""
    from bettergi_adapter.tools import one_dragon

    entries = one_dragon.parse_one_dragon_queue(queue)
    return one_dragon.prepare_keymouse_groups(
        root,
        script_id,
        user_id,
        [entry.get("name") for entry in entries if isinstance(entry, dict)],
    )
