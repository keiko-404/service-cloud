import os
import time
import uuid
from contextlib import contextmanager

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, Histogram, Counter, generate_latest
from pydantic import BaseModel, Field

app = FastAPI(docs_url=None, redoc_url=None)
duration = Histogram("sgd_http_seconds", "Tiempo de respuesta de la API", ["operacion"],
                     buckets=(.025, .05, .1, .25, .5, 1, 2, 4, 8))
registered = Counter("sgd_registros", "Expedientes nuevos confirmados")
errors = Counter("sgd_errores", "Respuestas de error del servidor")

@contextmanager
def database():
    try:
        with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3,
                             options="-c statement_timeout=4000") as conn:
            yield conn
    except psycopg.Error as exc:
        raise HTTPException(503, "Almacenamiento temporalmente no disponible") from exc

@app.middleware("http")
async def measure(request: Request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        duration.labels(request.method).observe(time.monotonic() - start)
        if response.status_code >= 500:
            errors.inc()
    return response

class Registro(BaseModel):
    solicitud: uuid.UUID
    asunto: str = Field(min_length=3, max_length=160)

@app.get("/health/live")
def live():
    return {"status": "live"}

@app.get("/health/ready")
def ready():
    with database() as conn:
        conn.execute("SELECT id FROM expedientes LIMIT 0")
    return {"status": "ready"}

@app.get("/api/saludo")
def saludo():
    return {"mensaje": "API funcionando"}

@app.post("/api/expedientes")
def registrar(data: Registro, response: Response):
    asunto = data.asunto.strip()
    if len(asunto) < 3:
        raise HTTPException(422, "Escriba un asunto de al menos tres caracteres")
    with database() as conn:
        row = conn.execute("""INSERT INTO expedientes (id, solicitud, asunto)
            VALUES (%s,%s,%s) ON CONFLICT (solicitud) DO NOTHING RETURNING id""",
            (uuid.uuid4(), data.solicitud, asunto)).fetchone()
        if row:
            conn.execute("INSERT INTO eventos (expediente) VALUES (%s)", row)
        else:
            previous = conn.execute("SELECT id,asunto FROM expedientes WHERE solicitud=%s",
                                    (data.solicitud,)).fetchone()
            if previous[1] != asunto:
                raise HTTPException(409, "La solicitud ya corresponde a otro asunto")
        expediente = row[0] if row else previous[0]
    if row:
        registered.inc()
        response.status_code = 201
    return {"expediente": expediente}

@app.get("/api/expedientes/{identificador}")
def consultar(identificador: uuid.UUID):
    with database() as conn:
        row = conn.execute("SELECT estado,creado FROM expedientes WHERE id=%s",
                           (identificador,)).fetchone()
    if row is None:
        raise HTTPException(404, "Expediente desconocido")
    return {"expediente": identificador, "estado": row[0], "creado": row[1]}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
