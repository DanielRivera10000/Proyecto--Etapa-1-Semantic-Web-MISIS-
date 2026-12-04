
# Librerías
import os
import asyncio

from getpass import getpass
from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j_graphrag.llm import AzureOpenAILLM
from neo4j_graphrag.embeddings import AzureOpenAIEmbeddings
from neo4j_graphrag.components.text_splitters.fixed_size_splitter import FixedSizeSplitter
from neo4j_graphrag.indexes import create_vector_index
from neo4j_graphrag.retrievers import VectorRetriever
from neo4j_graphrag.generation import GraphRAG
from neo4j_graphrag.exceptions import LLMGenerationError


# ------------- CONEXIÓN Y CONFIGURACIÓN -------------
load_dotenv(".env")

url = "bolt://localhost:7687"
usuario = "neo4j"
CHUNK_INDEX = "music-chunk-index"

configuracion = {
    "api_key": os.getenv("API_KEY"),
    "azure_endpoint": os.getenv("AZURE_ENDPOINT"),
    "api_version": os.getenv("API_VERSION")
}


# ------------------------- MODELOS -------------------------
llm = AzureOpenAILLM(
    model_name=os.getenv("DEPLOYMENT_NAME"),
    model_params={"temperature": 0},
    **configuracion
)

embedder = AzureOpenAIEmbeddings(
    model=os.getenv("DEPLOYMENT_NAME_EMBEDDINGS"),
    **configuracion
)

text_splitter = FixedSizeSplitter(chunk_size=1000, chunk_overlap=150)


# ------------------------- GENERAR FRAGMENTOS -------------------------
async def generar_fragmentos(sesion):
    interpretaciones = sesion.run("""
        MATCH (c:Cancion)-[:tieneInterpretacion]->(i:Interpretacion)
        RETURN i.id AS id, c.track_id AS track_id,
               c.titulo AS titulo, i.artist_name AS artista,
               i.interpretacion AS texto
    """).data()

    fragmentos = []

    for fila in interpretaciones:
        resultado = await text_splitter.run(text=fila["texto"])

        for chunk in resultado.chunks:
            fragmentos.append({
                "id": fila["id"] + "-" + str(chunk.index),
                "interpretacion_id": fila["id"],
                "track_id": fila["track_id"],
                "titulo": fila["titulo"],
                "artista": fila["artista"],
                "text": chunk.text,
                "index": chunk.index
            })

    sesion.run("""
        CREATE CONSTRAINT IF NOT EXISTS
        FOR (n:Chunk) REQUIRE n.id IS UNIQUE
    """).consume()

    sesion.run("""
        UNWIND $fragmentos AS fila
        MATCH (i:Interpretacion {id: fila.interpretacion_id})
        MERGE (c:Chunk {id: fila.id})
        SET c += fila
        MERGE (c)-[:FROM_DOCUMENT]->(i)
    """, fragmentos=fragmentos).consume()

    return len(fragmentos)


# ------------------------- GENERAR EMBEDDINGS -------------------------
def generar_embeddings(sesion):
    fragmentos = sesion.run("""
        MATCH (c:Chunk)
        WHERE c.embedding IS NULL
        RETURN c.id AS id, c.text AS texto
    """).data()

    for i in range(0, len(fragmentos), 32):
        lote = fragmentos[i:i + 32]

        respuesta = embedder.client.embeddings.create(
            model=os.getenv("DEPLOYMENT_NAME_EMBEDDINGS"),
            input=[fila["texto"] for fila in lote]
        )

        datos = [
            {
                "id": lote[r.index]["id"],
                "embedding": r.embedding
            }
            for r in respuesta.data
        ]

        sesion.run("""
            UNWIND $datos AS fila
            MATCH (c:Chunk {id: fila.id})
            SET c.embedding = fila.embedding
        """, datos=datos).consume()

    return len(fragmentos)


# ------------------------- PROCESAMIENTO RAG -------------------------
def generar_indice(driver, sesion):
    create_vector_index(
        driver,
        CHUNK_INDEX,
        label="Chunk",
        embedding_property="embedding",
        dimensions=1536,
        similarity_fn="cosine",
        fail_if_exists=False
    )

    sesion.run("CALL db.awaitIndexes(300)").consume()


def buscar_interpretaciones(retriever, consulta, k=100):
    resultados = retriever.get_search_results(
        query_text=consulta,
        top_k=k
    )

    return [
        {**dict(r["node"]), "puntaje_rag": r["score"]}
        for r in resultados.records
    ]


def generar_respuesta(retriever, consulta):
    graph_rag = GraphRAG(retriever, llm=llm)

    try:
        return graph_rag.search(
            query_text=consulta,
            retriever_config={"top_k": 6}
        ).answer

    except LLMGenerationError:
        return "No fue posible generar la explicación."


# ------------------------- EJECUTAR RAG -------------------------
def ejecutar_rag():
    contrasena = getpass("Contraseña de Neo4j: ")

    with GraphDatabase.driver(url, auth=(usuario, contrasena)) as driver:
        driver.verify_connectivity()

        with driver.session(database="neo4j") as sesion:
            cantidad_fragmentos = asyncio.run(generar_fragmentos(sesion))
            cantidad_embeddings = generar_embeddings(sesion)
            generar_indice(driver, sesion)

        retriever = VectorRetriever(
            driver,
            CHUNK_INDEX,
            embedder,
            return_properties=["track_id", "titulo", "artista", "text", "index"]
        )

        consulta = input("Ingrese una preferencia musical: ")

        resultados = buscar_interpretaciones(retriever, consulta, k=5)
        respuesta = generar_respuesta(retriever, consulta)


    # ------------------------- RESULTADOS  -------------------------
    print("Fragmentos procesados:", cantidad_fragmentos)
    print("Nuevos embeddings generados:", cantidad_embeddings)
    print("Indice vectorial listo")

    print("\nInterpretaciones encontradas:")

    for resultado in resultados:
        print(
            resultado["titulo"],
            "-",
            resultado["artista"],
            "| Puntaje:",
            round(resultado["puntaje_rag"], 6)
        )

    print("\nRespuesta RAG:")
    print(respuesta)


# ------------- EJECUCIÓN DEL PROGRAMA -------------
if __name__ == "__main__":
    ejecutar_rag()