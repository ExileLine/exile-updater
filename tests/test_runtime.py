# -*- coding: utf-8 -*-
# @Time    : 2026-12-01 22:56:05
# @Author  : yangyuexiong
# @File    : test_runtime.py

import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.core import config, lifespan
from app.db import session
from app.main import create_app


def test_missing_schema(tmp_path, monkeypatch):
    """空数据库在启动阶段返回可操作的迁移提示。"""
    monkeypatch.setattr(session, "engine", create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'empty.db'}"))
    with pytest.raises(RuntimeError, match="alembic upgrade head"), TestClient(create_app()):
        pass


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_weak_secret(environment, monkeypatch):
    """发布环境在连接外部服务前拒绝示例密钥。"""
    monkeypatch.setattr(lifespan.project_config, "ENV", environment)
    monkeypatch.setattr(lifespan.project_config, "SECRET_KEY", "your-secret-key")
    with pytest.raises(RuntimeError, match="SECRET_KEY"), TestClient(create_app()):
        pass


def test_partial_startup_cleanup(monkeypatch):
    """Redis 启动失败时回收已经获取的资源。"""
    monkeypatch.setattr(lifespan.project_config, "REDIS_ENABLED", True)
    monkeypatch.setattr(lifespan, "_init_db", AsyncMock())
    monkeypatch.setattr(lifespan, "_init_redis", AsyncMock(side_effect=RuntimeError("redis startup failed")))
    close_db, close_redis = AsyncMock(), AsyncMock()
    monkeypatch.setattr(lifespan, "_shutdown_db", close_db)
    monkeypatch.setattr(lifespan, "_shutdown_redis", close_redis)
    with pytest.raises(RuntimeError, match="redis startup failed"):
        asyncio.run(lifespan.startup_event(create_app()))
    close_db.assert_awaited_once()
    close_redis.assert_awaited_once()


def test_local_config_precedence(tmp_path, monkeypatch):
    """开发者本地配置覆盖共享文件，进程环境变量仍优先。"""
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.delenv("ENV_FILE", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    (tmp_path / ".env.development").write_text("SECRET_KEY=shared")
    (tmp_path / ".env.development.local").write_text("SECRET_KEY=local")
    files = config.resolve_env_files("development")
    assert config.BaseConfig(_env_file=files).SECRET_KEY == "local"
    monkeypatch.setenv("SECRET_KEY", "process")
    assert config.BaseConfig(_env_file=files).SECRET_KEY == "process"
