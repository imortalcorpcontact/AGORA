from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agora_api.reporting import router as reporting_router
from agora_api.routes import router
from agora_api.settings import settings

app = FastAPI(
    title="AGORA API",
    version="0.1.0",
    description="API de la plateforme AGORA. Socle de développement, non destiné à la production.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(router, prefix=settings.api_prefix)
app.include_router(reporting_router, prefix=settings.api_prefix)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {"name": "AGORA API", "status": "development"}


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
