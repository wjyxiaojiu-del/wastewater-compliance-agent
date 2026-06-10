"""Pydantic 数据模型"""
import uuid
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class RiskLevel(str, Enum):
    COMPLIANT = "达标"
    WARNING = "临界风险"
    MILD = "轻度超标"
    MODERATE = "中度超标"
    SEVERE = "严重超标"


class OverallRisk(str, Enum):
    LOW = "低风险"
    MEDIUM = "中等风险"
    HIGH = "高风险"
    CRITICAL = "极高风险"


class PollutantInput(BaseModel):
    """单项污染物检测数据"""
    name: str = Field(..., description="污染物名称")
    value: float = Field(..., description="检测值")
    unit: str = Field(default="mg/L", description="单位")


class DiagnosisRequest(BaseModel):
    """合规诊断请求"""
    enterprise_name: str = Field(..., description="企业名称")
    industry: str = Field(..., description="行业类型")
    province: str = Field(..., description="省份")
    city: Optional[str] = Field(None, description="城市")
    discharge_port: str = Field(default="DW001", description="排放口编号")
    discharge_type: str = Field(..., description="排放去向")
    detection_date: Optional[str] = Field(None, description="检测日期")
    pollutants: list[PollutantInput] = Field(..., description="污染物检测数据列表")


class PollutantResult(BaseModel):
    """单项污染物诊断结果"""
    name: str
    full_name: str
    detected_value: float
    unit: str
    standard_name: str
    standard_grade: str
    limit_value: str  # 可能是数字字符串或范围（如pH "6~9"）
    exceed_ratio: float = Field(default=0.0, description="超标倍数，0表示达标")
    risk_level: RiskLevel
    explanation: str
    treatment_suggestions: list[str]


class DiagnosisResult(BaseModel):
    """合规诊断结果"""
    enterprise_name: str
    industry: str
    province: str
    city: Optional[str]
    discharge_port: str
    discharge_type: str
    detection_date: Optional[str]
    standard_name: str
    standard_grade: str
    overall_risk: OverallRisk
    summary: str
    pollutant_results: list[PollutantResult]
    compliance_count: int
    exceed_count: int
    warning_count: int
    report_markdown: Optional[str] = None
    remediation_plan: Optional[str] = Field(None, description="分级整改方案")
    standard_source: Optional[str] = Field(None, description="标准来源: permit/local/national")
    standard_source_detail: Optional[str] = Field(None, description="标准来源详情")


class DiagnosisHistoryRecord(BaseModel):
    """诊断历史记录"""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    enterprise_name: str
    industry: str
    province: str
    overall_risk: str
    standard_name: str
    standard_grade: str
    compliance_count: int
    exceed_count: int
    warning_count: int
    pollutant_count: int
    result_json: Optional[str] = None  # 完整结果的 JSON 序列化
