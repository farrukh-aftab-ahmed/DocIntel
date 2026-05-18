FROM python:3.11-slim

LABEL maintainer="Farrukh Aftab Ahmed"
LABEL description="DocIntel - AI-Powered Document Intelligence & Compliance Engine"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m spacy download en_core_web_lg

# Copy application code
COPY . .

# Create data directories
RUN mkdir -p /app/data/documents /app/data/reports

EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
