# -*- coding: utf-8 -*-
# @Time: 2026/08/18 14:30
# @Author: MrWu
# @File: test_unit_of_work.py
# @Software: Codex


from types import TracebackType

from chatwithgirl_api.application.unit_of_work import UnitOfWork


class _FakeUnitOfWork:
    """仅用于验证工作单元端口结构的测试替身。"""

    contacts = object()
    memories = object()
    relationship_snapshots = object()
    conversations = object()
    messages = object()

    # 进入测试事务上下文。
    def __enter__(self) -> "_FakeUnitOfWork":
        return self

    # 退出测试事务上下文。
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.rollback()

    # 模拟提交测试事务。
    def commit(self) -> None:
        return None

    # 模拟回滚测试事务。
    def rollback(self) -> None:
        return None


# 验证基础设施实现可以通过结构化类型满足工作单元端口。
def test_unit_of_work_supports_structural_implementations() -> None:
    assert isinstance(_FakeUnitOfWork(), UnitOfWork)
