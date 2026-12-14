"""注册 BetterGI 的托管、账号、维护操作和原有编辑接口。"""

from auto_mas_core import Config, ScriptAdapterPlugin, ScriptTypeDecl, TaskMode
from fastapi import APIRouter

from .api import panel_router
from .api import router as editor_router
from .config import BetterGIConfig, BetterGIUserConfig
from .manager import BetterGIExpander, execution_session_prepare
from .tools.restore_service import RESTORE_POOLS

router = APIRouter()
router.include_router(editor_router, prefix="/api/scripts", tags=["脚本管理"])
router.include_router(
    editor_router, prefix="/api/plugin/bettergi_adapter", include_in_schema=False
)
router.include_router(panel_router, prefix="/api/plugin/bettergi_adapter")


def execution_session_check(config, context):
    return None


class Plugin(ScriptAdapterPlugin):
    script_type_key = "BetterGI"
    api_router = router
    decl = ScriptTypeDecl(
        script_type=BetterGIConfig,
        user_type=BetterGIUserConfig,
        expander_class=BetterGIExpander,
        supported_modes=(
            TaskMode.AUTO_PROXY,
            TaskMode.SCRIPT_CONFIG,
            TaskMode.SCRIPT_VIEW,
        ),
        activity_game="genshin",
        execution_session_check=execution_session_check,
        execution_session_prepare=execution_session_prepare,
        restore_pools=tuple(RESTORE_POOLS),
    )

    async def pre_enable(self):
        refs = {"PlanConfig": Config.PlanConfig, "games": Config.GameConfig}
        BetterGIConfig.related_config = refs
        BetterGIUserConfig.related_config = refs
