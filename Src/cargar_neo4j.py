import csv
import hashlib
from pathlib import Path
from decimal import Decimal
from itertools import islice
from getpass import getpass
from neo4j import GraphDatabase
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF
from rdflib.compare import to_canonical_graph

# ------------- RUTAS -------------
ruta_ontologia = Path("ontology.ttl")
ruta_instancias = Path("instances.ttl")
ruta_interpretaciones = Path("Resultados/interpretaciones_final.csv")

url = "bolt://localhost:7687"
usuario = "neo4j"


def cargar_lotes(sesion, consulta, datos):
    datos = iter(datos)
    cantidad = 0

    while lote := list(islice(datos, 1000)):
        sesion.run(consulta, filas=lote).consume()
        cantidad += len(lote)

    return cantidad


# ------------------------- CARGAR ONTOLOGÍA -------------------------
def cargar_ontologia(sesion):
    grafo = to_canonical_graph(
        Graph().parse(ruta_ontologia, format="turtle")
    )

    datos = (
        {"sujeto": s.n3(), "predicado": str(p), "objeto": o.n3()}
        for s, p, o in grafo
    )

    consulta = """
    UNWIND $filas AS fila
    MERGE (s:TerminoOntologia {id: fila.sujeto})
    MERGE (o:TerminoOntologia {id: fila.objeto})
    MERGE (s)-[:AXIOMA {predicado: fila.predicado}]->(o)
    """

    return cargar_lotes(sesion, consulta, datos)


# ------------------------- CARGAR INSTANCIAS -------------------------
def nombre_local(uri):
    return str(uri).split("#")[-1]


def obtener_nodos(grafo):
    for sujeto in set(grafo.subjects(RDF.type)):
        etiquetas = [
            nombre_local(tipo)
            for tipo in grafo.objects(sujeto, RDF.type)
        ]

        propiedades = {}

        for propiedad, objeto in grafo.predicate_objects(sujeto):
            if isinstance(objeto, Literal):
                valor = objeto.toPython()

                if isinstance(valor, Decimal):
                    valor = float(valor)

                clave = nombre_local(propiedad)
                propiedades.setdefault(clave, []).append(valor)

        propiedades = {
            clave: valores[0] if len(valores) == 1 else valores
            for clave, valores in propiedades.items()
        }

        yield {
            "uri": str(sujeto),
            "etiquetas": etiquetas,
            "propiedades": propiedades
        }


def cargar_instancias(sesion):
    grafo = Graph().parse(ruta_instancias, format="turtle")

    consulta_nodos = """
    UNWIND $filas AS fila
    MERGE (n:Recurso {uri: fila.uri})
    SET n:$(fila.etiquetas)
    SET n += fila.propiedades
    """

    cantidad_nodos = cargar_lotes(
        sesion, consulta_nodos, obtener_nodos(grafo)
    )

    relaciones = (
        {"origen": str(s), "tipo": nombre_local(p), "destino": str(o)}
        for s, p, o in grafo
        if p != RDF.type and isinstance(o, URIRef)
    )

    consulta_relaciones = """
    UNWIND $filas AS fila
    MATCH (a:Recurso {uri: fila.origen})
    MATCH (b:Recurso {uri: fila.destino})
    MERGE (a)-[:$(fila.tipo)]->(b)
    """

    cantidad_relaciones = cargar_lotes(
        sesion, consulta_relaciones, relaciones
    )

    return cantidad_nodos, cantidad_relaciones


# ------------------------- CARGAR INTERPRETACIONES -------------------------
def cargar_interpretaciones(sesion):
    consulta = """
    UNWIND $filas AS fila
    MATCH (c:Cancion {track_id: fila.track_id})
    MERGE (i:Interpretacion {id: fila.id})
    SET i += fila
    MERGE (c)-[:tieneInterpretacion]->(i)
    """

    with ruta_interpretaciones.open(encoding="utf-8-sig", newline="") as csv_archivo:
        datos = list(csv.DictReader(csv_archivo))

    for fila in datos:
        clave = fila["track_id"] + "|" + fila["interpretacion"]
        fila["id"] = hashlib.sha256(clave.encode("utf-8")).hexdigest()
        fila["coincidencia_album"] = fila["coincidencia_album"].lower() == "true"

    return cargar_lotes(sesion, consulta, datos)

# ------------------------- CARGAR NEO4J -------------------------
def cargar_neo4j():
    contrasena = getpass("Contraseña de Neo4j: ")

    with GraphDatabase.driver(url, auth=(usuario, contrasena)) as driver:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as sesion:
            sesion.run("""
                CREATE CONSTRAINT IF NOT EXISTS
                FOR (n:Recurso) REQUIRE n.uri IS UNIQUE
            """).consume()

            sesion.run("""
                CREATE CONSTRAINT IF NOT EXISTS
                FOR (n:Cancion) REQUIRE n.track_id IS UNIQUE
            """).consume()

            sesion.run("""
                CREATE CONSTRAINT IF NOT EXISTS
                FOR (n:Interpretacion) REQUIRE n.id IS UNIQUE
            """).consume()

            cantidad_tripletas = cargar_ontologia(sesion)
            cantidad_nodos, cantidad_relaciones = cargar_instancias(sesion)
            cantidad_interpretaciones = cargar_interpretaciones(sesion)


    # ------------------------- RESULTADOS  -------------------------
    print("Tripletas de la ontología:", cantidad_tripletas)
    print("Nodos procesados:", cantidad_nodos)
    print("Relaciones procesadas:", cantidad_relaciones)
    print("Interpretaciones procesadas:", cantidad_interpretaciones)
    print("Carga finalizada")


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    cargar_neo4j()