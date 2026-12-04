import csv
import json
from pathlib import Path

# ------------- RUTAS y URLs -------------
ruta = Path("Data/grupo_1.csv")
ruta_music4all = Path("Data/SongInterpretation/id_information.csv")
ruta_interpretaciones = Path("Data/SongInterpretation/dataset_positive_256_clean.json")
ruta_final = Path("Resultados/interpretaciones_final.csv")


def normalizar(texto):
    return " ".join(texto.casefold().split())


# ------------------------- OBTENER CANCIONES -------------------------
def obtener_canciones(ruta_archivo, titulo, artista, separador, ids=None):
    canciones = {}

    with ruta_archivo.open(encoding="utf-8-sig", newline="") as csv_archivo:
        archivo = csv.DictReader(csv_archivo, delimiter=separador)

        for fila in archivo:
            if ids is not None and fila["id"] not in ids:
                continue

            clave = (normalizar(fila[titulo]), normalizar(fila[artista]))

            if all(clave):
                canciones.setdefault(clave, []).append(fila)

    return canciones


# ------------------------- RECONCILIAR CANCIONES -------------------------
def reconciliar_canciones(originales, externas):
    coincidencias = {}

    for clave, filas in externas.items():
        candidatas = originales.get(clave, [])

        if len(filas) == 1 and len(candidatas) == 1:
            coincidencias[filas[0]["id"]] = (candidatas[0], filas[0])

    return coincidencias


# ------------------------- INTEGRACIÓN DE INTERPRETACIONES -------------------------
def organizar_interpretaciones(interpretaciones, coincidencias):
    resultados = []
    vistos = set()

    for fila in interpretaciones:
        id_cancion = fila["music4all_id"]
        comentario = fila["comment"].strip()

        if id_cancion not in coincidencias or not comentario:
            continue

        cancion, externa = coincidencias[id_cancion]
        clave = (cancion["track_id"], comentario)

        if clave in vistos:
            continue

        vistos.add(clave)
        album = normalizar(cancion["release"])

        resultados.append({
            "track_id": cancion["track_id"],
            "title": cancion["title"],
            "artist_name": cancion["artist_name"],
            "music4all_id": id_cancion,
            "songmeanings_id": fila["songmeanings_id"],
            "interpretacion": comentario,
            "coincidencia_album": bool(album and album == normalizar(externa["album_name"])),
            "source": "Song Interpretation Dataset",
            "url": "https://zenodo.org/records/7429711"
        })

    return resultados


def procesar_interpretaciones():
    with ruta_interpretaciones.open(encoding="utf-8") as archivo:
        interpretaciones = json.load(archivo)

    ids = {fila["music4all_id"] for fila in interpretaciones if fila["comment"].strip()}

    originales = obtener_canciones(ruta, "title", "artist_name", ",")
    externas = obtener_canciones(ruta_music4all, "song", "artist", "\t", ids)

    coincidencias = reconciliar_canciones(originales, externas)
    resultados = organizar_interpretaciones(interpretaciones, coincidencias)

    if resultados:
        with ruta_final.open("w", encoding="utf-8-sig", newline="") as csv_archivo:
            archivo = csv.DictWriter(csv_archivo, fieldnames=list(resultados[0]))
            archivo.writeheader()
            archivo.writerows(resultados)


    # ------------------------- RESULTADOS  -------------------------
    print("Interpretaciones disponibles:", len(interpretaciones))
    print("Interpretaciones encontradas:", len(resultados))
    print("Canciones enriquecidas:", len({r["track_id"] for r in resultados}))


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    procesar_interpretaciones()
