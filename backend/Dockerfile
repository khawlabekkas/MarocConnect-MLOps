# Image de l'API MarocConnect (contexte de build : racine du projet).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# git : requis par DVC lorsque le pipeline Prefect est lancé depuis l'API.
RUN apt-get update && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
COPY backend/constraints-docker.txt backend/constraints-docker.txt
COPY delivery/requirements_models.txt delivery/requirements_models.txt
# API + dépendances de chargement des modèles M2 + orchestration (Prefect, DVC) de M1.
# -c : versions figées (constraints-docker.txt) pour un build rapide et reproductible.
RUN pip install -c backend/constraints-docker.txt \
    -r backend/requirements.txt -r delivery/requirements_models.txt "prefect==3.9.8" "dvc>=3.0"

COPY src src
COPY backend backend
COPY delivery delivery
COPY reports reports
COPY params.yaml dvc.yaml dvc.lock ./

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \
    CMD curl -fs http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
