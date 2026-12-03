# T05 · Seguimiento

- [x] Revisar issue, responsables, main y dependencias; autorizar avance paralelo.
- [x] Contenedor y conector fijados; configuración sin secretos en mensajes.
- [x] Carga de SQL externo y snapshot de lectura; sin publicación T06.
- [x] Fixtures y pruebas de adaptador, errores y aritmética independiente.
- [x] Verificar build, tests Linux y errores de contenedor aislados; registrar límites.
- [x] Prueba anticipada en copia T02/T04/T05, con SQL real y MySQL ficticio aislado.
- [x] Actualizar la rama desde main con T02, T04 y T11 ya mergeadas; conservar el trabajo local T05.
- [x] Cerrar dependencias: conector solo en Docker, unitarias en dev sin driver.
- [x] Incluir unitarias ETL y lint en tooling T02; preparar job Docker/MySQL ficticio en CI.
- [x] Repetir integración con SQL T04 exacto y MySQL ficticio sobre la base actual; verificar limpieza.
- [ ] Publicar con autorización y observar CI real de T05 en Linux/Windows y Docker Linux.
- [x] Autorización de montaje SQL comunicada por el usuario: añadido en solo lectura a ETL.
- [x] Verificar extracción de Olist real en MySQL aislado, cuenta SELECT, `.env` de prueba
  ignorado y servicio ETL de Compose aislado; fuente y hashes conservados, sin publicar CSV.
- [ ] Revisar con Juan Carlos configuración permanente del entorno local y entrega final;
  la cuenta temporal desaparece al retirar el servidor y no sustituye esa configuración.
- [ ] Revisar con compañero, publicación y merge solo con autorización específica.
