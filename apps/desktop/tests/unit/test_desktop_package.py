# -*- coding: utf-8 -*-
# @Time: 2026/08/18 15:24
# @Author: MrWu
# @File: test_desktop_package.py
# @Software: Codex


import chatmate_desktop


# 验证桌面端顶层包可以被测试环境正常导入。
def test_desktop_package_can_be_imported() -> None:
    assert chatmate_desktop.__name__ == "chatmate_desktop"
