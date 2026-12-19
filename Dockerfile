FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m aura && mkdir data && chown aura data
COPY aura ./aura
USER aura
EXPOSE 8000
CMD ["python","-m","uvicorn","aura.main:app","--host","0.0.0.0","--port","8000"]
