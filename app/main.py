from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from app.config import settings

app = FastAPI(title=settings.app_name, debug=settings.debug)


# --- Схемы ---
class Item(BaseModel):
    name: str
    price: float
    in_stock: bool = True


# --- Хендлеры ---
@app.get("/")
def root():
    return {"message": f"Hello from {settings.app_name}!"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/items/{item_id}")
def get_item(item_id: int, q: str | None = None):
    if item_id == 0:
        raise HTTPException(status_code=404, detail="Item not found")
    return {"item_id": item_id, "q": q}


@app.post("/items")
def create_item(item: Item):
    return {"created": item.model_dump(), "total": item.price}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.debug)