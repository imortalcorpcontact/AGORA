from fastapi import APIRouter

router = APIRouter()


@router.get("/directory/categories", tags=["directory"])
def directory_categories() -> dict[str, list[dict[str, object]]]:
    from agora_api.categories import CATEGORIES

    return {"categories": CATEGORIES}


@router.get("/status", tags=["meta"])
def api_status() -> dict[str, str]:
    return {
        "service": "agora-api",
        "status": "development",
        "message": "Le socle API est disponible. Les fonctions communautaires ne sont pas encore activées.",
    }


@router.get("/health/ready", tags=["health"])
def readiness() -> dict[str, str]:
    from sqlalchemy import text
    from sqlalchemy.exc import SQLAlchemyError
    from fastapi import HTTPException

    from agora_api.database import get_engine

    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="La base de données AGORA est indisponible.",
        ) from exc

    return {"status": "ready", "database": "connected"}
