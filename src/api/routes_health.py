from fastapi import APIRouter, HTTPException

from src.api.dependencies import Service

router = APIRouter(tags=["Health"])


@router.get("/health/live")
def live():
    return {"status": "alive"}


@router.get("/health/ready")
def ready(service: Service):
    if not service.index.ready():
        raise HTTPException(503, "Cannot verify index parity. Check Qdrant and re-ingest.")
    return {
        "status": "ready",
        "chunks": len(service.index.retriever.bm25.chunks),
        "provider": service.settings.llm_provider,
    }
