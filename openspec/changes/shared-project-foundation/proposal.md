# T02 · Base compartida y ejecución reproducible de notebooks

## Why

La issue #2 debe dar a las sesiones del equipo un entorno, comandos, verificaciones y fuentes
comunes. T11 (#14) ya desarrolla el análisis por separado y necesita ejecutar su notebook sin
depender de kernels globales ni alterar originales. Tener pruebas locales no equivale a CI activa.

## What Changes

- Python 3.12 con `.venv` por worktree, dependencias directas y locks por perfil EDA/dev.
- Runner de notebooks con entradas verificadas, kernel nuevo, PNG, trazabilidad y salida ignorada.
- Comandos Task nuevos sin alterar las operaciones Docker existentes.
- CI de Python y OpenSpec preparada localmente; sin despliegue, secretos o activación remota.
- AGENTS y documentación común, bitácora y manual de T02.
- Auditoría y propuesta concreta para el ciclo de tarjetas del Project, sin instalar automatización
  privilegiada ni cambiar campos/secretos sin autorización.

## Impact

- Rama `chore/2-shared-project-foundation`, base main `64f1ebd` al comenzar; revisión Juan Carlos.
- T11 conserva `analysis/` y sus conclusiones; esta entrega no crea ni sobrescribe su notebook.
- No se modifican Dockerfile, dependencias o código del dashboard, ni Compose/SQL de Juan Carlos.
- pandas reutiliza la versión autorizada existente de `dashboard/requirements.txt` como constraint;
  no se instala Streamlit o Plotly en un entorno EDA nuevo. Migrar esa fuente requiere coordinación.
- La aprobación de T02 no autoriza merge ni activación de CI/Project; comunicar resultados locales
  y verificaciones remotas pendientes por separado.

David Lafuente (@davidlafuentem), con asistencia de OpenCode. Preserva contribuciones del equipo.
