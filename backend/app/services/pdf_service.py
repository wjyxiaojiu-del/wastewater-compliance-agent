"""PDF 报告导出 — 基于 fpdf2，支持中文"""
import re
from pathlib import Path
from io import BytesIO


def _get_font_path() -> str | None:
    """查找系统中可用的中文字体"""
    candidates = [
        # Windows
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        # Linux
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansSC-Regular.otf",
    ]
    for p in candidates:
        if Path(p).exists():
            return p
    return None


def markdown_to_pdf_bytes(markdown_text: str, title: str = "合规诊断报告") -> bytes:
    """将 Markdown 报告转为 PDF 字节流"""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    # 尝试加载中文字体
    font_path = _get_font_path()
    if font_path:
        pdf.add_font("zh", "", font_path, uni=True)
        pdf.add_font("zh", "B", font_path, uni=True)
        font_family = "zh"
    else:
        font_family = "helvetica"

    pdf.set_font(font_family, "B", 16)
    pdf.cell(0, 12, title, ln=True, align="C")
    pdf.ln(6)

    lines = markdown_text.split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            pdf.ln(3)
            continue

        # 标题
        if stripped.startswith("# "):
            pdf.set_font(font_family, "B", 14)
            pdf.multi_cell(0, 8, stripped[2:])
            pdf.ln(2)
        elif stripped.startswith("## "):
            pdf.set_font(font_family, "B", 12)
            pdf.multi_cell(0, 7, stripped[3:])
            pdf.ln(2)
        elif stripped.startswith("### "):
            pdf.set_font(font_family, "B", 11)
            pdf.multi_cell(0, 7, stripped[4:])
            pdf.ln(1)
        elif stripped.startswith("---"):
            pdf.ln(2)
            pdf.set_draw_color(200, 200, 200)
            pdf.line(10, pdf.get_y(), 200, pdf.get_y())
            pdf.ln(3)
        elif stripped.startswith("|"):
            # 表格行：简单渲染为等宽文本
            cells = [c.strip() for c in stripped.split("|")[1:-1]]
            # 跳过分隔行
            if all(re.match(r'^[-:]+$', c) for c in cells):
                continue
            pdf.set_font(font_family, "", 8)
            pdf.cell(0, 6, "  |  ".join(cells), ln=True)
        elif stripped.startswith("> "):
            pdf.set_font(font_family, "", 10)
            pdf.set_text_color(80, 80, 80)
            pdf.multi_cell(0, 6, stripped[2:])
            pdf.set_text_color(0, 0, 0)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(0, 6, "- " + stripped[2:])
        elif re.match(r'^\d+\.\s', stripped):
            pdf.set_font(font_family, "", 10)
            pdf.multi_cell(0, 6, stripped)
        else:
            pdf.set_font(font_family, "", 10)
            # 去除 markdown 加粗标记
            clean = re.sub(r'\*\*(.*?)\*\*', r'\1', stripped)
            pdf.multi_cell(0, 6, clean)

    # 输出到字节
    buffer = BytesIO()
    pdf.output(buffer)
    return buffer.getvalue()
