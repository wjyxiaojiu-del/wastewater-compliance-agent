"""FastAPI 主应用"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.routes import router

app = FastAPI(
    title="排放智查 - 工业废水排放标准合规诊断 Agent",
    description="自动理解排放数据、匹配排放标准、判断合规风险并生成整改建议",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
async def root():
    return {
        "name": "排放智查",
        "description": "工业废水排放标准合规诊断 Agent",
        "version": "1.0.0",
        "docs": "/docs",
    }
