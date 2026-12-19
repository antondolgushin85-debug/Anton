FROM python:3.12-slim
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-remote.txt && useradd -m flights
COPY --chmod=644 server.py remote.py fallback.py ./
USER flights
CMD ["python", "remote.py"]
