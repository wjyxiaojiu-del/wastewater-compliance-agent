"""通用文档解析器 — 支持 PDF / DOCX / TXT / MD / JSON"""
import json
import re
from pathlib import Path
from typing import Iterator


def _clean_text(text: str) -> str:
    """清理文本：去除多余空白、控制字符"""
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def parse_txt(path: Path) -> str:
    """解析纯文本文件"""
    encodings = ["utf-8", "gbk", "gb2312", "utf-16", "latin-1"]
    for enc in encodings:
        try:
            return _clean_text(path.read_text(encoding=enc))
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ValueError(f"无法解码文本文件: {path}")


def parse_md(path: Path) -> str:
    """解析 Markdown 文件（保留内容语义，去除格式噪音）"""
    text = parse_txt(path)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)         # 去除图片
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)     # 链接保留文本
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)  # 标题标记
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)       # 粗体保留内容
    text = re.sub(r'\*(.+?)\*', r'\1', text)            # 斜体保留内容
    text = re.sub(r'`(.+?)`', r'\1', text)              # 行内代码保留内容
    text = re.sub(r'```[\s\S]*?```', '', text)           # 去除代码块
    text = re.sub(r'^>\s?', '', text, flags=re.MULTILINE)  # 引用标记
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE) # 分隔线
    return _clean_text(text)


def parse_pdf(path: Path) -> str:
    """解析 PDF 文件"""
    try:
        import PyPDF2
    except ImportError:
        raise ImportError("请安装 PyPDF2: pip install PyPDF2")

    text_parts = []
    with open(path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return _clean_text("\n".join(text_parts))


def parse_docx(path: Path) -> str:
    """解析 Word 文档"""
    try:
        import docx
    except ImportError:
        raise ImportError("请安装 python-docx: pip install python-docx")

    doc = docx.Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return _clean_text("\n".join(paragraphs))


def parse_json_standard(path: Path) -> list[dict]:
    """解析标准 JSON 文件，返回文档块列表"""
    data = json.loads(path.read_text(encoding="utf-8"))
    chunks = []

    # 标准概述块
    overview = (
        f"【{data.get('standard_name', '')}（{data.get('standard_id', '')}）】\n"
        f"英文名称：{data.get('standard_name_en', '')}\n"
        f"发布机构：{data.get('issuer', '')}\n"
        f"实施日期：{data.get('implement_date', '')}\n"
        f"适用范围：{data.get('scope', '')}\n"
        f"备注：{data.get('notes', '')}"
    )
    chunks.append({
        "id": f"{data.get('standard_id', 'std')}_overview",
        "text": overview,
        "metadata": {
            "type": "standard_overview",
            "standard_id": data.get("standard_id", ""),
            "standard_name": data.get("standard_name", ""),
            "source_file": path.name,
        },
    })

    # 各等级限值块
    for grade, pollutants in data.get("grade_limits", {}).items():
        for pollutant, limit in pollutants.items():
            if pollutant == "pH":
                limit_text = f"pH 范围 {limit.get('min', 6)}~{limit.get('max', 9)}"
            else:
                limit_text = f"{limit.get('value')}{limit.get('unit', 'mg/L')}"

            doc_text = (
                f"【{data.get('standard_name', '')}（{data.get('standard_id', '')}）{grade}】\n"
                f"污染物：{pollutant}\n"
                f"排放限值：{limit_text}\n"
                f"适用行业：{', '.join(data.get('applicable_industries', []))}\n"
                f"备注：{data.get('notes', '')}"
            )
            chunks.append({
                "id": f"{data.get('standard_id', 'std')}_{grade}_{pollutant}",
                "text": doc_text,
                "metadata": {
                    "type": "standard_limit",
                    "standard_id": data.get("standard_id", ""),
                    "standard_name": data.get("standard_name", ""),
                    "grade": grade,
                    "pollutant": pollutant,
                    "source_file": path.name,
                },
            })

    return chunks


def parse_document(path: Path) -> str:
    """根据后缀自动解析文档，返回全文文本"""
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return parse_txt(path)
    elif suffix in (".md", ".markdown"):
        return parse_md(path)
    elif suffix == ".pdf":
        return parse_pdf(path)
    elif suffix == ".docx":
        return parse_docx(path)
    else:
        # 尝试作为文本读取
        return parse_txt(path)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """按段落切分文本，带重叠窗口"""
    if not text:
        return []

    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if not paragraphs:
        return []

    chunks = []
    current_chunk: list[str] = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para)
        if current_len + para_len > chunk_size and current_chunk:
            chunks.append("\n".join(current_chunk))
            # 保留末尾段落作为重叠（从后往前取）
            overlap_chunk: list[str] = []
            overlap_len = 0
            for p in reversed(current_chunk):
                if overlap_len + len(p) + 1 > overlap:
                    break
                overlap_chunk.append(p)
                overlap_len += len(p) + 1
            overlap_chunk.reverse()
            current_chunk = overlap_chunk
            current_len = overlap_len

        current_chunk.append(para)
        current_len += para_len + 1

    if current_chunk:
        chunks.append("\n".join(current_chunk))

    return chunks


def parse_and_chunk(path: Path, chunk_size: int = 500, overlap: int = 100) -> list[dict]:
    """解析文档并切分为块，返回 [{id, text, metadata}, ...]"""
    suffix = path.suffix.lower()

    # JSON 标准文件特殊处理
    if suffix == ".json" and "standard" in path.name.lower():
        return parse_json_standard(path)

    # 通用文档处理
    text = parse_document(path)
    texts = chunk_text(text, chunk_size, overlap)
    return [
        {
            "id": f"{path.stem}_{i}",
            "text": t,
            "metadata": {
                "type": "document_chunk",
                "source_file": path.name,
                "chunk_index": i,
            },
        }
        for i, t in enumerate(texts)
    ]
