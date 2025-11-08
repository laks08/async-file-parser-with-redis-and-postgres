from pathlib import Path
from typing import Callable
from uuid import UUID

from redis import Redis
from rq import Queue

from app.config import settings
from app.db import SessionLocal
from app.models import Artifact, File, Job, JobStatus
from app.parsers.csv_parser import parse_csv
from app.parsers.image_parser import parse_image
from app.parsers.pdf_parser import parse_pdf
from app.storage import save_artifact

redis = Redis.from_url(settings.redis_url)
queue = Queue("fileproc", connection=redis)

PARSER_MAP: dict[str, Callable[[Path], dict]] = {
    "text/csv": parse_csv,
    "application/pdf": parse_pdf,
}


def _parser_for(file: File) -> Callable[[Path], dict]:
    if file.mime in PARSER_MAP:
        return PARSER_MAP[file.mime]
    if file.mime.startswith("image/"):
        return parse_image
    raise ValueError(f"Unsupported mime type: {file.mime}")


def enqueue_job(job_id: UUID):
    queue.enqueue(process_job, str(job_id))


def process_job(job_id: str) -> None:
    session = SessionLocal()
    try:
        job: Job | None = session.get(Job, UUID(job_id))
        if job is None:
            return

        job.status = JobStatus.processing
        job.error = None
        session.commit()

        file = job.file
        parser = _parser_for(file)
        payload = parser(Path(file.path))

        artifact_path = save_artifact(str(job.id), payload)
        artifact = Artifact(job_id=job.id, path=str(artifact_path))
        job.status = JobStatus.done
        job.artifacts.append(artifact)
        session.add(job)
        session.commit()
    except Exception as exc:  # pragma: no cover - worker resilience
        job = session.get(Job, UUID(job_id))
        if job is not None:
            job.status = JobStatus.failed
            job.error = str(exc)
            session.commit()
        raise
    finally:
        session.close()
