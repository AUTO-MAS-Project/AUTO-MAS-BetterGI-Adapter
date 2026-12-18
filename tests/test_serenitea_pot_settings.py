"""尘歌壶「购买日期 + 商品」原生位置编码数组的适配测试。"""

import json
from uuid import uuid4

import pytest

from bettergi_adapter.tools import one_dragon
from bettergi_adapter.tools.serenitea_pot import (
    SERENITEA_PURCHASE_DAYS,
    SERENITEA_PURCHASE_GOODS,
    decode_serenitea_purchase,
    normalize_serenitea_purchase,
)


def test_days_and_goods_match_native_literal_sets():
    assert SERENITEA_PURCHASE_DAYS == (
        "每天重复",
        "星期一",
        "星期二",
        "星期三",
        "星期四",
        "星期五",
        "星期六",
        "星期日",
    )
    assert SERENITEA_PURCHASE_GOODS == (
        "布匹",
        "须臾树脂",
        "大英雄的经验",
        "流浪者的经验",
        "精锻用魔矿",
        "摩拉",
        "祝圣精华",
        "祝圣油膏",
    )


@pytest.mark.parametrize("day", SERENITEA_PURCHASE_DAYS)
def test_each_native_day_round_trips_as_first_item(day):
    raw = [day, "须臾树脂", "祝圣精华"]

    state = decode_serenitea_purchase(raw)

    assert state == {
        "schedule": day,
        "goods": ["须臾树脂", "祝圣精华"],
        "valid": True,
        "issue": None,
        "unknown": [],
    }
    assert normalize_serenitea_purchase(raw) == raw


def test_every_native_good_is_accepted_and_order_is_preserved():
    raw = ["星期三", *reversed(SERENITEA_PURCHASE_GOODS)]

    assert normalize_serenitea_purchase(raw) == raw


def test_empty_list_means_do_not_buy():
    assert decode_serenitea_purchase([])["schedule"] is None
    assert normalize_serenitea_purchase([]) == []


@pytest.mark.parametrize("day", SERENITEA_PURCHASE_DAYS)
def test_day_without_goods_is_normalized_to_do_not_buy(day):
    assert decode_serenitea_purchase([day])["valid"] is True
    assert normalize_serenitea_purchase([day]) == []


def test_legacy_goods_only_is_shown_but_not_silently_migrated_to_daily():
    raw = ["须臾树脂", "祝圣精华"]

    state = decode_serenitea_purchase(raw)

    assert state["valid"] is False
    assert state["issue"] == "missing_schedule"
    assert state["schedule"] is None
    assert state["goods"] == raw
    with pytest.raises(ValueError, match="缺少有效的购买日期"):
        normalize_serenitea_purchase(raw)


def test_explicit_day_plus_legacy_goods_round_trips():
    raw = ["星期四", "须臾树脂", "祝圣精华"]

    assert normalize_serenitea_purchase(raw) == raw


@pytest.mark.parametrize(
    ("raw", "issue"),
    [
        (None, "invalid_shape"),
        ("星期一", "invalid_shape"),
        ({"schedule": "星期一"}, "invalid_shape"),
        (["星期一", 1], "invalid_shape"),
        (["星期一", ""], "invalid_shape"),
        (["什么时候都买"], "invalid_schedule"),
        (["星期一", "不存在的商品"], "unknown_goods"),
        (["星期一", "星期二", "须臾树脂"], "unknown_goods"),
        (["星期一", "每天重复", "须臾树脂"], "unknown_goods"),
        (["星期一", "须臾树脂", "须臾树脂"], "duplicate_goods"),
    ],
)
def test_invalid_shapes_are_rejected(raw, issue):
    state = decode_serenitea_purchase(raw)

    assert state["valid"] is False
    assert state["issue"] == issue
    with pytest.raises(ValueError):
        normalize_serenitea_purchase(raw)


def test_write_settings_validates_before_persisting(tmp_path):
    root = tmp_path / "bgi"
    script_id = str(uuid4())
    user_id = str(uuid4())
    config_name = one_dragon.launch_slot_name()
    valid = ["星期三", "须臾树脂", "祝圣油膏"]

    one_dragon.write_user_one_dragon_settings(
        root,
        script_id,
        user_id,
        config_name,
        {
            "SereniteaPotTpType": "尘歌壶道具",
            "SecretTreasureObjects": valid,
        },
    )
    saved_path = one_dragon.per_owner_one_dragon_path(script_id, user_id, config_name)
    saved = json.loads(saved_path.read_text(encoding="utf-8"))

    assert saved["SereniteaPotTpType"] == "尘歌壶道具"
    assert saved["SecretTreasureObjects"] == valid
    assert (
        one_dragon.read_user_one_dragon_settings(root, script_id, user_id, config_name)[
            "SecretTreasureObjects"
        ]
        == valid
    )

    # 非法提交抛错，并且在写盘前后都不破坏上一次的有效值。
    before = saved_path.read_bytes()
    with pytest.raises(ValueError, match="缺少有效的购买日期"):
        one_dragon.write_user_one_dragon_settings(
            root,
            script_id,
            user_id,
            config_name,
            {"SecretTreasureObjects": ["须臾树脂"]},
        )
    assert saved_path.read_bytes() == before

    # 方向正确但商品为空：规范为不购买，不留下只有日期的壳。
    one_dragon.write_user_one_dragon_settings(
        root,
        script_id,
        user_id,
        config_name,
        {"SecretTreasureObjects": ["星期三"]},
    )
    assert (
        json.loads(saved_path.read_text(encoding="utf-8"))["SecretTreasureObjects"]
        == []
    )


def test_unchanged_legacy_purchase_does_not_block_other_settings(tmp_path):
    root = tmp_path / "bgi"
    script_id = str(uuid4())
    user_id = str(uuid4())
    config_name = one_dragon.launch_slot_name()
    legacy = ["须臾树脂"]
    path = one_dragon.per_owner_one_dragon_path(script_id, user_id, config_name)
    seed = one_dragon.load_seed_template()
    seed["SecretTreasureObjects"] = legacy
    seed["SereniteaPotTpType"] = "地图传送"
    one_dragon.write_file(path, seed)

    # 界面整份回传旧数组，本次只改进壶方式：旧购物清单必须原样通过。
    one_dragon.write_user_one_dragon_settings(
        root,
        script_id,
        user_id,
        config_name,
        {
            "SereniteaPotTpType": "尘歌壶道具",
            "SecretTreasureObjects": legacy,
        },
    )

    saved = one_dragon.read_file(path)
    assert saved["SereniteaPotTpType"] == "尘歌壶道具"
    assert saved["SecretTreasureObjects"] == legacy


def test_materialized_runtime_slot_preserves_purchase_day_and_goods(tmp_path):
    root = tmp_path / "bgi"
    script_id = str(uuid4())
    user_id = str(uuid4())
    valid = ["星期五", "须臾树脂", "祝圣精华"]

    one_dragon.write_user_one_dragon_settings(
        root,
        script_id,
        user_id,
        one_dragon.launch_slot_name(),
        {"SecretTreasureObjects": valid, "SereniteaPotTpType": "地图传送"},
    )

    one_dragon.write_user_one_dragon(root, script_id, user_id, [])
    slot = one_dragon.load_one_dragon(root, one_dragon.launch_slot_name())

    assert slot["SecretTreasureObjects"] == valid
    assert slot["SereniteaPotTpType"] == "地图传送"


def test_runtime_materialization_does_not_turn_legacy_goods_only_into_daily(tmp_path):
    root = tmp_path / "bgi"
    script_id = str(uuid4())
    user_id = str(uuid4())
    invalid = ["须臾树脂"]
    path = one_dragon.per_owner_one_dragon_path(
        script_id, user_id, one_dragon.launch_slot_name()
    )
    seed = one_dragon.load_seed_template()
    seed["SecretTreasureObjects"] = invalid
    one_dragon.write_file(path, seed)

    one_dragon.write_user_one_dragon(root, script_id, user_id, [])

    assert (
        one_dragon.load_one_dragon(root, one_dragon.launch_slot_name())[
            "SecretTreasureObjects"
        ]
        == invalid
    )
