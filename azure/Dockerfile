# Azure Container Apps image. Build from the repository root: docker build -f azure/Dockerfile .
FROM python:3.12-slim

WORKDIR /app
COPY azure/requirements.txt .
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r requirements.txt
COPY src/omnidamus/ omnidamus/

ENV PYTHONUNBUFFERED=1 OMNIDAMUS_MODEL_PROVIDER=azure
USER 10001
EXPOSE 8080
CMD ["uvicorn", "omnidamus.azure_app:app", "--host", "0.0.0.0", "--port", "8080"]
