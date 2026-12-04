# Proyecto – Etapa 2 de Web Semántica (MISIS)
## NOTA: Este es el proceso para desarrollar la etapa 2. Si desea ver el proceso de la etapa 3, saltarse este proceso.

## 1. Requisitos

- Python 3 y Docker Desktop.
- Git y Git LFS (para descargar `instances.ttl`, que supera los 100 MB).
- Biblioteca RDFLib.

## 2. Descargar el proyecto

En una terminal, ejecutar:

- git lfs install
- git clone https://github.com/DanielRivera10000/Proyecto--Etapa-1-Semantic-Web-MISIS-.git
- cd Proyecto--Etapa-1-Semantic-Web-MISIS-
- git lfs pull
- python -m pip install rdflib

Es necesario tener GIT LFS para poder descargar las instancias debido a su peso.

## 3. Generar la ontología y las instancias

Los archivos `ontology.ttl` e `instances.ttl` ya estan incluidos. Para volver a genrarlos, se realizan los siguientes comandos.

- python Src/generacion_ontologia.py
- python Src/generacion_instancias.py

El segundo programa utiliza `Resultados/canciones_enriquecidas_final.csv`. Si se desea reconstruir los datos enriquecidos. Realizar los sigueintes comandos

- python Src/consultar_musicbrainz.py --limite 5 (Escoges)
- python Src/generacion_datos.py
- python Src/consultar_tagtraum.py
- python Src/generacion_instancias.py

## 4. Iniciar Fuseki

Abrir Docker Desktop y ejecutar:

```powershell
docker compose up -d
```

Para detern Fuseki

```powershell
docker compose down
```

Abrir **http://localhost:3030**. El usuario es `admin` y la contraseña local está configurada en `docker-compose.yml` (`proyecto1`).

En la interfaz de Fuseki:

1. Entrar a `Manage datasets` → `Add new dataset`.
2. Crear el dataset `musica` (preferiblemente con almacenamiento `TDB2`).
3. Abrir el dataset y seleccionar `Add data`.
4. Subir `ontology.ttl` y después `instances.ttl`.
5. Entrar a `Query` para ejecutar las consultas.

## 5. Ejecutar las consultas SPARQL

Las cinco consultas están en `Consultas/consultas.sparql`

1. Abrir el archivo de consultas.
2. Copiar una consulta a la vez.
3. Pegarla en la pestaña `Query` del dataset `musica` y ejecutarla.
4. Comparar los resultados con `Resultados Consultas.pdf`.


## NOTA
Para la Etapa 2, se incorporó Tagtraum CD2 como una segunda fuente de enriquecimiento, agregando información sobre géneros musicales principales y minoritarios de las canciones, además de identificar clasificaciones ambiguas. Se conservó la información original y se ampliaron los datos disponibles para construir la ontología y sus instancias RDF.


# Proyecto – Etapa 3 de Web Semántica (MISIS)

## NOTA: SI SOLO DESEA CORRER LA APP, DIRIGIRSE AL ULTIMO PASO DE ESTE PROCESO.

## 1. Requisitos

- Python 3 y Docker Desktop.
- Git y Git LFS.
- Credenciales de Azure OpenAI.

## 2. Descargar el proyecto

En una terminal, ejecutar:

- git lfs install
- git clone https://github.com/DanielRivera10000/Proyecto--Etapa-1-Semantic-Web-MISIS-.git
- cd Proyecto--Etapa-1-Semantic-Web-MISIS-
- git checkout etapa3
- git lfs pull

Instalar las bibliotecas necesarias:

```powershell
python -m pip install rdflib neo4j networkx scipy "neo4j-graphrag[openai]" python-dotenv flask
```
Es necesario tener Git LFS para descargar los archivos de mayor tamaño.

## 3. Iniciar Neo4j

Abrir Docker Desktop y ejecutar:

```powershell
docker compose up -d neo4j
```

Abrir **http://localhost:7474**.

- Usuario: `neo4j`
- Contraseña local: `14738912`

## 4. Integrar las interpretaciones y cargar el grafo

Ejecutar los siguientes comandos:

```powershell
python Src/consultar_SongInterpretation.py
python Src/cargar_neo4j.py
```

El primer programa genera el archivo `Resultados/interpretaciones_final.csv`. El segundo carga la ontología, las instancias y las interpretaciones musicales en Neo4j.

Para verificar la carga, se pueden ejecutar las consultas Cypher disponibles en `Consultas/consultas.cypher` desde Neo4j (opcional).

## 5. Configurar y ejecutar el componente RAG

Crear un archivo `.env` en la carpeta principal del proyecto con las credenciales correspondientes de Azure OpenAI.

```env
API_KEY=
AZURE_ENDPOINT=
API_VERSION=
DEPLOYMENT_NAME=
DEPLOYMENT_NAME_EMBEDDINGS=
```

Ejecutar:

```powershell
python Src/rag.py
```

Ingresar la contraseña de Neo4j y una temática musical, por ejemplo, `Songs about happiness and friendship`.

Este programa genera los fragmentos, embeddings y el índice vectorial.

## 6. Iniciar el la APP

Ejecutar:

```powershell
python app.py
```

Ingresar la contraseña de Neo4j y abrir **http://127.0.0.1:5000**.

En la interfaz:

1. Seleccionar uno o varios géneros musicales.
2. Ingresar una temática musical (opcional).
3. Seleccionar la cantidad de canciones (5, 10 o 20).
4. Presionar el botón Recomendar.

## NOTA

Para la Etapa 3, se utilizó Song Interpretation Dataset como fuente alternativa a CritiqueBrainz. El sistema combina Personalized PageRank y similitud semántica para generar las recomendaciones.