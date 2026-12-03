from fastapi import FastAPI

app = FastAPI()

@app.get("/health/live")
def live():
    return {"status": "live"}

@app.get("/health/ready")
def ready():
    return {"status": "ready"}

@app.get("/api/saludo")
def saludo():
    return {"mensaje": "API funcionando"}