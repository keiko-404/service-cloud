import json
import os
import time
import psycopg

def process(conn):
    with conn.transaction():
        row = conn.execute("""SELECT expediente,intentos FROM eventos
            WHERE estado='PENDIENTE' AND disponible<=now() ORDER BY disponible
            LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not row:
            return False
        expediente, attempts = row
        # Interruptor para la demostración controlada de reintentos.
        failed = os.getenv("SIMULAR_FALLO", "0") == "1"
        attempts += 1
        status = ("DLQ" if attempts >= 3 else "PENDIENTE") if failed else "HECHO"
        conn.execute("""UPDATE eventos SET estado=%s,intentos=%s,
            disponible=now()+(%s * interval '1 second') WHERE expediente=%s""",
            (status, attempts, 2 ** attempts, expediente))
        if status != "PENDIENTE":
            conn.execute("UPDATE expedientes SET estado=%s WHERE id=%s",
                         ("EN_REVISION" if failed else "RECIBIDO", expediente))
    print(json.dumps(dict(evento=status, intento=attempts, expediente=str(expediente))), flush=True)
    return True

if __name__ == "__main__":
    while True:
        try:
            with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, connect_timeout=3,
                                 options="-c statement_timeout=4000") as connection:
                while True:
                    if not process(connection):
                        time.sleep(0.5)
        except psycopg.Error:
            print('{"evento":"reconexion_bd"}', flush=True)
            time.sleep(3)
