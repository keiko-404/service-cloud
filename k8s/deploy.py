"""Aplicar el perfil EKS a un contexto ya seleccionado."""
import os
import subprocess
from pathlib import Path

def apply(txt):
    subprocess.run(['kubectl','apply','-f','-'],input=txt,text=True,check=True)

root=Path(__file__).resolve().parent
ns='sgd-apf3'
text=(root/'app.yaml').read_text()
for token in ['REGISTRY','VERSION','DEMO_HOST','ACM_ARN']:
    text=text.replace(token,os.environ[token])
# El cliente psql usa la configuración TLS de DATABASE_URL.
subprocess.run(['psql','-v','ON_ERROR_STOP=1','-f',str(root/'init.sql')],
               env={**os.environ,'PGDATABASE':os.environ['DATABASE_URL']},check=True)
apply('apiVersion: v1\nkind: Namespace\nmetadata:\n  name: '+ns+'\n')
import json,sys
apply(json.dumps({'apiVersion':'v1','kind':'Secret','metadata':{'name':'sgd-db','namespace':ns},
    'stringData':{'DATABASE_URL':os.environ['DATABASE_URL']}}))
apply(text)
for name in ['api','worker','frontend']:
    subprocess.run(['kubectl','-n',ns,'rollout','status','deployment/'+name,'--timeout=5m'],check=True)
