"""培养计划刷取设置：类型规整、owner 隔离、物化快照与 Plan 往返。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

import pytest

from bettergi_adapter.tools import one_dragon, one_dragon_plan

SCRIPT_ID = str(uuid.uuid4())
USER_A = str(uuid.uuid4())
USER_B = str(uuid.uuid4())
CONFIG_REL = Path("User") / "config.json"

ADAPTED_DEFAULTS = {
    "trainingGuideCalculateRunsEnabled": True,
    "trainingGuideRunPreference": 0,
    "trainingGuideCraftingBonusReservePercent": 7,
    "trainingGuideRewardRecognitionEnabled": True,
    "trainingGuideRewardFailureBudgetEnabled": False,
    "trainingGuideLowARAdaptationEnabled": False,
    "trainingGuideDiagnosticsEnabled": False,
}
FALLBACK_KEYS = (
    "trainingGuideFallbackDomainName",
    "trainingGuideFallbackSundaySelectedValue",
)


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _bgi_config(root: Path) -> Any:
    return _read_json(root / CONFIG_REL)


def _root(tmp_path: Path) -> Path:
    root = tmp_path / "bgi"
    (root / "User").mkdir(parents=True, exist_ok=True)
    return root


def test_missing_config_reads_native_defaults_with_canonical_types() -> None:
    data = one_dragon.read_global_domain_settings(_root(Path.cwd() / "absent-root"))

    for key, expected in ADAPTED_DEFAULTS.items():
        assert data[key] == expected
        assert type(data[key]) is type(expected)
    # 原生 fallback 不是专项可编辑字段，不进入右栏读取结果。
    assert not any(key in data for key in FALLBACK_KEYS)


def test_read_coerces_dirty_native_values_like_native_setters(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _write_json(
        root / CONFIG_REL,
        {
            "autoDomainConfig": {
                "trainingGuideCalculateRunsEnabled": "false",
                "trainingGuideRunPreference": "1",
                "trainingGuideCraftingBonusReservePercent": "25",
                "trainingGuideRewardRecognitionEnabled": "0",
                "trainingGuideRewardFailureBudgetEnabled": "true",
                "trainingGuideLowARAdaptationEnabled": 1,
                "trainingGuideDiagnosticsEnabled": None,
                "trainingGuideFallbackDomainName": "原生旧备选",
                "unknownNativeField": {"keep": True},
            }
        },
    )

    data = one_dragon.read_global_domain_settings(root)

    assert data["trainingGuideCalculateRunsEnabled"] is False
    assert data["trainingGuideRunPreference"] == 1
    assert type(data["trainingGuideRunPreference"]) is int
    assert data["trainingGuideCraftingBonusReservePercent"] == 20
    assert data["trainingGuideRewardRecognitionEnabled"] is False
    assert data["trainingGuideRewardFailureBudgetEnabled"] is True
    assert data["trainingGuideLowARAdaptationEnabled"] is True
    assert data["trainingGuideDiagnosticsEnabled"] is False
    assert not any(key in data for key in FALLBACK_KEYS)


@pytest.mark.parametrize(
    ("key", "raw", "expected"),
    [
        ("trainingGuideRunPreference", "1", 1),
        ("trainingGuideRunPreference", 2, 0),
        ("trainingGuideRunPreference", -1, 0),
        ("trainingGuideRunPreference", True, 0),
        ("trainingGuideRunPreference", "bad", 0),
        ("trainingGuideCraftingBonusReservePercent", "20", 20),
        ("trainingGuideCraftingBonusReservePercent", 25, 20),
        ("trainingGuideCraftingBonusReservePercent", -1, 0),
        ("trainingGuideCraftingBonusReservePercent", "bad", 7),
        ("trainingGuideCraftingBonusReservePercent", False, 7),
        ("trainingGuideCalculateRunsEnabled", "false", False),
        ("trainingGuideCalculateRunsEnabled", "true", True),
        ("trainingGuideCalculateRunsEnabled", 0, False),
        ("trainingGuideCalculateRunsEnabled", "bad", True),
        ("trainingGuideDiagnosticsEnabled", "bad", False),
    ],
)
def test_training_guide_normalization(key: str, raw: Any, expected: Any) -> None:
    normalized = one_dragon.normalize_global_domain_settings({key: raw})
    assert normalized[key] == expected
    assert type(normalized[key]) is type(expected)


def test_normalize_filters_unknown_and_never_accepts_native_fallback() -> None:
    raw = {
        **ADAPTED_DEFAULTS,
        "trainingGuideRunPreference": "1",
        "trainingGuideRewardRecognitionEnabled": "false",
        FALLBACK_KEYS[0]: "某手动秘境",
        FALLBACK_KEYS[1]: "2",
        "notAWhitelistedKey": "drop me",
    }

    normalized = one_dragon.normalize_global_domain_settings(raw)

    assert set(normalized) == set(ADAPTED_DEFAULTS)
    assert normalized["trainingGuideRunPreference"] == 1
    assert type(normalized["trainingGuideRunPreference"]) is int
    assert normalized["trainingGuideRewardRecognitionEnabled"] is False
    assert all(key not in normalized for key in FALLBACK_KEYS)


def test_global_write_keeps_unknown_and_fallback_values_until_explicit_neutralize(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    original = {
        "autoDomainConfig": {
            "reviveRetryCount": 3,
            "trainingGuideRunPreference": 0,
            "trainingGuideFallbackDomainName": "原生备选",
            "trainingGuideFallbackSundaySelectedValue": "2",
        },
        "otherSection": {"untouched": True},
    }
    _write_json(root / CONFIG_REL, original)
    settings = {
        **ADAPTED_DEFAULTS,
        "trainingGuideRunPreference": "1",
        "trainingGuideCraftingBonusReservePercent": "18",
        "trainingGuideRewardRecognitionEnabled": "false",
        "trainingGuideRewardFailureBudgetEnabled": "true",
        "trainingGuideLowARAdaptationEnabled": "1",
        "trainingGuideDiagnosticsEnabled": "true",
        FALLBACK_KEYS[0]: "试图写入的备选",
        FALLBACK_KEYS[1]: "3",
    }

    assert one_dragon.write_global_domain_settings(root, settings) is True
    saved = _bgi_config(root)
    segment = saved["autoDomainConfig"]

    assert segment["reviveRetryCount"] == 3
    assert segment["trainingGuideRunPreference"] == 1
    assert type(segment["trainingGuideRunPreference"]) is int
    assert segment["trainingGuideCraftingBonusReservePercent"] == 18
    assert type(segment["trainingGuideCraftingBonusReservePercent"]) is int
    assert segment["trainingGuideCalculateRunsEnabled"] is True
    assert segment["trainingGuideRewardRecognitionEnabled"] is False
    assert segment["trainingGuideRewardFailureBudgetEnabled"] is True
    assert segment["trainingGuideLowARAdaptationEnabled"] is True
    assert segment["trainingGuideDiagnosticsEnabled"] is True
    # 普通写不触碰 fallback；它们由 MAS 运行期的中性化路径单独清空并还原。
    assert segment["trainingGuideFallbackDomainName"] == "原生备选"
    assert segment["trainingGuideFallbackSundaySelectedValue"] == "2"
    assert saved["otherSection"] == {"untouched": True}
    assert one_dragon.write_global_domain_settings(root, settings) is False


def test_owner_copies_are_typed_and_isolated_between_accounts_and_shared(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    _write_json(
        root / CONFIG_REL,
        {"autoDomainConfig": {**ADAPTED_DEFAULTS, "trainingGuideRunPreference": 0}},
    )

    one_dragon.write_user_global_domain_settings(
        SCRIPT_ID,
        USER_A,
        {
            "trainingGuideRunPreference": "1",
            "trainingGuideCraftingBonusReservePercent": "7",
            "trainingGuideCalculateRunsEnabled": False,
            "trainingGuideFallbackDomainName": "不应进入副本",
        },
        owner=USER_A,
    )
    one_dragon.write_user_global_domain_settings(
        SCRIPT_ID,
        USER_B,
        {
            "trainingGuideRunPreference": 0,
            "trainingGuideCraftingBonusReservePercent": 12,
        },
        owner="Default",
    )

    path_a = one_dragon.per_owner_global_domain_path(SCRIPT_ID, USER_A)
    path_b = one_dragon.per_owner_global_domain_path(SCRIPT_ID, USER_B)
    path_shared = one_dragon.per_owner_global_domain_path(SCRIPT_ID, "Default")
    copy_a = _read_json(path_a)
    copy_shared = _read_json(path_shared)
    assert not path_b.exists()

    assert copy_a["trainingGuideRunPreference"] == 1
    assert type(copy_a["trainingGuideRunPreference"]) is int
    assert copy_a["trainingGuideCraftingBonusReservePercent"] == 7
    assert copy_a["trainingGuideCalculateRunsEnabled"] is False
    assert FALLBACK_KEYS[0] not in copy_a
    assert copy_shared["trainingGuideCraftingBonusReservePercent"] == 12
    assert type(copy_shared["trainingGuideCraftingBonusReservePercent"]) is int

    read_a = one_dragon.read_user_global_domain_settings(
        root, SCRIPT_ID, USER_A, owner=USER_A
    )
    read_b = one_dragon.read_user_global_domain_settings(
        root, SCRIPT_ID, USER_B, owner=USER_B
    )
    read_shared_by_a = one_dragon.read_user_global_domain_settings(
        root, SCRIPT_ID, USER_A, owner="Default"
    )
    read_shared_by_b = one_dragon.read_user_global_domain_settings(
        root, SCRIPT_ID, USER_B, owner="Default"
    )
    assert read_a["trainingGuideRunPreference"] == 1
    assert read_a["trainingGuideCalculateRunsEnabled"] is False
    assert read_b["trainingGuideRunPreference"] == 0
    assert read_b["trainingGuideCraftingBonusReservePercent"] == 7
    assert read_shared_by_a["trainingGuideCraftingBonusReservePercent"] == 12
    assert read_shared_by_b == read_shared_by_a
    # 写副本从不触碰原生全局配置。
    assert _bgi_config(root)["autoDomainConfig"]["trainingGuideRunPreference"] == 0


def test_materialize_neutralizes_fallback_even_without_owner_copy_and_restores(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    original = {
        "autoDomainConfig": {
            "reviveRetryCount": 3,
            "trainingGuideCalculateRunsEnabled": True,
            "trainingGuideRunPreference": 0,
            "trainingGuideCraftingBonusReservePercent": 7,
            "trainingGuideFallbackDomainName": "原生旧备选",
            "trainingGuideFallbackSundaySelectedValue": "2",
        },
        "otherSection": {"keep": [1, 2, 3]},
    }
    _write_json(root / CONFIG_REL, original)
    one_dragon.write_user_global_domain_settings(
        SCRIPT_ID,
        USER_A,
        {
            "trainingGuideCalculateRunsEnabled": True,
            "trainingGuideRunPreference": 1,
            "trainingGuideCraftingBonusReservePercent": 7,
            "trainingGuideRewardRecognitionEnabled": False,
            "trainingGuideRewardFailureBudgetEnabled": True,
            "trainingGuideLowARAdaptationEnabled": True,
            "trainingGuideDiagnosticsEnabled": True,
        },
        owner=USER_A,
    )

    # 无 owner 副本的账号也应屏蔽原生旧 fallback，不能等首次保存才隔离。
    snapshot = one_dragon.snapshot_global_battle_config(root)
    assert (
        one_dragon.apply_user_global_domain_settings(
            root, SCRIPT_ID, USER_B, owner=USER_B
        )
        is True
    )
    live = _bgi_config(root)["autoDomainConfig"]
    assert live["trainingGuideFallbackDomainName"] == ""
    assert live["trainingGuideFallbackSundaySelectedValue"] == ""
    assert live["trainingGuideRunPreference"] == 0
    one_dragon.restore_global_battle_config(root, snapshot)
    assert _bgi_config(root) == original

    # 有 owner 副本：物化七个适配字段，保留同段未知字段，fallback 仍清空。
    snapshot = one_dragon.snapshot_global_battle_config(root)
    assert (
        one_dragon.apply_user_global_domain_settings(
            root, SCRIPT_ID, USER_A, owner=USER_A
        )
        is True
    )
    live_full = _bgi_config(root)
    segment = live_full["autoDomainConfig"]
    assert segment["reviveRetryCount"] == 3
    assert segment["trainingGuideRunPreference"] == 1
    assert type(segment["trainingGuideRunPreference"]) is int
    assert segment["trainingGuideCraftingBonusReservePercent"] == 7
    assert type(segment["trainingGuideCraftingBonusReservePercent"]) is int
    assert segment["trainingGuideRewardRecognitionEnabled"] is False
    assert segment["trainingGuideRewardFailureBudgetEnabled"] is True
    assert segment["trainingGuideLowARAdaptationEnabled"] is True
    assert segment["trainingGuideDiagnosticsEnabled"] is True
    assert segment["trainingGuideFallbackDomainName"] == ""
    assert segment["trainingGuideFallbackSundaySelectedValue"] == ""
    assert live_full["otherSection"] == original["otherSection"]
    one_dragon.restore_global_battle_config(root, snapshot)
    assert _bgi_config(root) == original


def test_materialize_does_not_create_missing_fallback_or_leave_changes_on_restore(
    tmp_path: Path,
) -> None:
    root = _root(tmp_path)
    original = {
        "autoDomainConfig": {"trainingGuideRunPreference": 0},
        "otherSection": {"untouched": True},
    }
    _write_json(root / CONFIG_REL, original)
    snapshot = one_dragon.snapshot_global_battle_config(root)

    assert (
        one_dragon.write_global_domain_settings(
            root, {}, neutralize_training_guide_fallback=True
        )
        is False
    )
    assert _bgi_config(root) == original

    assert (
        one_dragon.write_global_domain_settings(
            root,
            {"trainingGuideRunPreference": 1},
            neutralize_training_guide_fallback=True,
        )
        is True
    )
    segment = _bgi_config(root)["autoDomainConfig"]
    assert segment["trainingGuideRunPreference"] == 1
    assert all(key not in segment for key in FALLBACK_KEYS)
    one_dragon.restore_global_battle_config(root, snapshot)
    assert _bgi_config(root) == original


def _plan_for(settings: dict[str, Any], group: str = "自动秘境") -> str:
    normalized = one_dragon.normalize_global_domain_settings(settings)
    return one_dragon_plan.merge_rightbar_into_plan("", group, normalized)


def test_plan_mapping_covers_seven_fields_and_excludes_native_fallback() -> None:
    mapping = one_dragon_plan.RIGHTBAR_TO_PLAN["自动秘境"]
    allowed = one_dragon_plan.BUILTIN_STEP_SETTING_KEYS["自动秘境"]
    for key in ADAPTED_DEFAULTS:
        assert key in mapping
        assert key in allowed
    for key in FALLBACK_KEYS:
        assert key not in mapping
        assert key not in allowed

    plan_json = _plan_for(
        {
            **ADAPTED_DEFAULTS,
            "trainingGuideCalculateRunsEnabled": False,
            "trainingGuideRunPreference": 1,
            "trainingGuideCraftingBonusReservePercent": 20,
            "trainingGuideRewardRecognitionEnabled": False,
            "trainingGuideRewardFailureBudgetEnabled": True,
            "trainingGuideLowARAdaptationEnabled": True,
            "trainingGuideDiagnosticsEnabled": True,
            FALLBACK_KEYS[0]: "不应写入 Plan",
            FALLBACK_KEYS[1]: "2",
        }
    )
    steps = one_dragon_plan.parse_one_dragon_plan(plan_json)
    settings = steps[0]["settings"]

    assert set(settings) == set(ADAPTED_DEFAULTS)
    assert settings["trainingGuideCalculateRunsEnabled"] is False
    assert settings["trainingGuideRunPreference"] == 1
    assert type(settings["trainingGuideRunPreference"]) is int
    assert settings["trainingGuideCraftingBonusReservePercent"] == 20
    assert settings["trainingGuideRewardRecognitionEnabled"] is False
    assert settings["trainingGuideRewardFailureBudgetEnabled"] is True
    assert settings["trainingGuideLowARAdaptationEnabled"] is True
    assert settings["trainingGuideDiagnosticsEnabled"] is True
    assert all(key not in settings for key in FALLBACK_KEYS)

    roundtrip = _plan_for(
        {"trainingGuideRunPreference": 1, "trainingGuideCraftingBonusReservePercent": 7}
    )
    steps = one_dragon_plan.parse_one_dragon_plan(roundtrip)
    readback = one_dragon_plan.extract_rightbar_from_plan(roundtrip, "自动秘境")
    assert readback["trainingGuideRunPreference"] == 1
    assert readback["trainingGuideCraftingBonusReservePercent"] == 7
    assert steps[0]["settings"]["trainingGuideRunPreference"] == 1


def test_plan_merges_multiple_auto_domain_instances_independently() -> None:
    plan = one_dragon_plan.merge_rightbar_into_plan(
        "",
        "自动秘境",
        {
            "DomainName": "根据提升指南选择秘境",
            **one_dragon.normalize_global_domain_settings(
                {
                    "trainingGuideCalculateRunsEnabled": True,
                    "trainingGuideRunPreference": 1,
                    "trainingGuideCraftingBonusReservePercent": 7,
                    "trainingGuideRewardRecognitionEnabled": True,
                }
            ),
        },
    )
    plan = one_dragon_plan.merge_rightbar_into_plan(
        plan,
        "自动秘境-备选",
        {
            "DomainName": "逆悬的冰河",
            "WeeklyDomainEnabled": False,
            **one_dragon.normalize_global_domain_settings(
                {
                    "trainingGuideCalculateRunsEnabled": False,
                    "trainingGuideRunPreference": 0,
                    "trainingGuideCraftingBonusReservePercent": 15,
                    "trainingGuideRewardRecognitionEnabled": False,
                }
            ),
        },
    )
    steps = one_dragon_plan.parse_one_dragon_plan(plan)
    by_name = {step["name"]: step["settings"] for step in steps}
    assert set(by_name) == {"自动秘境", "自动秘境-备选"}
    assert by_name["自动秘境"]["trainingGuideRunPreference"] == 1
    assert by_name["自动秘境"]["trainingGuideCalculateRunsEnabled"] is True
    assert by_name["自动秘境-备选"]["trainingGuideRunPreference"] == 0
    assert by_name["自动秘境-备选"]["trainingGuideCalculateRunsEnabled"] is False
    assert by_name["自动秘境-备选"]["trainingGuideCraftingBonusReservePercent"] == 15
    assert by_name["自动秘境-备选"]["domainName"] == "逆悬的冰河"
    assert by_name["自动秘境-备选"]["weeklyDomainEnabled"] is False


def test_false_and_zero_are_preserved_in_plan_and_native_settings_mapping() -> None:
    settings = {
        "trainingGuideCalculateRunsEnabled": True,
        "trainingGuideRunPreference": 0,
        "trainingGuideCraftingBonusReservePercent": 0,
        "trainingGuideRewardRecognitionEnabled": False,
        "trainingGuideRewardFailureBudgetEnabled": False,
        "trainingGuideLowARAdaptationEnabled": False,
        "trainingGuideDiagnosticsEnabled": False,
    }
    plan = _plan_for(settings)
    step = one_dragon_plan.parse_one_dragon_plan(plan)[0]
    assert step["settings"] == settings

    native = one_dragon_plan.plan_steps_to_native_settings([step])["自动秘境"]
    for key, value in settings.items():
        assert key in native
        assert native[key] == value
        assert type(native[key]) is type(value)
