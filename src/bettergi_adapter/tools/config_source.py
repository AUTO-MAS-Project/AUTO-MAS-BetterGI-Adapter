#   AUTO-MAS: A Multi-Script, Multi-Config Management and Automation Software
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

"""BetterGI 配置来源（shared / independent / native）的唯一解析入口。

BetterGI 的「配置」被劈成两半：一半是 ``UserData.<user>.OneDragon.*`` 字段，
一半是 ``data/{script}/{owner}/**`` 副本文件。共享配置要求两者同时共享，因此
本模块同时回答三个问题，其它模块不得各自判断来源：

- :func:`config_base`：该账号当前来源（三态）；
- :func:`config_owner`：配置存储 owner（``Default`` 或账号 UUID）；
- :func:`task_fields`：任务字段所在的配置组（``script.Shared`` 或 ``user.OneDragon``）。

**owner 与 account 是两个概念**：owner 只用于副本目录与备份归档（共享=``Default``）；
物化组名 ``MAS-{短id}-*``、槽位标记、日志、账号状态一律用真实账号 UUID。

首次切换来源时由 :func:`seed_shared_from_user` / :func:`seed_account_from_shared`
做「只补缺」的播种，保证切过去接得上、切回来不丢配置（幂等，失败只记日志）。
"""

from __future__ import annotations

import asyncio
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from auto_mas_core.host.utils import constants as _utils_constants
from auto_mas_core.host.utils import get_logger

BASE_SHARED = _utils_constants.BASE_SHARED
BASE_INDEPENDENT = _utils_constants.BASE_INDEPENDENT
BASE_NATIVE = _utils_constants.BASE_NATIVE

DEFAULT_OWNER = "Default"
"""共享配置的 owner 名（对齐 MaaEnd：``data/{script}/Default``）。"""

SHARED_SUB_DIRS = ("OneDragon", "ScriptGroup", "GlobalDomain", "GlobalStygian")
"""会被共享的副本子目录（与 ``backup_archive._PER_USER_SUB_DIRS`` 同源）。"""

SHARED_TASK_FIELDS = (
    "AutoBossStrategyName",
    "AutoFightDefaults",
    "CustomGroups",
    "DailyRewardPartyName",
    "DefaultAdvancedStrategy",
    "Groups",
    "IfUseCustomGroups",
    "IfUseTeams",
    "PartyName",
    "Plan",
    "Queue",
    "Teams",
    "UseExecutionLayer",
)
"""可被 shared 账号共用的 OneDragon 字段。

``BossClaimCounts`` 故意不在其中：它按账号记录「累计成功领奖次数」，
共享会把 A 的次数算到 B 头上。
"""

logger = get_logger("BetterGI 配置来源")


def config_base(user: Any) -> str:
    """读取账号配置来源（三态），未知值回落到 ``independent``。

    与宿主 ``read_config_base`` 同口径：绝不把未知值解释成 ``native``
    （``native`` 会跳过 MAS 配置，猜错等于静默改行为）。
    """

    if user is None:
        return BASE_INDEPENDENT
    try:
        raw = user.info.mode
    except (AttributeError, KeyError, TypeError):
        return BASE_INDEPENDENT
    base = _utils_constants.normalize_base_source(raw)
    if base in (BASE_SHARED, BASE_INDEPENDENT, BASE_NATIVE):
        return base
    return BASE_INDEPENDENT


def is_shared(user: Any) -> bool:
    """该账号是否使用托管级共享配置。"""

    return config_base(user) == BASE_SHARED


def script_of(user: Any) -> Any:
    """从账号节点回到托管节点（``user.parent`` = users 集合，``.parent`` = 托管）。"""

    users = getattr(user, "parent", None)
    return getattr(users, "parent", None)


def config_owner(script: Any, user: Any) -> str:
    """配置存储 owner：shared 来源恒为 ``Default``，其余按账号 UUID。"""

    if is_shared(user):
        return DEFAULT_OWNER
    return str(getattr(user, "uid", user))


def shared_data_dir(script: Any) -> Path:
    """托管共享配置目录：``data/{script_id}/Default``。"""

    from auto_mas_core.host.core import Config  # 延迟导入：热态配置对象只在运行时存在

    return Path(Config.data_path) / str(script.uid) / DEFAULT_OWNER


def account_data_dir(script: Any, user: Any) -> Path:
    """账号独立配置目录：``data/{script_id}/{user_id}``。"""

    from auto_mas_core.host.core import Config

    return Path(Config.data_path) / str(script.uid) / str(user.uid)


def task_fields(script: Any, user: Any) -> Any:
    """任务字段所在的配置组：shared 取 ``script.Shared``，否则取 ``user.OneDragon``。

    调用方只依赖两侧同名的字段（见 :data:`SHARED_TASK_FIELDS`），
    因此可以鸭子类型地读写，不需要分支。
    """

    if is_shared(user):
        return script.Shared
    return user.OneDragon


def copy_tree(src: Path, dst: Path, *, overwrite: bool = False) -> int:
    """把 ``src`` 下的文件复制到 ``dst``，返回复制数。

    ``overwrite=False``（默认）只补缺，供来源切换播种使用——不覆盖目标侧已有内容；
    ``overwrite=True`` 覆盖同名文件（目标侧独有的文件仍保留、不删除），供用户显式
    「添加到共享/独立配置」的复制操作使用。
    """

    src, dst = Path(src), Path(dst)
    if not src.is_dir():
        return 0
    copied = 0
    for path in src.rglob("*"):
        if not path.is_file():
            continue
        target = dst / path.relative_to(src)
        if target.exists() and not overwrite:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        copied += 1
    return copied


def copy_tree_missing(src: Path, dst: Path) -> int:
    """``copy_tree(overwrite=False)`` 的旧名（播种专用）。"""

    return copy_tree(src, dst)


def _has_files(directory: Path) -> bool:
    directory = Path(directory)
    return directory.is_dir() and any(p.is_file() for p in directory.rglob("*"))


def _shared_payload(script: Any) -> dict[str, Any]:
    """构造写入 ``script.Shared`` 的载荷（只取共享字段，便于 ``model_validate``）。"""

    payload: dict[str, Any] = {}
    shared = script.Shared
    for key in SHARED_TASK_FIELDS:
        if hasattr(shared, key):
            payload[key] = getattr(shared, key)
    return payload


async def seed_shared_from_user(script: Any, user: Any) -> bool:
    """首次切到 shared 时，把该账号的任务字段与副本「只补缺」地搬进共享配置。

    幂等：``Shared.SeededAt`` 非空即跳过（共享配置已由别的账号 / 上次切换播种）。
    失败只记日志、不抛出——切来源不能被一次 IO 错误挡住。
    返回是否真的播种了。
    """

    try:
        if str(getattr(script.Shared, "SeededAt", "") or "").strip():
            return False
        payload = {
            key: getattr(user.OneDragon, key)
            for key in SHARED_TASK_FIELDS
            if hasattr(user.OneDragon, key)
        }
        payload["SeededAt"] = datetime.now().isoformat(timespec="seconds")
        await script.update(
            type(script).model_validate({"Shared": payload}), check_visibility=False
        )
        copied = await asyncio.to_thread(
            _copy_shared_dirs, account_data_dir(script, user), shared_data_dir(script)
        )
        logger.info(
            f"已把账号 {user.info.name} 的配置播种为托管共享配置（副本 {copied} 个文件）"
        )
        return True
    except Exception:
        logger.opt(exception=True).warning("共享配置播种失败，已跳过（不影响来源切换）")
        return False


async def ensure_shared_seed(script: Any, user: Any) -> None:
    """进入 shared 来源的任何入口都调用一次：未播种则先用本账号配置播种。

    覆盖两条 ``apply_config_source`` 钩子覆盖不到的路径：
    - 存量 / 手工改过的配置（加载时不触发 runtime 钩子）直接以 shared 打开；
    - 页面打开（``get_editor_context``）与运行前置检查。
    幂等且静默——已播种直接返回，失败只记日志。
    """

    if not is_shared(user):
        return
    if str(getattr(script.Shared, "SeededAt", "") or "").strip():
        return
    await seed_shared_from_user(script, user)


async def seed_account_from_shared(script: Any, user: Any) -> int:
    """切回 independent 时，若账号目录为空则从共享配置「只补缺」补一份。

    账号自己原有的独立副本永远优先（存在即不覆盖），因此切回独立不会丢配置；
    失败只记日志。返回复制的文件数。
    """

    try:
        copied = await asyncio.to_thread(
            _copy_shared_dirs, shared_data_dir(script), account_data_dir(script, user)
        )
        if copied:
            logger.info(
                f"已把共享配置的 {copied} 个副本文件补到账号 {user.info.name} 的独立配置"
            )
        return copied
    except Exception:
        logger.opt(exception=True).warning(
            "从共享配置补齐账号配置失败，已跳过（不影响来源切换）"
        )
        return 0


def _copy_shared_dirs(
    src_root: Path, dst_root: Path, *, overwrite: bool = False
) -> int:
    """按副本子目录复制（共享与独立同构；默认只补缺，``overwrite=True`` 覆盖同名）。"""

    copied = 0
    for sub in SHARED_SUB_DIRS:
        copied += copy_tree(
            Path(src_root) / sub, Path(dst_root) / sub, overwrite=overwrite
        )
    return copied


async def copy_task_config(script: Any, user: Any) -> dict[str, Any]:
    """把当前来源的任务配置复制到另一来源（shared ⇄ independent）。

    与「首次播种」不同：这是用户显式发起的复制，**覆盖**目标侧的共享字段与同名副本
    文件（目标侧独有的文件保留、不删除）。``BossClaimCounts`` 等账号私有字段不参与。

    native 来源没有可复制的 MAS 配置，直接报错（由端点转成 400）。

    Returns:
        ``{"source": ..., "target": ..., "fields": n, "files": n}``。
    """

    base = config_base(user)
    if base == BASE_NATIVE:
        raise ValueError("原生来源没有可复制的 MAS 配置，请先切换到共享或独立配置")
    if base == BASE_SHARED:
        fields = {
            key: getattr(script.Shared, key)
            for key in SHARED_TASK_FIELDS
            if hasattr(script.Shared, key)
        }
        await user.update(
            type(user).model_validate({"OneDragon": fields}), check_visibility=False
        )
        copied = await asyncio.to_thread(
            _copy_shared_dirs,
            shared_data_dir(script),
            account_data_dir(script, user),
            overwrite=True,
        )
        logger.info(
            f"已把共享配置复制到账号 {user.info.name} 的独立配置"
            f"（{len(fields)} 项字段、{copied} 个副本文件）"
        )
        return {
            "source": BASE_SHARED,
            "target": BASE_INDEPENDENT,
            "fields": len(fields),
            "files": copied,
        }

    fields = {
        key: getattr(user.OneDragon, key)
        for key in SHARED_TASK_FIELDS
        if hasattr(user.OneDragon, key)
    }
    fields["SeededAt"] = datetime.now().isoformat(timespec="seconds")
    await script.update(
        type(script).model_validate({"Shared": fields}), check_visibility=False
    )
    copied = await asyncio.to_thread(
        _copy_shared_dirs,
        account_data_dir(script, user),
        shared_data_dir(script),
        overwrite=True,
    )
    logger.info(
        f"已把账号 {user.info.name} 的任务配置复制到托管共享配置"
        f"（{len(fields) - 1} 项字段、{copied} 个副本文件）"
    )
    return {
        "source": BASE_INDEPENDENT,
        "target": BASE_SHARED,
        "fields": len(fields) - 1,
        "files": copied,
    }


def shared_field_payload(shared: Any) -> dict[str, Any]:
    """把共享配置组序列化为前端可消费的扁平 dict（含 ``SeededAt``）。"""

    payload: dict[str, Any] = {}
    for key in (*SHARED_TASK_FIELDS, "SeededAt"):
        if hasattr(shared, key):
            value = getattr(shared, key)
            if value is not None:
                payload[key] = value
    return payload


def task_field_names(fields: Iterable[str] | None = None) -> tuple[str, ...]:
    """共享字段名白名单（供侧车拆分 / 测试断言用）。"""

    return tuple(SHARED_TASK_FIELDS) if fields is None else tuple(fields)
