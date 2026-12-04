
# Librerías
import sys
from pathlib import Path
from getpass import getpass
from flask import Flask, render_template, request
from neo4j import GraphDatabase

sys.path.insert(0, str(Path(__file__).resolve().parent / "Src"))

from generacion_grafo import proyectar_neo4j_in_networkx
from generacion_ranking import generar_recomendaciones, url, usuario

app = Flask(__name__)


# ------------------------- OBTENER GÉNEROS -------------------------
def obtener_generos(G):
    generos = {}

    for nodo, datos in G.nodes(data=True):
        if "GeneroMusical" in datos["etiquetas"]:
            nombre = datos["nombre"]

            if not isinstance(nombre, str) or not nombre.strip():
                continue

            cantidad = sum(
                "Cancion" in G.nodes[n]["etiquetas"]
                for n in G.successors(nodo)
            )

            if cantidad > 0:
                generos[nombre] = cantidad

    principales = sorted(
        generos, key=lambda g: (-generos[g], g.casefold())
    )[:20]

    return principales


# ------------------------- INTERFAZ -------------------------
@app.route("/", methods=["GET", "POST"])
def inicio():
    genero = ""
    preferencias = ""
    tematica = ""
    cantidad = 10
    recomendaciones = []
    mensaje = ""

    generos = app.config["GENEROS"]

    if request.method == "POST":
        genero = request.form.get("genero", "")
        preferencias = request.form.get("preferencias", "")
        tematica = request.form.get("tematica", "")
        cantidad = request.form.get("cantidad", 10, type=int)

        if cantidad not in (5, 10, 20):
            cantidad = 10

        entradas = [
            p.strip() for p in preferencias.split(",") if p.strip()
        ]

        if genero in generos:
            entradas.append(genero)

        if entradas:
            consulta = tematica.strip() or ", ".join(entradas)

            with app.config["DRIVER"].session(database="neo4j") as sesion:
                recomendaciones = generar_recomendaciones(
                    sesion,
                    app.config["GRAFO"],
                    entradas,
                    consulta,
                    k=cantidad
                )

            for cancion in recomendaciones:
                if isinstance(cancion["artista"], list):
                    cancion["artista"] = ", ".join(cancion["artista"])

            if not recomendaciones:
                mensaje = "No se encontraron recomendaciones."

        else:
            mensaje = "Ingrese al menos una preferencia musical."

    return render_template(
        "home.html",
        generos=generos,
        genero=genero,
        preferencias=preferencias,
        tematica=tematica,
        cantidad=cantidad,
        recomendaciones=recomendaciones,
        mensaje=mensaje
    )


# ------------------------- INICIAR APLICACIÓN -------------------------
def iniciar_app():
    contrasena = getpass("Contraseña de Neo4j: ")

    with GraphDatabase.driver(url, auth=(usuario, contrasena)) as driver:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as sesion:
            G = proyectar_neo4j_in_networkx(sesion)

        app.config["GRAFO"] = G
        app.config["DRIVER"] = driver
        app.config["GENEROS"] = obtener_generos(G)

        app.run()


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    iniciar_app()

