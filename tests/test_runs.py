import asyncio
from datetime import timezone

import pytest
from fastapi.testclient import TestClient

import eval_gateway.routers.runs as runs_router
from eval_gateway.main import app


ADMIN_HEADERS = {"Authorization": "Bearer sk-admin-001"}
READONLY_HEADERS = {"Authorization": "Bearer sk-readonly-101"}


@pytest.fixture(autouse=True)
def clear_runs():
    runs_router.RUNS_DB.clear()
    yield
    runs_router.RUNS_DB.clear()


@pytest.fixture
def prompt_store(monkeypatch):
    prompts = {
        "pr_101": {
            "id": "pr_101",
            "name": "RAG Context Summarizer",
            "template": "Answer {{question}}",
            "model": "gpt-4o",
            "tags": ["rag", "test"],
        }
    }
    monkeypatch.setattr(runs_router, "load_prompts", lambda: prompts)
    return prompts


@pytest.fixture
def client(prompt_store):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def stub_background_execution(monkeypatch):
    async def execute(run_id, prompt_id, max_concurrent=5):
        runs_router.RUNS_DB[run_id]["status"] = "completed"

    monkeypatch.setattr(runs_router, "execute_eval_run", execute)


def test_trigger_eval_run_queues_run(client, stub_background_execution):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        headers=ADMIN_HEADERS,
        json={"dataset_name": "smoke-test"},
    )

    assert response.status_code == 202
    body = response.json()
    assert body["prompt_id"] == "pr_101"
    assert body["dataset_name"] == "smoke-test"
    assert body["status"] == "queued"
    assert body["completed_at"] is None
    assert body["total_cases"] == 0
    assert body["passed_cases"] == 0
    assert body["pass_rate"] is None
    assert body["error"] is None
    assert body["id"].startswith("run_")
    assert body["id"] in runs_router.RUNS_DB
    assert runs_router.RUNS_DB[body["id"]]["status"] == "completed"


def test_trigger_eval_run_uses_default_dataset_name(client, stub_background_execution):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        headers=ADMIN_HEADERS,
        json={},
    )

    assert response.status_code == 202
    assert response.json()["dataset_name"] == "default"


@pytest.mark.parametrize("payload", [None, {"dataset_name": ""}])
def test_trigger_eval_run_rejects_invalid_payload(client, payload):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        headers=ADMIN_HEADERS,
        json=payload,
    )

    assert response.status_code == 422


def test_trigger_eval_run_requires_admin(client):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        headers=READONLY_HEADERS,
        json={"dataset_name": "smoke-test"},
    )

    assert response.status_code == 403
    assert response.json()["title"] == "Forbidden"


def test_trigger_eval_run_requires_authentication(client):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        json={"dataset_name": "smoke-test"},
    )

    assert response.status_code == 401


def test_trigger_eval_run_rejects_invalid_token(client):
    response = client.post(
        "/v1/prompts/pr_101/runs",
        headers={"Authorization": "Bearer invalid-token"},
        json={"dataset_name": "smoke-test"},
    )

    assert response.status_code == 401
    assert response.json()["title"] == "Unauthorized"


def test_trigger_eval_run_returns_problem_when_prompt_missing(client):
    response = client.post(
        "/v1/prompts/pr_missing/runs",
        headers=ADMIN_HEADERS,
        json={"dataset_name": "smoke-test"},
    )

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Prompt does not exist."
    assert response.json()["detail"] == "Prompt pr_missing does not exists"
    assert response.json()["instance"] == "/v1/prompts/pr_missing/runs"


def test_get_eval_run_returns_run(client):
    runs_router.RUNS_DB["run_101"] = {
        "id": "run_101",
        "prompt_id": "pr_101",
        "dataset_name": "smoke-test",
        "status": "running",
        "created_at": "2026-12-19T17:00:00Z",
        "completed_at": None,
        "total_cases": 0,
        "passed_cases": 0,
        "pass_rate": None,
        "error": None,
    }

    response = client.get("/v1/runs/run_101", headers=READONLY_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "run_101"
    assert body["prompt_id"] == "pr_101"
    assert body["status"] == "running"


def test_get_eval_run_returns_problem_when_missing(client):
    response = client.get("/v1/runs/run_missing", headers=ADMIN_HEADERS)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Resource not found"
    assert response.json()["detail"] == "Evaluation run run_missing does not exist."
    assert response.json()["instance"] == "/v1/runs/run_missing"


def test_get_eval_run_requires_authentication(client):
    response = client.get("/v1/runs/run_101")

    assert response.status_code == 401


def test_get_eval_run_rejects_invalid_token(client):
    response = client.get(
        "/v1/runs/run_101",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_execute_single_case_returns_result(monkeypatch):
    async def fake_sleep(seconds):
        return None

    perf_values = iter([100.0, 100.1234])
    monkeypatch.setattr(runs_router.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(runs_router.time, "perf_counter", lambda: next(perf_values))
    monkeypatch.setattr(runs_router.random, "random", lambda: 0.01)
    monkeypatch.setattr(runs_router.random, "randint", lambda start, end: 2)

    semaphore = asyncio.Semaphore(1)
    result = asyncio.run(runs_router.execute_single_case(7, semaphore))

    assert result == {
        "case_id": 7,
        "passed": 2,
        "latency_ms": 123.4,
    }


def test_execute_eval_run_marks_run_completed(monkeypatch):
    async def fake_case(case_id, semaphore):
        return {
            "case_id": case_id,
            "passed": 1 if case_id < 3 else 0,
            "latency_ms": 10.0,
        }

    monkeypatch.setattr(runs_router, "execute_single_case", fake_case)
    monkeypatch.setattr(runs_router.random, "randint", lambda start, end: 4)
    runs_router.RUNS_DB["run_101"] = {"status": "queued"}

    asyncio.run(runs_router.execute_eval_run("run_101", "pr_101"))

    record = runs_router.RUNS_DB["run_101"]
    assert record["status"] == "completed"
    assert record["total_cases"] == 4
    assert record["passed_cases"] == 2
    assert record["pass_rate"] == 0.5
    assert record["completed_at"].tzinfo is timezone.utc
    assert "error" not in record


def test_execute_eval_run_marks_run_failed(monkeypatch):
    async def failing_case(case_id, semaphore):
        raise RuntimeError("simulated failure")

    monkeypatch.setattr(runs_router, "execute_single_case", failing_case)
    monkeypatch.setattr(runs_router.random, "randint", lambda start, end: 2)
    runs_router.RUNS_DB["run_101"] = {"status": "queued"}

    asyncio.run(runs_router.execute_eval_run("run_101", "pr_101"))

    record = runs_router.RUNS_DB["run_101"]
    assert record["status"] == "failed"
    assert record["completed_at"].tzinfo is timezone.utc
    assert record["error"] == "simulated failure"