# -*- coding: utf-8 -*-
# @Time: 2026/08/17 16:55
# @Author: MrWu
# @File: test_package.py
# @Software: PyCharm


import chatwithgirl_api


# 验证顶层包可以被测试环境正常导入。
def test_package_can_be_imported() -> None:
    assert chatwithgirl_api.__name__ == "chatwithgirl_api"
