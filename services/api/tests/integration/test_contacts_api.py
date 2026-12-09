# -*- coding: utf-8 -*-
# @Time: 2026/12/09 10:39
# @Author: MrWu
# @File: test_contacts_api.py
# @Software: Codex


from uuid import uuid4

from starlette.testclient import TestClient

from chatwithgirl_api.bootstrap.app import create_app

_PROFILE = {
    "display_name": "  小林  ",
    "alias": "联系人 A",
    "notes": "测试备注",
    "relationship_stage": "new_contact",
}


# 验证联系人档案、关系阶段和归档状态在服务重启后仍可读取。
def test_contact_profile_and_lifecycle_persist(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        response = client.post("/contacts", json=_PROFILE)
        assert response.status_code == 201
        created = response.json()
        assert created["display_name"] == "小林"
        assert created["alias"] == "联系人 A"
        endpoint = f"/contacts/{created['public_id']}"
        assert client.get("/contacts").json() == [created]
        assert client.get(endpoint).json() == created

        updates = {
            **_PROFILE,
            "display_name": "林",
            "alias": None,
            "notes": "更新的备注",
            "relationship_stage": "familiar",
            "is_archived": True,
        }
        response = client.put(endpoint, json=updates)
        assert response.status_code == 200
        archived = response.json()
        assert archived["relationship_stage"] == "familiar"
        assert archived["display_name"] == "林"
        assert archived["notes"] == "更新的备注"
        assert archived["alias"] is None
        assert archived["is_archived"] is True
        assert client.put(endpoint, json=updates).json() == archived
        assert client.get("/contacts").json() == []
        assert client.get("/contacts?include_archived=true").json() == [archived]

    with TestClient(create_app()) as restarted:
        assert restarted.get(endpoint).json() == archived
        response = restarted.put(endpoint, json={**updates, "is_archived": False})
        assert response.status_code == 200
        assert response.json()["is_archived"] is False
        assert restarted.get("/contacts").json() == [response.json()]


# 验证软删除的可见性，以及永久删除必须满足确认和生命周期要求。
def test_contact_deletion_requires_confirmation(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        contact = client.post("/contacts", json=_PROFILE).json()
        endpoint = f"/contacts/{contact['public_id']}"
        permanent = f"{endpoint}/permanent"

        assert client.delete(permanent).status_code == 422
        assert client.delete(f"{permanent}?confirm=true").status_code == 409
        assert client.delete(endpoint).status_code == 204
        assert client.get(endpoint).status_code == 404
        deleted = client.get(f"{endpoint}?include_deleted=true").json()
        assert deleted["deleted_at"] is not None
        assert client.delete(endpoint).status_code == 204
        assert client.put(endpoint, json=_PROFILE).status_code == 409
        assert client.get("/contacts").json() == []
        assert client.get("/contacts?include_archived=true&include_deleted=true").json() == [
            deleted
        ]
        assert client.delete(f"{permanent}?confirm=false").status_code == 409
        assert client.delete(f"{permanent}?confirm=true").status_code == 204
        assert client.get(f"{endpoint}?include_deleted=true").status_code == 404


# 验证输入和标识错误使用统一响应模型，联系人契约可从 OpenAPI 获取。
def test_contact_validation_and_openapi(migrated_contacts_db: None) -> None:
    with TestClient(create_app()) as client:
        for profile in (
            {**_PROFILE, "display_name": "  "},
            {**_PROFILE, "relationship_stage": "unsupported"},
            {**_PROFILE, "is_archived": True},
        ):
            response = client.post("/contacts", json=profile)
            assert response.status_code == 422
            assert response.json()["request_id"] == response.headers["X-Request-ID"]

        assert client.get("/contacts").json() == []
        assert client.get("/contacts/invalid-uuid").status_code == 422
        assert client.get(f"/contacts/{uuid4()}").json()["error_code"] == "resource.not_found"
        paths = client.get("/openapi.json").json()["paths"]
        assert set(paths["/contacts"]) == {"get", "post"}
        assert set(paths["/contacts/{contact_id}"]) == {"get", "put", "delete"}
        assert "delete" in paths["/contacts/{contact_id}/permanent"]
