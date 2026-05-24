import pandas as pd
import requests
import time
import datetime
import random

ARQUIVO = "acidentesapi.csv"

# ==========================
# INPUT
# ==========================
LIMITE = int(input("Quantas chamadas deseja fazer? "))

# ==========================
# LER CSV (CORRIGIDO)
# ==========================
df = pd.read_csv(ARQUIVO, sep=",", encoding="latin1", dtype=str)

# ==========================
# LIMPAR NOMES DE COLUNAS
# ==========================
df.columns = (
    df.columns
    .str.encode("utf-8").str.decode("utf-8-sig")
    .str.strip()
    .str.lower()
)

# ==========================
# VALIDAÇÃO
# ==========================
if "latitude" not in df.columns or "longitude" not in df.columns:
    print("Colunas disponíveis:", df.columns.tolist())
    raise Exception("CSV não contém 'latitude' e 'longitude'")

# ==========================
# LIMPAR LAT/LON
# ==========================
df["latitude"] = pd.to_numeric(
    df["latitude"].astype(str).str.replace(",", "."),
    errors="coerce"
)

df["longitude"] = pd.to_numeric(
    df["longitude"].astype(str).str.replace(",", "."),
    errors="coerce"
)

# ==========================
# COLUNAS DE CLIMA
# ==========================
cols = [
    "precipitation","rain","visibility","weathercode",
    "temperature","apparent_temperature","windspeed","windgusts"
]

for c in cols:
    if c not in df.columns:
        df[c] = None

# ==========================
# CACHE
# ==========================
cache = {}

# ==========================
# CONTROLE DE SALVAMENTO
# ==========================
ultimo_save = datetime.datetime.now()

# ==========================
# FUNÇÃO API
# ==========================
def buscar_clima(lat, lon, data_hora):
    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "precipitation,rain,visibility,weathercode,temperature_2m,apparent_temperature,windspeed_10m,windgusts_10m",
        "start": data_hora,
        "end": data_hora,
        "timezone": "America/Fortaleza"
    }

    try:
        r = requests.get(url, params=params, timeout=15)

        if r.status_code != 200:
            print(f"Erro HTTP {r.status_code}")
            return None

        data = r.json()
        h = data.get("hourly")

        if not h:
            return None

        return {
            "precipitation": h["precipitation"][0],
            "rain": h["rain"][0],
            "visibility": h["visibility"][0],
            "weathercode": h["weathercode"][0],
            "temperature": h["temperature_2m"][0],
            "apparent_temperature": h["apparent_temperature"][0],
            "windspeed": h["windspeed_10m"][0],
            "windgusts": h["windgusts_10m"][0],
        }

    except Exception as e:
        print("Erro:", e)
        return None


# ==========================
# LOOP PRINCIPAL
# ==========================
contador = 0

for i, row in df.iterrows():

    if contador >= LIMITE:
        print("Limite atingido")
        break

    if pd.notna(row["temperature"]):
        continue

    lat = row["latitude"]
    lon = row["longitude"]

    if pd.isna(lat) or pd.isna(lon):
        continue

    dia = row.get("dia", "")
    hora = row.get("horario", "")
    cidade = row.get("cidade", "")

    data_hora = f"{dia}T{hora}:00"
    chave = f"{lat}_{lon}_{cidade}_{dia}_{hora}"

    # ==========================
    # CACHE + API
    # ==========================
    if chave in cache:
        clima = cache[chave]
    else:
        clima = buscar_clima(lat, lon, data_hora)

        if clima:
            cache[chave] = clima
            contador += 1

            time.sleep(0.2 + random.uniform(0, 0.2))

    # ==========================
    # APLICAR RESULTADO
    # ==========================
    if clima:
        for k, v in clima.items():
            df.at[i, k] = str(v)

    print(f"Linha {i} processada ({contador}/{LIMITE})")

    # ==========================
    # AUTO SAVE
    # ==========================
    agora = datetime.datetime.now()

    if (agora - ultimo_save).seconds >= 300:
        df.to_csv(ARQUIVO, sep=",", index=False, encoding="latin1")
        print("Salvando progresso (5 min)...")
        ultimo_save = agora


# ==========================
# SALVAR FINAL
# ==========================
df.to_csv(ARQUIVO, sep=",", index=False, encoding="latin1")

print("Finalizado e salvo.")