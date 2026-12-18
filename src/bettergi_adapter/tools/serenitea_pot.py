"""BetterGI 一条龙「领取尘歌壶奖励」的洞天百宝购买配置编解码。

原生 ``OneDragonFlowConfig.SecretTreasureObjects`` 是一个按位置约定语义的
字符串数组：首项是购买日期，其后是商品；空数组表示不购买。日期只控制
是否进入洞天百宝商店，好感和宝钱的领取由 BGI 原生流程照常执行。

本模块只负责 MAS 自己保存/回显时的结构与值域，不判断今天是星期几，
也不改变原生执行行为。
"""

from typing import Any

# 与 BetterGI OneDragonFlowPage.SereniteaPotSchedule 以及
# GetDayOfWeekFromConfig 的匹配字面量保持逐字一致。落盘值不随界面语言变化。
SERENITEA_PURCHASE_DAYS: tuple[str, ...] = (
    "每天重复",
    "星期一",
    "星期二",
    "星期三",
    "星期四",
    "星期五",
    "星期六",
    "星期日",
)

# 与 BGI GoToSereniteaPotTask 的 switch (potBuyItem) 分支保持逐字一致。
SERENITEA_PURCHASE_GOODS: tuple[str, ...] = (
    "布匹",
    "须臾树脂",
    "大英雄的经验",
    "流浪者的经验",
    "精锻用魔矿",
    "摩拉",
    "祝圣精华",
    "祝圣油膏",
)

_DAY_SET = frozenset(SERENITEA_PURCHASE_DAYS)
_GOOD_SET = frozenset(SERENITEA_PURCHASE_GOODS)


def decode_serenitea_purchase(raw: Any) -> dict[str, Any]:
    """把原生数组拆成前端可显示的日期、商品及问题标记。

    只做解码，不修改输入，也不替用户补日期。``valid`` 表示该数组是否能原样
    交给原生任务产生预期购买行为；``issue`` 供调用方/界面给出可读提示：

    - ``None``：空数组或合法数组；
    - ``invalid_shape``：不是数组，或包含非字符串/空字符串；
    - ``missing_schedule``：旧 MAS 多选留下的「仅商品」数组，首项不是日期；
    - ``invalid_schedule``：首项既不是合法日期也不是已知商品；
    - ``unknown_goods``：日期后的项含原生不认识的商品或额外日期标记；
    - ``duplicate_goods``：同一商品重复出现。

    空日期槽、或日期后没有商品，会由 :func:`normalize_serenitea_purchase`
    规范为 ``[]``；它们不算非法输入，但不应生成新的「只有日期的空壳」。
    """

    if not isinstance(raw, list):
        return {
            "schedule": None,
            "goods": [],
            "valid": False,
            "issue": "invalid_shape",
            "unknown": [],
        }
    if not raw:
        return {
            "schedule": None,
            "goods": [],
            "valid": True,
            "issue": None,
            "unknown": [],
        }
    if any(not isinstance(item, str) or not item for item in raw):
        return {
            "schedule": None,
            "goods": [],
            "valid": False,
            "issue": "invalid_shape",
            "unknown": [],
        }

    first = raw[0]
    if first not in _DAY_SET:
        if first in _GOOD_SET:
            # 旧 MAS 把 daily 与商品混成多选：取消 daily 后只剩余商品。原生看
            # 首项不是日期会把它当未配置购买，不能静默替用户改成每天消费。
            goods = [item for item in raw if item in _GOOD_SET]
            return {
                "schedule": None,
                "goods": list(dict.fromkeys(goods)),
                "valid": False,
                "issue": "missing_schedule",
                "unknown": [],
            }
        return {
            "schedule": None,
            "goods": [],
            "valid": False,
            "issue": "invalid_schedule",
            "unknown": [],
        }

    goods = raw[1:]
    unknown = [item for item in goods if item not in _GOOD_SET]
    known_goods = [item for item in goods if item in _GOOD_SET]
    if unknown:
        return {
            "schedule": first,
            "goods": known_goods,
            "valid": False,
            "issue": "unknown_goods",
            "unknown": list(dict.fromkeys(unknown)),
        }
    if len(set(known_goods)) != len(known_goods):
        return {
            "schedule": first,
            "goods": list(dict.fromkeys(known_goods)),
            "valid": False,
            "issue": "duplicate_goods",
            "unknown": [],
        }
    return {
        "schedule": first,
        "goods": known_goods,
        "valid": True,
        "issue": None,
        "unknown": [],
    }


def _error_message(state: dict[str, Any]) -> str:
    issue = state["issue"]
    if issue == "invalid_shape":
        return "尘歌壶购买配置必须是字符串数组。"
    if issue == "missing_schedule":
        return (
            "尘歌壶购买配置缺少有效的购买日期：首项必须是「每天重复」或"
            "「星期一」至「星期日」。请选择购买日期后再保存。"
        )
    if issue == "invalid_schedule":
        return (
            "尘歌壶购买配置首项不是有效的购买日期：必须是「每天重复」或"
            "「星期一」至「星期日」。"
        )
    if issue == "unknown_goods":
        return (
            "尘歌壶购买配置包含 BetterGI 未识别的商品："
            + "、".join(state["unknown"])
            + "。请移除后重试。"
        )
    if issue == "duplicate_goods":
        return (
            "尘歌壶购买配置包含重复商品："
            + "、".join(state["goods"])
            + "。请移除重复项后重试。"
        )
    return "尘歌壶购买配置无效。"


def normalize_serenitea_purchase(raw: Any) -> list[str]:
    """校验并返回可写入 native config 的规范数组。

    - 空数组返回 ``[]``；
    - 合法 ``[日期, ...商品]`` 返回同序数组；
    - 合法日期但没有商品时返回 ``[]``，避免原生在匹配日空进商店；
    - 其余情况抛 ``ValueError``，保存路径据此拒绝写入。

    这里刻意不自动给旧「仅商品」数组补 ``每天重复``：那只会在用户没有
    明确知情的情况下把不购买的配置变成持续消费。
    """

    state = decode_serenitea_purchase(raw)
    if not state["valid"]:
        raise ValueError(_error_message(state))
    if not state["goods"]:
        return []
    return [state["schedule"], *state["goods"]]
