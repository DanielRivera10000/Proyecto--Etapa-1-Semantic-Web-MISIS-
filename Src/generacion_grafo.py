# Librerías
import networkx as nx
from getpass import getpass
from neo4j import GraphDatabase

# ------------- CONEXIÓN -------------
url = "bolt://localhost:7687"
usuario = "neo4j"


def run_cypher(sesion, query, **parameters):
    return [dict(r) for r in sesion.run(query, **parameters)]


# ------------------------- PROYECTAR GRAFO -------------------------
def proyectar_neo4j_in_networkx(sesion):
    G = nx.DiGraph()

    nodos = run_cypher(sesion, """
        MATCH (n:Recurso)
        WHERE n:Cancion OR n:Artista OR n:Lanzamiento
           OR n:GeneroMusical OR n:Lugar
        RETURN n.uri AS id, labels(n) AS etiquetas,
               n.titulo AS titulo, n.nombre AS nombre,
               n.nombre_artista AS artista,
               n.nombre_musicbrainz AS nombre_musicbrainz,
               n.track_id AS track_id
    """)

    for row in nodos:
        G.add_node(row["id"], **row)

    relaciones = run_cypher(sesion, """
        MATCH (a:Recurso)-[r]->(b:Recurso)
        WHERE type(r) IN [
            'interpretadoPor',
            'perteneceALanzamiento',
            'tieneGenero',
            'tieneGeneroPrincipal',
            'tieneGeneroMinoritario',
            'asociadoALugar'
        ]
        RETURN a.uri AS origen, b.uri AS destino
    """)

    for row in relaciones:
        origen = row["origen"]
        destino = row["destino"]

        G.add_edge(origen, destino)
        G.add_edge(destino, origen)

    return G


# ------------------------- PREFERENCIAS -------------------------
def normalizar(texto):
    return " ".join(texto.casefold().split())


def buscar_preferencias(graph, preferencias):
    preferencias = {normalizar(p) for p in preferencias}
    semillas = []

    for nodo, datos in graph.nodes(data=True):
        nombres = []

        for propiedad in [
            "titulo", "nombre", "artista", "nombre_musicbrainz"
        ]:
            valor = datos.get(propiedad)

            if isinstance(valor, list):
                nombres.extend(valor)
            elif valor:
                nombres.append(valor)

        if any(normalizar(n) in preferencias for n in nombres):
            semillas.append(nodo)

    return semillas


def recomendar_ppr(graph, preferencias, alpha=0.85, k=100):
    semillas = buscar_preferencias(graph, preferencias)

    if not semillas:
        return []

    scores = nx.pagerank(
        graph,
        alpha=alpha,
        personalization={nodo: 1.0 for nodo in semillas},
        max_iter=300,
        tol=1e-10
    )

    items = []

    for nodo, score in scores.items():
        datos = graph.nodes[nodo]

        if "Cancion" not in datos["etiquetas"]:
            continue

        if nodo in semillas or score <= 0:
            continue

        artistas = [
            graph.nodes[a]["artista"]
            for a in graph.successors(nodo)
            if "Artista" in graph.nodes[a]["etiquetas"]
        ]

        items.append({
            "track_id": datos["track_id"],
            "titulo": datos["titulo"],
            "artista": artistas[0] if artistas else "",
            "puntaje_grafo": float(score)
        })

    return sorted(
        items,
        key=lambda x: (-x["puntaje_grafo"], x["track_id"])
    )[:k]


# ------------------------- GENERAR GRAFO -------------------------
def generar_grafo():
    contrasena = getpass("Contraseña de Neo4j: ")

    with GraphDatabase.driver(url, auth=(usuario, contrasena)) as driver:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as sesion:
            G = proyectar_neo4j_in_networkx(sesion)

    entrada = input("Ingrese sus preferencias musicales: ")
    preferencias = entrada.split(",")

    candidatos = recomendar_ppr(G, preferencias, k=10)


    # ------------------------- RESULTADOS  -------------------------
    print("Nodos:", G.number_of_nodes())
    print("Aristas:", G.number_of_edges())

    if candidatos:
        print("Canciones candidatas:")

        for posicion, cancion in enumerate(candidatos, 1):
            print(
                posicion,
                cancion["titulo"],
                "-",
                cancion["artista"],
                "| Puntaje:",
                round(cancion["puntaje_grafo"], 8)
            )
    else:
        print("No se encontraron canciones candidatas")


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    generar_grafo()
