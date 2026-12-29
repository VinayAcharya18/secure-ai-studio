FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 studio
COPY --chown=studio:studio studio ./studio
COPY --chown=studio:studio web ./web
USER studio
CMD ["uvicorn","studio.api:app","--host","0.0.0.0","--port","8000","--no-access-log"]
