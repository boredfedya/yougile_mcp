# 📌 Yougile MCP Server

MCP-сервер, реализующий интеграцию с системой управления проектами **Yougile** через инструменты протокола Model-Context Protocol (MCP). Используется как компонент в рамках Evolution AI Agents (Cloud.ru).

---

## 🚀 Возможности

Сервер предоставляет два MCP-инструмента:

- `create_yougile_task`: создание задачи в проекте Yougile
- `get_yougile_tasks_summary`: генерация краткой сводки по задачам проекта

Все вызовы совместимы с A2A/LLM-агентами, включая Smol Agents, LangChain и др.

---

## 🛠 Технологии

- `FastMCP` — минимальный сервер MCP
- `FastAPI` — основа для HTTP
- `Python 3.11+`
- MCP transport: `streamable-http`
- Локальный запуск без внешней базы

---

## 📁 Структура проекта

```
yougile-mcp/
├── main.py                # Точка входа: инициализация FastMCP и запуск
├── tools/                 # MCP-инструменты
│   ├── create_task.py     # Создание задачи в Yougile
│   ├── get_summary.py     # Резюме по задачам
│   └── __init__.py        # Регистрация инструментов
├── models.py              # (если есть) — вспомогательные модели
├── requirements.txt       # Зависимости
├── Dockerfile             # Контейнеризация
├── .env                   # Токены и переменные окружения
```

---

## 🧪 Запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Запуск сервера

```bash
python main.py
```

### 3. MCP-запрос (пример через curl)

```bash
curl http://localhost:8000 \
  -H "Content-Type: application/json" \
  -d '{
    "tool": "get_yougile_tasks_summary",
    "input": {
      "project_id": "abc123"
    }
  }'
```

---

## 🐳 Docker

### Сборка:

```bash
docker compose build
```

### Запуск:

```bash
docker compose up
```

---

## 📎 Примечания

- MCP endpoint: `POST /`
- Работает в `stateless_http=True` (режим запроса/ответа)
- Можно подключать к Cloud.ru Evolution Agents