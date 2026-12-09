# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:40
# @Author: MrWu
# @File: __main__.py
# @Software: Codex


import uvicorn


# 在本机回环地址启动 ChatWithGirl Backend 开发服务。
def main() -> None:
    uvicorn.run(
        "chatwithgirl_api.bootstrap.app:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
    )


if __name__ == "__main__":
    main()
