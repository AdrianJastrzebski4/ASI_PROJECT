import os

import requests
import streamlit as st

TIMEOUT_SECONDS = 30


def get_prediction(api_url: str, api_key: str, features: dict) -> dict:
    response = requests.post(
        f"{api_url.rstrip('/')}/predict",
        json=features,
        headers={"X-API-Key": api_key},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()


def describe_error(error: requests.RequestException) -> str:
    if error.response is None:
        return "Brak połączenia z API. Sprawdź, czy usługa działa i czy API_URL jest poprawny."
    status = error.response.status_code
    if status == 401:
        return "API odrzuciło klucz (401). Sprawdź API_KEY."
    if status == 422:
        return "API odrzuciło dane z formularza (422)."
    return f"API zwróciło błąd {status}."


st.set_page_config(page_title="Predykcja awarii maszyny")
st.title("Predykcja awarii maszyny")

api_url = os.environ.get("API_URL")
api_key = os.environ.get("API_KEY")
if not api_url or not api_key:
    st.error("Brak konfiguracji: ustaw zmienne środowiskowe API_URL i API_KEY.")
    st.stop()

with st.form("prediction"):
    # Klucze słownika to nazwy pól z kontraktu /predict.
    features = {
        "Type": st.selectbox("Typ produktu (jakość)", ["L", "M", "H"], index=1),
        "Air temperature [K]": st.number_input(
            "Temperatura powietrza [K]", min_value=0.0, value=298.9, step=0.1, format="%.1f"
        ),
        "Process temperature [K]": st.number_input(
            "Temperatura procesu [K]", min_value=0.0, value=309.2, step=0.1, format="%.1f"
        ),
        "Rotational speed [rpm]": st.number_input(
            "Prędkość obrotowa [rpm]", min_value=0, value=1412, step=1
        ),
        "Torque [Nm]": st.number_input(
            "Moment obrotowy [Nm]", min_value=0.0, value=44.1, step=0.1, format="%.1f"
        ),
        "Tool wear [min]": st.number_input("Zużycie narzędzia [min]", min_value=0, value=140),
    }
    submitted = st.form_submit_button("Sprawdź")

if submitted:
    try:
        with st.spinner("Czekam na odpowiedź API..."):
            result = get_prediction(api_url, api_key, features)
    except requests.RequestException as error:
        st.error(describe_error(error))
    else:
        if result["predicted_class"] == 1:
            st.warning("Predykcja: awaria (klasa 1)")
        else:
            st.success("Predykcja: brak awarii (klasa 0)")
        st.metric("Prawdopodobieństwo awarii", f"{result['probability']:.2%}")
        st.caption(f"Wersja modelu: {result['model_version']}")
