# Project Instructions

## 项目定位

本项目是“排放智查：工业废水排放标准合规诊断 Agent”。核心原则：规则引擎负责合规计算，RAG/LLM 只负责解释增强，不允许让大模型替代标准限值判断。

## 技术栈

- Python 3.11
- FastAPI：API 层
- Streamlit：本地演示前端
- Pydantic v2：数据模型
- ChromaDB + BM25：RAG 检索
- pytest：测试
- Docker / docker-compose：容器化运行

## 关键入口

- 前端启动：`python run.py`
- API 启动：`python run.py api`
- Streamlit 主入口：`frontend/app.py`
- FastAPI 主入口：`backend/app/main.py`
- API 路由：`backend/app/api/routes.py`
- 规则核心：`backend/app/services/rule_engine.py`
- 增强诊断编排：`backend/app/services/diagnosis_service.py`
- 标准数据：`data/standards/`
- 测试：`tests/`

## 开发规则

1. 修改合规判断逻辑时，优先改 `rule_engine.py`，并同步更新 `tests/test_rule_engine.py`。
2. 修改标准数据时，必须检查：标准 ID、标准名称、等级名称、污染物键名、单位、pH 范围格式。
3. LLM 相关代码不得改变 `detected_value`、`limit_value`、`risk_level`、`overall_risk` 等规则计算结果。
4. 新增导入格式时，修改 `import_service.py` 并补测试。
5. 前端展示逻辑优先放在 `frontend/components/shared.py` 或 `frontend/pages/`，避免继续膨胀 `frontend/app.py`。
6. 不要把真实 API Key 写入代码、README、docker-compose 或测试数据。
7. 对用户展示的结论要保留法规免责声明：本工具仅辅助分析，正式结论需人工复核。

## 常用命令

```bash
pip install -r requirements.txt
python run.py
python run.py api
pytest -q
docker compose up --build
```

## 数据持久化

- 诊断历史：`data/diagnosis_history.json`
- 上传文档：`data/uploads/`
- RAG 索引：`data/chroma_db/`

这些路径适合本地演示。若做生产化，应迁移到数据库/对象存储，并增加并发控制、备份和审计。

## 测试要求

提交前至少运行：

```bash
pytest -q
```

如果改了前端，可手动启动 Streamlit 走一遍：示例诊断 → AI/规则诊断 → 历史记录 → PDF 导出。
