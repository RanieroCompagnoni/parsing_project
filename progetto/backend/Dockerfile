FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y gcc libmariadb-dev
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install --with-deps chromium
COPY src/ ./src/
#Espongo la porta su cui il server FastAPI sarà in ascolto
EXPOSE 8000
#Avvio dell'applicazione FastAPI, src.server:app indica che l'applicazione FastAPI si trova nel file src/server.py
CMD ["sh", "-c", "python src/init_db.py && exec uvicorn src.server:app --host 0.0.0.0 --port 8000"]