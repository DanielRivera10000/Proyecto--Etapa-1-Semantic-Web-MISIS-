
# Librerías
import csv
import urllib.error
from pathlib import Path
from consultar_musicbrainz import consultar_musicbrainz


# ------------- RUTAS -------------
ruta_canciones = Path("Resultados/canciones_enriquecidas_final.csv")
ruta_resenas = Path("Resultados/resenas_critiquebrainz.csv")
url_api = "https://critiquebrainz.org/ws/1/review/"


# ------------------------- OBTENER CANCIONES -------------------------
def obtener_canciones():
    canciones = {}

    with ruta_canciones.open(encoding="utf-8-sig", newline="") as csv_archivo:
        for fila in csv.DictReader(csv_archivo):
            clave = (fila["title"].strip().casefold(), fila["artist_mbid"].strip())
            canciones.setdefault(clave, []).append(fila)

    return canciones


# ------------------------- OBTENER RESENAS -------------------------
def obtener_resenas():
    resenas = []
    offset = 0

    while True:
        url = f"{url_api}?entity_type=recording&review_type=review&limit=50&offset={offset}"
        datos = consultar_musicbrainz(url)

        resenas.extend(datos["reviews"])
        offset += len(datos["reviews"])

        if offset >= datos["count"] or not datos["reviews"]:
            break

    return resenas


# ------------------------- RELACIONAR CANCIONES -------------------------
def relacionar_canciones(canciones, resenas):
    resultados = []
    recordings = {}

    for resena in resenas:
        id_recording = resena["entity_id"]

        if id_recording not in recordings:
            url = f"https://musicbrainz.org/ws/2/recording/{id_recording}?fmt=json&inc=artist-credits"

            try:
                recordings[id_recording] = consultar_musicbrainz(url)
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
                recordings[id_recording] = None
                continue

        recording = recordings[id_recording]

        if not recording or recording.get("length") is None:
            continue

        titulo = recording["title"].strip().casefold()
        candidatos = {}

        for artista in recording.get("artist-credit", []):
            clave = (titulo, artista["artist"]["id"])

            for cancion in canciones.get(clave, []):
                try:
                    diferencia = abs(float(cancion["duration"]) * 1000 - recording["length"])
                except (ValueError, TypeError):
                    continue

                if diferencia <= 10000:
                    candidatos[cancion["track_id"]] = cancion

        if len(candidatos) != 1:
            continue

        cancion = next(iter(candidatos.values()))

        resultados.append({
            "track_id": cancion["track_id"],
            "title": cancion["title"],
            "artist_name": cancion["artist_name"],
            "artist_mbid": cancion["artist_mbid"],
            "recording_mbid": id_recording,
            "id_resena": resena["id"],
            "resena": resena.get("text"),
            "calificacion": resena.get("rating"),
            "idioma": resena.get("language"),
            "autor": (resena.get("user") or {}).get("display_name"),
            "licencia": resena.get("license_id"),
            "url_licencia": resena.get("info_url"),
            "source": "CritiqueBrainz",
            "url": "https://critiquebrainz.org/review/" + resena["id"]
        })

        print(cancion["title"] + ": consulta exitosa")

    return resultados


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    canciones = obtener_canciones()
    resenas = obtener_resenas()

    print("Resenas disponibles:", len(resenas))

    resultados = relacionar_canciones(canciones, resenas)

    if resultados:
        with ruta_resenas.open("w", encoding="utf-8-sig", newline="") as csv_archivo:
            archivo = csv.DictWriter(csv_archivo, fieldnames=list(resultados[0]))
            archivo.writeheader()
            archivo.writerows(resultados)

    print("Resenas encontradas:", len(resultados))
    print("Canciones enriquecidas:", len({r["track_id"] for r in resultados}))
