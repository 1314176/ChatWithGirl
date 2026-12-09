# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:50
# @Author: MrWu
# @File: test_conversations_api.py
# @Software: Codex


import json
from uuid import uuid4

import pytest
from starlette.testclient import TestClient

from chatwithgirl_api.application.llm.ports import ChatCompletionRequest, ChatCompletionResult
from chatwithgirl_api.bootstrap.app import create_app
from chatwithgirl_api.bootstrap.config import load_settings
from chatwithgirl_api.infrastructure.llm.fake import FakeLlmProvider
from chatwithgirl_api.infrastructure.llm.prompt_registry import load_prompt_release
from chatwithgirl_api.shared.errors import ConfigurationError, ProviderTimeoutError


# 创建测试联系人并返回其会话接口路径。
def _create_contact_path(client: TestClient, display_name: str) -> str:
    response = client.post(
        "/contacts", json={"display_name": display_name, "relationship_stage": "new_contact"}
    )
    assert response.status_code == 201
    return f"/contacts/{response.json()['public_id']}"


# 创建测试会话并返回可读取该会话详情的路径。
def _create_conversation_path(client: TestClient, contact_path: str) -> str:
    endpoint = f"{contact_path}/conversations"
    response = client.post(endpoint, json={"title": "  周末聊天  ", "source": "clipboard"})
    assert response.status_code == 201
    created = response.json()
    assert created["title"] == "周末聊天"
    assert created["started_at"] is None
    assert created["last_message_at"] is None
    assert client.get(endpoint).json() == [created]
    return f"{endpoint}/{created['public_id']}"


# 检查预览脱敏、会话隔离、过期确认和离线生成主流程。
def test_preview_and_generate_replies(
    migrated_contacts_db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = FakeLlmProvider()
    monkeypatch.setattr("chatwithgirl_api.bootstrap.app.create_llm_provider", lambda _: provider)
    monkeypatch.setenv("CHATWITHGIRL_LLM_PROVIDER", "fake")
    monkeypatch.setenv("CHATWITHGIRL_GENERATION_PROMPT_RELEASE", "chatwithgirl-prompt-2.2.0")
    with TestClient(create_app()) as client:
        contact = _create_contact_path(client, "测试姓名")
        endpoint = _create_conversation_path(client, contact)
        other = _create_contact_path(client, "另一个人")
        wrong_scope = f"{other}/conversations/{endpoint.rsplit('/', 1)[-1]}"
        assert client.post(f"{wrong_scope}/replies/preview").status_code == 404
        assert client.post(f"{endpoint}/replies/preview").status_code == 422
        history = f"{endpoint}/messages"
        preview_path = f"{endpoint}/replies/preview"
        replies_path = f"{endpoint}/replies"
        first = {"sender_type": "contact", "content": "我是测试姓名，电话 13812345678。"}
        assert client.post(history, json={"messages": [first]}).status_code == 200
        preview = client.post(preview_path).json()
        assert preview["context"]["messages"][0]["content"] == "我是[联系人]，电话 [手机号]。"
        assert not provider.requests

        assert client.post(history, json={"messages": [first]}).status_code == 200
        assert (
            client.post(replies_path, json={"preview_id": preview["preview_id"]}).status_code == 409
        )
        assert not provider.requests

        preview = client.post(preview_path).json()
        assert preview["prompt_release"] == "chatwithgirl-prompt-2.2.0"
        result = client.post(replies_path, json={"preview_id": preview["preview_id"]})
        assert result.status_code == 200
        assert result.json()["prompt_release"] == preview["prompt_release"]
        assert result.json()["rewrite_status"] == "skipped"
        assert len({candidate["text"] for candidate in result.json()["candidates"]}) == 3
        assert [request.purpose for request in provider.requests] == [
            "reply_analysis",
            "reply_generation",
        ]
        assert all(
            "13812345678" not in request.messages[-1].content for request in provider.requests
        )


# 模型引用上下文之外的关系证据时，停止后续生成并返回安全错误。
def test_reply_generation_rejects_bad_evidence(
    migrated_contacts_db: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = FakeLlmProvider(
        [
            '{"primary_intent":"question","emotion":"neutral","relationship_signal":"warmer",'
            '"evidence_message_ids":["m999"],"reply_tone":"natural","should_ask_question":false}'
        ]
    )
    monkeypatch.setattr("chatwithgirl_api.bootstrap.app.create_llm_provider", lambda _: provider)
    with TestClient(create_app()) as client:
        contact = _create_contact_path(client, "模型校验")
        endpoint = _create_conversation_path(client, contact)
        response = client.post(
            f"{endpoint}/messages",
            json={"messages": [{"sender_type": "contact", "content": "周末有空吗？"}]},
        )
        assert response.status_code == 200
        preview = client.post(f"{endpoint}/replies/preview").json()
        result = client.post(f"{endpoint}/replies", json={"preview_id": preview["preview_id"]})
        assert result.status_code == 503
        assert result.json()["error_code"] == "provider.schema_invalid"
        assert len(provider.requests) == 1


# 检查成功改写会替换低分候选，而无效或重复改写会保留原文。
@pytest.mark.parametrize(
    ("rewrite_response", "expected_status", "expected_text"),
    [
        ('{"text":"今天确实够呛的。"}', "applied", "今天确实够呛的。"),
        ('{"text":"先歇一会儿！"}', "kept_original", "我理解你的感受，感谢你的分享。"),
        ('{"text":"再忙 2 小时就好了。"}', "kept_original", "我理解你的感受，感谢你的分享。"),
        ("bad json", "kept_original", "我理解你的感受，感谢你的分享。"),
        (None, "kept_original", "我理解你的感受，感谢你的分享。"),
    ],
)
def test_review_and_rewrite_replies(
    migrated_contacts_db: None,
    monkeypatch: pytest.MonkeyPatch,
    rewrite_response: str | None,
    expected_status: str,
    expected_text: str,
) -> None:
    monkeypatch.setenv("CHATWITHGIRL_GENERATION_PROMPT_RELEASE", "chatwithgirl-prompt-2.2.0")
    monkeypatch.setenv("CHATWITHGIRL_GENERATION_HUMANIZER_REWRITE_THRESHOLD", "65")
    provider = FakeLlmProvider(
        [
            '{"primary_intent":"share","emotion":"tired","relationship_signal":"unclear",'
            '"evidence_message_ids":[],"reply_tone":"natural","should_ask_question":false}',
            json.dumps(
                {
                    "candidates": [
                        {"tone": tone, "text": text, "risk_flags": [], "style_match": 80}
                        for tone, text in (
                            ("natural", "我理解你的感受，感谢你的分享。"),
                            ("warm", "先歇一会儿。"),
                            ("playful", "下班啦，今天到此为止。"),
                        )
                    ]
                },
                ensure_ascii=False,
            ),
            rewrite_response or "模拟服务超时",
        ]
    )
    complete = provider.complete

    # 仅在指定场景模拟改写调用超时，仍记录请求以校验调用次数。
    async def complete_with_timeout(request: ChatCompletionRequest) -> ChatCompletionResult:
        reply = await complete(request)
        if rewrite_response is None and request.purpose == "reply_rewrite":
            raise ProviderTimeoutError()
        return reply

    monkeypatch.setattr(provider, "complete", complete_with_timeout)
    monkeypatch.setattr("chatwithgirl_api.bootstrap.app.create_llm_provider", lambda _: provider)
    with TestClient(create_app()) as client:
        contact = _create_contact_path(client, "改写校验")
        endpoint = _create_conversation_path(client, contact)
        assert (
            client.post(
                f"{endpoint}/messages",
                json={"messages": [{"sender_type": "contact", "content": "今天忙得喘不过气。"}]},
            ).status_code
            == 200
        )
        preview = client.post(f"{endpoint}/replies/preview").json()
        response = client.post(f"{endpoint}/replies", json={"preview_id": preview["preview_id"]})
        assert response.status_code == 200
        result = response.json()
        candidate = result["candidates"][0]
        assert result["rewrite_status"] == expected_status
        assert candidate["text"] == expected_text
        assert candidate["rewritten"] is (expected_status == "applied")
        assert candidate["naturalness_score"] == (100 if expected_status == "applied" else 55)
        assert [request.purpose for request in provider.requests] == [
            "reply_analysis",
            "reply_generation",
            "reply_rewrite",
        ]
        assert "今天忙得喘不过气。" not in provider.requests[-1].messages[-1].content


# 验证提示词回滚会使上一版本的预览失效，并阻止未知版本启动。
def test_prompt_release_rollback(migrated_contacts_db: None) -> None:
    new = "chatwithgirl-prompt-2.2.0"
    old = "chatwithgirl-prompt-2.1.0"
    with pytest.raises(ConfigurationError):
        create_app(settings=load_settings(overrides={"generation": {"prompt_release": "missing"}}))
    assert load_prompt_release(old).rewrite is None
    assert load_prompt_release(new).rewrite is not None
    with TestClient(
        create_app(settings=load_settings(overrides={"generation": {"prompt_release": new}}))
    ) as client:
        contact = _create_contact_path(client, "回滚校验")
        endpoint = _create_conversation_path(client, contact)
        assert (
            client.post(
                f"{endpoint}/messages",
                json={"messages": [{"sender_type": "contact", "content": "明天见。"}]},
            ).status_code
            == 200
        )
        preview = client.post(f"{endpoint}/replies/preview").json()
    with TestClient(
        create_app(settings=load_settings(overrides={"generation": {"prompt_release": old}}))
    ) as client:
        assert (
            client.post(
                f"{endpoint}/replies", json={"preview_id": preview["preview_id"]}
            ).status_code
            == 409
        )
        assert client.post(f"{endpoint}/replies/preview").json()["prompt_release"] == old


# 验证会话改名、导入、排序、时间区间及重启后历史读取。
def test_conversation_messages_persist_and_filter(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        contact_path = _create_contact_path(client, "联系人甲")
        endpoint = _create_conversation_path(client, contact_path)
        messages_path = f"{endpoint}/messages"
        renamed = client.patch(endpoint, json={"title": "周末安排"})
        assert renamed.status_code == 200
        assert client.patch(endpoint, json={"title": "周末安排"}).json() == renamed.json()
        assert client.get(messages_path).json() == []

        payload = {
            "messages": [
                {"sender_type": "owner", "content": "下午见", "sent_at": "2026-01-03T08:00:00Z"},
                {
                    "sender_type": "contact",
                    "content": "周末有空吗？",
                    "sent_at": "2026-01-02T16:00:00+08:00",
                },
            ]
        }
        result = client.post(messages_path, json=payload)
        assert result.status_code == 200
        assert len(result.json()["messages"]) == 2
        assert result.json()["skipped"] == 0
        conversation = client.get(endpoint).json()
        assert conversation["title"] == "周末安排"
        assert conversation["started_at"] == "2026-01-02T08:00:00Z"
        assert conversation["last_message_at"] == "2026-01-03T08:00:00Z"

    with TestClient(create_app()) as restarted:
        history = restarted.get(messages_path).json()
        assert [item["content"] for item in history] == ["周末有空吗？", "下午见"]
        response = restarted.get(
            messages_path,
            params={"since": "2026-01-02T16:00:00+08:00", "before": "2026-01-03T08:00:00Z"},
        )
        assert response.status_code == 200
        assert response.json() == history[:1]
        assert restarted.get(messages_path, params={"limit": 1}).json() == history[-1:]
        assert restarted.get(messages_path, params={"limit": 0}).status_code == 422
        assert (
            restarted.get(messages_path, params={"since": "2026-01-02T08:00:00"}).status_code == 422
        )
        assert (
            restarted.get(
                messages_path,
                params={"since": "2026-01-03T08:00:00Z", "before": "2026-01-03T08:00:00Z"},
            ).status_code
            == 422
        )


# 验证导入重试去重，冲突和无效草稿不会造成部分写入。
def test_message_import_deduplicates_and_is_atomic(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        contact_path = _create_contact_path(client, "联系人乙")
        endpoint = _create_conversation_path(client, contact_path)
        messages_path = f"{endpoint}/messages"
        draft = {"sender_type": "owner", "content": "收到", "import_key": str(uuid4())}
        response = client.post(messages_path, json={"messages": [draft, draft]})
        assert response.status_code == 200
        assert response.json()["skipped"] == 1
        first = response.json()["messages"][0]
        assert first["sent_at"] is None
        conversation = client.get(endpoint).json()
        assert conversation["last_message_at"] == first["created_at"]
        assert client.post(messages_path, json={"messages": [draft]}).json() == {
            "messages": [],
            "skipped": 1,
        }

        another = {"sender_type": "owner", "content": "收到"}
        invalid = client.post(
            messages_path, json={"messages": [another, {**another, "content": " "}]}
        )
        conflict = client.post(
            messages_path, json={"messages": [another, {**draft, "content": "不同内容"}]}
        )
        assert invalid.status_code == 422
        assert conflict.status_code == 409
        assert conflict.json()["error_code"] == "resource.conflict"
        assert client.get(endpoint).json() == conversation
        assert client.get(messages_path).json() == [first]

        # 没有导入标识的重复正文可能是不同消息，应独立保存。
        accepted = client.post(messages_path, json={"messages": [another, another]})
        assert accepted.status_code == 200
        assert len(accepted.json()["messages"]) == 2
        assert len(client.get(messages_path).json()) == 3


# 验证跨联系人访问和已软删除联系人的会话与消息均不可访问。
def test_conversation_access_is_contact_scoped(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        contact_path = _create_contact_path(client, "联系人丙")
        other_path = _create_contact_path(client, "另一位联系人")
        endpoint = _create_conversation_path(client, contact_path)
        conversation_id = endpoint.rsplit("/", 1)[-1]
        misbound = f"{other_path}/conversations/{conversation_id}"
        payload = {"messages": [{"sender_type": "contact", "content": "会话私有正文"}]}
        assert client.post(f"{endpoint}/messages", json=payload).status_code == 200
        assert client.get(f"{other_path}/conversations").json() == []
        assert client.get(misbound).status_code == 404
        assert client.patch(misbound, json={"title": "越界标题"}).status_code == 404
        assert client.get(f"{misbound}/messages").status_code == 404
        assert client.post(f"{misbound}/messages", json=payload).status_code == 404

        assert client.delete(contact_path).status_code == 204
        assert client.get(endpoint).status_code == 404
        assert client.get(f"{endpoint}/messages").status_code == 404
        assert client.post(f"{endpoint}/messages", json=payload).status_code == 404
        assert (
            client.post(f"{contact_path}/conversations", json={"title": "新对话"}).status_code
            == 404
        )


# 验证多行聊天解析预览、角色校正、重复提交和错误输入原子性。
def test_chat_text_preview_role_correction_and_import(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        contact_path = _create_contact_path(client, "联系人丁")
        endpoint = _create_conversation_path(client, contact_path)
        messages_path = f"{endpoint}/messages"
        text = "我：今晚有空吗？\n\n她: 有呀\n我：我六点下班\n可以一起吃饭"
        preview = client.post(f"{messages_path}/preview", json={"text": text})
        assert preview.status_code == 200
        assert preview.json()["messages"] == [
            {"sender_label": "我", "sender_type": "owner", "content": "今晚有空吗？"},
            {"sender_label": "她", "sender_type": "contact", "content": "有呀"},
            {
                "sender_label": "我",
                "sender_type": "owner",
                "content": "我六点下班\n可以一起吃饭",
            },
        ]

        invalid_roles = client.post(
            f"{messages_path}/preview",
            json={"text": text, "sender_types": ["contact"]},
        )
        assert invalid_roles.status_code == 422
        assert client.get(messages_path).json() == []

        payload = {"text": text, "sender_types": ["contact", "owner", "contact"]}
        result = client.post(f"{messages_path}/import-text", json=payload)
        assert result.status_code == 200
        assert result.json()["skipped"] == 0
        imported = result.json()["messages"]
        assert [message["sender_type"] for message in imported] == [
            "contact",
            "owner",
            "contact",
        ]
        assert [message["content"] for message in imported] == [
            "今晚有空吗？",
            "有呀",
            "我六点下班\n可以一起吃饭",
        ]
        retry = client.post(f"{messages_path}/import-text", json=payload)
        assert retry.status_code == 200
        assert retry.json() == {"messages": [], "skipped": 3}
        assert client.get(messages_path).json() == imported


# 验证无角色前缀的文本及空内容不会导入部分消息。
def test_chat_text_import_rejects_malformed_text_atomically(
    migrated_contacts_db: None,
) -> None:
    with TestClient(create_app()) as client:
        contact_path = _create_contact_path(client, "联系人戊")
        endpoint = _create_conversation_path(client, contact_path)
        messages_path = f"{endpoint}/messages"
        assert (
            client.post(f"{messages_path}/preview", json={"text": "没有说话人前缀"}).status_code
            == 422
        )
        assert client.post(f"{messages_path}/import-text", json={"text": "   "}).status_code == 422
        assert client.get(messages_path).json() == []
