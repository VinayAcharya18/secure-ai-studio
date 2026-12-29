FROM python:3.12-alpine
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN apk upgrade --no-cache && pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip \
    && adduser -D -u 10001 studio
COPY --chown=studio:studio studio ./studio
COPY --chown=studio:studio web ./web
USER studio
CMD ["uvicorn","studio.api:app","--host","0.0.0.0","--port","8000","--no-access-log"]
