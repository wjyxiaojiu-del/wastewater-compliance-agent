"""RAG 服务 + 导入服务 + 历史服务 单元测试"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))


# =====================================================================
# RAG — tokenize / expand_query
# =====================================================================

class TestTokenize:
    def test_chinese(self):
        from backend.app.services.rag_service import _tokenize
        tokens = _tokenize("化学需氧量超标处理")
        assert "化学需氧量" in tokens
        assert "超标" in tokens

    def test_english(self):
        from backend.app.services.rag_service import _tokenize
        tokens = _tokenize("COD BOD5 SS")
        assert "cod" in tokens
        # jieba 可能把 BOD5 拆成 bod + 5，或保留为 bod5
        assert "bod" in tokens or "bod5" in tokens

    def test_mixed(self):
        from backend.app.services.rag_service import _tokenize
        tokens = _tokenize("COD 超标如何处理")
        assert "cod" in tokens
        assert "超标" in tokens

    def test_empty(self):
        from backend.app.services.rag_service import _tokenize
        assert _tokenize("") == []


class TestExpandQuery:
    def test_cod_expansion(self):
        from backend.app.services.rag_service import expand_query
        result = expand_query("COD 超标")
        assert len(result) >= 2
        # 应包含原查询和至少一个扩展
        assert any("COD" in q for q in result)

    def test_chinese_alias(self):
        from backend.app.services.rag_service import expand_query
        result = expand_query("化学需氧量 超标")
        assert len(result) >= 2

    def test_no_expansion(self):
        from backend.app.services.rag_service import expand_query
        result = expand_query("废水处理工艺")
        assert len(result) >= 1


# =====================================================================
# Import Service
# =====================================================================

class TestImportService:
    def test_parse_csv_wide(self):
        from backend.app.services.import_service import parse_csv_content, convert_to_diagnosis_requests
        csv = "enterprise_name,industry,province,COD,BOD5,SS\nTestCo,Chemical,JS,100,30,50".encode("utf-8")
        rows = parse_csv_content(csv)
        assert len(rows) == 1
        results = convert_to_diagnosis_requests(rows)
        assert len(results) == 1
        assert len(results[0]["pollutants"]) == 3

    def test_parse_csv_long(self):
        from backend.app.services.import_service import parse_csv_content, convert_to_diagnosis_requests
        csv = (
            "enterprise_name,industry,pollutant_name,value,unit\n"
            "TestCo,Chemical,COD,100,mg/L\n"
            "TestCo,Chemical,BOD5,30,mg/L"
        ).encode("utf-8")
        rows = parse_csv_content(csv)
        results = convert_to_diagnosis_requests(rows)
        assert len(results) == 1
        assert len(results[0]["pollutants"]) == 2

    def test_parse_csv_multiple_enterprises(self):
        from backend.app.services.import_service import parse_csv_content, convert_to_diagnosis_requests
        csv = (
            "enterprise_name,industry,province,COD\n"
            "Co1,Chemical,JS,100\n"
            "Co2,Textile,ZJ,200"
        ).encode("utf-8")
        rows = parse_csv_content(csv)
        results = convert_to_diagnosis_requests(rows)
        assert len(results) == 2

    def test_parse_csv_empty(self):
        from backend.app.services.import_service import parse_csv_content
        csv = "enterprise_name,COD\n".encode("utf-8")
        rows = parse_csv_content(csv)
        assert len(rows) == 0

    def test_column_aliases(self):
        from backend.app.services.import_service import parse_csv_content
        csv = "企业名称,行业,检测值\nCo,Chemical,100".encode("utf-8")
        rows = parse_csv_content(csv)
        assert "enterprise_name" in rows[0]

    def test_zero_values_filtered(self):
        from backend.app.services.import_service import convert_to_diagnosis_requests
        rows = [{"enterprise_name": "T", "industry": "I", "province": "P",
                 "discharge_type": "排入城镇下水道",
                 "pollutants": [{"name": "COD", "value": 0, "unit": "mg/L"}]}]
        results = convert_to_diagnosis_requests(rows)
        # value=0 should be filtered out
        assert len(results[0]["pollutants"]) == 0


# =====================================================================
# History Service
# =====================================================================

class TestHistoryService:
    @pytest.fixture(autouse=True)
    def cleanup(self):
        from backend.app.services.history_service import clear_history
        clear_history()
        yield
        clear_history()

    def test_save_and_retrieve(self):
        from backend.app.services.rule_engine import run_diagnosis
        from backend.app.services.history_service import save_diagnosis, get_history
        from backend.app.models.data_models import DiagnosisRequest, PollutantInput

        req = DiagnosisRequest(
            enterprise_name="HTest", industry="化工", province="JS",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[PollutantInput(name="COD", value=100, unit="mg/L")],
        )
        result = run_diagnosis(req)
        record = save_diagnosis(result)
        assert record.enterprise_name == "HTest"

        history = get_history()
        assert len(history) == 1
        assert history[0]["enterprise_name"] == "HTest"
        # result_json should not be in list view
        assert "result_json" not in history[0]

    def test_detail(self):
        from backend.app.services.rule_engine import run_diagnosis
        from backend.app.services.history_service import save_diagnosis, get_history_detail
        from backend.app.models.data_models import DiagnosisRequest, PollutantInput

        req = DiagnosisRequest(
            enterprise_name="DTest", industry="化工", province="JS",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[PollutantInput(name="COD", value=100, unit="mg/L")],
        )
        result = run_diagnosis(req)
        record = save_diagnosis(result)

        detail = get_history_detail(record.id)
        assert detail is not None
        assert detail["enterprise_name"] == "DTest"
        assert "result_json" in detail

    def test_delete(self):
        from backend.app.services.rule_engine import run_diagnosis
        from backend.app.services.history_service import save_diagnosis, delete_history, get_history
        from backend.app.models.data_models import DiagnosisRequest, PollutantInput

        req = DiagnosisRequest(
            enterprise_name="DelTest", industry="化工", province="JS",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[PollutantInput(name="COD", value=100, unit="mg/L")],
        )
        result = run_diagnosis(req)
        record = save_diagnosis(result)
        assert len(get_history()) == 1

        assert delete_history(record.id) is True
        assert len(get_history()) == 0

    def test_delete_nonexistent(self):
        from backend.app.services.history_service import delete_history
        assert delete_history("nonexistent") is False

    def test_clear(self):
        from backend.app.services.rule_engine import run_diagnosis
        from backend.app.services.history_service import save_diagnosis, clear_history, get_history
        from backend.app.models.data_models import DiagnosisRequest, PollutantInput

        req = DiagnosisRequest(
            enterprise_name="ClearTest", industry="化工", province="JS",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[PollutantInput(name="COD", value=100, unit="mg/L")],
        )
        result = run_diagnosis(req)
        save_diagnosis(result)
        clear_history()
        assert len(get_history()) == 0


# =====================================================================
# PDF Service
# =====================================================================

class TestPdfService:
    def test_generate_pdf(self):
        from backend.app.services.pdf_service import markdown_to_pdf_bytes
        md = "# Test\n\nThis is a test report.\n\n## Section\n\nContent here."
        pdf = markdown_to_pdf_bytes(md)
        assert len(pdf) > 0
        assert pdf[:5] == b"%PDF-"

    def test_empty_markdown(self):
        from backend.app.services.pdf_service import markdown_to_pdf_bytes
        pdf = markdown_to_pdf_bytes("")
        assert len(pdf) > 0
