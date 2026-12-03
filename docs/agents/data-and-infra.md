# Datos e infraestructura (T03)

- Todo se ejecuta con `task <nombre>`; `task --list` muestra los comandos. Los scripts son bash, están
  en `scripts/` y corren en contenedores, así que en Windows basta con Docker y Task.
- Los servicios de Compose son `mysql`, `etl` y `dashboard` *(nombres provisionales hasta T02)*.
  `fetch` e `importer` son herramientas puntuales (perfil `tools`).
- Las credenciales solo van en `.env`, que nunca se sube a Git. `.env.example` lleva valores ficticios.
  Nunca se pasan contraseñas como argumento ni se imprimen.
- El dataset original se distribuye como release `data-vN` de este repo y se verifica contra el
  `data/SHA256SUMS` versionado. `data/raw/` es de solo lectura para todo salvo `fetch` y nunca se
  sube a Git. Un dataset nuevo lleva un tag nuevo; nunca se sobrescribe uno publicado.
- MySQL guarda el origen tal cual:
  - Se conservan todos los estados de pedido.
  - No se deduplica nada.
  - No se renombran columnas (ni siquiera `*_lenght`).
- Arrancar no importa ni borra. `task db:import` se niega si las tablas ya existen. `task db:destroy`
  (`down -v`) borra los datos y solo se usa a propósito.
- **Grano:** nunca se unen `order_items` con `order_payments` (ni con `order_reviews`) sin agregar
  antes, porque se infla el importe.
- Las consultas de las tres salidas están en `queries/` (T04). Quien las consume las lee tal cual,
  sin copias. Cualquier cambio pasa `task queries:check`, que debe terminar en 0.
- Detalles: [setup-docker.md](../setup-docker.md) y [data-provenance.md](../data-provenance.md).
