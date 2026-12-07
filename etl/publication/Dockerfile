# David Lafuente (@davidlafuentem), assisted by OpenCode. Integrated T05 dependency.
# Build from repo root; no named build contexts or external worktrees required.
ARG EXTRACTION_IMAGE=olist-etl:t05-local
FROM ${EXTRACTION_IMAGE}

# Reuse T05's locked Python/driver/user and the extraction source from this same revision.
COPY etl/src /app/etl/src
COPY etl/publication /app/etl/publication
COPY docs/verification/t01_values.py /app/docs/verification/t01_values.py
COPY openspec/changes/define-initial-data-contract/specs/olist-data/spec.md /app/openspec/changes/define-initial-data-contract/specs/olist-data/spec.md

ENV PYTHONPATH=/app
USER 10001:10001
ENTRYPOINT ["python", "-B", "-m", "etl.publication"]
