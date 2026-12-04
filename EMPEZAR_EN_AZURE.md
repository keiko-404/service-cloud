# SGD del Grupo 5 · Laboratorio en Azure for Students
Perfil para una VM Ubuntu Server 24.04 LTS x64 de 2 vCPU y 8 GiB de RAM, disco de 64 GiB y acceso SSH desde la IP del equipo. Incluye todos los archivos del prototipo. El README de la raíz contiene los antecedentes locales y AWS. Para Azure siga este archivo.

1. Cree un grupo dedicado rg-sgd-lab y una VM vm-sgd-lab en una región permitida. Elija el usuario azureuser y clave SSH. Permita TCP 22 solo desde su IP. Conserve la IP pública y el archivo PEM. Antes de crear, revise la estimación de costo y el crédito restante.
2. Desde PowerShell en Descargas, defina $ip y $key según su VM y ejecute los comandos de la respuesta del chat. Copie el ZIP por scp y conéctese con ssh -L 8443:127.0.0.1:9443. En Ubuntu instale unzip, extraiga el paquete, entre en SGD_Azure y ejecute bash azure/instalar.sh.
3. En esa conexión ejecute sudo k3s kubectl -n kube-system port-forward svc/traefik 9443:443. Mantenga la ventana abierta. Abra https://sgd.localhost:8443 en Windows. El certificado autofirmado de laboratorio explica el aviso del navegador. Si Windows no resuelve sgd.localhost, agregue la línea «127.0.0.1 sgd.localhost» al archivo C:\Windows\System32\drivers\etc\hosts como administrador.
4. Registre un asunto ficticio y consulte el UUID hasta RECIBIDO. En otra conexión SSH use sudo k3s kubectl -n sgd-apf3 get pods,svc,ingress,hpa,pvc, y consulte logs con sudo k3s kubectl -n sgd-apf3 logs deploy/worker --tail=20. Para observar las tres aplicaciones desde una terminal use sudo k3s kubectl -n sgd-apf3 logs -l 'app in (api,frontend,worker)' --prefix --tail=10. Esta consulta de logs vivos depende de la retención de los pods.
5. Para probar el fallo, ejecute sudo k3s kubectl -n sgd-apf3 set env deploy/worker SIMULAR_FALLO=1. Espere con sudo k3s kubectl -n sgd-apf3 rollout status deploy/worker; registre un expediente nuevo. Observe EN_REVISION y tres intentos. Restaure SIMULAR_FALLO=0 por el mismo procedimiento.
6. Desde ~/SGD_Azure ejecute bash azure/carga.sh UUID_REAL. Requiere que el port-forward de la etapa 3 siga activo. El cliente k6 usa el certificado local y corre en la misma VM; anote este hecho al reportar latencia. Observe el HPA desde otra sesión y espere más de 180 s tras retirar la carga. Si aparece <unknown> revise sudo k3s kubectl top pods -n sgd-apf3 y sudo k3s kubectl -n sgd-apf3 describe hpa api. Registre las réplicas efectivas.
7. Para la parte de monitoreo, ejecute bash azure/monitor.sh. El script instala kube-prometheus-stack mediante Helm Controller de K3s, configura el tablero y un receptor HTTP interno que registra las notificaciones. Requiere acceso saliente a los repositorios de imágenes y charts. Consulte el chart instalado con sudo k3s kubectl -n monitoring get secrets -l owner=helm. Para revisar incidencias use sudo k3s kubectl -n kube-system logs job/helm-install-obs y sudo k3s kubectl -n monitoring get pods. Si faltan recursos revise los eventos del scheduler antes de cambiar el tamaño de la VM.
8. En otra ventana PowerShell: ssh -i $key -L 3000:127.0.0.1:3000 "azureuser@$ip". En esa conexión ejecute sudo k3s kubectl -n monitoring port-forward svc/obs-grafana 3000:80. Abra http://localhost:3000 y busque «SGD | Operación de mesa de partes». El usuario es admin. Obtenga la contraseña en su terminal privada con sudo k3s kubectl -n monitoring get secret obs-grafana -o jsonpath='{.data.admin-password}' | base64 -d; echo. Antes de probar la alerta, compruebe que los targets de la API están UP y registre algunos asuntos para poblar el tablero. El panel de CPU/red depende de las métricas de kubelet/cAdvisor.
9. En un momento sin usuarios, active y restaure el selector del Service con los dos comandos siguientes. Entre ambos, espere a recibir firing. Tras restaurarlo, espere resolved (la agrupación puede demorar varios minutos).
```bash
sudo k3s kubectl -n sgd-apf3 patch svc api -p '{"spec":{"selector":{"app":"pausa-demo"}}}'
# Observar en otra sesión: sudo k3s kubectl -n monitoring logs -f deploy/avisos
sudo k3s kubectl -n sgd-apf3 patch svc api -p '{"spec":{"selector":{"app":"api"}}}'
```
10. Conserve tablero, alerta, logs, carga, TLS, fecha y resultados antes de eliminar el grupo. La base de datos usa un volumen local y depende de esa VM. Si seguirá mañana, detenga la VM desde el portal y compruebe «Detenido (desasignado)». Disco e IP pueden conservar costo.

## Acceso público opcional
Plantilla preparada para un FQDN asociado a la IP pública de la VM. Requiere DNS resolviendo a la VM, Traefik disponible, entrada TCP 80/443, cert-manager operativo y envsubst (gettext-base en Ubuntu). Para una demo con expedientes ficticios, desde la raíz del proyecto:
```bash
read -rp 'FQDN completo de Azure: ' DOMINIO
read -rp 'Correo para Let’s Encrypt: ' CORREO
export DOMINIO CORREO
envsubst '${DOMINIO} ${CORREO}' < azure/dominio-publico.yaml.template > azure/dominio-publico.yaml
sudo k3s kubectl apply -f azure/dominio-publico.yaml
sudo k3s kubectl -n sgd-apf3 get certificate -w
```
Verificar el certificado mesa-publica-tls en Ready y probar el FQDN desde una red externa. El acceso público requiere validación en la VM del grupo.
