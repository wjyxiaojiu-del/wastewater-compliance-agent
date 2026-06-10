"""LLM 限值解析器 — 从标准原文（文本/PDF/HTML）中提取排放限值表格"""
import json
import os
import re
import time
from html.parser import HTMLParser
from pathlib import Path

try:
    from PyPDF2 import PdfReader
except ImportError:  # pragma: no cover
    PdfReader = None  # type: ignore[assignment,misc]

from openai import OpenAI

# ---------------------------------------------------------------------------
# LLM 配置（复用环境变量，与 llm_service.py 保持一致）
# ---------------------------------------------------------------------------
_LLM_API_KEY = os.environ.get("LLM_API_KEY", os.environ.get("OPENAI_API_KEY", ""))
_LLM_BASE_URL = os.environ.get("LLM_BASE_URL", os.environ.get("OPENAI_BASE_URL", "https://api.deepseek.com"))
_LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")

_client: OpenAI | None = None


def _get_client() -> OpenAI | None:
    """懒加载 OpenAI 客户端"""
    global _client
    if _client is not None:
        return _client
    if not _LLM_API_KEY:
        return None
    _client = OpenAI(
        api_key=_LLM_API_KEY,
        base_url=_LLM_BASE_URL,
        timeout=60.0,
    )
    return _client


# ---------------------------------------------------------------------------
# LLM 调用（带重试 + JSON 容错）
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """你是一个环保标准数据提取专家。你的任务是从给定的排放标准原文中提取所有污染物排放限值，并输出为严格的 JSON 格式。

输出要求：
1. 只输出纯 JSON，不要包含任何额外说明、注释或 markdown 标记
2. JSON 结构必须严格遵循以下 schema：
{
  "standard_id": "标准编号，如 GB18918-2002",
  "standard_name": "标准名称",
  "grade_limits": {
    "等级名称": {
      "污染物名": {"value": 数值, "unit": "单位"},
      "pH": {"min": 6, "max": 9, "unit": "-"}
    }
  }
}
3. 如果是范围型限值（如 pH），使用 {"min": 下限, "max": 上限, "unit": "-"} 格式
4. 如果是单一限值，使用 {"value": 数值, "unit": "单位"} 格式
5. 保留原文中的所有等级分类和所有污染物
6. 数值必须是数字类型，不能是字符串"""


def _call_llm(system_prompt: str, user_prompt: str, retries: int = 2) -> str | None:
    """调用 LLM，带重试机制"""
    client = _get_client()
    if client is None:
        return None

    for attempt in range(retries + 1):
        try:
            response = client.chat.completions.create(
                model=_LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,  # 低温度保证稳定性
                max_tokens=4000,
            )
            return response.choices[0].message.content
        except Exception as e:
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            print(f"[LLM 限值解析失败] 已重试 {retries} 次: {e}")
            return None


def _extract_json_from_text(raw: str) -> dict | None:
    """从 LLM 返回的文本中提取 JSON，兼容 markdown 包裹等常见情况"""
    if not raw:
        return None

    text = raw.strip()

    # 尝试去掉 markdown ```json ... ``` 包裹
    code_block = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
    if code_block:
        text = code_block.group(1).strip()

    # 直接尝试解析
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # 尝试找到第一个 { 到最后一个 }
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        try:
            return json.loads(text[first_brace: last_brace + 1])
        except json.JSONDecodeError:
            pass

    return None


# ---------------------------------------------------------------------------
# 核心解析函数
# ---------------------------------------------------------------------------

def parse_standard_from_text(text: str, standard_id_hint: str = "") -> dict | None:
    """从标准原文文本中提取限值表格，返回符合目标格式的 dict。

    Args:
        text: 标准原文文本
        standard_id_hint: 可选的标准编号提示，帮助 LLM 更好提取

    Returns:
        符合目标格式的 dict，失败时返回 None
    """
    if not text or not text.strip():
        return None

    hint_line = f"\n已知标准编号：{standard_id_hint}" if standard_id_hint else ""
    user_prompt = f"请从以下标准原文中提取所有污染物排放限值{hint_line}：\n\n{text}"

    raw = _call_llm(_SYSTEM_PROMPT, user_prompt)
    if raw is None:
        return None

    data = _extract_json_from_text(raw)
    if data is None:
        return None

    # 基础校验
    errors = validate_parsed_standard(data)
    if errors:
        print(f"[LLM 限值解析] 校验失败: {errors}")
        return None

    return data


def parse_standard_from_pdf(pdf_path: str, standard_id_hint: str = "") -> dict | None:
    """从 PDF 文件中提取文本，再解析限值。

    Args:
        pdf_path: PDF 文件路径
        standard_id_hint: 可选的标准编号提示

    Returns:
        符合目标格式的 dict，失败时返回 None
    """
    if PdfReader is None:
        print("[LLM 限值解析] PyPDF2 未安装，无法解析 PDF")
        return None

    path = Path(pdf_path)
    if not path.exists():
        print(f"[LLM 限值解析] PDF 文件不存在: {pdf_path}")
        return None

    try:
        reader = PdfReader(str(path))
        pages_text: list[str] = []
        for page in reader.pages:
            content = page.extract_text()
            if content:
                pages_text.append(content)
        full_text = "\n".join(pages_text)
    except Exception as e:
        print(f"[LLM 限值解析] PDF 读取失败: {e}")
        return None

    if not full_text.strip():
        return None

    return parse_standard_from_text(full_text, standard_id_hint)


# ---------------------------------------------------------------------------
# HTML 文本提取（标准库，无额外依赖）
# ---------------------------------------------------------------------------

class _HTMLTextExtractor(HTMLParser):
    """从 HTML 中提取纯文本，忽略 script/style 标签内容"""

    def __init__(self) -> None:
        super().__init__()
        self._result: list[str] = []
        self._skip_tags: set[str] = {"script", "style"}
        self._skip_depth: int = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._skip_tags:
            self._skip_depth += 1
        if tag in ("tr", "p", "div", "br", "li", "th", "td"):
            self._result.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._skip_tags and self._skip_depth > 0:
            self._skip_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            text = data.strip()
            if text:
                self._result.append(text)

    def get_text(self) -> str:
        return "\n".join(self._result)


def parse_standard_from_html(html: str, standard_id_hint: str = "") -> dict | None:
    """从 HTML 字符串中提取纯文本，再解析限值。

    Args:
        html: HTML 字符串
        standard_id_hint: 可选的标准编号提示

    Returns:
        符合目标格式的 dict，失败时返回 None
    """
    if not html or not html.strip():
        return None

    extractor = _HTMLTextExtractor()
    try:
        extractor.feed(html)
    except Exception as e:
        print(f"[LLM 限值解析] HTML 解析失败: {e}")
        return None

    text = extractor.get_text()
    if not text.strip():
        return None

    return parse_standard_from_text(text, standard_id_hint)


# ---------------------------------------------------------------------------
# 校验函数
# ---------------------------------------------------------------------------

def validate_parsed_standard(data: dict) -> list[str]:
    """校验 LLM 输出的 JSON 是否符合标准格式。

    Args:
        data: 待校验的 dict

    Returns:
        错误列表（空列表 = 合法）
    """
    errors: list[str] = []

    if not isinstance(data, dict):
        return ["输入不是 dict 类型"]

    # 必须字段
    for field in ("standard_id", "standard_name", "grade_limits"):
        if field not in data:
            errors.append(f"缺少必须字段: {field}")

    # grade_limits 必须是非空 dict
    grade_limits = data.get("grade_limits")
    if not isinstance(grade_limits, dict):
        errors.append("grade_limits 必须是 dict 类型")
    elif not grade_limits:
        errors.append("grade_limits 不能为空")
    else:
        # 遍历每个等级下的限值
        for grade_name, limits in grade_limits.items():
            if not isinstance(limits, dict):
                errors.append(f"等级 '{grade_name}' 的限值必须是 dict 类型")
                continue
            for pollutant_name, limit_val in limits.items():
                if isinstance(limit_val, (int, float)):
                    # 数值类型直接通过
                    continue
                if isinstance(limit_val, dict):
                    # 必须包含 unit
                    if "unit" not in limit_val:
                        errors.append(f"'{grade_name}.{pollutant_name}' 缺少 unit 字段")
                    # value 或 (min, max) 至少有一组
                    has_value = "value" in limit_val
                    has_range = "min" in limit_val and "max" in limit_val
                    if not has_value and not has_range:
                        errors.append(
                            f"'{grade_name}.{pollutant_name}' 缺少 value 或 min/max"
                        )
                else:
                    errors.append(
                        f"'{grade_name}.{pollutant_name}' 限值类型无效: {type(limit_val).__name__}"
                    )

    return errors


# ---------------------------------------------------------------------------
# 合并函数
# ---------------------------------------------------------------------------

def merge_with_local(parsed: dict, local_dir: Path | None = None) -> dict:
    """将 LLM 解析结果与本地已有标准 JSON 合并。

    本地有的字段保留（不被覆盖），没有的字段从 parsed 中补充。

    Args:
        parsed: LLM 解析出的标准 dict
        local_dir: 本地标准 JSON 目录，默认为 data/standards/

    Returns:
        合并后的 dict
    """
    if local_dir is None:
        local_dir = Path(__file__).resolve().parent.parent / "data" / "standards"

    standard_id = parsed.get("standard_id", "")
    local_file = local_dir / f"{standard_id.replace('-', '_')}.json"

    if not local_file.exists():
        return parsed

    try:
        with open(local_file, encoding="utf-8") as f:
            local_data = json.load(f)
    except Exception:
        return parsed

    return _deep_merge(base=local_data, overlay=parsed)


def _deep_merge(base: dict, overlay: dict) -> dict:
    """深度合并两个 dict。base 中已有的键保留，overlay 中的补充。"""
    result = dict(base)
    for key, overlay_val in overlay.items():
        if key not in result:
            result[key] = overlay_val
        elif isinstance(result[key], dict) and isinstance(overlay_val, dict):
            result[key] = _deep_merge(result[key], overlay_val)
        # 已有值保留，不做覆盖
    return result
