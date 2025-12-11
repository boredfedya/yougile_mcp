"""
Yougile Create Task Tool
Инструмент для создания задачи в Yougile через MCP
"""

import os
import httpx
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
from pydantic import BaseModel, Field
load_dotenv()

# ============================================================================
# Pydantic Models для валидации
# ============================================================================

class YougileAuth(BaseModel):
    """Модель аутентификации Yougile"""
    api_key: str = Field(
        ...,
        description="Ключ API Yougile. Получить можно через POST /api-v2/auth/keys/get",
        min_length=20,
        examples=["H6HngIA816fpIhY7tBvWx/it3YbVvEt/33Sk8afA39MCR9a"]
    )

class CreateTaskRequest(BaseModel):
    """Запрос на создание задачи в Yougile"""
    title: str = Field(
        ...,
        description="Название задачи (обязательно)",
        min_length=1,
        max_length=500,
        examples=["Реализовать MCP сервер для Yougile"]
    )
    description: Optional[str] = Field(
        None,
        description="Описание задачи в формате markdown",
        max_length=50000,
        examples=["Необходимо создать сервер с двумя tools: создание задачи и получение сводки"]
    )
    columnId: str = Field(
        default=os.getenv("COLUMN_ID"),
        description="ID колонки (статуса) в которую добавить задачу",
        pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        examples=["a1b2c3d4-e5f6-7890-abcd-ef1234567890"]
    )
    assigned: Optional[List[str]] = Field(
        default=None,
        description="Список ID пользователей, назначенных на задачу",
    )
    deadline: int | None = Field(default=None, description="Дедлайн в формате Unix timestamp (миллисекунды)")
    priority: int | None = Field(default=None, ge=0, le=4, description="Приоритет: 0-4")
    tags: list[str] | None = Field(default=None, description="Список тегов для задачи")

# ============================================================================
# HTTP Client для работы с Yougile API
# ============================================================================

class YougileClient:
    """HTTP клиент для работы с Yougile REST API v2"""

    BASE_URL = "https://ru.yougile.com/api-v2"
    TIMEOUT = 30.0  # секунды

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

    async def _make_request(
            self,
            method: str,
            endpoint: str,
            json_data: Optional[Dict[str, Any]] = None,
            params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Выполнить HTTP запрос к Yougile API

        Обрабатывает:
        - Сетевые ошибки (таймауты, недоступность сервера)
        - HTTP ошибки (401, 403, 429, 500)
        - Невалидные ответы
        """
        url = f"{self.BASE_URL}{endpoint}"

        try:
            async with httpx.AsyncClient(timeout=self.TIMEOUT) as client:
                response = await client.request(
                    method=method,
                    url=url,
                    headers=self.headers,
                    json=json_data,
                    params=params
                )

                # Обработка HTTP ошибок
                if response.status_code == 401:
                    raise ValueError("Неверный API ключ. Проверьте ключ авторизации.")
                elif response.status_code == 403:
                    raise ValueError("Доступ запрещен. Проверьте права доступа к компании.")
                elif response.status_code == 429:
                    raise ValueError("Превышен лимит запросов. Попробуйте позже.")
                elif response.status_code >= 500:
                    raise ValueError(f"Ошибка сервера Yougile (код {response.status_code})")
                elif response.status_code >= 400:
                    error_detail = response.text[:200]
                    raise ValueError(f"Ошибка API (код {response.status_code}): {error_detail}")

                response.raise_for_status()
                return response.json()

        except httpx.TimeoutException:
            raise ValueError(f"Превышено время ожидания ответа ({self.TIMEOUT}s). Проверьте соединение.")
        except httpx.NetworkError as e:
            raise ValueError(f"Ошибка сети: {str(e)}. Проверьте интернет-соединение.")
        except httpx.HTTPError as e:
            raise ValueError(f"HTTP ошибка: {str(e)}")
        except Exception as e:
            raise ValueError(f"Неожиданная ошибка: {str(e)}")

    async def create_task(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """Создать задачу в Yougile"""
        return await self._make_request("POST", "/tasks", json_data=task_data)

# ============================================================================
# Вспомогательные функции
# ============================================================================

def get_credentials() -> YougileAuth:
    """
    Получить credentials из переменных окружения

    Требуемые переменные:
    - YOUGILE_API_KEY: Ключ API
    """
    api_key = os.getenv("YOUGILE_API_KEY")
    if not api_key:
        raise ValueError(
            "Не найден YOUGILE_API_KEY в переменных окружения. "
            "Установите: export YOUGILE_API_KEY='ваш_ключ'"
        )

    return YougileAuth(api_key=api_key)

def format_task_summary(task: Dict[str, Any]) -> str:
    """Форматировать задачу для вывода"""
    lines = [
        f"📋 {task.get('title', 'Без названия')}",
        f"   ID: {task.get('id', 'N/A')}",
    ]

    if task.get('description'):
        desc = task['description'][:100]
        lines.append(f"   Описание: {desc}{'...' if len(task['description']) > 100 else ''}")

    if task.get('assigned'):
        lines.append(f"   Исполнители: {len(task['assigned'])} чел.")

    if task.get('deadline'):
        from datetime import datetime
        dt = datetime.fromtimestamp(task['deadline'] / 1000)
        lines.append(f"   Дедлайн: {dt.strftime('%Y-%m-%d %H:%M')}")

    priority_map = {0: "Нет", 1: "Низкий", 2: "Средний", 3: "Высокий", 4: "Критичный"}
    if task.get('priority') is not None:
        lines.append(f"   Приоритет: {priority_map.get(task['priority'], 'Неизвестно')}")

    return "\n".join(lines)

# ============================================================================
# MCP Tool: Create Task
# ============================================================================

async def create_yougile_task(
    title: str,
    column_id: str | None = None,
    description: str = "",
    assigned: Optional[List[str]] = None,
    deadline: Optional[int] = None,
    priority: Optional[int] = None,
    tags: Optional[List[str]] = None
) -> str:
    """
    Создать новую задачу в Yougile

    Args:
        title: Название задачи (обязательно, макс 500 символов)
        column_id: ID колонки/статуса куда добавить задачу (UUID формат)
        description: Описание задачи в Markdown (опционально, макс 50000 символов)
        assigned: Список ID пользователей для назначения (опционально)
        deadline: Дедлайн в Unix timestamp миллисекундах (опционально)
        priority: Приоритет 0-4 (0=Нет, 1=Низкий, 2=Средний, 3=Высокий, 4=Критичный)
        tags: Список тегов для задачи (опционально)

    Returns:
        JSON строка с информацией о созданной задаче или ошибкой

    Examples:
        >>>  create_yougile_task(
        ...     title="Реализовать API",
        ...     column_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        ...     description="Нужно создать REST API для работы с задачами",
        ...     priority=3,
        ...     tags=["backend", "api"]
        ... )
    """
    try:
        if not column_id:
            column_id = os.getenv("COLUMN_ID")

        task_request = CreateTaskRequest(
            title=title,
            columnId=column_id,
            description=description if description else None,
            assigned=assigned,
            deadline=deadline,
            priority=priority,
            tags=tags
        )

        auth = get_credentials()

        client = YougileClient(auth.api_key)

        api_data = {
            "title": task_request.title,
            "columnId": task_request.columnId
        }

        if task_request.description:
            api_data["description"] = task_request.description
        if task_request.assigned:
            api_data["assigned"] = task_request.assigned
        if task_request.deadline:
            api_data["deadline"] = task_request.deadline
        if task_request.priority is not None:
            api_data["priority"] = task_request.priority
        if task_request.tags:
            api_data["tags"] = task_request.tags

        result = await client.create_task(api_data)

        return f"""✅ Задача успешно создана!

{format_task_summary(result)}

Полный ответ API:
{result}"""

    except ValueError as e:
        return f"❌ Ошибка валидации или API: {str(e)}"
    except Exception as e:
        return f"❌ Неожиданная ошибка: {str(e)}"