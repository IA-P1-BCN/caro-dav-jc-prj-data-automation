FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MYSQL_HOST=mysql MYSQL_PORT=3306
WORKDIR /app
COPY requirements.lock /app/requirements.lock
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.lock \
    && python -m pip check
COPY main.py /app/etl/main.py
COPY src /app/etl/src
USER 10001:10001
ENTRYPOINT ["python", "-B", "/app/etl/main.py"]
