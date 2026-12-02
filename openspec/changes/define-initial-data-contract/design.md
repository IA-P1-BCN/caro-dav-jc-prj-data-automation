# Diseño de la especificación T01

## Context

Entrega inicial prevista para 2026-12-04. Equipo mixto Mac/Windows. Hay PR de infraestructura
y dashboard en paralelo; T01 no debe absorber sus entregables ni instalar la estructura de T02.

## Decisions

1. **Una responsabilidad, una fuente:** `specs/olist-data/spec.md` gobierna requisitos, tipos y
   fórmulas. `docs/evidence/olist-profile.json` registra una observación del origen, no reglas.
   `docs/verification/t01_examples.json` contiene entradas ficticias y resultados esperados;
   el comprobador solo verifica esos ejemplos, no es código de producción para reutilizar como ETL.
2. **Tres granos separados:** pedidos, artículos y registros de pago. Filtrar pedidos primero y
   restringir las otras tablas por sus IDs. Una combinación necesaria agrega cada relación antes
   de usar LEFT JOIN; LEFT JOIN sin agregación no impide multiplicar filas.
3. **Ausencia no equivale a cero:** un pedido sin pago permanece; su ausencia se cuenta. Si una
   selección no contiene registros de pago, el indicador monetario es no disponible, no cero.
   Una suma conocida de cero sí se presenta como cero cuando existen registros.
4. **Conciliación contra la misma fuente:** salida versus sus registros seleccionados en MySQL
   debe coincidir; pagos versus productos más flete es diagnóstico, no igualdad universal.
5. **Calidad por ámbito:** claves de pedido/artículo/pago son obligatorias; las repeticiones de
   review_id o prefijo postal no infringen esas claves y no se depuran automáticamente.
6. **Publicación completa:** T06 debe acordar el mecanismo con T07/T08. Se exige consistencia
   del conjunto, pero no se impone aquí un manifiesto concreto ni se implementa su protocolo.
7. **Dinero:** valores decimal exacto, dos decimales en CSV, sin float para conciliar.
   Redondeo de presentación de porcentajes a dos decimales, mitad hacia arriba; no redondear
   importes por pedido para ocultar diferencias. No se infiere liquidación bancaria o beneficio.

## Risks / Trade-offs

- El origen tiene un pedido entregado sin pago: conservarlo evita alterar la población, pero exige
  cobertura visible junto al indicador monetario. El dato desconocido no se estima.
- Conservar dos nombres de categoría evita perder información cuando falta traducción. No se
  unen categorías distintas solo porque sus etiquetas de presentación coincidan.
- Perfilado completo con biblioteca estándar evita instalar dependencias; geolocalización exige
  memoria para detectar duplicados exactos. El paso es opcional, local y no forma parte del ETL.
- Validar OpenSpec verifica estructura, no verdad de fórmulas ni aprobación humana.

## Migration Plan

No hay migración de base de datos. Revisión por compañeros → integración autorizada → T02/T04
implementan herramientas y consumidores. Cambiar columnas, poblaciones o fórmulas requiere nuevo
cambio revisado, no adaptación silenciosa de cada consumidor.

## Attribution

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Preserva autoría del dataset Olist.
