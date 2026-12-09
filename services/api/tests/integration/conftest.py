# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:50
# @Author: MrWu
# @File: conftest.py
# @Software: Codex


from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

_ALEMBIC_INI = Path(__file__).resolve().parents[2] / "migrations" / "alembic.ini"


# 准备独立数据目录，使用与服务相同的配置执行正式迁移。
@pytest.fixture
def migrated_contacts_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHATWITHGIRL_APP_DATA_DIR", str(tmp_path / "data"))
    command.upgrade(Config(str(_ALEMBIC_INI)), "head")
