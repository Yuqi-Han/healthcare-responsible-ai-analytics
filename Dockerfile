FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt duckdb==1.4.3 fastapi uvicorn httpx "psycopg[binary]"
COPY *.py scores.json.gz replay.gz policy.json template.html ./
COPY sql ./sql
CMD ["sh","-ec","python pipeline.py && python verify.py && python advanced.py"]
