FROM python:3.10-slim
# slim - минимальный образ

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MLSERVER_PARALLEL_WORKERS=0

# PYTHONDONTWRITEBYTECODE=1 - не создавать .pyc файлы (меньше мусора).
# PYTHONUNBUFFERED=1 - логи сразу выводятся в stdout/stderr (для логов).
# MLSERVER_PARALLEL_WORKERS=0 - отключает параллельные воркеры MLServer (MVP, предсказуемое поведение).

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# сделал без кеша pip (меньше размер слоя)

COPY model.py model-settings.json model.pkl ./

EXPOSE 8080 8081 8082
# REST (8080), gRPC (8081), metrics (8082)

CMD ["mlserver", "start", "."]
