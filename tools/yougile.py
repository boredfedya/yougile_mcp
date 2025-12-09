"""
Yougile MCP Tools
Инструменты для работы с Yougile через MCP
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
    company_id: str = Field(
        ...,
        description="ID компании в формате UUID",
        pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
        examples=["858c5d32-dd93-4d2b-9b9c-aa1ec7007c0c"]
    )

class TaskPriority(BaseModel):
    """Приоритет задачи"""
    value: Optional[int] = Field(
        None,
        ge=0,
        le=4,
        description="Приоритет задачи: 0=Без приоритета, 1=Низкий, 2=Средний, 3=Высокий, 4=Критичный"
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
    column_id: str = Field(
        default=None,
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


class GetTasksRequest(BaseModel):
    """Запрос на получение списка задач"""
    column_id: Optional[str] = Field(
        None,
        description="ID колонки для фильтрации задач",
        pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
    )
    assigned_to_me: bool = Field(
        False,
        description="Получить только задачи, назначенные на текущего пользователя"
    )
    include_archived: bool = Field(
        False,
        description="Включить архивные задачи в результат"
    )
    limit: int = Field(
        50,
        ge=1,
        le=100,
        description="Максимальное количество задач для получения"
    )

# ============================================================================
# HTTP Client для работы с Yougile API
# ============================================================================

class YougileClient:
    """HTTP клиент для работы с Yougile REST API v2"""

    BASE_URL = "https://ru.yougile.com/api-v2"
    TIMEOUT = 30.0  # секунды

    def __init__(self, api_key: str, company_id: str):
        self.api_key = api_key
        self.company_id = company_id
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
        # Добавляем company_id к запросу
        task_data["companyId"] = self.company_id
        return await self._make_request("POST", "/tasks", json_data=task_data)

    async def get_tasks(
            self,
            column_id: Optional[str] = None,
            limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Получить список задач"""
        params = {
            "companyId": self.company_id,
            "limit": limit
        }
        if column_id:
            params["columnId"] = column_id

        response = await self._make_request("GET", "/tasks", params=params)
        return response.get("content", [])

# ============================================================================
# Вспомогательные функции
# ============================================================================

def get_credentials() -> YougileAuth:
    """
    Получить credentials из переменных окружения

    Требуемые переменные:
    - YOUGILE_API_KEY: Ключ API
    - YOUGILE_COMPANY_ID: ID компании
    """
    api_key = os.getenv("YOUGILE_API_KEY")
    company_id = os.getenv("YOUGILE_COMPANY_ID")

    if not api_key:
        raise ValueError(
            "Не найден YOUGILE_API_KEY в переменных окружения. "
            "Установите: export YOUGILE_API_KEY='ваш_ключ'"
        )

    if not company_id:
        raise ValueError(
            "Не найден YOUGILE_COMPANY_ID в переменных окружения. "
            "Установите: export YOUGILE_COMPANY_ID='id_компании'"
        )

    return YougileAuth(api_key=api_key, company_id=company_id)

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
# MCP Tools
# ============================================================================

async def create_yougile_task(
    title: str,
    column_id: str,
    description: str = "",
    assigned: Optional[List[str]] = None,
    deadline: Optional[int] = 0,
    priority: Optional[int] = 0,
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
        >>> await create_yougile_task(
        ...     title="Реализовать API",
        ...     column_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        ...     description="Нужно создать REST API для работы с задачами",
        ...     priority=3,
        ...     tags=["backend", "api"]
        ... )
    """
    try:
        # Валидация входных данных
        task_request = CreateTaskRequest(
            title=title,
            column_id=column_id,
            description=description if description else None,
            assigned=assigned,
            deadline=deadline,
            priority=priority,
            tags=tags
        )

        # Получение credentials
        auth = get_credentials()

        # Создание клиента и выполнение запроса
        client = YougileClient(auth.api_key)#, auth.company_id)

        # Подготовка данных для API (преобразуем snake_case в camelCase)
        api_data = {
            "title": task_request.title,
            "columnId": task_request.column_id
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

async def get_yougile_tasks_summary(
        column_id: str = None,
        limit: int = 50
) -> str:
    """
    Получить сводку по задачам в Yougile

    Args:
        column_id: ID колонки для фильтрации (UUID, опционально)
        limit: Максимальное количество задач (1-100, по умолчанию 50)

    Returns:
        Форматированная сводка по задачам или сообщение об ошибке

    Examples:
        >>> await get_yougile_tasks_summary(limit=10)
        >>> await get_yougile_tasks_summary(
        ...     column_id="a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        ...     limit=20
        ... )
    """
    try:
        # Валидация
        if limit < 1 or limit > 100:
            return "❌ Ошибка: limit должен быть от 1 до 100"

        # Получение credentials
        auth = get_credentials()

        # Создание клиента и получение задач
        client = YougileClient(auth.api_key, auth.company_id)
        tasks = await client.get_tasks(column_id=column_id, limit=limit)

        if not tasks:
            return "📭 Задачи не найдены"

        # Формирование сводки
        summary_lines = [
            f"📊 Сводка по задачам (найдено: {len(tasks)})",
            "=" * 50,
            ""
        ]

        # Статистика
        priority_count = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}
        has_deadline = 0
        has_assigned = 0

        for task in tasks:
            if task.get('priority') is not None:
                priority_count[task['priority']] = priority_count.get(task['priority'], 0) + 1
            if task.get('deadline'):
                has_deadline += 1
            if task.get('assigned'):
                has_assigned += 1

        summary_lines.extend([
            "📈 Статистика:",
            f"   Всего задач: {len(tasks)}",
            f"   С дедлайном: {has_deadline}",
            f"   С исполнителями: {has_assigned}",
            "",
            "🎯 По приоритетам:",
            f"   Критичный: {priority_count.get(4, 0)}",
            f"   Высокий: {priority_count.get(3, 0)}",
            f"   Средний: {priority_count.get(2, 0)}",
            f"   Низкий: {priority_count.get(1, 0)}",
            f"   Без приоритета: {priority_count.get(0, 0)}",
            "",
            "📝 Задачи:",
            ""
        ])

        # Список задач (показываем первые 10)
        display_tasks = tasks[:10]
        for i, task in enumerate(display_tasks, 1):
            summary_lines.append(f"{i}. {format_task_summary(task)}")
            summary_lines.append("")

        if len(tasks) > 10:
            summary_lines.append(f"... и еще {len(tasks) - 10} задач(и)")

        return "\n".join(summary_lines)

    except ValueError as e:
        return f"❌ Ошибка: {str(e)}"
    except Exception as e:
        return f"❌ Неожиданная ошибка: {str(e)}"