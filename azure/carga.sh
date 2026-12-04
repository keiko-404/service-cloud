#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
codigo=${1:?Indique el UUID de un expediente de prueba}
chmod 644 "$HOME/.sgd-azure/tls.crt"
sudo docker run --rm --network host --add-host sgd.localhost:127.0.0.1 \
  -v "$PWD/load:/scripts:ro" -v "$HOME/.sgd-azure/tls.crt:/tmp/mesa.crt:ro" \
  -e SSL_CERT_FILE=/tmp/mesa.crt -e BASE_URL=https://sgd.localhost:9443 \
  -e EXPEDIENTE="$codigo" grafana/k6 run /scripts/consulta.js
