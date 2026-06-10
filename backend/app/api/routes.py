"""API 路由"""
import json
import shutil
from pathlib import Path
from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import Response

from backend.app.models.data_models import DiagnosisRequest, DiagnosisResult
from backend.app.services.diagnosis_service import run_enhanced_diagnosis
from backend.app.services import rag_service, llm_service
from backend.app.services import history_service
from backend.app.services.import_service import (
    parse_csv_content, parse_excel_content, convert_to_diagnosis_requests,
)
from backend.app.services.pdf_service import markdown_to_pdf_bytes
from backend.app.services.report_generator import generate_report
from backend.app.services.rule_engine import run_diagnosis
from backend.app.core.config import INDUSTRIES, PROVINCES, DISCHARGE_TYPES, SAMPLES_DIR

router = APIRouter(prefix="/api")


@router.post("/diagnosis", response_model=DiagnosisResult)
async def diagnosis(request: DiagnosisRequest):
    """执行增强合规诊断（规则引擎 + RAG + LLM）"""
    try:
        result = run_enhanced_diagnosis(request)
        # 自动保存到历史记录
        history_service.save_diagnosis(result)
        return result
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"诊断过程出错: {str(e)}")


@router.get("/options")
async def get_options():
    """获取表单选项数据"""
    return {
        "industries": INDUSTRIES,
        "provinces": PROVINCES,
        "discharge_types": DISCHARGE_TYPES,
    }


@router.get("/samples")
async def get_samples():
    """获取示例企业数据"""
    path = SAMPLES_DIR / "sample_enterprises.json"
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/samples/{sample_id}")
async def get_sample(sample_id: str):
    """获取单个示例企业数据"""
    path = SAMPLES_DIR / "sample_enterprises.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="示例数据文件不存在")
    with open(path, "r", encoding="utf-8") as f:
        samples = json.load(f)
    for s in samples:
        if s["id"] == sample_id:
            return s
    raise HTTPException(status_code=404, detail=f"示例 {sample_id} 不存在")


# =====================================================================
# RAG / 知识库管理
# =====================================================================

@router.post("/rag/build")
async def build_rag_index():
    """构建/重建 RAG 向量索引"""
    try:
        result = rag_service.build_index()
        return {"status": "ok", "detail": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"索引构建失败: {str(e)}")


@router.get("/rag/status")
async def rag_status():
    """RAG 索引状态"""
    try:
        std_col = rag_service._get_standards_collection()
        doc_col = rag_service._get_documents_collection()
        return {
            "status": "ok",
            "standards_count": std_col.count(),
            "documents_count": doc_col.count(),
        }
    except Exception as e:
        return {"status": "error", "detail": str(e)}


@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    """上传文档到知识库"""
    try:
        uploads_dir = rag_service.UPLOADS_DIR
        uploads_dir.mkdir(parents=True, exist_ok=True)

        file_path = uploads_dir / file.filename
        with open(file_path, "wb") as f:
            shutil.copyfileobj(file.file, f)

        result = rag_service.index_document(file_path)
        return {
            "status": "ok",
            "filename": file.filename,
            "chunks_indexed": result.get("chunks", 0),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")


@router.get("/documents")
async def list_documents():
    """列出已索引的文档"""
    try:
        docs = rag_service.list_indexed_documents()
        return {"status": "ok", "documents": docs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/documents/{filename}")
async def delete_document(filename: str):
    """删除文档索引"""
    try:
        result = rag_service.delete_document(filename)
        if result["status"] == "error":
            raise HTTPException(status_code=500, detail=result["detail"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/documents/clear")
async def clear_documents():
    """清空通用文档索引"""
    try:
        rag_service.clear_documents_index()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents/search")
async def search_documents(q: str, n: int = 5):
    """测试检索通用知识库"""
    try:
        results = rag_service.retrieve_general(q, n_results=n)
        return {"status": "ok", "query": q, "results": results}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =====================================================================
# LLM
# =====================================================================

@router.get("/llm/status")
async def llm_status():
    """LLM 连接状态"""
    available = llm_service.is_llm_available()
    return {
        "available": available,
        "model": llm_service.LLM_MODEL if available else None,
        "base_url": llm_service.LLM_BASE_URL,
    }


# =====================================================================
# 诊断历史
# =====================================================================

@router.get("/history")
async def get_history(limit: int = 50, offset: int = 0):
    """获取诊断历史记录"""
    records = history_service.get_history(limit=limit, offset=offset)
    return {"status": "ok", "records": records, "total": len(history_service._load_history())}


@router.get("/history/{record_id}")
async def get_history_detail(record_id: str):
    """获取历史记录详情"""
    record = history_service.get_history_detail(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


@router.delete("/history/{record_id}")
async def delete_history(record_id: str):
    """删除一条历史记录"""
    ok = history_service.delete_history(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"status": "ok"}


@router.post("/history/clear")
async def clear_history():
    """清空历史记录"""
    history_service.clear_history()
    return {"status": "ok"}


# =====================================================================
# PDF 导出
# =====================================================================

@router.post("/export/pdf")
async def export_pdf(request: DiagnosisRequest):
    """执行诊断并导出 PDF 报告"""
    try:
        result = run_enhanced_diagnosis(request)
        if not result.report_markdown:
            result.report_markdown = generate_report(result)

        pdf_bytes = markdown_to_pdf_bytes(
            result.report_markdown,
            title=f"废水排放合规诊断报告 — {result.enterprise_name}",
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="compliance_report_{result.enterprise_name}.pdf"'
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF 导出失败: {str(e)}")


# =====================================================================
# 批量导入
# =====================================================================

@router.post("/import/upload")
async def import_upload(file: UploadFile = File(...)):
    """上传 Excel/CSV 文件，解析为诊断请求列表"""
    try:
        content = await file.read()
        suffix = Path(file.filename).suffix.lower()

        if suffix == ".csv":
            rows = parse_csv_content(content)
        elif suffix in (".xlsx", ".xls"):
            rows = parse_excel_content(content)
        else:
            raise HTTPException(status_code=400, detail=f"不支持的文件格式: {suffix}")

        requests = convert_to_diagnosis_requests(rows)
        return {
            "status": "ok",
            "filename": file.filename,
            "enterprise_count": len(requests),
            "data": requests,
        }
    except ImportError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析失败: {str(e)}")


@router.post("/import/batch-diagnosis")
async def batch_diagnosis(requests: list[DiagnosisRequest]):
    """批量执行诊断"""
    results = []
    for req in requests:
        try:
            result = run_enhanced_diagnosis(req)
            history_service.save_diagnosis(result)
            results.append({
                "enterprise_name": req.enterprise_name,
                "overall_risk": result.overall_risk.value,
                "compliance_count": result.compliance_count,
                "exceed_count": result.exceed_count,
                "status": "ok",
            })
        except Exception as e:
            results.append({
                "enterprise_name": req.enterprise_name,
                "status": "error",
                "detail": str(e),
            })
    return {"status": "ok", "total": len(results), "results": results}
