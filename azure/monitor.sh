#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
k() { sudo k3s kubectl "$@"; }
k create namespace monitoring --dry-run=client -o yaml | k apply -f -
k -n monitoring create configmap codigo-avisos --from-file=azure/avisos.py --dry-run=client -o yaml | k apply -f -
k apply -f azure/avisos.yaml
receptor=http://avisos.monitoring.svc:8080/
printf %s "$receptor" | k -n monitoring create secret generic sgd-canal --from-file=url=/dev/stdin --dry-run=client -o yaml | k apply -f -
unset receptor
{
cat <<'YAML'
apiVersion: helm.cattle.io/v1
kind: HelmChart
metadata:
  name: obs
  namespace: kube-system
spec:
  repo: https://prometheus-community.github.io/helm-charts
  chart: kube-prometheus-stack
  targetNamespace: monitoring
  valuesContent: |-
YAML
sed 's/^/    /' monitoring/values.yaml
} | k apply -f -
for i in $(seq 1 90); do
  if k -n monitoring get svc obs-grafana >/dev/null 2>&1 && k get crd prometheusrules.monitoring.coreos.com >/dev/null 2>&1; then break; fi
  sleep 5
done
k -n monitoring rollout status deploy/obs-grafana --timeout=8m
k apply -f monitoring/sgd.yaml
echo 'Abra otro túnel para Grafana según la guía.'
