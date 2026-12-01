# -*- coding: utf-8 -*-
# @Time    : 2026-03-19 17:55:21
# @Author  : yangyuexiong
# @File    : local_run.py

import uvicorn


from app.core.config import get_config


if __name__ == "__main__":
    settings = get_config()
    uvicorn.run("app.main:app", host=settings.RUN_HOST, port=settings.RUN_PORT, reload=settings.IS_DEV, access_log=False)
