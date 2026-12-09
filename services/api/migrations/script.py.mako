# -*- coding: utf-8 -*-
# @Time: ${create_date.strftime("%Y/%m/%d %H:%M")}
# @Author: MrWu
# @File: ${up_revision}_${slug}.py
# @Software: Codex


"""${message}"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}


revision: str = ${repr(up_revision)}
down_revision: str | None = ${repr(down_revision)}
branch_labels: str | Sequence[str] | None = ${repr(branch_labels)}
depends_on: str | Sequence[str] | None = ${repr(depends_on)}


# 应用当前数据库版本变更。
def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


# 回滚当前数据库版本变更。
def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
