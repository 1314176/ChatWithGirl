# -*- coding: utf-8 -*-
# @Time: 2026/12/09 12:09
# @Author: MrWu
# @File: prompt_registry.py
# @Software: Codex


import tomllib
from importlib.resources import files

from chatwithgirl_api.application.llm.prompt_release import PromptRelease
from chatwithgirl_api.shared.errors import ConfigurationError


# 读取打包的提示词发布清单，按版本引用并校验所需组件。
def load_prompt_release(version: str) -> PromptRelease:
    asset = files("chatwithgirl_api.infrastructure.llm").joinpath("prompt_releases.toml")
    try:
        manifest = tomllib.loads(asset.read_text(encoding="utf-8"))
        release = manifest["releases"][version]
        components = manifest["components"]
        analyze = components[release["analyze"]]
        generate = components[release["generate"]]
        rewrite = components[release["rewrite"]] if "rewrite" in release else None
        system = components[release["system"]] if "system" in release else None
        selected = [analyze, generate]
        if "rewrite" in release:
            selected.append(rewrite)
        if "system" in release:
            selected.append(system)
        if any(not isinstance(component, str) or not component.strip() for component in selected):
            raise ValueError("提示词组件必须是非空文本。")
    except (OSError, ValueError, KeyError, TypeError):
        raise ConfigurationError(
            internal_message="提示词版本不存在，或发布清单中的组件缺失、格式无效。"
        ) from None
    prefix = f"{system}\n\n" if system is not None else ""
    return PromptRelease(
        version=version,
        analyze=prefix + analyze,
        generate=prefix + generate,
        rewrite=prefix + rewrite if rewrite is not None else None,
    )
