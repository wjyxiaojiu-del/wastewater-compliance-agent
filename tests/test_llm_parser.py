"""LLM 限值解析器单元测试"""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from fetchers.llm_parser import (
    parse_standard_from_html,
    parse_standard_from_pdf,
    parse_standard_from_text,
    merge_with_local,
    validate_parsed_standard,
    _extract_json_from_text,
)


# =====================================================================
# validate_parsed_standard
# =====================================================================

class TestValidateParsedStandard:
    def test_valid_data_returns_empty_list(self):
        """合法数据应返回空错误列表"""
        data = {
            "standard_id": "GB18918-2002",
            "standard_name": "城镇污水处理厂污染物排放标准",
            "grade_limits": {
                "一级A标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                    "pH": {"min": 6, "max": 9, "unit": "-"},
                },
                "一级B标准": {
                    "BOD5": {"value": 10, "unit": "mg/L"},
                },
            },
        }
        errors = validate_parsed_standard(data)
        assert errors == []

    def test_numeric_limit_valid(self):
        """数值类型限值应合法"""
        data = {
            "standard_id": "TEST",
            "standard_name": "测试标准",
            "grade_limits": {
                "一级": {
                    "COD": 50,  # 直接数值
                },
            },
        }
        errors = validate_parsed_standard(data)
        assert errors == []

    def test_missing_required_fields(self):
        """缺少必须字段应返回错误"""
        data = {"standard_id": "X"}
        errors = validate_parsed_standard(data)
        assert len(errors) >= 2
        field_names = " ".join(errors)
        assert "standard_name" in field_names
        assert "grade_limits" in field_names

    def test_empty_grade_limits(self):
        """空 grade_limits 应返回错误"""
        data = {
            "standard_id": "X",
            "standard_name": "Y",
            "grade_limits": {},
        }
        errors = validate_parsed_standard(data)
        assert any("grade_limits" in e and "空" in e for e in errors)

    def test_grade_limits_not_dict(self):
        """grade_limits 非 dict 应返回错误"""
        data = {
            "standard_id": "X",
            "standard_name": "Y",
            "grade_limits": "not a dict",
        }
        errors = validate_parsed_standard(data)
        assert any("grade_limits" in e for e in errors)

    def test_limit_missing_unit(self):
        """限值 dict 缺少 unit 应返回错误"""
        data = {
            "standard_id": "X",
            "standard_name": "Y",
            "grade_limits": {
                "一级": {
                    "COD": {"value": 50},  # 缺 unit
                },
            },
        }
        errors = validate_parsed_standard(data)
        assert any("unit" in e for e in errors)

    def test_limit_missing_value_and_range(self):
        """限值 dict 既无 value 也无 min/max 应返回错误"""
        data = {
            "standard_id": "X",
            "standard_name": "Y",
            "grade_limits": {
                "一级": {
                    "COD": {"unit": "mg/L"},
                },
            },
        }
        errors = validate_parsed_standard(data)
        assert any("value" in e or "min" in e for e in errors)

    def test_input_not_dict(self):
        """非 dict 输入应返回错误"""
        errors = validate_parsed_standard("not a dict")  # type: ignore[arg-type]
        assert len(errors) == 1

    def test_invalid_limit_value_type(self):
        """限值类型为 list 等无效类型应返回错误"""
        data = {
            "standard_id": "X",
            "standard_name": "Y",
            "grade_limits": {
                "一级": {
                    "COD": [50, "mg/L"],
                },
            },
        }
        errors = validate_parsed_standard(data)
        assert any("类型无效" in e for e in errors)


# =====================================================================
# _extract_json_from_text
# =====================================================================

class TestExtractJsonFromText:
    def test_plain_json(self):
        raw = '{"standard_id": "X"}'
        result = _extract_json_from_text(raw)
        assert result == {"standard_id": "X"}

    def test_markdown_wrapped(self):
        raw = '```json\n{"standard_id": "X"}\n```'
        result = _extract_json_from_text(raw)
        assert result == {"standard_id": "X"}

    def test_text_with_json_embedded(self):
        raw = 'Here is the result:\n{"standard_id": "X"}\nDone.'
        result = _extract_json_from_text(raw)
        assert result == {"standard_id": "X"}

    def test_no_json(self):
        result = _extract_json_from_text("no json here")
        assert result is None

    def test_empty_string(self):
        result = _extract_json_from_text("")
        assert result is None


# =====================================================================
# parse_standard_from_text — 无 LLM 环境
# =====================================================================

class TestParseStandardFromTextNoLLM:
    def test_returns_none_when_no_api_key(self):
        """无 API key 时应返回 None，不崩溃"""
        with patch("fetchers.llm_parser._LLM_API_KEY", ""):
            result = parse_standard_from_text("some standard text")
            assert result is None

    def test_returns_none_when_client_is_none(self):
        """客户端创建失败时应返回 None"""
        with patch("fetchers.llm_parser._get_client", return_value=None):
            result = parse_standard_from_text("some text")
            assert result is None

    def test_returns_none_for_empty_text(self):
        """空文本应返回 None"""
        result = parse_standard_from_text("")
        assert result is None

    def test_returns_none_for_whitespace_only(self):
        """纯空白文本应返回 None"""
        result = parse_standard_from_text("   \n\t  ")
        assert result is None


# =====================================================================
# parse_standard_from_text — 有 LLM mock
# =====================================================================

def _make_llm_json_response() -> str:
    """构造一个合法的 LLM 返回 JSON"""
    return json.dumps({
        "standard_id": "GB18918-2002",
        "standard_name": "城镇污水处理厂污染物排放标准",
        "grade_limits": {
            "一级A标准": {
                "COD": {"value": 50, "unit": "mg/L"},
                "BOD5": {"value": 10, "unit": "mg/L"},
            },
        },
    }, ensure_ascii=False)


class TestParseStandardFromTextWithLLM:
    def test_success(self):
        """LLM 返回合法 JSON 时应正确解析"""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = _make_llm_json_response()
        mock_client.chat.completions.create.return_value = mock_response

        with (
            patch("fetchers.llm_parser._get_client", return_value=mock_client),
            patch("fetchers.llm_parser._LLM_API_KEY", "fake-key"),
        ):
            result = parse_standard_from_text("标准原文", "GB18918-2002")

        assert result is not None
        assert result["standard_id"] == "GB18918-2002"
        assert "COD" in result["grade_limits"]["一级A标准"]

    def test_llm_returns_none(self):
        """LLM 调用失败应返回 None"""
        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = Exception("API error")

        with (
            patch("fetchers.llm_parser._get_client", return_value=mock_client),
            patch("fetchers.llm_parser._LLM_API_KEY", "fake-key"),
        ):
            result = parse_standard_from_text("some text")

        assert result is None

    def test_llm_returns_invalid_json(self):
        """LLM 返回非法 JSON 应返回 None"""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "this is not json at all"
        mock_client.chat.completions.create.return_value = mock_response

        with (
            patch("fetchers.llm_parser._get_client", return_value=mock_client),
            patch("fetchers.llm_parser._LLM_API_KEY", "fake-key"),
        ):
            result = parse_standard_from_text("some text")

        assert result is None


# =====================================================================
# parse_standard_from_html
# =====================================================================

class TestParseStandardFromHTML:
    def test_extracts_text_from_html(self):
        """HTML 应被正确转换为纯文本后调用 LLM"""
        html = "<html><body><p>COD: 50mg/L</p></body></html>"

        with patch("fetchers.llm_parser.parse_standard_from_text") as mock_parse:
            mock_parse.return_value = {"standard_id": "X", "standard_name": "Y", "grade_limits": {"a": {"b": 1}}}
            result = parse_standard_from_html(html, "TEST")

        assert result is not None
        call_args = mock_parse.call_args
        extracted_text = call_args[0][0]
        assert "COD" in extracted_text

    def test_empty_html_returns_none(self):
        result = parse_standard_from_html("")
        assert result is None

    def test_strips_script_tags(self):
        """script 标签内容应被排除"""
        html = '<html><script>var x=1;</script><body>COD: 50</body></html>'

        with patch("fetchers.llm_parser.parse_standard_from_text") as mock_parse:
            mock_parse.return_value = None
            parse_standard_from_html(html)

        call_args = mock_parse.call_args
        extracted_text = call_args[0][0]
        assert "var x" not in extracted_text
        assert "COD" in extracted_text


# =====================================================================
# parse_standard_from_pdf
# =====================================================================

class TestParseStandardFromPDF:
    def test_nonexistent_file_returns_none(self):
        result = parse_standard_from_pdf("/nonexistent/file.pdf")
        assert result is None

    def test_calls_text_parser(self, tmp_path):
        """PDF 文件存在时应提取文本并调用 parse_standard_from_text"""
        # 创建一个简单的 PDF 模拟文件（用 mock）
        with patch("fetchers.llm_parser.PdfReader") as mock_reader_cls:
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "COD: 50 mg/L"
            mock_reader = MagicMock()
            mock_reader.pages = [mock_page]
            mock_reader_cls.return_value = mock_reader

            fake_path = tmp_path / "test.pdf"
            fake_path.write_bytes(b"fake pdf content")

            with patch("fetchers.llm_parser.parse_standard_from_text") as mock_parse:
                mock_parse.return_value = {"standard_id": "X", "standard_name": "Y", "grade_limits": {"a": {"b": 1}}}
                result = parse_standard_from_pdf(str(fake_path), "TEST")

        assert result is not None
        mock_parse.assert_called_once()
        assert "COD" in mock_parse.call_args[0][0]


# =====================================================================
# merge_with_local
# =====================================================================

class TestMergeWithLocal:
    def test_merge_adds_missing_fields(self, tmp_path):
        """本地有的字段保留，LLM 解析的补充"""
        local_data = {
            "standard_id": "GB18918-2002",
            "standard_name": "城镇污水处理厂污染物排放标准",
            "issuer": "国家环境保护总局",  # 本地有
            "grade_limits": {
                "一级A标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                },
            },
        }
        local_file = tmp_path / "GB18918_2002.json"
        local_file.write_text(json.dumps(local_data, ensure_ascii=False), encoding="utf-8")

        parsed = {
            "standard_id": "GB18918-2002",
            "standard_name": "城镇污水处理厂污染物排放标准",  # 重复，不覆盖
            "grade_limits": {
                "一级A标准": {
                    "COD": {"value": 50, "unit": "mg/L"},  # 重复，不覆盖
                    "BOD5": {"value": 10, "unit": "mg/L"},  # 新增
                },
            },
        }

        result = merge_with_local(parsed, local_dir=tmp_path)
        assert result["issuer"] == "国家环境保护总局"
        assert "BOD5" in result["grade_limits"]["一级A标准"]
        assert "COD" in result["grade_limits"]["一级A标准"]

    def test_no_local_file_returns_parsed(self, tmp_path):
        """本地无对应文件时直接返回 parsed"""
        parsed = {
            "standard_id": "FAKE-STANDARD",
            "standard_name": "测试",
            "grade_limits": {},
        }
        result = merge_with_local(parsed, local_dir=tmp_path)
        assert result == parsed

    def test_local_value_not_overwritten(self, tmp_path):
        """本地已有的值不应被覆盖"""
        local_data = {
            "standard_id": "X",
            "standard_name": "本地名称",
            "grade_limits": {"一级": {"COD": {"value": 100, "unit": "mg/L"}}},
        }
        local_file = tmp_path / "X.json"
        local_file.write_text(json.dumps(local_data, ensure_ascii=False), encoding="utf-8")

        parsed = {
            "standard_id": "X",
            "standard_name": "LLM名称",
            "grade_limits": {"一级": {"COD": {"value": 999, "unit": "mg/L"}}},
        }
        result = merge_with_local(parsed, local_dir=tmp_path)
        # 本地名称保留
        assert result["standard_name"] == "本地名称"
        # 本地限值保留
        assert result["grade_limits"]["一级"]["COD"]["value"] == 100
