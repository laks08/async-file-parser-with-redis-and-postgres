import json
from uuid import UUID

from fastapi import Depends, FastAPI, File as FastAPIFile, Header, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session, joinedload

from app import schemas
from app.config import settings
from app.db import Base, engine, get_db
from app.models import Artifact, File, Job
from app.storage import read_artifact, save_upload
from app.workers import enqueue_job

app = FastAPI(title="File Processing Backend", version="0.1.0")


@app.on_event("startup")
def _startup() -> None:
    Base.metadata.create_all(bind=engine)


def require_api_key(x_api_key: str = Header(..., alias="X-API-Key")) -> None:
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")


@app.post("/files", response_model=schemas.FileUploadResponse)
async def upload_file(
    file: UploadFile = FastAPIFile(...),
    _: None = Depends(require_api_key),
    db: Session = Depends(get_db),
):
    content_type = file.content_type or "application/octet-stream"
    if content_type not in {"text/csv", "application/pdf"} and not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Unsupported file type")

    stored_path, size = save_upload(file)
    db_file = File(path=str(stored_path), mime=content_type, size=size)
    db.add(db_file)
    db.commit()
    db.refresh(db_file)
    return db_file


@app.post("/jobs", response_model=schemas.JobRead, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: schemas.JobCreate,
    _: None = Depends(require_api_key),
    db: Session = Depends(get_db),
):
    db_file = db.get(File, payload.file_id)
    if db_file is None:
        raise HTTPException(status_code=404, detail="File not found")

    job = Job(file_id=db_file.id)
    db.add(job)
    db.commit()
    db.refresh(job)

    enqueue_job(job.id)
    return job


@app.get("/jobs/{job_id}", response_model=schemas.JobStatusResponse)
def job_status(
    job_id: UUID,
    _: None = Depends(require_api_key),
    db: Session = Depends(get_db),
):
    job = (
        db.query(Job)
        .options(joinedload(Job.file), joinedload(Job.artifacts))
        .filter(Job.id == job_id)
        .first()
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return schemas.JobStatusResponse.model_validate(job, from_attributes=True)


@app.get("/artifacts/{artifact_id}")
def get_artifact(
    artifact_id: UUID,
    _: None = Depends(require_api_key),
    db: Session = Depends(get_db),
):
    artifact = db.get(Artifact, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found")

    data = json.loads(read_artifact(artifact.path))
    return JSONResponse(content=data)


@app.get("/healthz")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}
