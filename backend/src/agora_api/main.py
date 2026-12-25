# ruff: noqa: I001
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agora_api.admin import router as admin_router
from agora_api.auth import router as auth_router
from agora_api.bootstrap import router as bootstrap_router
from agora_api.community import router as community_router
from agora_api.extras import router as extras_router
from agora_api.features import router as features_router
from agora_api.reporting import router as reporting_router
from agora_api.social import router as social_router
from agora_api.server_settings import router as server_settings_router
from agora_api.server_emojis import router as server_emojis_router
from agora_api.help_server import router as help_server_router
from agora_api.account_security import router as security_router
from agora_api.realtime import router as realtime_router
from agora_api.workspace import router as workspace_router, admin_router as workspace_admin_router
from agora_api.mobile_updates import router as mobile_updates_router
from agora_api.routes import router
from agora_api.settings import settings

is_production = settings.env.lower() == "production"

app = FastAPI(
    title="AGORA API",
    version="0.2.0",
    description="API de la plateforme communautaire AGORA.",
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
)

@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=()"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    if is_production and (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").lower() == "https"
    ):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys([*settings.allowed_origins, "capacitor://localhost", "http://localhost", "https://localhost"])),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(bootstrap_router, prefix=settings.api_prefix)
app.include_router(admin_router, prefix=settings.api_prefix)
app.include_router(community_router, prefix=settings.api_prefix)
app.include_router(extras_router, prefix=settings.api_prefix)
app.include_router(features_router, prefix=settings.api_prefix)
app.include_router(reporting_router, prefix=settings.api_prefix)
app.include_router(social_router, prefix=settings.api_prefix)
app.include_router(server_settings_router, prefix=settings.api_prefix)
app.include_router(server_emojis_router, prefix=settings.api_prefix)
app.include_router(help_server_router, prefix=settings.api_prefix)
app.include_router(security_router, prefix=settings.api_prefix)
app.include_router(realtime_router, prefix=settings.api_prefix)
app.include_router(workspace_router, prefix=settings.api_prefix)
app.include_router(workspace_admin_router, prefix=settings.api_prefix)
app.include_router(mobile_updates_router, prefix=settings.api_prefix)


@app.get("/", tags=["meta"])
def root() -> dict[str, str]:
    return {"name": "AGORA API", "status": "development"}


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
