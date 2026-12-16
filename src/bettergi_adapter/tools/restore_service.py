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

"""BetterGI 配置恢复服务：MAS 配置池 / BetterGI 原生配置池（声明式池）。

池声明只提供**专项知识**（归档什么 + 放哪里 + 恢复语义 + 定制预览），
``list`` / ``snapshot`` / ``read_file`` / ``files`` 兜底全部由基座
（``app.utils.common.config.restore``）从 ``files`` + ``backup_root`` 声明派生。
备份文件级原语见同目录 ``backup_archive``。

mas 池 = 「MAS 为该账号维护的全部配置」：owner 副本目录
（OneDragon / ScriptGroup / GlobalDomain / GlobalStygian，前端端点直接读写）+
页面字段侧车（任务字段 + Task.OneDragonConfigName + Switch.Resource）。

来源三态（``mas_base="tri_state"``）：

- owner 随 ``info.mode`` 切换：shared=托管共享 ``Default`` 目录、independent=账号目录、
  native=无 MAS 配置（池为空、恢复报可读错误）；
- 归档时把当次来源写入备份（``_mas_base``），列表展示来源标签；
- 恢复时若备份来源 ≠ 当前来源，基座先把 ``info.mode`` 写回备份时点再执行，
  于是专项按「当前 base」解析 owner 自然落到备份来源的目录；
- 侧车按来源拆分回填：共享字段回 ``script.Shared``、账号字段回 ``UserData``。

native 池 = BetterGI 全局主配置 ``{RootPath}/User/config.json`` +
BGI 一条龙实配（``User/OneDragon/*.json``），按物理安装根指纹分桶。
"""

import uuid
from pathlib import Path

from auto_mas_core.host.utils import (
    BASE_NATIVE,
    get_logger,
)
from auto_mas_core.host.utils_common_config import restore as _utils_config_restore

from . import config_source
from .backup_archive import (
    OVERLAY_SIDECAR_NAME,
    _collect_mas_files,
    build_mas_preview,
    build_native_preview,
    collect_native_files,
    get_mas_backup_dir,
    mas_backup_root,
    native_backup_root,
    overlay_sidecar_content,
    read_overlay_sidecar,
    read_overlay_values,
    restore_mas_backup,
    restore_native_backup,
    split_overlay,
)

logger = get_logger("BetterGI 配置恢复")


def _user(ctx: _utils_config_restore.RestoreContext):
    """目标账号配置节点。"""

    return ctx.script_config.users[uuid.UUID(ctx.user_id)]


def _user_guard(ctx: _utils_config_restore.RestoreContext) -> None:
    """恢复守卫：目标账号必须存在，避免把配置恢复进孤儿目录。"""

    try:
        _user(ctx)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("BetterGI 账号不存在，请刷新后重试") from error


async def _set_base(ctx: _utils_config_restore.RestoreContext, base: str) -> None:
    """跨来源恢复前把 ``info.mode`` 写回备份时点（tri_state 必须）。

    写回后 ``_mas_owner`` 解析出的就是备份来源的目录；失败由基座回滚来源切换。
    """

    user = _user(ctx)
    await user.update(type(user).model_validate({"info": {"mode": base}}))


async def _current_base(ctx: _utils_config_restore.RestoreContext):
    """读当前配置来源；账号不存在/字段异常返回 ``None``（降级为不标注、不切换）。"""

    try:
        return config_source.config_base(_user(ctx))
    except (ValueError, KeyError, TypeError):
        return None


def _mas_owner(ctx: _utils_config_restore.RestoreContext) -> str | None:
    """当前账号的配置存储 owner；原生来源或账号不存在返回 ``None``。

    shared=``Default``、independent=该账号 UUID，与
    :mod:`bettergi_adapter.tools.config_source` 的 owner 规则同源。
    """

    try:
        base = config_source.config_base(_user(ctx))
    except (ValueError, KeyError, TypeError):
        return None
    if base == BASE_NATIVE:
        return None
    return config_source.config_owner(ctx.script_config, _user(ctx))


def _root_path(ctx: _utils_config_restore.RestoreContext) -> Path | None:
    """BetterGI 安装根目录；未配置脚本路径返回 ``None``。"""

    raw = str(ctx.script_config.Info.RootPath or "").strip()
    return Path(raw) if raw else None


# ══════════════════ mas 池（声明式 + 定制预览/恢复） ══════════════════


async def _mas_files(
    ctx: _utils_config_restore.RestoreContext,
) -> dict[str, Path | str] | None:
    """归档内容 = owner 副本文件集 + 页面字段侧车（内存 JSON）。

    ``shared`` 账号的任务字段取托管 ``Shared``、副本取 ``Default`` 目录；
    其余账号取自身 ``OneDragon`` 与账号目录。
    """

    owner = _mas_owner(ctx)
    if owner is None:
        return None
    user = _user(ctx)
    shared = ctx.script_config.Shared if config_source.is_shared(user) else None
    files: dict[str, Path | str] = dict(_collect_mas_files(ctx.script_id, owner))
    overlay = read_overlay_values(user, shared)
    if overlay:
        files[OVERLAY_SIDECAR_NAME] = overlay_sidecar_content(overlay)
    return files or None


async def _mas_root(ctx: _utils_config_restore.RestoreContext) -> Path:
    return mas_backup_root(ctx.script_id, ctx.user_id)


async def _preview_mas(ctx: _utils_config_restore.RestoreContext, ts: str) -> dict:
    backup_dir = get_mas_backup_dir(ctx.script_id, ctx.user_id, ts)
    if backup_dir is None:
        raise ValueError(f"备份不存在: {ts}")
    overlay = read_overlay_sidecar(backup_dir)
    return build_mas_preview(backup_dir, overlay)


async def _restore_mas(ctx: _utils_config_restore.RestoreContext, ts: str) -> None:
    _user_guard(ctx)
    owner = _mas_owner(ctx)
    if owner is None:
        raise ValueError("原生来源账号不使用 MAS 配置，无可恢复内容")
    script = ctx.script_config
    user = _user(ctx)
    shared = script.Shared if owner == config_source.DEFAULT_OWNER else None
    restored_overlay = restore_mas_backup(
        ctx.script_id,
        ctx.user_id,
        ts,
        overlay=read_overlay_values(user, shared),
        owner=owner,
    )
    if not restored_overlay:
        return
    shared_payload, account_payload = split_overlay(restored_overlay)
    shared_fields = shared_payload.get("Shared") or {}
    if shared_fields:
        # 共享来源 → 托管 Shared；独立来源 → 该账号 OneDragon（旧备份的字段归属）
        if owner == config_source.DEFAULT_OWNER:
            await script.update(
                type(script).model_validate({"Shared": shared_fields}),
                check_visibility=False,
            )
        else:
            await user.update(
                type(user).model_validate({"OneDragon": shared_fields}),
                check_visibility=False,
            )
    if account_payload:
        # account_payload 已由 split_overlay 按段分组（Switch / Task / OneDragon），
        # 直接按组回填即可；再调 group_overlay 会把组名当成扁平键（Switch → OneDragon.Switch）。
        await user.update(
            type(user).model_validate(account_payload),
            check_visibility=False,
        )


# ══════════════════ native 池（声明式 + 定制预览/恢复） ══════════════════


async def _native_files(
    ctx: _utils_config_restore.RestoreContext,
) -> dict[str, Path] | None:
    """归档内容 = BetterGI 全局主配置（缺失项跳过）。"""

    root_path = _root_path(ctx)
    if root_path is None:
        return None
    return collect_native_files(root_path) or None


async def _native_root(ctx: _utils_config_restore.RestoreContext) -> Path | None:
    root_path = _root_path(ctx)
    if root_path is None:
        return None
    return native_backup_root(root_path)


async def _preview_native(ctx: _utils_config_restore.RestoreContext, ts: str) -> dict:
    root_path = _root_path(ctx)
    if root_path is None:
        return {"sections": []}
    return build_native_preview(root_path, ts)


async def _restore_native(ctx: _utils_config_restore.RestoreContext, ts: str) -> None:
    root_path = _root_path(ctx)
    if root_path is None:
        raise ValueError("请先设置 BetterGI 脚本路径")
    restore_native_backup(root_path, ts)


RESTORE_POOLS = [
    _utils_config_restore.ConfigRestorePool(
        key="mas",
        kind="user",
        editor_scope="user",
        mas_base="tri_state",
        set_base=_set_base,
        current_base=_current_base,
        files=_mas_files,
        backup_root=_mas_root,
        preview=_preview_mas,
        restore=_restore_mas,
    ),
    _utils_config_restore.ConfigRestorePool(
        key="native",
        kind="script",
        editor_scope="user",
        files=_native_files,
        backup_root=_native_root,
        preview=_preview_native,
        restore=_restore_native,
    ),
]
