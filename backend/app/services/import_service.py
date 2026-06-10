"""Excel / CSV 批量导入检测数据"""
import csv
import io
from pathlib import Path
from typing import Optional


def parse_csv_content(content: bytes) -> list[dict]:
    """解析 CSV 文件内容，返回标准化的检测数据行"""
    text = content.decode("utf-8-sig")  # 兼容 BOM
    reader = csv.DictReader(io.StringIO(text))
    return _normalize_rows(reader)


def parse_excel_content(content: bytes) -> list[dict]:
    """解析 Excel 文件内容"""
    try:
        import openpyxl
    except ImportError:
        raise ImportError("请安装 openpyxl: pip install openpyxl")

    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return []

    headers = [str(h).strip() if h else "" for h in rows[0]]
    records = []
    for row in rows[1:]:
        record = {}
        for i, val in enumerate(row):
            if i < len(headers) and headers[i]:
                record[headers[i]] = val
        records.append(record)

    return _normalize_rows(records)


# 列名别名映射
COLUMN_ALIASES = {
    "企业名称": "enterprise_name",
    "企业": "enterprise_name",
    "名称": "enterprise_name",
    "行业": "industry",
    "行业类型": "industry",
    "省份": "province",
    "城市": "city",
    "排放口": "discharge_port",
    "排放口编号": "discharge_port",
    "排放去向": "discharge_type",
    "排放类型": "discharge_type",
    "检测日期": "detection_date",
    "日期": "detection_date",
    "污染物": "pollutant_name",
    "污染物名称": "pollutant_name",
    "指标": "pollutant_name",
    "检测值": "value",
    "数值": "value",
    "单位": "unit",
}

# 两种支持的格式：
# 格式A（宽表）：每行一个企业，多个污染物作为列
# 格式B（长表）：每行一条 污染物记录，含企业名+污染物名+值


def _normalize_rows(raw_rows) -> list[dict]:
    """统一列名并返回标准化的 dict 列表"""
    normalized = []
    for row in raw_rows:
        new_row = {}
        for k, v in row.items():
            if k is None:
                continue
            key = COLUMN_ALIASES.get(str(k).strip(), str(k).strip())
            new_row[key] = v
        normalized.append(new_row)
    return normalized


def _is_long_format(rows: list[dict]) -> bool:
    """判断是否为长表格式（有 pollutant_name 列）"""
    if not rows:
        return False
    return "pollutant_name" in rows[0]


def convert_to_diagnosis_requests(rows: list[dict]) -> list[dict]:
    """将导入数据转换为 DiagnosisRequest 兼容的 dict 列表"""
    if not rows:
        return []

    if _is_long_format(rows):
        return _convert_long_format(rows)
    else:
        return _convert_wide_format(rows)


def _convert_long_format(rows: list[dict]) -> list[dict]:
    """长表格式：按企业名分组"""
    from collections import defaultdict

    groups = defaultdict(lambda: {"pollutants": []})
    meta_keys = {"pollutant_name", "value", "unit"}

    for row in rows:
        name = str(row.get("enterprise_name", "未命名企业"))
        g = groups[name]

        # 填充企业级字段（取第一条非空值）
        for k, v in row.items():
            if k not in meta_keys and v and k not in g:
                g[k] = v

        p_name = str(row.get("pollutant_name", "")).strip()
        p_value = row.get("value", 0)
        p_unit = str(row.get("unit", "mg/L")).strip()

        if p_name:
            try:
                p_value = float(p_value) if p_value is not None else 0.0
            except (ValueError, TypeError):
                p_value = 0.0
            g["pollutants"].append({"name": p_name, "value": p_value, "unit": p_unit})

    results = []
    for name, g in groups.items():
        results.append({
            "enterprise_name": name,
            "industry": g.get("industry", "其他工业"),
            "province": g.get("province", "北京"),
            "city": g.get("city"),
            "discharge_port": g.get("discharge_port", "DW001"),
            "discharge_type": g.get("discharge_type", "排入地表水III类水域"),
            "detection_date": g.get("detection_date"),
            "pollutants": g["pollutants"],
        })

    return results


def _convert_wide_format(rows: list[dict]) -> list[dict]:
    """宽表格式：每行一个企业，污染物列名直接作为指标名"""
    # 识别哪些列是污染物列（排除企业信息列）
    meta_cols = {
        "enterprise_name", "industry", "province", "city",
        "discharge_port", "discharge_type", "detection_date",
    }

    if not rows:
        return []

    pollutant_cols = [k for k in rows[0] if k not in meta_cols]

    results = []
    for row in rows:
        pollutants = []
        for col in pollutant_cols:
            val = row.get(col)
            if val is not None:
                try:
                    val = float(val)
                except (ValueError, TypeError):
                    continue
                if val > 0:
                    pollutants.append({"name": col, "value": val, "unit": "mg/L"})

        results.append({
            "enterprise_name": str(row.get("enterprise_name", "未命名企业")),
            "industry": str(row.get("industry", "其他工业")),
            "province": str(row.get("province", "北京")),
            "city": row.get("city"),
            "discharge_port": str(row.get("discharge_port", "DW001")),
            "discharge_type": str(row.get("discharge_type", "排入地表水III类水域")),
            "detection_date": row.get("detection_date"),
            "pollutants": pollutants,
        })

    return results
