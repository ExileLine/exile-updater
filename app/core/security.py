# -*- coding: utf-8 -*-
# @Time    : 2026-03-19 17:55:21
# @Author  : yangyuexiong
# @File    : security.py

import json
import secrets

from fastapi import Depends, Header
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.custom_exception import CustomException
from app.db.redis_client import get_redis_pool, get_value, set_key_value
from app.db.session import get_db_session
from app.models.admin import Admin


class Token:
    def __init__(self):
        """初始化令牌及有效期。"""
        self.token = None
        self.timeout = 3600 * 24 * 30

    async def gen_token(self):
        """生成并保存随机登录令牌。"""
        token = secrets.token_urlsafe(32)
        self.token = token
        return token

    @staticmethod
    async def get_user_info(token: str):
        """按令牌读取用户信息。"""
        query_user_info = await get_value(token)
        if not query_user_info:
            return False
        user_info = json.loads(query_user_info)
        return user_info

    async def single_login(self, key: str, user_info_json_str: str):
        """撤销同一用户的旧令牌后登记本次登录。"""
        pool = await get_redis_pool()
        old_key_list = await pool.keys(pattern=f"{key}*")
        old_token_list = [await get_value(old_key) for old_key in old_key_list]
        if old_key_list or old_token_list:
            logger.debug(f"single_login revoke tokens: keys={len(old_key_list)} tokens={len(old_token_list)}")
        if old_key_list:
            await pool.delete(*old_key_list)
        valid_old_tokens = [token for token in old_token_list if token]
        if valid_old_tokens:
            await pool.delete(*valid_old_tokens)

        await self.gen_token()
        await set_key_value(f"{key}{self.token}", self.token, self.timeout)
        await set_key_value(self.token, user_info_json_str, self.timeout)

    async def many_login(self, key: str, user_info_json_str: str):
        """登记允许多端并存的登录令牌。"""
        await self.gen_token()
        await set_key_value(f"{key}{self.token}", self.token, self.timeout)
        await set_key_value(self.token, user_info_json_str, self.timeout)


async def get_token_header(token: str = Header()):
    """校验请求头令牌并返回用户信息。"""
    query_user_info = await get_value(token)
    if not query_user_info:
        raise CustomException(status_code=401, detail="未授权")
    user_info = json.loads(query_user_info)
    return user_info


async def check_admin_existence(user_info: dict = Depends(get_token_header), db: AsyncSession = Depends(get_db_session)):
    """检查当前用户在数据库中的记录。"""
    try:
        admin_id = int(user_info.get("id"))
    except (TypeError, ValueError):
        raise CustomException(status_code=401, detail="无效的用户身份")
    stmt = select(Admin).where(Admin.id == admin_id)
    admin = (await db.execute(stmt)).scalars().first()
    if not admin:
        raise CustomException(status_code=404, detail=f"后台用户 {admin_id} 不存在", custom_code=10002)
    return admin
