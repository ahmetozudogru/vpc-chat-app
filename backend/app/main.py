from fastapi import FastAPI

app = FastAPI(title="VPC Chat App")


@app.get("/health")
def health():
    return {"status": "ok"}
