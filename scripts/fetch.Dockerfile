# Minimal image for scripts/fetch-dataset.sh (bash, curl, unzip, sha256sum).
FROM alpine:3.24.4
RUN apk add --no-cache bash curl unzip coreutils
