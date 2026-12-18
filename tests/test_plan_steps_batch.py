"""一条龙 Plan 步骤启用状态的批量写入。

评审关注点：批量启停曾逐条请求、后端逐条提交 Plan —— 中途失败会留下
「界面已整体回滚、磁盘上一半已生效」。这里锁住"整批一次写入"的契约。
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from bettergi_adapter import api_service
from bettergi_adapter.tools import one_dragon_plan


class _FakeConfig:
    """替身：记录 update 调用次数，Plan 由 monkeypatch 的解析/序列化处理。"""

    OneDragon = SimpleNamespace(Plan="")

    def __init__(self) -> None:
        self.updates: list[dict] = []

    @classmethod
    def model_validate(cls, data: dict) -> dict:
        return data

    async def update(self, payload: dict, *, check_visibility: bool = True) -> None:
        self.updates.append(payload)


@pytest.fixture()
def fake_plan(monkeypatch):
    config = _FakeConfig()
    existing = [
        {
            "uid": "a1",
            "kind": "builtin",
            "name": "自动秘境",
            "enabled": True,
            "settings": {},
        },
        {
            "uid": "a2",
            "kind": "builtin",
            "name": "自动地脉花",
            "enabled": True,
            "settings": {},
        },
    ]
    monkeypatch.setattr(api_service, "_bettergi_script_config", lambda _sid: object())
    monkeypatch.setattr(api_service, "_bettergi_user_id", lambda *_args: None)
    monkeypatch.setattr(api_service, "_bettergi_user_config", lambda *_args: config)
    monkeypatch.setattr(
        one_dragon_plan,
        "parse_one_dragon_plan",
        lambda _raw: json.loads(json.dumps(existing)),
    )
    monkeypatch.setattr(one_dragon_plan, "plan_to_json", lambda plan: json.dumps(plan))
    return config


async def test_batch_steps_written_once(fake_plan: _FakeConfig) -> None:
    applied = await api_service.set_plan_steps_enabled(
        "script", "user", [("自动秘境", False), ("自动地脉花", False)]
    )

    assert applied == 2
    # 关键：整批只提交一次，不存在"第一条成功、第二条失败"的中间态
    assert len(fake_plan.updates) == 1
    plan = json.loads(fake_plan.updates[0]["OneDragon"]["Plan"])
    assert {step["name"]: step["enabled"] for step in plan} == {
        "自动秘境": False,
        "自动地脉花": False,
    }


async def test_batch_steps_creates_missing_step(fake_plan: _FakeConfig) -> None:
    applied = await api_service.set_plan_steps_enabled(
        "script", "user", [("自动秘境-3", True)]
    )

    assert applied == 1
    assert len(fake_plan.updates) == 1
    plan = json.loads(fake_plan.updates[0]["OneDragon"]["Plan"])
    added = next(step for step in plan if step["name"] == "自动秘境-3")
    assert added["enabled"] is True and added["kind"] == "builtin" and added["uid"]


async def test_single_step_entry_uses_same_write_path(fake_plan: _FakeConfig) -> None:
    await api_service.set_plan_step_enabled(
        "script", "user", name="自动秘境", enabled=False
    )

    assert len(fake_plan.updates) == 1
    plan = json.loads(fake_plan.updates[0]["OneDragon"]["Plan"])
    assert {step["name"]: step["enabled"] for step in plan}["自动秘境"] is False


async def test_empty_batch_does_not_touch_config(fake_plan: _FakeConfig) -> None:
    assert await api_service.set_plan_steps_enabled("script", "user", []) == 0
    assert fake_plan.updates == []
