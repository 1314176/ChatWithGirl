# -*- coding: utf-8 -*-
# @Time: 2026/08/17 16:55
# @Author: MrWu
# @File: test_package.py
# @Software: PyCharm


import re
from pathlib import Path

import chatwithgirl_api
from chatwithgirl_version import __version__


# 验证顶层包可以被测试环境正常导入。
def test_package_can_be_imported() -> None:
    assert chatwithgirl_api.__name__ == "chatwithgirl_api"


# 校验开发版本记录从 0.0.1 连续递增，且最新记录与应用版本一致。
def test_development_version_matches_changelog() -> None:
    changelog = Path(__file__).resolve().parents[4] / "CHANGELOG.md"
    versions = re.findall(
        r"^## (\d+\.\d+\.\d+)（\d{4}-\d{2}-\d{2}）$",
        changelog.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert versions
    assert versions[0] == __version__
    assert versions == [f"0.0.{patch}" for patch in range(len(versions), 0, -1)]
