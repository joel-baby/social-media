import os
from secrets import compare_digest

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.auth import router as auth_router
from app.posts import router as posts_router

app = FastAPI(title="Social Media API")
app.include_router(auth_router)
app.include_router(posts_router)


@app.middleware("http")
async def protect_staging_api(request: Request, call_next):
    secret = os.getenv("STAGING_PROXY_SECRET")
    if secret and (request.method, request.url.path) != ("GET", "/health"):
        supplied = request.headers.get("X-Commonplace-Proxy", "")
        if not compare_digest(supplied.encode(), secret.encode()):
            return JSONResponse({"detail": "Staging access required."}, status_code=403)
        request.state.staging_proxy_authenticated = True
    return await call_next(request)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
