# -*- coding: utf-8 -*-
# @Time: 2026/08/18 16:14
# @Author: MrWu
# @File: env.py
# @Software: Codex


from logging.config import fileConfig

from alembic import context
from sqlalchemy import URL, engine_from_config, event, pool
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.pool import ConnectionPoolEntry

from chatwithgirl_api.bootstrap.config import load_settings
from chatwithgirl_api.infrastructure.persistence.database import DATABASE_FILENAME
from chatwithgirl_api.infrastructure.persistence.models import Base

config = context.config
if config.config_file_name is not None and config.get_section("loggers") is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


# 复用 Backend 的数据库路径，同时保留测试或部署显式指定的 Alembic URL。
def _configure_database_url(*, create_directory: bool) -> None:
    if config.get_main_option("sqlalchemy.url"):
        return
    database_path = (load_settings().app.data_dir / DATABASE_FILENAME).expanduser().resolve()
    if create_directory:
        database_path.parent.mkdir(parents=True, exist_ok=True)
    url = URL.create("sqlite+pysqlite", database=str(database_path))
    config.set_main_option("sqlalchemy.url", url.render_as_string().replace("%", "%%"))


# 为迁移连接启用 SQLite 外键和并发相关参数。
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


# 在不建立实际数据库连接时生成迁移 SQL。
def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# 建立数据库连接并执行在线迁移。
def run_migrations_online() -> None:
    configuration = config.get_section(config.config_ini_section, {})
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    event.listen(connectable, "connect", _configure_sqlite_connection)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    _configure_database_url(create_directory=False)
    run_migrations_offline()
else:
    _configure_database_url(create_directory=True)
    run_migrations_online()
