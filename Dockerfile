FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends chromium ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-remote.txt && useradd -m flights
COPY --chmod=644 server.py remote.py fallback.py cards.py ./
USER flights
CMD ["python", "remote.py"]
