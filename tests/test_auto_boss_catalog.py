"""自动首领讨伐的首领目录：以 BGI 路径资产文件名为准，资产缺失时回落内置清单。

BetterGI 的分组字典（AutoBossData.CountryToBosses）是 C# 硬编码，磁盘上没有名录；
但每个可讨伐首领都带一份路径资产 ``GameTask/AutoBoss/Assets/Pathing/{首领}前往.json``，
其文件名前缀就是配置里要写的 AutoBossName，因此这里以该目录为权威来源。
"""

from pathlib import Path

from bettergi_adapter.tools import one_dragon

PATHING_REL = Path("GameTask") / "AutoBoss" / "Assets" / "Pathing"


def _assets(root: Path, *file_names: str) -> Path:
    """在临时 BetterGI 根目录里造一份路径资产目录。"""
    pathing = root / PATHING_REL
    pathing.mkdir(parents=True, exist_ok=True)
    for file_name in file_names:
        (pathing / file_name).write_text("{}", encoding="utf-8")
    return pathing


def _builtin_names() -> list[str]:
    """内置清单（地区 → 首领）按声明顺序展开。"""
    return [name for names in one_dragon._AUTO_BOSS_REGIONS.values() for name in names]


def test_scan_groups_by_region_in_declaration_order(tmp_path):
    pathing = _assets(
        tmp_path,
        "急冻树前往.json",
        "重拳出击鸭战斗后快速前往.json",
        "游雪的护刃前往.json",
    )

    source, items = one_dragon.scan_auto_boss_catalog(tmp_path)

    assert source == str(pathing)
    # 顺序跟地区声明顺序（蒙德 → 挪德卡莱 → 至冬），不是文件名字典序
    assert [(item["name"], item["region"]) for item in items] == [
        ("急冻树", "蒙德"),
        ("重拳出击鸭", "挪德卡莱"),
        ("游雪的护刃", "至冬"),
    ]


def test_scan_merges_variants_and_lists_unknown_bosses(tmp_path):
    _assets(
        tmp_path,
        "蕴光月守宫强制传送.json",
        "蕴光月守宫键鼠前往.json",
        "某新首领前往.json",
        "另一新首领.json",  # 后缀不认识，猜不出首领名
    )

    _source, items = one_dragon.scan_auto_boss_catalog(tmp_path)
    names = [item["name"] for item in items]
    regions = {item["name"]: item["region"] for item in items}

    # 同一首领的多套走法只列一次
    assert names.count("蕴光月守宫") == 1
    assert regions["蕴光月守宫"] == "挪德卡莱"
    # 未收录的新首领照样列出（BGI 升级后无需改代码）
    assert regions["某新首领"] == one_dragon._AUTO_BOSS_UNGROUPED_REGION
    # 后缀不认识时宁可漏列，也不造出 BGI 认不得的名字
    assert "另一新首领" not in names


def test_scan_falls_back_to_builtin_list_without_assets(tmp_path):
    for root in (tmp_path, tmp_path / "empty"):
        root.mkdir(exist_ok=True)
        source, items = one_dragon.scan_auto_boss_catalog(root)

        assert source == ""
        assert [item["name"] for item in items] == _builtin_names()
        assert all(item["region"] for item in items)


def test_scan_falls_back_when_every_asset_suffix_is_unknown(tmp_path):
    # 目录在、但一个名字都认不出来：回落内置清单，否则「选择首领」会整块空掉
    _assets(tmp_path, "另一新首领.json")

    source, items = one_dragon.scan_auto_boss_catalog(tmp_path)

    assert source == ""
    assert [item["name"] for item in items] == _builtin_names()


def test_scan_falls_back_to_builtin_list_without_root():
    source, items = one_dragon.scan_auto_boss_catalog(None)

    assert source == ""
    assert [item["name"] for item in items] == _builtin_names()
    assert all(item["region"] for item in items)


def test_read_auto_boss_catalog_falls_back_when_root_unset(monkeypatch):
    from types import SimpleNamespace

    from bettergi_adapter import api_service

    script_config = SimpleNamespace(Info=SimpleNamespace(RootPath=None))
    monkeypatch.setattr(
        api_service, "_bettergi_script_config", lambda _sid: script_config
    )

    source, items = api_service.read_auto_boss_catalog("script-id")

    assert source == ""
    assert [item["name"] for item in items] == _builtin_names()
