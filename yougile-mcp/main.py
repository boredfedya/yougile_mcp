from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import uvicorn
from dotenv import load_dotenv
import os

load_dotenv()

app = FastAPI(title="Yougile MCP Server")

class ProjectRequest(BaseModel):
    project_id: str = Field(..., description="ID проекта в YouGile")

class ProjectResponse(BaseModel):
    name: str
    status: str

@app.get("/")
def read_root():
    return {"message": "Yougile MCP Server", "status": "running"}

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.post("/api/project", response_model=ProjectResponse)
def get_project_info(request: ProjectRequest):
    """Получить информацию о проекте в YouGile"""
    # Здесь будет интеграция с Yougile API
    api_token = os.getenv("YOUGILE_API_TOKEN", "test-token")

    # Пока заглушка
    return ProjectResponse(
        name=f"Проект {request.project_id}",
        status="active"
    )

@app.get("/api/project/{project_id}")
def get_project_by_id(project_id: str):
    """Получить информацию о проекте по ID"""
    return {
        "project_id": project_id,
        "name": f"Проект {project_id}",
        "status": "active",
        "description": "Тестовые данные"
    }

if __name__ == "__main__":
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info"
    )