import json
import shutil
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import settings


def _extension(filename: str | None) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.split(".")[-1]


def save_upload(upload: UploadFile) -> tuple[Path, int]:
    suffix = _extension(upload.filename)
    name = f"{uuid.uuid4()}"
    if suffix:
        name = f"{name}.{suffix.lower()}"

    destination = settings.storage_dir / name
    with destination.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)

    size = destination.stat().st_size
    return destination, size


def save_artifact(job_id: str, payload: dict) -> Path:
    destination = settings.artifact_dir / f"{job_id}.json"
    with destination.open("w", encoding="utf-8") as fp:
        json.dump(payload, fp, indent=2)
    return destination


def read_artifact(path: str | Path) -> str:
    artifact_path = Path(path)
    return artifact_path.read_text(encoding="utf-8")
