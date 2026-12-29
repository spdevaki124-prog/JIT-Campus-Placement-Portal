FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -M -u 10001 portal
COPY app.py models.py ./
COPY templates templates
COPY static static
COPY migrations migrations
USER portal
EXPOSE 8000
CMD ["gunicorn","--bind","0.0.0.0:8000","--workers","2","--access-logfile","-","app:app"]
