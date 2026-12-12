FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 EW_API_HOST=0.0.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY data data
COPY experiments experiments
COPY frontend frontend
RUN useradd --create-home app && chown -R app /app
USER app
EXPOSE 5000
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5000/api/system/health',timeout=2)"
CMD ["python", "-m", "backend.api.main"]
