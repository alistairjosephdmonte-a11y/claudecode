FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1
# Continuous mode with the built-in scheduler; mount /app/data to keep the database.
CMD ["python", "main.py", "serve"]
