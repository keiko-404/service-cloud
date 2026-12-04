"""Verifica alta, reenvío, conflicto, consumo y consultas HTTP sobre un laboratorio activo."""
import argparse
import json
import math
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Ejemplo: http://localhost:8080")
    base = parser.parse_args().url.rstrip("/")
    def request(path, data=None):
        body = json.dumps(data).encode() if data else None
        req = Request(base + path, data=body, headers={"Content-Type":"application/json"})
        with urlopen(req, timeout=10) as result:
            return result.status, json.load(result)

    form = {"solicitud": str(uuid.uuid4()), "asunto": "Ensayo académico"}
    status, record = request("/api/expedientes", form)
    assert status == 201
    assert request("/api/expedientes", form) == (200, record)
    try:
        request("/api/expedientes", {**form, "asunto": "Otro asunto"})
    except HTTPError as error:
        assert error.code == 409
    else:
        raise RuntimeError("No se rechazó el conflicto de clave")
    path = "/api/expedientes/" + record["expediente"]
    for _ in range(40):
        if request(path)[1]["estado"] == "RECIBIDO":
            break
        time.sleep(.5)
    else:
        raise RuntimeError("El worker no confirmó la recepción")
    def client(_):
        samples = []
        for _ in range(10):
            start = time.perf_counter()
            assert request(path)[1]["expediente"] == record["expediente"]
            samples.append(time.perf_counter() - start)
        return samples
    with ThreadPoolExecutor(max_workers=50) as pool:
        latency = sorted(sample for batch in pool.map(client, range(50)) for sample in batch)
    index = math.ceil(.95 * len(latency)) - 1
    print(json.dumps({**record, "consultas":len(latency), "clientes":50,
                      "p95_ms":round(latency[index] * 1000, 2)}, indent=2))

if __name__ == "__main__":
    main()
