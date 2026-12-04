
// CONSULTAS CYPHER - PROYECTO ETAPA 3 (MISIS)

// ------------------------- CONSULTA 1 -------------------------
// ¿Cuáles son las etiquetas de los nodos registrados en Neo4j
// y cuántos nodos corresponden a cada etiqueta?

MATCH (n)
UNWIND labels(n) AS etiqueta
RETURN etiqueta, count(*) AS cantidad
ORDER BY cantidad DESC;


// ------------------------- CONSULTA 2 -------------------------
// ¿Cuáles son los tipos de relaciones registrados en Neo4j
// y cuántas relaciones corresponden a cada tipo?

MATCH ()-[r]->()
RETURN type(r) AS relacion, count(*) AS cantidad
ORDER BY cantidad DESC;


// ------------------------- CONSULTA 3 -------------------------
// ¿Cuántas canciones cuentan con interpretaciones asociadas
// y cuántas interpretaciones se incorporaron al grafo?

MATCH (c:Cancion)-[:tieneInterpretacion]->(i:Interpretacion)
RETURN count(DISTINCT c) AS canciones,
       count(i) AS interpretaciones;