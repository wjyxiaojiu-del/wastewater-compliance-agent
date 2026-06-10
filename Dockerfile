FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖（字体文件用于 PDF 中文输出）
RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-wqy-microhei \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 确保 data 目录结构存在
RUN mkdir -p data/standards/local data/standards/permits data/uploads data/chroma_db

# 默认启动 Streamlit 前端
EXPOSE 8501
EXPOSE 8000

CMD ["python", "-m", "streamlit", "run", "frontend/app.py", "--server.port=8501", "--server.headless=true", "--server.address=0.0.0.0"]
