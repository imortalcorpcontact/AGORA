from fastapi import APIRouter

router = APIRouter()


@router.get("/status", tags=["meta"])
def api_status() -> dict[str, str]:
    return {
        "service": "agora-api",
        "status": "development",
        "message": "Le socle API est disponible. Les fonctions communautaires ne sont pas encore activées.",
    }
