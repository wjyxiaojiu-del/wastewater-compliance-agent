# 排放智查：工业废水排放标准合规诊断 Agent

一个面向工业废水排放数据的本地合规诊断工具。它可以根据企业行业、地区、排放去向和污染物检测值，自动匹配适用排放标准，判断达标/超标风险，并生成整改建议与诊断报告。

> 注意：本项目适合学习、演示、原型验证和辅助分析。正式环保合规结论必须由具备资质的专业人员结合最新法规、地方标准、环评/排污许可证和现场情况复核。

## 1. 项目定位

### 目标用户

- 环保咨询/第三方检测人员：快速初筛检测数据中的超标风险。
- 企业环保负责人：整理排放口检测数据，生成内部整改参考。
- 学生/课程/竞赛项目：展示“规则引擎 + RAG + LLM”的行业智能体方案。

### 核心问题

工业废水合规判断通常涉及：

1. 行业对应的国家/行业排放标准；
2. 排放去向对应的标准等级；
3. 污染物名称别名与单位；
4. 单指标限值、pH 范围值、超标倍数；
5. 多指标综合风险；
6. 报告解释和整改建议。

本项目把这些步骤拆成“规则引擎负责精确判断，RAG/LLM 负责解释增强”的架构，避免让大模型直接替代法规计算。

## 2. 已实现功能

### 合规诊断

- 手动录入企业名称、行业、省份、排放口、排放去向、检测日期。
- 录入 COD、BOD5、SS、氨氮、总磷、总氮、pH、重金属等常见指标。
- 自动匹配适用标准和标准等级。
- 判断每个污染物：达标、临界风险、轻度超标、中度超标、严重超标。
- 计算综合风险：低风险、中等风险、高风险、极高风险。

### AI 增强

- RAG 检索标准条款、污染物说明和上传文档。
- 调用 OpenAI 兼容大模型接口生成诊断解释、整改建议和摘要。
- 当未配置 LLM 时，自动退回规则引擎 + RAG 检索模式。

### 知识库

- 支持上传 TXT、MD、JSON、PDF、DOCX。
- 自动解析、切块并写入 ChromaDB。
- 支持文档列表、删除、清空、搜索。

### 批量导入

- 支持 CSV / Excel。
- 支持宽表：一行一个企业，多列污染物。
- 支持长表：一行一个污染物检测值。
- 支持批量诊断并汇总风险。

### 历史与报告

- 保存诊断历史到 `data/diagnosis_history.json`。
- 支持历史列表、详情查看、删除、清空。
- 支持两次诊断结果对比。
- 支持 Markdown 报告与 PDF 导出。

## 3. 技术栈

| 层 | 技术 |
|---|---|
| 前端 | Streamlit |
| API | FastAPI |
| 数据模型 | Pydantic v2 |
| 规则引擎 | Python 纯规则计算 |
| RAG | ChromaDB + BM25 混合检索 |
| 文档解析 | PyPDF2、python-docx、自定义 JSON/TXT/MD 解析 |
| LLM | OpenAI SDK 兼容接口 |
| 报告 | Markdown + fpdf2 PDF 导出 |
| 测试 | pytest |
| 部署 | Docker / docker-compose |

## 4. 项目结构

```text
backend/
  app/
    api/routes.py                  FastAPI 路由
    core/config.py                 行业、标准、风险阈值等配置
    models/data_models.py          Pydantic 请求/结果模型
    parsers/document_parser.py     文档解析与切块
    services/rule_engine.py        合规判断核心规则引擎
    services/diagnosis_service.py  规则 + RAG + LLM 编排
    services/rag_service.py        ChromaDB + BM25 检索
    services/llm_service.py        大模型解释服务
    services/import_service.py     CSV/Excel 批量导入
    services/history_service.py    诊断历史 JSON 持久化
    services/report_generator.py   Markdown 报告生成
    services/pdf_service.py        PDF 导出
frontend/
  app.py                           Streamlit 主入口
  components/shared.py             公共样式和结果展示组件
  pages/batch_import.py            批量导入页面
  pages/history.py                 历史记录与对比页面
data/
  standards/                       排放标准 JSON 与污染物字典
  samples/                         示例企业数据
  uploads/                         用户上传文档
tests/                             pytest 测试
run.py                             启动脚本
```

## 5. 快速开始

### 5.1 创建环境

建议 Python 3.11。

```bash
python -m venv .venv
source .venv/Scripts/activate  # Windows Git Bash
pip install -r requirements.txt
```

如果你使用 PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 5.2 配置环境变量

复制示例配置：

```bash
cp .env.example .env
```

按需填写：

```env
LLM_API_KEY=你的 API Key
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
```

不配置 LLM 也可以运行规则引擎诊断。

### 5.3 启动 Streamlit 前端

```bash
python run.py
```

默认打开：

```text
http://localhost:8501
```

### 5.4 启动 FastAPI 后端

```bash
python run.py api
```

接口文档：

```text
http://localhost:8000/docs
```

### 5.5 Docker 启动

```bash
docker compose up --build
```

默认暴露 Streamlit：

```text
http://localhost:8501
```

## 6. 推荐演示流程

1. 打开 Streamlit 首页。
2. 在“合规诊断”中选择“加载示例数据”。
3. 先运行“规则引擎诊断”，展示标准匹配、单指标风险、综合风险。
4. 如果配置了 LLM，再运行“AI 智能诊断”，展示 RAG 和整改建议。
5. 进入“知识库管理”，上传一份标准/说明文档，测试搜索。
6. 进入“批量导入”，下载模板，导入多个企业样例。
7. 进入“历史记录”，查看详情并对比两次诊断。
8. 导出 PDF 报告。

## 7. 后端 API 摘要

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/diagnosis` | 执行增强合规诊断 |
| GET | `/options` | 获取行业、省份、排放去向等选项 |
| GET | `/samples` | 获取示例企业列表 |
| GET | `/samples/{sample_id}` | 获取单个示例 |
| POST | `/rag/build` | 构建标准 RAG 索引 |
| GET | `/rag/status` | 查看 RAG 状态 |
| POST | `/documents/upload` | 上传知识库文档 |
| GET | `/documents` | 文档列表 |
| DELETE | `/documents/{filename}` | 删除文档 |
| POST | `/documents/clear` | 清空上传文档索引 |
| GET | `/documents/search` | 搜索知识库 |
| GET | `/llm/status` | 查看 LLM 配置状态 |
| GET | `/history` | 历史列表 |
| GET | `/history/{record_id}` | 历史详情 |
| DELETE | `/history/{record_id}` | 删除历史 |
| POST | `/history/clear` | 清空历史 |
| POST | `/export/pdf` | 导出 PDF |
| POST | `/import/upload` | 解析上传表格 |
| POST | `/import/batch-diagnosis` | 批量诊断 |

## 8. 数据与标准说明

标准数据位于 `data/standards/`，当前包含：

- GB8978-1996 污水综合排放标准
- GB18918-2002 城镇污水处理厂污染物排放标准
- GB4287-2012 纺织染整工业水污染物排放标准
- GB3544-2008 制浆造纸工业水污染物排放标准
- GB21900-2008 电镀污染物排放标准
- GB31571-2015 石油化学工业污染物排放标准
- GB31572-2015 合成树脂工业污染物排放标准
- 以及钢铁、煤炭、啤酒、肉类加工、油墨、味精、淀粉、白酒/酒精、乳制品等行业标准。

维护原则：

1. 标准 JSON 是规则引擎判断的事实来源。
2. RAG 检索和 LLM 解释只能辅助说明，不直接决定达标结果。
3. 更新标准时，应补充或更新对应测试用例。
4. 如果有地方标准、排污许可证限值或特别排放限值，应优先于通用标准，并在数据结构中显式标注来源和适用条件。

## 9. 测试

运行全部测试：

```bash
pytest -q
```

当前测试重点：

- 标准加载和缓存；
- 污染物别名解析；
- pH 范围和普通数值限值解析；
- 行业/排放去向到标准等级的匹配；
- 单指标风险和综合风险；
- CSV/Excel 导入；
- 历史记录；
- PDF 导出。

## 10. 后续路线图

### 优先级 P0：演示闭环

- 保证 README、演示样例、启动命令、测试命令完整可用。
- 保证无 LLM Key 时仍能完成规则引擎诊断。
- 增加法规免责声明和“人工复核”提示。

### 优先级 P1：标准数据治理

- 给每个标准 JSON 增加来源、发布日期、实施日期、更新时间。
- 支持地方标准/排污许可证限值覆盖国家标准。
- 增加标准版本选择和变更记录。

### 优先级 P2：工程化

- 将 `frontend/app.py` 继续拆分成页面模块。
- 将 JSON 历史替换为 SQLite，支持并发和查询。
- 增加日志、异常处理和导入数据校验报告。
- 增加 API 集成测试。

### 优先级 P3：产品化

- 用户/项目/企业多租户管理。
- 报告模板自定义。
- 权限与审计日志。
- 部署到内网服务器或云端。

## 11. 已知限制

- 当前法规/标准数据需要人工校验，不能直接作为正式执法或合规结论。
- `data/diagnosis_history.json` 适合单机演示，不适合多人同时写入。
- LLM 输出可能出现不准确解释，必须以规则引擎计算结果和原标准文本为准。
- ChromaDB 本地索引体积可能增长，是否提交到 Git 需要根据项目用途决定。
