from fastapi import APIRouter

from src.api.dependencies import Service
from src.schemas.query import QueryRequest, QueryResponse

router = APIRouter(tags=["Retrieval"])


@router.post("/query")
def query(request: QueryRequest, service: Service) -> QueryResponse:
    return service.query(request)
