#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
sudo apt-get update
sudo apt-get install -y docker.io curl ca-certificates openssl
sudo systemctl enable --now docker
if ! command -v k3s >/dev/null; then
  curl -fsSL https://get.k3s.io -o /tmp/instalar-k3s-sgd.sh
  sudo sh /tmp/instalar-k3s-sgd.sh
fi
k() { sudo k3s kubectl "$@"; }
for intento in $(seq 1 90); do
  if k get nodes -o name 2>/dev/null | grep -q "^node/"; then break; fi
  sleep 2
done
k wait --for=condition=Ready nodes --all --timeout=180s
for parte in frontend api worker; do
  etiqueta=azure-v1
  if [[ "$parte" == frontend ]]; then etiqueta=azure-v2; fi
  sudo docker build -t "sgd-$parte:$etiqueta" "$parte"
  sudo docker save "sgd-$parte:$etiqueta" | sudo k3s ctr images import -
done
k create namespace sgd-apf3 --dry-run=client -o yaml | k apply -f -
if ! k -n sgd-apf3 get secret sgd-db >/dev/null 2>&1; then
  clave=$(openssl rand -hex 24)
  printf 'POSTGRES_PASSWORD=%s\nDATABASE_URL=postgresql://postgres:%s@db:5432/sgd\n' "$clave" "$clave" |
    k -n sgd-apf3 create secret generic sgd-db --from-env-file=/dev/stdin
  unset clave
fi
certdir="$HOME/.sgd-azure"
mkdir -p -m 700 "$certdir"
if [ ! -s "$certdir/tls.key" ] || [ ! -s "$certdir/tls.crt" ]; then
  (umask 077; openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj '/CN=sgd.localhost' -addext 'subjectAltName=DNS:sgd.localhost' -keyout "$certdir/tls.key" -out "$certdir/tls.crt")
fi
k -n sgd-apf3 create secret tls mesa-tls --cert="$certdir/tls.crt" --key="$certdir/tls.key" --dry-run=client -o yaml | k apply -f -
k -n sgd-apf3 create configmap esquema-sgd --from-file=01-init.sql=k8s/init.sql --dry-run=client -o yaml | k apply -f -
k apply -f azure/db.yaml
k -n sgd-apf3 rollout status deploy/postgres --timeout=6m
k apply -f azure/app.yaml
for parte in api frontend worker; do k -n sgd-apf3 rollout status "deploy/$parte" --timeout=6m; done
k -n kube-system rollout status deploy/traefik --timeout=5m
k -n sgd-apf3 get pods,svc,hpa,ingress,pvc
