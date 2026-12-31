FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/srv
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini ./
COPY migrations ./migrations
COPY app ./app
# Экраны уже собраны: на небольшом сервере сборка заняла бы память других проектов
COPY web/dist ./web/dist
RUN useradd --uid 1000 arenda && mkdir -p /data && chown arenda /data
USER arenda
EXPOSE 8000
# Ровно один процесс: в нём же работают бот и напоминания
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log"]
