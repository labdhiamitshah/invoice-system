FROM python:3.12-slim
# Libraries OpenCV needs, which slim images leave out
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Pack the OCR models into the image, so nothing is downloaded while someone waits
ENV PADDLE_PDX_CACHE_HOME=/app/models PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True HOME=/tmp
COPY ocr.py .
RUN python -c "from ocr import load_ocr; load_ocr()"
COPY *.py ./
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-80}"]
