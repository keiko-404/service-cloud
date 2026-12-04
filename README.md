# Plataforma de gestión documental · Servicios Cloud · Grupo 5
Prototipo académico para datos ficticios. Base revisada: keiko-404/service-cloud, rama feature/base-test, commit de74dd2. Este paquete extiende esa rama. La aplicación recibe el asunto, asigna un UUID y tramita la recepción mediante una cola persistente en PostgreSQL. No incluye los WAR de la entidad, adjuntos ni autenticación ciudadana.

## 1. Arranque local
Requisitos: Docker Engine con Compose v2, Bash y OpenSSL. Conservar el mismo archivo .env mientras se use el volumen. En la carpeta que contiene compose.yaml:
```bash
test -f .env || (umask 077 && printf 'DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
docker compose up --build -d
docker compose ps
```
Abra http://localhost:8080, registre un asunto ficticio y consulte el código hasta ver RECIBIDO. Repita Registrar sin modificar el asunto para verificar la idempotencia. Reinicie la API con `docker compose restart api` y vuelva a consultar el código. Para probar la reserva de fallos:
```bash
SIMULAR_FALLO=1 docker compose up -d --force-recreate worker
# Registre OTRO asunto y consulte hasta ver EN_REVISION.
docker compose logs --tail=20 worker
docker compose up -d --force-recreate worker
docker compose exec db psql -U postgres -d sgd -c 'select estado,intentos,count(*) from eventos group by 1,2'
```
Para recuperar un caso en DLQ después de corregir la causa, abra psql y ejecute en una transacción: `UPDATE eventos SET estado='PENDIENTE',intentos=0,disponible=now() WHERE expediente='UUID_DEL_CASO' AND estado='DLQ';` El worker volverá a actualizar el estado del expediente. Cierre con `docker compose down` para conservar el volumen.

## 2. Perfil privado EKS
Se aplica a una base ya aprovisionada: clúster en sa-east-1 y nodos privados, ECR con tres repositorios sgd-api, sgd-worker y sgd-frontend, PostgreSQL accesible desde los pods y el equipo de despliegue, SG que permita 5432 únicamente desde esos clientes, DNS privado, certificado ACM para el host, ALB Controller, Metrics Server y acceso desde la sede/VPN. El grupo de nodos tendrá mínimo 2 y máximo 4 y requiere un controlador de capacidad (p. ej., Cluster Autoscaler) para variar el número de nodos. El HPA incluido escala pods de la API. No ejecutar sobre una instalación municipal. El rol de laboratorio debe poder crear las tablas en una base dedicada. El perfil comparte un rol de BD para el prototipo; para producción separar migraciones, API y consumidor. Se necesitan AWS CLI, Docker, kubectl, Helm, psql, Python 3, jq y k6.
```bash
export AWS_REGION=sa-east-1
export CLUSTER='nombre-real' DEMO_HOST='nombre-dns-privado-real' ACM_ARN='arn-real-del-certificado'
export REGISTRY="$(aws sts get-caller-identity --query Account --output text).dkr.ecr.$AWS_REGION.amazonaws.com"
export VERSION=apf3-v3-01
aws eks update-kubeconfig --name "$CLUSTER" --region "$AWS_REGION"
kubectl config current-context
kubectl get nodes
kubectl top nodes
aws ecr get-login-password --region "$AWS_REGION" | docker login --username AWS --password-stdin "$REGISTRY"
for parte in api worker frontend; do
  docker build -t "$REGISTRY/sgd-$parte:$VERSION" "./$parte" && docker push "$REGISTRY/sgd-$parte:$VERSION" || exit 1
done
read -rsp 'URL PostgreSQL de laboratorio con TLS: ' DATABASE_URL; echo; export DATABASE_URL
python3 k8s/deploy.py
kubectl -n sgd-apf3 get ingress,svc,deploy,hpa
```
Use una URI PostgreSQL con sslmode=verify-full y un certificado de confianza disponible para psql y en los contenedores (para RDS, monte el bundle CA con un ConfigMap de certificados y referencie sslrootcert en la URI; incluya la misma ruta en el cliente). No incluya la URI en Git. Si usa el laboratorio privado con sslmode=require, cifrará el canal pero quedará pendiente la validación explícita de identidad exigida en producción. Cree el alias DNS privado del host hacia el ALB que informa el Ingress y compruebe HTTPS desde la VPN. El frontend es el único destino del ALB. Limite el acceso del balanceador a los clientes del laboratorio mediante SG. Las imágenes deben corresponder a la arquitectura de los nodos. Use una etiqueta distinta por revisión.

## 3. Tablero, logs y alerta
Utilice el chart kube-prometheus-stack, que instala Prometheus, Grafana, kube-state-metrics, Alertmanager y sus CRD. Registre en el acta la versión exacta elegida con helm search. Configure un endpoint HTTPS que acepte el cuerpo JSON genérico de Alertmanager y conserve sus notificaciones (ambiente del equipo). No usar un webhook de formato incompatible.
```bash
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
read -rsp 'Webhook del equipo: ' WEBHOOK_URL; echo
printf %s "$WEBHOOK_URL" | kubectl -n monitoring create secret generic sgd-canal --from-file=url=/dev/stdin --dry-run=client -o yaml | kubectl apply -f -
unset WEBHOOK_URL
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm search repo prometheus-community/kube-prometheus-stack --versions | head
read -rp 'Versión del chart seleccionada: ' CHART_VERSION
helm upgrade --install obs prometheus-community/kube-prometheus-stack -n monitoring --version "$CHART_VERSION" -f monitoring/values.yaml --wait
kubectl apply -f monitoring/sgd.yaml
kubectl -n monitoring port-forward svc/obs-grafana 3000:80
```
Desde otra terminal autorizada consulte la clave inicial con `kubectl -n monitoring get secret obs-grafana -o jsonpath='{.data.admin-password}' | base64 -d`. Abra localhost:3000 y el tablero «SGD | Operación de mesa de partes». Genere registros mientras se recolectan muestras. Prometheus debe mostrar el target api UP. Para logs centralizados active el complemento EKS amazon-cloudwatch-observability con su rol IAM para CloudWatch y tolerancias compatibles; verifique que el agente y Fluent Bit estén Ready en amazon-cloudwatch. Consulte en CloudWatch Logs Insights el grupo /aws/containerinsights/<cluster>/application:
```
fields @timestamp, kubernetes.pod_name, log
| filter kubernetes.namespace_name = "sgd-apf3"
| sort @timestamp desc
| limit 50
```
Para probar la alerta, con el laboratorio sin usuarios cambie temporalmente el selector del Service api. El valor original en este paquete es app=api. Conserve las notificaciones firing y resolved con sus horas:
```bash
kubectl -n sgd-apf3 patch service api -p '{"spec":{"selector":{"app":"pausa-demo"}}}'
# Espere al menos 1 min más los intervalos de scrape, evaluación y agrupación.
kubectl -n sgd-apf3 patch service api -p '{"spec":{"selector":{"app":"api"}}}'
```

## 4. Elasticidad y comprobantes
Registre un expediente por HTTPS; exporte BASE_URL (p. ej. https://mesa.lab.ejemplo) y EXPEDIENTE con el UUID devuelto. Desde un cliente en la sede con confianza en el certificado:
```bash
kubectl -n sgd-apf3 get hpa -w
# En otra terminal
k6 run -e BASE_URL="$BASE_URL" -e EXPEDIENTE="$EXPEDIENTE" --summary-export=resultado-k6.json load/consulta.js
```
Conserve réplicas iniciales, máximo observado y mínimo final tras al menos 180 s de estabilización. Si no escala, compruebe Metrics Server, CPU real frente al request de 100m, capacidad de nodos y carga efectiva. Documente el comportamiento observado y separe la prueba de saturación de la aceptación con 50 usuarios. Para probar la DLQ en EKS use kubectl -n sgd-apf3 set env deployment/worker SIMULAR_FALLO=1, espere rollout status, registre un nuevo caso y consulte hasta EN_REVISION. Restaure con SIMULAR_FALLO=0 y repita con un nuevo expediente.

## 5. Entrega y cierre
Guarde salidas con fecha, región, versión del chart, tag de imagen y commit. Cada integrante incorpora su contribución real y la explica. Para retorno de una revisión de aplicación use kubectl rollout undo deployment/<nombre> -n sgd-apf3 si existe una revisión anterior; compruebe compatibilidad del esquema. Conserve evidencias antes de retirar los recursos creados para el curso. Retire primero el Ingress y confirme que el ALB se ha eliminado. Revise los costos de EKS, EC2, RDS, NAT, logs, VPN y endpoints en la cuenta educativa. Los anexos de este paquete no acreditan recursos activos en AWS.

Para repetir el ensayo corto de registro, reenvío, conflicto y carga con un ambiente ya encendido, ejecute `python3 load/verificar.py http://localhost:8080`. También acepta la URL privada HTTPS del laboratorio. El cliente termina con error si falla una consulta; los resultados previos corresponden a la API local directa.
