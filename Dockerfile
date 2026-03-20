# ── Etapa 1: imagen base ligera ───────────────────────────────────────────────
# python:3.11-slim pesa ~150MB vs python:3.11 que pesa ~900MB
# Azure Container Apps cobra por tiempo de arranque — imagen pequeña = arranque rápido
FROM python:3.11-slim

# ── Metadatos del contenedor ───────────────────────────────────────────────────
LABEL maintainer="Equipo Análisis Demográfico"
LABEL description="API FastAPI — Predicción Demográfica Provincial Ecuador 2023-2035"
LABEL version="1.0.0"

# ── Variables de entorno ───────────────────────────────────────────────────────
# Evita que Python escriba archivos .pyc (innecesarios en contenedor)
ENV PYTHONDONTWRITEBYTECODE=1
# Fuerza que los logs salgan sin buffer → visibles en Azure Log Stream
ENV PYTHONUNBUFFERED=1
# Ruta donde la app buscará los CSV de datos
ENV DATA_DIR=/app/data
# Puerto que expone el contenedor (Azure Container Apps lo mapea automáticamente)
ENV PORT=8000

# ── Directorio de trabajo dentro del contenedor ────────────────────────────────
WORKDIR /app

# ── Instalar dependencias Python ───────────────────────────────────────────────
# Se copia SOLO requirements.txt primero para aprovechar el cache de Docker:
# si el código cambia pero las dependencias no, Docker no reinstala todo
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ── Copiar código fuente y datos ───────────────────────────────────────────────
COPY app/  ./app/
COPY data/ ./data/

# ── Puerto que el contenedor escucha ──────────────────────────────────────────
EXPOSE 8000

# ── Health check para Azure Container Apps ────────────────────────────────────
# Azure verifica cada 30s que el contenedor responde.
# Si falla 3 veces consecutivas, reinicia el contenedor automáticamente.
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/')" \
  || exit 1

# ── Comando de arranque ────────────────────────────────────────────────────────
# --host 0.0.0.0  → escucha en todas las interfaces (obligatorio en contenedor)
# --port 8000     → puerto interno del contenedor
# --workers 2     → 2 procesos paralelos (suficiente para Azure Container Apps básico)
# --no-access-log → reduce ruido en logs de Azure (los errores sí se registran)
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "2", \
     "--no-access-log"]
