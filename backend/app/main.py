from fastapi import FastAPI

from app.auth import router as auth_router
from app.posts import router as posts_router

app = FastAPI(title="Social Media API")
app.include_router(auth_router)
app.include_router(posts_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
