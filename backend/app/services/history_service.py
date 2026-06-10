"""诊断历史记录服务 — 基于 JSON 文件持久化"""
import json
from pathlib import Path
from typing import Optional
from backend.app.core.config import DATA_DIR
from backend.app.models.data_models import DiagnosisResult, DiagnosisHistoryRecord

HISTORY_FILE = DATA_DIR / "diagnosis_history.json"


def _load_history() -> list[dict]:
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _save_history(records: list[dict]):
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def save_diagnosis(result: DiagnosisResult) -> DiagnosisHistoryRecord:
    """保存一次诊断结果到历史记录"""
    import json as _json

    record = DiagnosisHistoryRecord(
        enterprise_name=result.enterprise_name,
        industry=result.industry,
        province=result.province,
        overall_risk=result.overall_risk.value,
        standard_name=result.standard_name,
        standard_grade=result.standard_grade,
        compliance_count=result.compliance_count,
        exceed_count=result.exceed_count,
        warning_count=result.warning_count,
        pollutant_count=len(result.pollutant_results),
        result_json=_json.dumps(result.model_dump(), ensure_ascii=False),
    )

    records = _load_history()
    records.insert(0, record.model_dump())
    # 保留最近 200 条
    _save_history(records[:200])

    return record


def get_history(limit: int = 50, offset: int = 0) -> list[dict]:
    """获取历史记录列表（不含完整结果 JSON）"""
    records = _load_history()
    page = records[offset: offset + limit]
    # 为了列表接口轻量，去掉 result_json
    for r in page:
        r.pop("result_json", None)
    return page


def get_history_detail(record_id: str) -> Optional[dict]:
    """获取单条历史记录的完整详情"""
    records = _load_history()
    for r in records:
        if r.get("id") == record_id:
            return r
    return None


def delete_history(record_id: str) -> bool:
    """删除一条历史记录"""
    records = _load_history()
    new_records = [r for r in records if r.get("id") != record_id]
    if len(new_records) < len(records):
        _save_history(new_records)
        return True
    return False


def clear_history():
    """清空所有历史记录"""
    _save_history([])
