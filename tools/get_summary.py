"""
Yougile Get Tasks Summary Tool
Инструмент для получения сводки задач в Yougile через MCP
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

class GetTasksRequest(BaseModel):
    """Запрос на получение списка задач"""
    column_id: Optional[str] = Field(
        default=os.getenv("COLUMN_ID"),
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

    async def get_tasks(
            self,
            column_id: Optional[str] = None,
            limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Получить список задач"""
        params = {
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
# MCP Tool: Get Tasks Summary
# ============================================================================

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
        >>>  get_yougile_tasks_summary(limit=10)
        >>>  get_yougile_tasks_summary(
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
        client = YougileClient(auth.api_key)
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