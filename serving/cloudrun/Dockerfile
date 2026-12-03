FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --uid 10001 --create-home appuser
USER 10001
ENV PYTHONUNBUFFERED=1 PORT=8080
CMD ["sh","-c","exec gunicorn --workers 1 --worker-class sync --threads 1 --timeout 60 --bind 0.0.0.0:$PORT app:application"]
