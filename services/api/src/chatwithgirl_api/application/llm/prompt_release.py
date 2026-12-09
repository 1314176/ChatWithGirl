# -*- coding: utf-8 -*-
# @Time: 2026/12/09 12:09
# @Author: MrWu
# @File: prompt_release.py
# @Software: Codex


from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PromptRelease:
    """生成流程使用的不可变提示词版本。"""

    version: str
    analyze: str
    generate: str
    rewrite: str | None = None
