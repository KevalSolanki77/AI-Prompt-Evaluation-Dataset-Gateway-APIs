from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

import eval_gateway.routers.prompts as prompts_router
from eval_gateway.main import app


ADMIN_HEADERS = {"Authorization": "Bearer sk-admin-001"}
READONLY_HEADERS = {"Authorization": "Bearer sk-readonly-101"}


@pytest.fixture
def prompt_store(monkeypatch):
    store = {
        "pr_101": {
            "id": "pr_101",
            "name": "RAG Context Summarizer",
            "template": "Answer {{question}} using only: {{context}}",
            "model": "gpt-4o",
            "tags": ["rag", "production"],
        },
        "pr_102": {
            "id": "pr_102",
            "name": "SQL Query Generator",
            "template": "Write a Postgres query for: {{request}}",
            "model": "claude-sonnet-4-6",
            "tags": ["sql", "analytics"],
        },
        "pr_103": {
            "id": "pr_103",
            "name": "Support Ticket Classifier",
            "template": "Classify {{ticket}}",
            "model": "gpt-4o-mini",
            "tags": ["rag", "support"],
        },
    }

    monkeypatch.setattr(prompts_router, "load_prompts", lambda: deepcopy(store))
    saved = {}

    def save_prompts(value):
        store.clear()
        store.update(deepcopy(value))
        saved["value"] = deepcopy(value)

    monkeypatch.setattr(prompts_router, "save_prompts", save_prompts)
    return store, saved


@pytest.fixture
def client(prompt_store):
    with TestClient(app) as test_client:
        yield test_client


def test_list_prompts_returns_default_page(client):
    response = client.get("/v1/prompts/", headers=READONLY_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 3
    assert body["offset"] == 0
    assert [item["id"] for item in body["result"]] == ["pr_101", "pr_102", "pr_103"]


def test_list_prompts_filters_by_tag(client):
    response = client.get("/v1/prompts/?tag=rag&limit=100", headers=READONLY_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["id"] for item in body["result"]] == ["pr_101", "pr_103"]


def test_list_prompts_applies_limit_and_offset(client):
    response = client.get("/v1/prompts/?limit=1&offset=1", headers=ADMIN_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert [item["id"] for item in body["result"]] == ["pr_102"]


@pytest.mark.parametrize(
    ("query", "error_field"),
    [
        ("tag=a", "tag"),
        ("tag=" + ("x" * 31), "tag"),
        ("limit=0", "limit"),
        ("limit=101", "limit"),
        ("offset=-1", "offset"),
    ],
)
def test_list_prompts_rejects_invalid_query_parameters(client, query, error_field):
    response = client.get(f"/v1/prompts/?{query}", headers=READONLY_HEADERS)

    assert response.status_code == 422
    assert any(error["loc"][-1] == error_field for error in response.json()["detail"])


def test_list_prompts_requires_authentication(client):
    response = client.get("/v1/prompts/")

    assert response.status_code == 401


def test_list_prompts_rejects_invalid_token(client):
    response = client.get(
        "/v1/prompts/",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
    assert response.json()["title"] == "Unauthorized"
    assert response.json()["detail"] == "Invalid or missing bearer token."


def test_fetch_prompt_returns_prompt(client):
    response = client.get("/v1/prompts/pr_101", headers=READONLY_HEADERS)

    assert response.status_code == 200
    assert response.json()["id"] == "pr_101"
    assert response.json()["name"] == "RAG Context Summarizer"


def test_fetch_prompt_returns_problem_when_missing(client):
    response = client.get("/v1/prompts/pr_missing", headers=READONLY_HEADERS)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Prompt Not Found"
    assert response.json()["detail"] == "Prompt pr_missing does not exist."
    assert response.json()["instance"] == "/v1/prompts/pr_missing"


def test_create_prompt_saves_normalized_prompt(client, prompt_store):
    _, saved = prompt_store
    payload = {
        "id": "pr_201",
        "name": "Customer Summary",
        "template": "Summarize {{ticket}} for {{customer}}",
        "model": "gpt-4o-mini",
        "tags": [" Support ", "support", "Production"],
    }

    response = client.post("/v1/prompts/", headers=ADMIN_HEADERS, json=payload)

    assert response.status_code == 201
    assert response.json() is None
    created = saved["value"]["pr_201"]
    assert created["tags"] == ["support", "production"]
    assert created["input_variables"] == ["ticket", "customer"]


def test_create_prompt_rejects_null_tags(client):
    response = client.post(
        "/v1/prompts/",
        headers=ADMIN_HEADERS,
        json={
            "id": "pr_202",
            "name": "General Prompt",
            "template": "Hello",
            "model": "gpt-4o-mini",
            "tags": None,
        },
    )

    assert response.status_code == 422


def test_create_prompt_rejects_duplicate(client):
    response = client.post(
        "/v1/prompts/",
        headers=ADMIN_HEADERS,
        json={
            "id": "pr_101",
            "name": "Duplicate Prompt",
            "template": "Hello {{name}}",
            "model": "gpt-4o",
            "tags": ["test", "duplicate"],
        },
    )

    assert response.status_code == 400
    assert response.json()["title"] == "Prompt already exists"
    assert response.json()["detail"] == "Prompt pr_101 already exists."


@pytest.mark.parametrize(
    "payload",
    [
        {
            "id": "short",
            "name": "Valid Name",
            "template": "Hello",
            "model": "gpt-4o",
            "tags": ["tag1", "tag2"],
        },
        {
            "id": "pr_201",
            "name": "tiny",
            "template": "Hello",
            "model": "gpt-4o",
            "tags": ["tag1", "tag2"],
        },
        {
            "id": "pr_201",
            "name": "Valid Name",
            "template": "Hello",
            "model": "gpt-4o",
            "tags": ["only-one"],
        },
    ],
)
def test_create_prompt_rejects_invalid_schema(client, payload):
    response = client.post("/v1/prompts/", headers=ADMIN_HEADERS, json=payload)

    assert response.status_code == 422


def test_create_prompt_requires_admin(client):
    payload = {
        "id": "pr_201",
        "name": "Readonly Attempt",
        "template": "Hello",
        "model": "gpt-4o",
        "tags": ["test", "readonly"],
    }

    response = client.post("/v1/prompts/", headers=READONLY_HEADERS, json=payload)

    assert response.status_code == 403
    assert response.json()["title"] == "Forbidden"


def test_update_prompt_updates_only_supplied_fields(client, prompt_store):
    _, saved = prompt_store

    response = client.patch(
        "/v1/prompts/pr_101",
        headers=ADMIN_HEADERS,
        json={
            "name": "Updated Prompt Name",
            "template": "Answer {{question}}",
            "tags": [" Updated ", "updated", "RAG"],
        },
    )

    assert response.status_code == 200
    assert response.json() is None
    updated = saved["value"]["pr_101"]
    assert updated["name"] == "Updated Prompt Name"
    assert updated["template"] == "Answer {{question}}"
    assert updated["tags"] == ["updated", "rag"]
    assert updated["model"] == "gpt-4o"
    assert "input_variables" not in updated


def test_update_prompt_accepts_empty_object_without_changes(client, prompt_store):
    store, saved = prompt_store

    response = client.patch("/v1/prompts/pr_101", headers=ADMIN_HEADERS, json={})

    assert response.status_code == 200
    assert saved["value"]["pr_101"] == store["pr_101"]


def test_update_prompt_rejects_invalid_name(client):
    response = client.patch(
        "/v1/prompts/pr_101",
        headers=ADMIN_HEADERS,
        json={"name": "tiny"},
    )

    assert response.status_code == 422


def test_update_prompt_returns_problem_when_missing(client):
    response = client.patch(
        "/v1/prompts/pr_missing",
        headers=ADMIN_HEADERS,
        json={"model": "gpt-4o-mini"},
    )

    assert response.status_code == 404
    assert response.json()["title"] == "Prompt does not exists"
    assert response.json()["detail"] == "Prompt pr_missing does not exist."


def test_update_prompt_requires_admin(client):
    response = client.patch(
        "/v1/prompts/pr_101",
        headers=READONLY_HEADERS,
        json={"model": "gpt-4o-mini"},
    )

    assert response.status_code == 403


def test_delete_prompt_removes_prompt(client, prompt_store):
    _, saved = prompt_store

    response = client.delete("/v1/prompts/pr_102", headers=ADMIN_HEADERS)

    assert response.status_code == 204
    assert response.content == b""
    assert "pr_102" not in saved["value"]


def test_delete_prompt_returns_problem_when_missing(client):
    response = client.delete("/v1/prompts/pr_missing", headers=ADMIN_HEADERS)

    assert response.status_code == 404
    assert response.json()["title"] == "Prompt does not exist."
    assert response.json()["detail"] == "Prompt pr_missing does not exist."


def test_delete_prompt_requires_admin(client):
    response = client.delete("/v1/prompts/pr_101", headers=READONLY_HEADERS)

    assert response.status_code == 403