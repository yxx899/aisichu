import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agent.runtime import close_agent, init_agent
from app.api.v1 import auth, chat, oss
from app.common.logger import setup_logging
from app.config import settings
from app.db import init_db

setup_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.uploads_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
    init_db()
    await init_agent()
    yield
    await close_agent()


app = FastAPI(
    title="拍照识题 Agent API",
    description="2601B 第二周周考 · 拍照识题 Agent",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(oss.router, prefix="/api/v1")

uploads_dir = settings.uploads_dir
Path(uploads_dir).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=uploads_dir), name="uploads")

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir, html=True), name="static")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "has_dashscope_key": bool(settings.dashscope_api_key),
        "has_tavily_key": bool(settings.tavily_api_key),
        "oss_enabled": settings.oss_enabled,
        "model": settings.qwen_vl_model or settings.qwen_model,
    }


@app.get("/")
def root():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return {"message": "拍照识题 Agent API", "docs": "/docs", "health": "/api/health"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8001, reload=True)
