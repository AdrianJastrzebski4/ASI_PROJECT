# Obraz usługi predykcji (Sprint 4). Bez condy; Python 3.11 jak przy treningu modelu.
# Budowanie (z katalogu głównego repo, po pobraniu pakietu modelu do data/06_models/packages/ag_fast):
#   docker build -f docker/api.Dockerfile -t asi-api:s4 .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# LightGBM wymaga biblioteki OpenMP (libgomp).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 1. Zależności — osobna warstwa, żeby zmiana kodu nie wymuszała ponownej instalacji.
#    preflight-s4.txt: FastAPI, Uvicorn, SQLAlchemy, pydantic-settings.
#    Do tego biblioteki wczytania modelu ag_fast (CatBoost, LightGBM, RandomForest)
#    w wersjach z treningu — patrz docs/model_card.md, sekcja „Wersje”.
COPY constraints.txt ./
COPY requirements/preflight-s4.txt requirements/preflight-s4.txt
RUN python -m pip install -r requirements/preflight-s4.txt \
        "autogluon.tabular[lightgbm,catboost]==1.6.3" lightgbm==4.7.0 catboost==1.2.10 \
        psycopg2-binary==2.9.10 \
        -c constraints.txt \
    && python -m pip check

# 2. Kod projektu (pakiet asi_project, bez zależności — są już zainstalowane).
COPY pyproject.toml README.md ./
COPY src/ src/
RUN python -m pip install --no-deps . \
    && rm -rf build

# 3. Pakiet modelu produkcyjnego wkopiowany do obrazu (decyzja opisana w ADR-3).
#    Nazwa katalogu jest wersją modelu, jeśli metadata.json nie zawiera model_version.
COPY data/06_models/packages/ag_fast /app/models/ag_fast

# 4. Użytkownik bez uprawnień roota i katalog na bazę SQLite (montowany jako wolumen).
RUN useradd --create-home --uid 1000 app \
    && mkdir -p /data \
    && chown app:app /data
USER app

# Konfiguracja nieposiadająca sekretów. API_KEY podajemy przy uruchomieniu (--env-file / -e).
ENV MODEL_PATH=/app/models/ag_fast \
    PERSISTENCE_MODE=disabled \
    DATABASE_URL=sqlite:////data/predictions.db \
    PORT=8080

EXPOSE 8080

# Port z $PORT (wymóg Cloud Run); exec, żeby uvicorn dostawał sygnały zatrzymania.
CMD ["sh", "-c", "exec uvicorn asi_project.api.app:app --host 0.0.0.0 --port ${PORT}"]
