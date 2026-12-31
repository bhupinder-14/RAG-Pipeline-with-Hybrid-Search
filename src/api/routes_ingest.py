from pathlib import Path
from time import perf_counter

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from src.api.dependencies import Service, Services
from src.ingestion.loader import load_corpus, parse_bytes
from src.logging_utils import elapsed, event
from src.schemas.documents import DocumentListResponse, IngestRequest, IngestResponse

router = APIRouter(tags=["Index"])
MAX_UPLOAD = 10 * 1024 * 1024
BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": IngestRequest.model_json_schema(),
                "example": {"rebuild": True},
            },
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["files"],
                    "properties": {
                        "files": {"type": "array", "items": {"type": "string", "format": "binary"}},
                        "rebuild": {"type": "boolean", "default": False},
                    },
                }
            },
        },
    }
}


def index_files(service: Services, job: IngestRequest, uploads: list[tuple[str, bytes]] | None):
    if uploads is None:
        root = service.settings.corpus_dir
        docs = load_corpus(root, Path(job.corpus_dir) if job.corpus_dir else root)
    else:
        docs = [parse_bytes("uploads/" + name, raw) for name, raw in uploads]
    return service.index.ingest(docs, job.rebuild)


@router.post("/ingest", openapi_extra=BODY)
async def ingest(request: Request, service: Service) -> IngestResponse:
    """Replace the local corpus from JSON, or merge uploaded files by default."""
    start = perf_counter()
    mime = request.headers.get("content-type", "").split(";")[0].lower()
    uploads = None
    try:
        if mime == "application/json":
            job = IngestRequest.model_validate(await request.json())
        elif mime == "multipart/form-data":
            uploads = []
            total = 0
            async with request.form(max_files=20, max_fields=2) as form:
                mode = str(form.get("rebuild", "false")).lower()
                if mode not in {"true", "false"}:
                    raise ValueError("rebuild must be true or false")
                job = IngestRequest(rebuild=mode == "true")
                for file in form.getlist("files"):
                    if (
                        not isinstance(file, UploadFile)
                        or not file.filename
                        or any(s in file.filename for s in ("/", "\\", "\0", ":"))
                    ):
                        raise ValueError("Invalid upload filename")
                    raw = await file.read(MAX_UPLOAD + 1)
                    total += len(raw)
                    if total > MAX_UPLOAD:
                        raise HTTPException(413, "Upload batch exceeds 10 MiB")
                    uploads.append((file.filename, raw))
        else:
            raise HTTPException(415, "Expected JSON or multipart/form-data")
        result = await run_in_threadpool(index_files, service, job, uploads)
    except (ValidationError, UnicodeError) as exc:
        raise HTTPException(422, "Invalid ingest request or text encoding") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    result.duration_ms = elapsed(start)
    event("ingest", **result.model_dump())
    return result


@router.get("/documents")
def documents(service: Service) -> DocumentListResponse:
    return service.index.documents()
