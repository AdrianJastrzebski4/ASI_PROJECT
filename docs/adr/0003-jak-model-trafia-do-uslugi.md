# ADR-3: Jak model trafia do usługi i obrazu

- **Status** — przyjęty (część S4); uzupełnienie w S5 i S6
- **Sprint** — S4
- **Autor** — Kamil Bertram
- **Recenzent** — Antoni Kluczkowski

## Kontekst

API w kontenerze wczytuje przy starcie model `ag_fast` (ADR-2), który leży w W&B
jako `ag-fast:production`. W obrazie nie może być sekretów.

## Rozważone opcje

1. Model kopiowany do obrazu przy `docker build`.
2. Model pobierany z W&B przy starcie kontenera.

## Decyzja

Wybieramy opcję 1. Kontener nie potrzebuje klucza W&B, a wersja modelu jest
zamrożona w obrazie.

| Wielkość | Wartość | Skąd pochodzi |
|---|---|---|
| Rozmiar modelu `ag_fast` | 36 MiB | pakiet z W&B |
| Rozmiar obrazu `asi-api:s4` | 1,72 GB | `docker image ls`, 20.12.2026 |

Model to ok. 2% obrazu, więc kopiowanie go prawie nie zwiększa rozmiaru.

## Odrzucone alternatywy

- **Pobieranie z W&B przy starcie** — wymaga klucza W&B w kontenerze (sekret),
  a po zmianie aliasu `production` usługa mogłaby po cichu wczytać inny model.

## Konsekwencje

- Przed `docker build` trzeba pobrać model z W&B do `data/06_models/packages/ag_fast`.
- Zmiana modelu wymaga przebudowania obrazu.

## Historia

| Data | Zmiana                |
|---|-----------------------|
| 2026-12-20 | Szkic (S4)            |
| 2026-12-20 | Recenzja szkicu ADR-3 |
