# tools/__init__.py

from .yougile import (
    create_yougile_task,
    get_yougile_tasks_summary,
)

# Оставляем только переменную, НО БЕЗ автоматической регистрации!
mcp = None


def register_tools():
    """Вызывается вручную из main.py после создания mcp"""
    if mcp is None:
        raise RuntimeError("mcp не инициализирован! Сначала выполните: import tools; tools.mcp = mcp")

    # Регистрируем инструменты
    mcp.tool()(create_yougile_task)
    mcp.tool()(get_yougile_tasks_summary)
