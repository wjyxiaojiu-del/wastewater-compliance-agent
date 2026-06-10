# wastewater-compliance-agent 项目细化计划

创建时间：2026-06-09 00:00:35
项目路径：C:\Users\wangjunyi\wastewater-compliance-agent
用户原路径：E:\Project coding\wastewater-compliance-agent（当前工具环境未挂载 E 盘，发现可见副本位于 C 盘用户目录）

## 目标

把当前“排放智查 - 工业废水排放标准合规诊断 Agent”从可运行原型细化为结构清晰、可演示、可继续迭代的项目：

1. 明确产品定位、用户、核心流程和边界。
2. 梳理后端规则引擎、RAG、LLM、历史、导入导出等模块职责。
3. 补齐项目文档、开发命令、环境变量说明和演示路径。
4. 给出后续迭代优先级，避免盲目堆功能。

## 当前识别到的技术栈

- 后端：FastAPI + Pydantic v2
- 前端：Streamlit
- 核心服务：规则引擎、RAG 检索、LLM 解释、报告生成、PDF 导出、历史记录、批量导入
- 检索：ChromaDB + BM25 混合检索
- 文档解析：TXT / MD / JSON / PDF / DOCX
- 数据：data/standards 标准 JSON，data/samples 示例企业，data/diagnosis_history.json 历史记录
- 测试：pytest
- 部署：Dockerfile + docker-compose.yml

## 阶段计划

### Phase 1：项目体检与现状梳理 [已完成]

- [x] 验证项目路径
- [x] 识别目录结构和技术栈
- [x] 摘要关键模块、路由、测试和数据资产

### Phase 2：补齐项目说明文档 [已完成]

- [x] 创建 README.md，包含定位、功能、架构、启动、测试、演示流程
- [x] 创建 CLAUDE.md，记录项目约定和后续给 AI Agent 的开发规则
- [x] 创建 .env.example，避免 docker-compose 暴露真实/占位密钥

### Phase 3：产品与功能细化 [已完成]

- [x] 明确用户画像：环保顾问 / 企业环保负责人 / 学生演示
- [x] 明确主流程：录入/导入检测数据 → 标准匹配 → 合规判定 → RAG/LLM 解释 → 报告导出 → 历史追踪
- [x] 增加 Roadmap：MVP、增强版、产品化版
- [x] 标注数据可信度与法规免责声明

### Phase 4：工程质量检查 [已完成]

- [x] 运行 pytest：68 passed, 6 warnings
- [x] 检查导入路径与启动命令
- [x] 检查 Docker 配置基本可读性
- [x] 识别明显风险：硬编码配置、历史 JSON 并发写入、标准数据准确性、LLM 密钥管理

### Phase 5：交付总结 [已完成]

- [x] 列出新增/修改文件
- [x] 列出已验证结果
- [x] 列出下一步建议

## 重要发现

详见 findings.md。

## 错误记录

| 时间 | 错误/现象 | 原因 | 处理 |
|---|---|---|---|
| 2026-06-09 00:00:35 | /e 与 /mnt/e 下找不到项目 | 当前工具环境未挂载 E 盘 | 在可见文件系统搜索到 C:\Users\wangjunyi\wastewater-compliance-agent |
| 2026-06-09 00:00:35 | terminal 使用 Windows 原生 workdir 失败 | 当前 shell 是 bash/WSL 风格，不接受 C:\Users... 作为 cwd | 改用 Python pathlib 读取 Windows 根路径 |
