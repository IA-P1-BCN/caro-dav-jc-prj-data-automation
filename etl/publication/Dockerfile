# David Lafuente (@davidlafuentem), assisted by OpenCode. Explicit pending T05 dependency.
# Build from repo root with --build-context extraction=/verified/t05/etl.
ARG EXTRACTION_IMAGE=olist-etl:t05-local
FROM ${EXTRACTION_IMAGE}

# Reuse T05's locked Python/driver/user. The named context supplies its current reviewed
# (or explicitly tested pending) extraction source, not a second implementation in T06.
COPY --from=extraction src /app/etl/src
COPY etl/publication /app/etl/publication
COPY docs/verification/t01_values.py /app/docs/verification/t01_values.py
COPY openspec/changes/define-initial-data-contract/specs/olist-data/spec.md /app/openspec/changes/define-initial-data-contract/specs/olist-data/spec.md

ENV PYTHONPATH=/app:/app/etl
USER 10001:10001
ENTRYPOINT ["python", "-B", "-m", "etl.publication"]
