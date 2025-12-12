import os
import pytest
import httpx
from unittest.mock import AsyncMock


from tools.create_task import (
    create_yougile_task,
    format_task_summary,
    get_credentials,
    YougileClient,
)



# ---------------------------
# Helpers / fixtures
# ---------------------------

VALID_UUID = "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
API_KEY = "x" * 40  # валидная длина для примера


@pytest.fixture
def env_ok(monkeypatch):
    monkeypatch.setenv("YOUGILE_API_KEY", API_KEY)
    monkeypatch.setenv("COLUMN_ID", VALID_UUID)


def _sample_task(**overrides):
    base = {
        "id": "task-123",
        "title": "Test task",
        "description": "Hello **markdown**",
        "assigned": ["u1", "u2"],
        "deadline": 1735689600000,  # ms
        "priority": 3,
    }
    base.update(overrides)
    return base


# ---------------------------
# Tests: helpers
# ---------------------------

def test_get_credentials_ok(env_ok):
    creds = get_credentials()
    assert creds.api_key == API_KEY


def test_get_credentials_missing_key(monkeypatch):
    monkeypatch.delenv("YOUGILE_API_KEY", raising=False)
    with pytest.raises(ValueError) as e:
        get_credentials()
    assert "YOUGILE_API_KEY" in str(e.value)


def test_format_task_summary_basic():
    task = _sample_task()
    text = format_task_summary(task)

    assert "📋" in text
    assert "Test task" in text
    assert "ID:" in text
    assert "Описание:" in text
    assert "Исполнители:" in text
    assert "Дедлайн:" in text
    assert "Приоритет:" in text


def test_format_task_summary_handles_missing_fields():
    task = {"title": "No fields"}
    text = format_task_summary(task)

    assert "No fields" in text
    assert "ID: N/A" in text


# ---------------------------
# Tests: create_yougile_task (happy path)
# ---------------------------

async def test_create_task_basic_builds_payload_and_returns_success(env_ok, monkeypatch):
    captured = {}

    async def fake_create_task(self, task_data):
        captured["task_data"] = task_data
        return _sample_task(title=task_data["title"], description=task_data.get("description"))

    monkeypatch.setattr(YougileClient, "create_task", fake_create_task)

    out = await create_yougile_task(
        title="Make MCP tool",
        description="desc",
        assigned=["u1"],
        deadline=1735689600000,
        priority=2,
        tags=["backend", "mcp"],
    )

    assert "✅ Задача успешно создана!" in out
    assert "Make MCP tool" in out

    # Проверяем что payload собрался как ожидаем
    assert captured["task_data"]["title"] == "Make MCP tool"
    assert captured["task_data"]["columnId"] == VALID_UUID  # взял из env
    assert captured["task_data"]["description"] == "desc"
    assert captured["task_data"]["assigned"] == ["u1"]
    assert captured["task_data"]["deadline"] == 1735689600000
    assert captured["task_data"]["priority"] == 2
    assert captured["task_data"]["tags"] == ["backend", "mcp"]


async def test_create_task_uses_explicit_column_id(env_ok, monkeypatch):
    captured = {}

    async def fake_create_task(self, task_data):
        captured["task_data"] = task_data
        return _sample_task(title=task_data["title"])

    monkeypatch.setattr(YougileClient, "create_task", fake_create_task)

    out = await create_yougile_task(
        title="Task",
        column_id="ffffffff-ffff-ffff-ffff-ffffffffffff",
    )

    assert "✅" in out
    assert captured["task_data"]["columnId"] == "ffffffff-ffff-ffff-ffff-ffffffffffff"


async def test_create_task_omits_optional_fields_when_none(env_ok, monkeypatch):
    captured = {}

    async def fake_create_task(self, task_data):
        captured["task_data"] = task_data
        return _sample_task(title=task_data["title"])

    monkeypatch.setattr(YougileClient, "create_task", fake_create_task)

    await create_yougile_task(title="Only required")

    # В api_data должны быть только title + columnId
    assert captured["task_data"] == {"title": "Only required", "columnId": VALID_UUID}


# ---------------------------
# Tests: create_yougile_task (env / validation / errors)
# ---------------------------

async def test_create_task_missing_env_api_key_returns_error(monkeypatch):
    monkeypatch.delenv("YOUGILE_API_KEY", raising=False)
    monkeypatch.setenv("COLUMN_ID", VALID_UUID)

    out = await create_yougile_task(title="Task")
    assert "❌" in out
    assert "YOUGILE_API_KEY" in out


async def test_create_task_invalid_column_id_triggers_validation_error(env_ok, monkeypatch):
    # передаем не-UUID
    out = await create_yougile_task(title="Task", column_id="not-a-uuid")
    assert "❌" in out
    # В текущей реализации ValidationError ловится общим Exception
    assert "validation error" in out.lower() or "ошиб" in out.lower()


async def test_create_task_handles_client_valueerror(env_ok, monkeypatch):
    async def boom(self, task_data):
        raise ValueError("Неверный API ключ. Проверьте ключ авторизации.")

    monkeypatch.setattr(YougileClient, "create_task", boom)

    out = await create_yougile_task(title="Task")
    assert "❌ Ошибка валидации или API" in out
    assert "Неверный API ключ" in out


# ---------------------------
# Tests: YougileClient._make_request mapping (HTTP status -> ValueError)
# ---------------------------

class _FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text

    def json(self):
        return self._payload

    def raise_for_status(self):
        # эмулируем httpx behavior для 4xx/5xx
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                message="error",
                request=httpx.Request("GET", "https://example.com"),
                response=httpx.Response(self.status_code),
            )


class _AsyncClientCtx:
    """Заменяет httpx.AsyncClient как async context manager."""
    def __init__(self, response: _FakeResponse):
        self._resp = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def request(self, *args, **kwargs):
        return self._resp


async def test_make_request_401(monkeypatch):
    client = YougileClient(API_KEY)
    monkeypatch.setattr(httpx, "AsyncClient", lambda timeout: _AsyncClientCtx(_FakeResponse(401)))

    with pytest.raises(ValueError) as e:
        await client._make_request("GET", "/tasks")

    assert "Неверный API ключ" in str(e.value)


async def test_make_request_429(monkeypatch):
    client = YougileClient(API_KEY)
    monkeypatch.setattr(httpx, "AsyncClient", lambda timeout: _AsyncClientCtx(_FakeResponse(429)))

    with pytest.raises(ValueError) as e:
        await client._make_request("GET", "/tasks")

    assert "лимит" in str(e.value).lower()


async def test_make_request_500(monkeypatch):
    client = YougileClient(API_KEY)
    monkeypatch.setattr(httpx, "AsyncClient", lambda timeout: _AsyncClientCtx(_FakeResponse(500)))

    with pytest.raises(ValueError) as e:
        await client._make_request("GET", "/tasks")

    assert "Ошибка сервера" in str(e.value)


async def test_make_request_ok_returns_json(monkeypatch):
    client = YougileClient(API_KEY)
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda timeout: _AsyncClientCtx(_FakeResponse(200, payload={"ok": True}))
    )

    data = await client._make_request("GET", "/tasks")
    assert data == {"ok": True}
