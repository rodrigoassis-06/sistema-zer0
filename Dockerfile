FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PRODUCTION=1

WORKDIR /app

# Instala dependências Python com cache otimizado
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia código da aplicação
COPY run.py ./
COPY backend ./backend
COPY frontend ./frontend

EXPOSE 8000

# 2 workers Uvicorn para resposta rápida na VPS Hostinger
CMD ["uvicorn", "run:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
