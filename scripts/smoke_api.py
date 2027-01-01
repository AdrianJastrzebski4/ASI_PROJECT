"""Wspólny smoke test API (Sprinty 4–6): kontener, compose i Cloud Run.

Przebieg: /healthz → tryb persistence → /predict bez tokenu (401) → /predict z tokenem
→ kontrakt odpowiedzi → w trybie ``sql`` nowy rekord w bazie, w ``disabled`` brak wymogu zapisu.

Przykład (kontener z SQLite podpiętym z katalogu data/api):
    $env:API_KEY = "..."
    python scripts/smoke_api.py --url http://localhost:8080 \
        --database-url sqlite:///data/api/predictions.db
"""

import argparse
import os
import sys

SAMPLE_REQUEST = {
    "Type": "M",
    "Air temperature [K]": 298.9,
    "Process temperature [K]": 309.2,
    "Rotational speed [rpm]": 1412,
    "Torque [Nm]": 44.1,
    "Tool wear [min]": 140,
}
RESPONSE_KEYS = {"predicted_class", "probability", "model_version"}


def fail(message: str) -> None:
    print(f"SMOKE FAIL: {message}")
    sys.exit(1)


def count_predictions(database_url: str) -> int:
    from sqlalchemy import create_engine, func, select

    from asi_project.api.database import Prediction

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            return connection.execute(select(func.count()).select_from(Prediction)).scalar_one()
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke test działającej usługi API.")
    parser.add_argument("--url", default="http://localhost:8080", help="adres bazowy API")
    parser.add_argument(
        "--api-key",
        default=os.environ.get("API_KEY"),
        help="token API (domyślnie ze zmiennej środowiskowej API_KEY)",
    )
    parser.add_argument(
        "--database-url",
        help="adres bazy widocznej ze smoke testu; wymagany, gdy usługa działa w trybie sql",
    )
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument(
        "--expected-persistence",
        choices=["sql", "disabled"],
        help="oczekiwany tryb persistence",
    )
    args = parser.parse_args()

    if not args.api_key:
        parser.error("Podaj token przez --api-key albo zmienną środowiskową API_KEY.")

    import httpx

    with httpx.Client(base_url=args.url.rstrip("/"), timeout=args.timeout) as client:
        # 1. /healthz
        health = client.get("/healthz")
        if health.status_code != 200:
            fail(f"/healthz zwrócił {health.status_code}")
        health_body = health.json()
        if health_body.get("status") != "ok":
            fail(f"/healthz: nieoczekiwany status {health_body}")
        print(f"[ok] /healthz: {health_body}")

        # 2. Tryb persistence
        persistence = health_body.get("persistence")
        if persistence not in {"sql", "disabled"}:
            fail(f"nieznany tryb persistence: {persistence!r}")
        if args.expected_persistence and persistence != args.expected_persistence:
            fail(f"tryb persistence to {persistence!r}, oczekiwano {args.expected_persistence!r}")
        if persistence == "sql" and not args.database_url:
            parser.error("Usługa działa w trybie sql — podaj --database-url, żeby sprawdzić zapis.")
        print(f"[ok] tryb persistence: {persistence}")

        before = count_predictions(args.database_url) if persistence == "sql" else None

        # 3. /predict
        unauthorized = client.post("/predict", json=SAMPLE_REQUEST)
        if unauthorized.status_code != 401:
            fail(f"/predict bez tokenu zwrócił {unauthorized.status_code}, oczekiwano 401")
        print("[ok] /predict bez tokenu: 401")

        # 3.1. /predict
        response = client.post("/predict", json=SAMPLE_REQUEST, headers={"X-API-Key": args.api_key})
        if response.status_code != 200:
            fail(f"/predict zwrócił {response.status_code}: {response.text[:200]}")
        body = response.json()

        # 4. Schemat odpowiedzi
        if set(body) != RESPONSE_KEYS:
            fail(f"pola odpowiedzi {sorted(body)}, oczekiwano {sorted(RESPONSE_KEYS)}")
        if body["predicted_class"] not in (0, 1):
            fail(f"predicted_class poza {{0, 1}}: {body['predicted_class']}")
        if not 0.0 <= body["probability"] <= 1.0:
            fail(f"probability poza [0, 1]: {body['probability']}")
        if body["model_version"] != health_body.get("model_version"):
            fail("model_version w /predict różni się od /healthz")
        print(f"[ok] /predict z tokenem: {body}")

        # 5. Zapis rekordu
        if persistence == "sql":
            after = count_predictions(args.database_url)
            if after != before + 1:
                fail(f"liczba rekordów {before} -> {after}, oczekiwano +1")
            print(f"[ok] zapis w bazie: rekordów {before} -> {after}")
        else:
            print("[ok] tryb disabled: brak zapisu jest poprawnym zachowaniem")

    print("SMOKE OK")


if __name__ == "__main__":
    main()
