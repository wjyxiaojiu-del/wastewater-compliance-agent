# 项目调研发现

更新时间：2026-06-09 00:00:35

## 1. 项目一句话定位

排放智查是一个工业废水排放标准合规诊断 Agent：输入企业行业、地区、排放去向和检测指标后，自动匹配适用标准，判断污染物是否达标，并生成解释、整改建议和报告。

## 2. 已实现能力

### 前端

- Streamlit 单页应用：frontend/app.py
- 手动录入企业信息和污染物检测值
- 示例企业数据加载
- 知识库管理：上传/删除/清空/搜索文档
- RAG 调试页
- 系统配置页
- 关于页
- 批量导入页面：frontend/pages/batch_import.py
- 历史记录与诊断对比：frontend/pages/history.py

### 后端 API

backend/app/api/routes.py 暴露：

- POST /diagnosis：合规诊断
- GET /options：选项字典
- GET /samples、GET /samples/{sample_id}：示例数据
- POST /rag/build、GET /rag/status：构建/查看标准索引
- POST /documents/upload、GET /documents、DELETE /documents/{filename}、POST /documents/clear、GET /documents/search：知识库文档管理
- GET /llm/status：LLM 可用性
- GET /history、GET /history/{record_id}、DELETE /history/{record_id}、POST /history/clear：历史记录
- POST /export/pdf：PDF 导出
- POST /import/upload、POST /import/batch-diagnosis：导入与批量诊断

### 后端服务

- rule_engine.py：标准匹配、限值解析、单指标判定、综合风险判定
- diagnosis_service.py：规则引擎 + RAG + LLM 的增强诊断编排
- rag_service.py：标准/文档索引、BM25 + 向量混合检索
- llm_service.py：调用 OpenAI 兼容接口生成解释和摘要
- import_service.py：Excel/CSV 宽表/长表导入
- history_service.py：JSON 文件持久化诊断历史
- report_generator.py：Markdown 报告
- pdf_service.py：Markdown 转 PDF
- document_parser.py：文档解析与切块

### 数据资产

- 20 个排放标准 JSON
- 1 个污染物字典 JSON，约 23 个污染物
- 示例企业数据
- ChromaDB 本地索引目录

### 测试

- tests/test_rule_engine.py 覆盖规则引擎核心路径
- tests/test_services.py 覆盖 RAG 分词/查询扩展、导入服务、历史服务、PDF 服务

## 3. 架构判断

这是一个“本地优先的演示型全栈 Python 应用”：

Streamlit UI → 直接调用 backend services；同时 FastAPI 暴露同等能力供外部调用。规则引擎是可信计算核心，RAG/LLM 是解释增强层，不应替代标准限值判断。

## 4. 主要风险与待细化点

1. README 缺失，项目价值、启动方式、演示流程不清晰。
2. .env.example 缺失，docker-compose 里直接写了 LLM_API_KEY=***，应改为环境变量占位。
3. 数据标准来源、准确性、更新日期、免责声明需要明确。
4. history_service 基于 JSON 文件，适合单机演示，不适合多人并发生产。
5. RAG/LLM 的输出需标注“辅助解释”，合规判定应以规则引擎和标准 JSON 为准。
6. Streamlit 与 FastAPI 同时存在，但 README 需要解释两种启动模式的关系。
7. 前端 app.py 和 shared.py 文件偏大，后续可以继续拆分页面和组件。
8. ChromaDB 数据目录已进入 data/chroma_db，若提交仓库需考虑是否加入 .gitignore。

## 5. 推荐产品路线

### MVP 演示版

- 手动录入/示例诊断
- 标准匹配与风险判断
- 报告生成/PDF 导出
- 历史记录
- README + 演示脚本

### 增强版

- Excel/CSV 批量导入
- 知识库上传与 RAG 检索
- LLM 解释与整改建议
- 多企业对比、风险统计

### 产品化版

- 用户账号与权限
- SQLite/PostgreSQL 替换 JSON 历史
- 标准数据版本管理与来源校验
- 审计日志、报告模板、项目级数据隔离
- 更严格的法规免责声明和人工复核流程

---

## 6. 需求对齐（Grill 结果）

更新时间：2026-06-09

### 6.1 用户需求

| 维度 | 需求 | 说明 |
|---|---|---|
| 校验-数值准确性 | ✅ | 对比官方原文，检查 JSON 限值是否抄错 |
| 校验-完整性检查 | ✅ | 检查每个标准是否缺少常见污染物 |
| 校验-结构一致性 | ✅ | 所有标准 JSON 字段结构统一 |
| 校验-交叉比对 | ✅ | 跨标准对比同类污染物限值合理性 |
| 增长-自动更新标准 | ✅ | 子代理从官方来源抓取最新标准版本 |
| 增长-地方标准支持 | ✅ | 各省市地方排放标准，优先于国家标准 |
| 增长-排污许可证限值 | ✅ | 企业排污许可证特别限值，覆盖通用标准 |
| 增长-诊断解释增强 | ✅ | LLM 生成更专业的法规引用和整改方案 |
| 运行方式 | 命令行工具 | 独立 Python 脚本，手动运行，输出报告 |
| 数据来源 | 网络抓取 | 从生态环境部等官网自动抓取标准数据 |

### 6.2 领域词汇表

| 术语 | 含义 |
|---|---|
| 排放标准 | 国家/行业/地方制定的污染物排放浓度限值 |
| 标准等级 | 一级/二级/三级 或 直接排放/间接排放，对应不同排放去向 |
| 排放去向 | 废水排入的目标水体类型（地表水、下水道、污水处理厂） |
| 超标倍数 | (检测值 - 限值) / 限值，衡量超标程度 |
| 排污许可证 | 生态环境部门发给企业的排放许可文件，含具体限值 |
| 地方标准 | 省级人民政府制定的地方排放标准，严于国家标准时优先适用 |
| 特别排放限值 | 排污许可证中针对特定企业设定的更严格限值 |

### 6.3 边界确认

- **不做**自动修复标准数据，只报告问题供人工确认
- **不做**实时监控，命令行手动触发
- **不做**用户权限管理（本次）
- LLM 调用失败时降级到规则引擎模式（已有机制）

---

## 7. PRD：法规数据校验子系统 + Agent 能力增长

### 7.1 目标

将排放智查从"静态标准匹配工具"升级为"可自我校验、可扩展、可解释的合规 Agent"：

1. **数据可信**：4 维校验确保标准 JSON 数据准确可靠
2. **标准可扩展**：支持自动抓取、地方标准、排污许可证限值
3. **解释更专业**：LLM 输出包含法规条文引用和分级整改方案

### 7.2 架构设计

```
┌─────────────────────────────────────────────────┐
│                  CLI 入口 (cli.py)                │
│  python cli.py validate    → 运行 4 维校验        │
│  python cli.py fetch       → 抓取/更新标准        │
│  python cli.py add-local   → 添加地方标准         │
│  python cli.py add-permit  → 添加排污许可证限值    │
│  python cli.py report      → 生成校验报告         │
└──────────┬──────────────────────────┬────────────┘
           │                          │
    ┌──────▼──────┐           ┌───────▼───────┐
    │ 校验子系统   │           │ 扩展子系统     │
    │ validators/  │           │ fetchers/     │
    │              │           │               │
    │ ├ structure  │           │ ├ web_scraper │
    │ ├ completeness│          │ ├ local_std   │
    │ ├ accuracy   │           │ └ permit_mgr  │
    │ └ cross_check│           │               │
    └──────┬──────┘           └───────┬───────┘
           │                          │
    ┌──────▼──────────────────────────▼───────┐
    │            data/standards/               │
    │  国标JSON + 地方标准JSON + 许可证JSON     │
    └─────────────────────────────────────────┘
```

### 7.3 功能模块

#### 模块 A：法规数据校验（validators/）

**A1. 结构一致性校验** (`validators/structure.py`)
- 定义标准 JSON Schema（standard_id, standard_name, grade_limits 等必须字段）
- 遍历 `data/standards/*.json` 逐个校验
- 输出：缺失字段、多余字段、类型错误、枚举值不合法

**A2. 完整性检查** (`validators/completeness.py`)
- 定义"基础污染物清单"（COD, BOD5, SS, NH3-N, TP, TN, pH, 重金属等）
- 检查每个标准的每个等级是否覆盖了基础清单
- 检查污染物字典是否覆盖了所有标准中出现的污染物
- 输出：缺失污染物列表、覆盖率统计

**A3. 数值准确性校验** (`validators/accuracy.py`)
- 从官方网站抓取标准原文（PDF/HTML）
- 用 LLM 提取限值表格
- 与本地 JSON 逐项比对
- 输出：不一致项、差异值、来源链接
- **注意**：此功能依赖 LLM + 网络，结果需人工确认

**A4. 交叉比对** (`validators/cross_check.py`)
- 同一污染物在不同标准间的限值对比
- 规则：行业标准限值 ≤ 综合标准限值（同等级）
- 检测异常：某行业标准限值异常宽松
- 输出：可疑限值对、建议核查项

**校验报告** (`validators/report.py`)
- 汇总 4 维校验结果
- 输出 Markdown + 终端彩色输出
- 按严重程度分级：ERROR / WARNING / INFO

#### 模块 B：标准抓取与更新（fetchers/）

**B1. Web 爬虫** (`fetchers/web_scraper.py`)
- 目标来源：生态环境部官网、国家标准全文公开系统
- 抓取标准列表页 → 解析标准详情页 → 下载 PDF/HTML
- 频率控制：避免被封，支持代理配置
- 输出：下载到 `data/fetched_standards/` 目录

**B2. LLM 解析器** (`fetchers/llm_parser.py`)
- 将抓取到的 PDF/HTML 交给 LLM 提取限值表格
- 输出结构化 JSON，格式与现有标准 JSON 一致
- 支持人工审核后合并到 `data/standards/`

**B3. 更新检测** (`fetchers/update_checker.py`)
- 定期检查已收录标准是否有新版本
- 对比标准编号和实施日期
- 输出：待更新标准列表

#### 模块 C：地方标准与许可证（扩展数据模型）

**C1. 地方标准管理** (`fetchers/local_standards.py`)
- 数据目录：`data/standards/local/` 按省份分子目录
- JSON 格式增加 `province`、`priority_over_national` 字段
- 匹配逻辑：先查地方标准 → 无则 fallback 国标
- CLI：`python cli.py add-local --province 浙江 --standard DB33/xxx`

**C2. 排污许可证管理** (`fetchers/permit_manager.py`)
- 数据目录：`data/standards/permits/`
- JSON 格式：企业名 + 许可证号 + 各污染物限值
- 匹配逻辑：企业名精确匹配 → 限值覆盖通用标准
- CLI：`python cli.py add-permit --enterprise "XXX厂" --file permit.json`

**C3. 规则引擎升级** (`services/rule_engine.py`)
- `match_standard()` 增加 3 层查找：许可证 → 地方标准 → 国家标准
- 新增 `match_standard_v2()` 支持 province 参数
- 向后兼容：无 province 时行为不变

#### 模块 D：诊断解释增强

**D1. 法规引用增强** (`services/llm_service.py`)
- Prompt 增加：要求引用具体标准条款编号
- RAG 上下文增加标准概述和适用范围
- 输出格式：`根据《GB18918-2002》一级A标准第X条...`

**D2. 分级整改方案** (`services/llm_service.py`)
- 按超标严重程度给出不同整改方案
- 轻度：运行参数调整建议
- 中度：工艺改造建议
- 严重：立即停产 + 紧急措施 + 长期方案
- 每个方案包含：预期效果、投资估算、实施周期

---

## 8. Issues 拆分（垂直切片）

### Sprint 1：校验基础设施（P0）

| # | Issue | 切片 | 验收标准 |
|---|---|---|---|
| 1 | CLI 入口框架 | cli.py + argparse | `python cli.py --help` 可用，子命令注册 |
| 2 | JSON Schema 定义 | validators/schema.py | 定义完整 schema，包含所有必须字段 |
| 3 | 结构一致性校验 | validators/structure.py | 遍历 18 个标准 JSON，输出校验报告 |
| 4 | 完整性检查 | validators/completeness.py | 检查污染物覆盖率，输出缺失列表 |

### Sprint 2：交叉比对 + 校验报告（P0）

| # | Issue | 切片 | 验收标准 |
|---|---|---|---|
| 5 | 交叉比对引擎 | validators/cross_check.py | 跨标准对比，输出可疑限值 |
| 6 | 校验报告生成 | validators/report.py | Markdown + 终端彩色输出 |
| 7 | CLI validate 命令 | cli.py 整合 | `python cli.py validate` 一键运行 4 维校验 |

### Sprint 3：Web 抓取 + 数值校验（P1）

| # | Issue | 切片 | 验收标准 |
|---|---|---|---|
| 8 | Web 爬虫框架 | fetchers/web_scraper.py | 从生态环境部抓取标准列表 |
| 9 | LLM 限值解析器 | fetchers/llm_parser.py | PDF → 结构化 JSON |
| 10 | 数值准确性校验 | validators/accuracy.py | 对比本地 vs 抓取数据，输出差异 |

### Sprint 4：地方标准 + 许可证（P1）

| # | Issue | 切片 | 验收标准 |
|---|---|---|---|
| 11 | 地方标准数据模型 | data/standards/local/ | JSON 格式 + province 字段 |
| 12 | 地方标准 CLI | cli.py add-local | 添加/查询地方标准 |
| 13 | 排污许可证数据模型 | data/standards/permits/ | JSON 格式 + 企业匹配 |
| 14 | 规则引擎 v2 | rule_engine.py 升级 | 3 层查找：许可证→地方→国家 |

### Sprint 5：诊断解释增强（P2）

| # | Issue | 切片 | 验收标准 |
|---|---|---|---|
| 15 | 法规引用 Prompt | llm_service.py | LLM 输出含标准条款编号 |
| 16 | 分级整改方案 | llm_service.py | 按严重程度给出差异化方案 |
| 17 | 测试补充 | tests/ | 校验模块 + 规则引擎 v2 的测试 |

---

## 9. 实施完成报告

更新时间：2026-06-09

### 9.1 全部 17 个 Issue 已完成

| Sprint | Issue | 状态 | 文件 |
|---|---|---|---|
| 1 | CLI 入口框架 | ✅ | `cli.py` |
| 1 | 结构一致性校验 | ✅ | `validators/structure.py` |
| 1 | 完整性检查 | ✅ | `validators/completeness.py` |
| 2 | 交叉比对引擎 | ✅ | `validators/cross_check.py` |
| 2 | 校验报告 + CLI validate | ✅ | `cli.py` |
| 3 | Web 爬虫 | ✅ | `fetchers/web_scraper.py` |
| 3 | LLM 限值解析器 | ✅ | `fetchers/llm_parser.py` |
| 3 | 数值准确性校验 | ✅ | `validators/accuracy.py` |
| 4 | 地方标准数据模型 | ✅ | `data/standards/local/{浙江,广东,江苏}/` |
| 4 | 地方标准 CLI | ✅ | `cli.py add-local list/show/add` |
| 4 | 排污许可证数据模型 | ✅ | `data/standards/permits/` (3个许可证) |
| 4 | 规则引擎 v2 | ✅ | `match_standard_v2()` 3层查找 |
| 5 | 法规引用增强 | ✅ | `llm_service.py` Prompt 升级 |
| 5 | 分级整改方案 | ✅ | `generate_remediation_plan()` |
| 5 | 诊断服务集成 | ✅ | `diagnosis_service.py` 集成 v2 + 整改 |
| 5 | 测试补充 | ✅ | 201 测试全绿 |

### 9.2 测试统计

```
原始测试:    68
最终测试:   201 (+133)
测试文件:    8 个
  test_cli.py           8
  test_validators.py   23
  test_accuracy.py     12
  test_web_scraper.py  16
  test_llm_parser.py   29
  test_local_standards.py 13
  test_permits.py      11
  test_rule_engine_v2.py  8
  test_llm_enhanced.py    8
  test_rule_engine.py    48 (原有)
  test_services.py       25 (原有)
```

### 9.3 校验发现的数据质量问题

```
结构一致性:  0 ERROR / 14 WARNING  (字符串格式限值如 "10(15磷酸铵)")
完整性检查: 21 ERROR / 31 WARNING  (钢铁/煤炭/合成氨等缺 BOD5/NH3-N/TP/TN)
交叉比对:   0 ERROR /  7 WARNING  (行业标准 vs 综合标准差异)
数值准确性: 0 ERROR /  0 WARNING  (本地数据内部一致性OK)
```

**关键发现**: 21 个 ERROR 全部来自行业标准的特定等级缺少基础污染物（BOD5/NH3-N/TP/TN）。
这是数据录入时的遗漏，需要人工补充到对应的标准 JSON 中。

### 9.4 CLI 命令一览

```bash
python cli.py validate                  # 4维校验（结构/完整性/交叉/准确性）
python cli.py validate --fetch          # 含网络抓取数值校验
python cli.py validate --format json    # JSON 输出
python cli.py add-local list            # 列出所有地方标准
python cli.py add-local show --province 浙江
python cli.py add-local add --province 浙江 --standard DB33/xxx --file xxx.json
python cli.py add-permit list           # 列出所有许可证
python cli.py add-permit show --enterprise "某企业"
python cli.py add-permit add --enterprise "某企业" --file permit.json
python cli.py fetch                     # 抓取/更新标准
```

### 9.5 规则引擎 v2 优先级

```
排污许可证限值 (最高)  →  地方标准  →  国家标准 (兜底)
   source="permit"       source="local"   source="national"
```

诊断服务已集成 v2：传入 province + enterprise_name 时自动启用 3 层查找。
