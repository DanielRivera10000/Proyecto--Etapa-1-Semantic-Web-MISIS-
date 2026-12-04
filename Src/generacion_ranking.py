from getpass import getpass
from neo4j import GraphDatabase

from generacion_grafo import proyectar_neo4j_in_networkx, recomendar_ppr, run_cypher
from rag import embedder


# ------------- CONEXIÓN -------------
url = "bolt://localhost:7687"
usuario = "neo4j"

# ------------------------- CALCULO DE PUNTAJES -------------------------

def obtener_puntajes(sesion, candidatos, consulta):
    embedding = embedder.embed_query(consulta)
    ids = [c["track_id"] for c in candidatos]

    resultados = run_cypher(sesion, """
        MATCH (c:Chunk)
        WHERE c.track_id IN $ids AND c.embedding IS NOT NULL
        RETURN c.track_id AS track_id,
               max(vector.similarity.cosine(c.embedding, $embedding))
               AS puntaje_rag
    """, ids=ids, embedding=embedding)

    return {r["track_id"]: r["puntaje_rag"] for r in resultados}


def combinar_puntajes(candidatos, puntajes):
    maximo = max(c["puntaje_grafo"] for c in candidatos)

    for cancion in candidatos:
        grafo = cancion["puntaje_grafo"] / maximo
        rag = puntajes.get(cancion["track_id"])

        cancion["puntaje_grafo"] = grafo
        cancion["puntaje_rag"] = rag
        cancion["puntaje_final"] = 0.7 * grafo + 0.3 * (rag or 0)

    return sorted(
        candidatos,
        key=lambda c: (-c["puntaje_final"], c["track_id"])
    )


# ------------------------- GENERAR RECOMENDACIONES -------------------------

def generar_recomendaciones(sesion, G, preferencias, consulta, k=10):
    candidatos = recomendar_ppr(G, preferencias, k=500)

    if not candidatos:
        return []

    puntajes = obtener_puntajes(sesion, candidatos, consulta)
    ranking = combinar_puntajes(candidatos, puntajes)

    return ranking[:k]


def generar_ranking():
    contrasena = getpass("Contraseña de Neo4j: ")

    entrada = input("Ingrese sus preferencias musicales: ")
    preferencias = entrada.split(",")

    consulta = input("Ingrese una temática musical: ")
    consulta = consulta.strip() or entrada

    with GraphDatabase.driver(url, auth=(usuario, contrasena)) as driver:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as sesion:
            G = proyectar_neo4j_in_networkx(sesion)
            ranking = generar_recomendaciones(
                sesion, G, preferencias, consulta
            )

    # ------------------------- RESULTADOS -------------------------
    
    if ranking:
        print("Canciones recomendadas:")

        for posicion, cancion in enumerate(ranking, 1):
            print(
                posicion,
                cancion["titulo"],
                "-",
                cancion["artista"],
                "| Puntaje:",
                round(cancion["puntaje_final"], 6)
            )
    else:
        print("No se encontraron recomendaciones")


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    generar_ranking()
