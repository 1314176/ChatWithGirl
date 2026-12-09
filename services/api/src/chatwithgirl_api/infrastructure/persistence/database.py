# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:56
# @Author: MrWu
# @File: database.py
# @Software: Codex


from pathlib import Path

from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry


# 创建启用完整性约束和并发优化参数的 SQLite 引擎。
def create_sqlite_engine(database_path: Path, *, echo: bool = False) -> Engine:
    resolved_path = database_path.expanduser().resolve()
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(resolved_path)),
        connect_args={"check_same_thread": False, "timeout": 5.0},
        echo=echo,
    )

    # 为每个 SQLite 连接启用外键、WAL 和繁忙等待策略。
    @event.listens_for(engine, "connect")
    def _configure_sqlite_connection(
        dbapi_connection: DBAPIConnection,
        _connection_record: ConnectionPoolEntry,
    ) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA synchronous = NORMAL")
            cursor.execute("PRAGMA busy_timeout = 5000")
        finally:
            cursor.close()

    return engine


# 创建提交后仍可读取实体状态的同步会话工厂。
def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
