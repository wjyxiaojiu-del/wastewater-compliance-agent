"""RAG 向量检索服务 — 基于 ChromaDB + BM25 混合检索"""
import json
import hashlib
import re
from pathlib import Path
from typing import Optional
import chromadb
from chromadb.config import Settings
import jieba

from backend.app.core.config import STANDARDS_DIR
from backend.app.parsers.document_parser import parse_and_chunk

# 注册环保领域专业词汇，提升分词精度
_DOMAIN_WORDS = [
    "化学需氧量", "生化需氧量", "氨氮", "总磷", "总氮", "悬浮物",
    "石油类", "挥发酚", "硫化物", "六价铬", "总铬", "总镍", "总镉",
    "总铅", "总汞", "总砷", "色度", "动植物油", "排放限值", "排放标准",
    "污水处理", "达标排放", "超标倍数", "合规诊断", "整改建议",
    "城镇污水处理厂", "直接排放", "间接排放", "预处理",
]
for w in _DOMAIN_WORDS:
    # 当前依赖环境中的 jieba.add_word 要求 freq 为数字；
    # 使用较高词频确保环保专业词汇不被错误拆分。
    jieba.add_word(w, freq=10000)

# ChromaDB 持久化目录
CHROMA_DIR = Path(__file__).parent.parent.parent.parent / "data" / "chroma_db"

_client = None
_standards_collection = None
_documents_collection = None

# BM25 索引缓存
_bm25_index = None
_bm25_docs = None


def _get_client():
    global _client
    if _client is not None:
        return _client
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    _client = chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False),
    )
    return _client


def _get_standards_collection():
    global _standards_collection
    if _standards_collection is not None:
        return _standards_collection
    client = _get_client()
    _standards_collection = client.get_or_create_collection(
        name="wastewater_standards",
        metadata={"hnsw:space": "cosine"},
    )
    return _standards_collection


def _get_documents_collection():
    global _documents_collection
    if _documents_collection is not None:
        return _documents_collection
    client = _get_client()
    _documents_collection = client.get_or_create_collection(
        name="general_documents",
        metadata={"hnsw:space": "cosine"},
    )
    return _documents_collection


# =====================================================================
# 标准索引（原有功能）
# =====================================================================

def _chunk_standard(standard_data: dict) -> list[dict]:
    """将标准 JSON 切分为可检索的文档块"""
    chunks = []
    std_id = standard_data["standard_id"]
    std_name = standard_data["standard_name"]

    for grade, pollutants in standard_data.get("grade_limits", {}).items():
        for pollutant, limit in pollutants.items():
            if pollutant == "pH":
                if isinstance(limit, dict):
                    limit_text = f"pH 范围 {limit.get('min', 6)}~{limit.get('max', 9)}"
                else:
                    limit_text = f"pH 范围 {limit}"
            else:
                if isinstance(limit, dict):
                    limit_text = f"{limit.get('value')}{limit.get('unit', 'mg/L')}"
                else:
                    limit_text = f"{limit} mg/L"

            doc_text = (
                f"【{std_name}（{std_id}）{grade}】\n"
                f"污染物：{pollutant}\n"
                f"排放限值：{limit_text}\n"
                f"适用行业：{', '.join(standard_data.get('applicable_industries', []))}\n"
                f"备注：{standard_data.get('notes', '')}"
            )

            doc_id = f"{std_id}_{grade}_{pollutant}"
            chunks.append({
                "id": doc_id,
                "text": doc_text,
                "metadata": {
                    "standard_id": std_id,
                    "standard_name": std_name,
                    "grade": grade,
                    "pollutant": pollutant,
                    "limit_text": limit_text,
                    "doc_type": "standard_limit",
                },
            })

    # 标准概述
    overview_text = (
        f"【{std_name}（{std_id}）概述】\n"
        f"标准全称：{standard_data.get('standard_name_en', '')}\n"
        f"发布机构：{standard_data.get('issuer', '')}\n"
        f"实施日期：{standard_data.get('implement_date', '')}\n"
        f"适用范围：{standard_data.get('scope', '')}\n"
        f"备注：{standard_data.get('notes', '')}"
    )
    chunks.append({
        "id": f"{std_id}_overview",
        "text": overview_text,
        "metadata": {
            "standard_id": std_id,
            "standard_name": std_name,
            "grade": "概述",
            "pollutant": "概述",
            "limit_text": "",
            "doc_type": "standard_overview",
        },
    })
    return chunks


def _chunk_pollutant_dictionary(pollutant_dict: dict) -> list[dict]:
    """将污染物字典切分为可检索的文档块"""
    chunks = []
    for name, info in pollutant_dict.items():
        aliases = ", ".join(info.get("aliases", [name]))
        suggestions = "\n".join(f"  - {s}" for s in info.get("treatment_suggestions", []))

        doc_text = (
            f"【污染物：{name}（{info.get('full_name', name)}）】\n"
            f"别名：{aliases}\n"
            f"分类：{info.get('category', '')}\n"
            f"环境意义：{info.get('significance', '')}\n"
            f"超标危害：{info.get('exceed_harm', '')}\n"
            f"治理建议：\n{suggestions}"
        )

        chunks.append({
            "id": f"pollutant_{name}",
            "text": doc_text,
            "metadata": {
                "type": "pollutant_info",
                "pollutant": name,
                "full_name": info.get("full_name", name),
                "category": info.get("category", ""),
                "doc_type": "pollutant_dictionary",
            },
        })
    return chunks


def build_standards_index():
    """构建/重建排放标准向量索引"""
    collection = _get_standards_collection()
    try:
        collection.delete(where={})
    except Exception:
        pass

    all_chunks = []

    # 遍历标准文件
    for std_file in STANDARDS_DIR.glob("*.json"):
        if std_file.name == "pollutant_dictionary.json":
            continue
        with open(std_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        all_chunks.extend(_chunk_standard(data))

    # 污染物字典
    dict_path = STANDARDS_DIR / "pollutant_dictionary.json"
    if dict_path.exists():
        with open(dict_path, "r", encoding="utf-8") as f:
            pollutant_dict = json.load(f)
        all_chunks.extend(_chunk_pollutant_dictionary(pollutant_dict))

    if all_chunks:
        collection.add(
            ids=[c["id"] for c in all_chunks],
            documents=[c["text"] for c in all_chunks],
            metadatas=[c["metadata"] for c in all_chunks],
        )

    return len(all_chunks)


def ensure_standards_index():
    """确保标准索引存在，如果为空则构建"""
    collection = _get_standards_collection()
    if collection.count() == 0:
        build_standards_index()


# =====================================================================
# 通用文档索引（新增）
# =====================================================================

UPLOADS_DIR = Path(__file__).parent.parent.parent.parent / "data" / "uploads"


def index_document(file_path: Path, doc_id: Optional[str] = None) -> dict:
    """索引单个文档到通用知识库"""
    collection = _get_documents_collection()
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

    if doc_id is None:
        doc_id = file_path.stem

    # 先删除旧的同名文档
    try:
        collection.delete(where={"source_file": file_path.name})
    except Exception:
        pass

    # 解析并切分
    chunks = parse_and_chunk(file_path)

    if not chunks:
        return {"status": "empty", "chunks": 0}

    # 添加 doc_id 前缀避免冲突
    for c in chunks:
        c["id"] = f"{doc_id}_{c['id']}"
        c["metadata"]["doc_id"] = doc_id

    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )

    # 重建 BM25 索引
    _invalidate_bm25()

    return {"status": "ok", "chunks": len(chunks), "doc_id": doc_id}


def index_all_uploads() -> dict:
    """索引 uploads 目录下所有文档"""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    files = []
    for f in UPLOADS_DIR.iterdir():
        if f.is_file() and f.suffix.lower() in (
            ".txt", ".md", ".pdf", ".docx", ".json"
        ):
            result = index_document(f)
            total += result.get("chunks", 0)
            files.append(f.name)

    return {"status": "ok", "indexed_files": files, "total_chunks": total}


def list_indexed_documents() -> list[dict]:
    """列出已索引的文档"""
    collection = _get_documents_collection()
    count = collection.count()
    if count == 0:
        return []

    results = collection.get()
    files = {}
    for meta in results.get("metadatas", []):
        fname = meta.get("source_file", "unknown")
        if fname not in files:
            files[fname] = {"source_file": fname, "chunks": 0, "doc_type": meta.get("type", "document_chunk")}
        files[fname]["chunks"] += 1

    return list(files.values())


def delete_document(source_file: str) -> dict:
    """删除指定文档的索引"""
    collection = _get_documents_collection()
    try:
        collection.delete(where={"source_file": source_file})
        _invalidate_bm25()
        return {"status": "ok", "deleted": source_file}
    except Exception as e:
        return {"status": "error", "detail": str(e)}


def clear_documents_index():
    """清空通用文档索引"""
    collection = _get_documents_collection()
    try:
        collection.delete(where={})
    except Exception:
        pass
    _invalidate_bm25()


# =====================================================================
# 混合检索（BM25 + 向量）
# =====================================================================

def _build_bm25_index():
    """构建 BM25 索引"""
    global _bm25_index, _bm25_docs
    from rank_bm25 import BM25Okapi

    collection = _get_documents_collection()
    if collection.count() == 0:
        _bm25_index = None
        _bm25_docs = []
        return

    results = collection.get()
    docs = []
    for doc in results.get("documents", []):
        # 简单中文分词：按字符和常用词分割
        tokens = _tokenize(doc)
        docs.append(tokens)

    if docs:
        _bm25_index = BM25Okapi(docs)
        _bm25_docs = results.get("documents", [])
    else:
        _bm25_index = None
        _bm25_docs = []


def _tokenize(text: str) -> list[str]:
    """中文分词（jieba + 英文/数字拆分）"""
    text = text.lower()
    # 兼容旧版 jieba：部分版本没有 lcut，只提供 cut 生成器。
    words = list(jieba.cut(text))
    tokens = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        parts = re.findall(r'[a-zA-Z]+|\d+|[一-鿿]+', w)
        tokens.extend(parts)
    return tokens


def _invalidate_bm25():
    """使 BM25 缓存失效"""
    global _bm25_index
    _bm25_index = None


def _get_bm25_index():
    if _bm25_index is None:
        _build_bm25_index()
    return _bm25_index, _bm25_docs


def _bm25_search(query: str, top_k: int = 10) -> list[tuple[int, float]]:
    """BM25 检索，返回 (doc_index, score) 列表"""
    index, docs = _get_bm25_index()
    if index is None or not docs:
        return []

    tokens = _tokenize(query)
    if not tokens:
        return []

    scores = index.get_scores(tokens)
    # 取 top_k
    indexed_scores = list(enumerate(scores))
    indexed_scores.sort(key=lambda x: x[1], reverse=True)
    return indexed_scores[:top_k]


def _vector_search(collection, query: str, n_results: int = 10, where: dict = None) -> list[dict]:
    """向量检索"""
    if collection.count() == 0:
        return []

    kwargs = {
        "query_texts": [query],
        "n_results": min(n_results, collection.count()),
    }
    if where:
        kwargs["where"] = where

    results = collection.query(**kwargs)
    docs = []
    if results and results["documents"] and results["documents"][0]:
        for i, doc in enumerate(results["documents"][0]):
            metadata = results["metadatas"][0][i] if results["metadatas"] else {}
            distance = results["distances"][0][i] if results["distances"] else 0
            docs.append({
                "text": doc,
                "metadata": metadata,
                "relevance": round(1 - distance, 4),
                "source": "vector",
            })
    return docs


def hybrid_retrieve(
    query: str,
    n_results: int = 5,
    where: dict = None,
    use_bm25: bool = True,
    rerank: bool = True,
    use_query_expansion: bool = True,
) -> list[dict]:
    """
    混合检索：ChromaDB 向量检索 + BM25 稀疏检索 + 查询扩展 + 重排序
    """
    collection = _get_documents_collection()
    if collection.count() == 0:
        return []

    # 查询扩展：生成同义词变体，提升召回率
    queries = expand_query(query) if use_query_expansion else [query]

    # 向量检索：对所有扩展查询取并集
    vector_results = []
    seen_vec_texts = set()
    for q in queries:
        for r in _vector_search(collection, q, n_results=n_results * 2, where=where):
            key = r["text"][:100]
            if key not in seen_vec_texts:
                seen_vec_texts.add(key)
                vector_results.append(r)

    bm25_results = []

    if use_bm25:
        # BM25 对原始查询和扩展查询分别检索
        seen_bm25_texts = set()
        all_docs = collection.get()  # 只调用一次，不在循环内重复获取
        all_doc_texts = all_docs.get("documents", []) or []
        all_doc_metas = all_docs.get("metadatas", []) or []
        for q in queries:
            bm25_top = _bm25_search(q, top_k=n_results * 2)
            for idx, score in bm25_top:
                if idx < len(all_doc_texts):
                    text = all_doc_texts[idx]
                    key = text[:100]
                    if key not in seen_bm25_texts:
                        seen_bm25_texts.add(key)
                        bm25_results.append({
                            "text": text,
                            "metadata": all_doc_metas[idx] if all_doc_metas else {},
                            "relevance": min(score / 10.0, 1.0),
                            "source": "bm25",
                        })

    # 合并去重
    seen_texts = set()
    merged = []
    for r in vector_results + bm25_results:
        key = r["text"][:100]
        if key not in seen_texts:
            seen_texts.add(key)
            merged.append(r)

    # 简单重排序：基于相关性 + 来源加权
    if rerank:
        def _score(item):
            base = item.get("relevance", 0)
            # vector 结果稍微加权
            if item.get("source") == "vector":
                base *= 1.05
            return base
        merged.sort(key=_score, reverse=True)

    return merged[:n_results]


# =====================================================================
# 兼容原有接口
# =====================================================================

def build_index():
    """构建所有索引（标准 + 通用文档）"""
    std_count = build_standards_index()
    doc_result = index_all_uploads()
    return {
        "standards_chunks": std_count,
        "documents_chunks": doc_result.get("total_chunks", 0),
        "indexed_files": doc_result.get("indexed_files", []),
    }


def ensure_index():
    ensure_standards_index()


def retrieve(query: str, n_results: int = 5, where: dict = None) -> list[dict]:
    """通用检索接口（优先通用文档， fallback 标准库）"""
    # 先查通用文档
    docs = hybrid_retrieve(query, n_results=n_results, where=where)
    if docs:
        return docs

    # fallback 到标准库
    ensure_standards_index()
    collection = _get_standards_collection()
    return _vector_search(collection, query, n_results=n_results, where=where)


def retrieve_for_pollutant(pollutant_name: str, standard_id: str = None, grade: str = None) -> list[dict]:
    """针对特定污染物检索相关标准条款"""
    query = f"{pollutant_name} 排放限值 标准"
    where = {"pollutant": pollutant_name}

    collection = _get_standards_collection()
    if collection.count() == 0:
        ensure_standards_index()

    results = _vector_search(collection, query, n_results=5, where=where)

    # 如果没有精确匹配，放宽条件
    if not results:
        results = _vector_search(collection, query, n_results=5)

    return results


def retrieve_for_treatment(pollutant_name: str) -> list[dict]:
    """检索污染物治理建议"""
    query = f"{pollutant_name} 治理方法 处理工艺 建议"
    # 先查污染物字典
    collection = _get_standards_collection()
    if collection.count() == 0:
        ensure_standards_index()

    results = _vector_search(collection, query, n_results=3)

    # 再查通用文档补充
    docs = hybrid_retrieve(query, n_results=3)

    # 合并去重
    seen = set()
    merged = []
    for r in results + docs:
        key = r["text"][:100]
        if key not in seen:
            seen.add(key)
            merged.append(r)
    return merged[:5]


def retrieve_general(query: str, n_results: int = 5) -> list[dict]:
    """通用知识库检索（用于LLM上下文增强）"""
    return hybrid_retrieve(query, n_results=n_results)


def expand_query(query: str) -> list[str]:
    """查询扩展：生成同义词/相关词"""
    expansions = [query]

    # 常见污染物别名映射
    aliases = {
        "cod": ["化学需氧量", "CODcr"],
        "bod": ["生化需氧量", "BOD5"],
        "nh3-n": ["氨氮", "铵氮", "nh3n"],
        "tp": ["总磷", "磷酸盐"],
        "tn": ["总氮"],
        "ss": ["悬浮物", "悬浮固体"],
    }

    q_lower = query.lower()
    for key, alist in aliases.items():
        if key in q_lower:
            for a in alist:
                expansions.append(query.lower().replace(key, a))
        for a in alist:
            if a in query:
                expansions.append(query.replace(a, key.upper()))

    return list(set(expansions))[:3]
