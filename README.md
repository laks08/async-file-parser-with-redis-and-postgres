# File Processing Backend

FastAPI + Redis/RQ backend that accepts files (CSV, PDF, image), stores them under `/data/storage`, processes each file in a background worker, and exposes the JSON summary as a downloadable artifact.

## Features

- Upload CSV, PDF, or any image type supported by Pillow.
- Queue processing jobs via Redis/RQ (`fileproc` queue) so the API remains responsive.
- Parsers produce lightweight summaries:
  - CSV → pandas describe stats + sample rows.
  - PDF → pdfplumber text/table preview with optional OCR (pytesseract).
  - Image → format/mode/dimensions plus EXIF metadata when available.
- JSON artifacts persisted to disk for later download.
- Minimal security via `X-API-Key` header (set through env).

## Stack

| Layer      | Tech                                                      |
|------------|-----------------------------------------------------------|
| API        | FastAPI, Uvicorn                                         |
| Database   | PostgreSQL + SQLAlchemy ORM + Alembic migrations          |
| Queue      | Redis + RQ worker (`worker` service)                      |
| Storage    | Local `/data/storage` volume (easy to swap for S3 later)  |

## Folder Layout

```
app/
  main.py          # FastAPI routes + dependency wiring
  config.py        # pydantic Settings (API key, URLs, directories)
  db.py            # SQLAlchemy engine/session helpers
  models.py        # File / Job / Artifact tables + enums
  schemas.py       # Pydantic request/response models
  storage.py       # Helpers to persist uploads + artifacts
  parsers/         # csv_parser.py, pdf_parser.py, image_parser.py
  workers.py       # Redis queue setup + job execution
migrations/        # Alembic env + versions
docker-compose.yml # api, worker, db, redis services
Dockerfile         # Shared image for api + worker
.env.example       # Configuration template
```

## Configuration

Create your local env file:

```bash
cp .env.example .env
# edit APP_API_KEY and any URLs you need to override
```

Key settings (all prefixed with `APP_`):

| Variable           | Description                                         | Default                                |
|--------------------|-----------------------------------------------------|----------------------------------------|
| `API_KEY`          | Value expected in `X-API-Key` header                 | `dev-secret`                           |
| `DATABASE_URL`     | SQLAlchemy URL for Postgres                         | `postgresql+psycopg2://postgres:postgres@db:5432/postgres` |
| `REDIS_URL`        | Redis connection string                             | `redis://redis:6379/0`                 |
| `STORAGE_DIR`      | Directory for uploads                               | `/data/storage`                        |
| `ARTIFACT_DIR`     | Directory for JSON summaries                        | `/data/storage/artifacts`              |
| `OCR_ENABLED`      | Toggle optional pytesseract OCR in PDF parser       | `false`                                |

## Running with Docker Compose

Prereqs: Docker Desktop or engine with Compose V2.

```bash
docker compose up --build -d
docker compose exec api alembic upgrade head  # create tables
```

Check status:

```bash
docker compose ps
docker compose logs -f api
docker compose logs -f worker   # watch job processing
```

Stop everything:

```bash
docker compose down
# docker compose down -v  # drop postgres volume too
```

## Smoke Test Script

1. Upload a file:
   ```bash
   curl -s -X POST http://127.0.0.1:8000/files \
     -H "X-API-Key: dev-secret" \
     -F "file=@samples/demo.csv;type=text/csv"
   ```
   Save the returned `file_id`.

2. Create a job:
   ```bash
   curl -s -X POST http://127.0.0.1:8000/jobs \
     -H "X-API-Key: dev-secret" \
     -H "Content-Type: application/json" \
     -d '{"file_id":"<file_id>"}'
   ```
   Note the `job_id`.

3. Poll status:
   ```bash
   curl -s -H "X-API-Key: dev-secret" \
     http://127.0.0.1:8000/jobs/<job_id>
   ```
   When `status` becomes `done`, grab the `artifact_id`.

4. Download artifact:
   ```bash
   curl -s -H "X-API-Key: dev-secret" \
     http://127.0.0.1:8000/artifacts/<artifact_id>
   ```

## Example curl Scenarios

Below are concrete upload commands for each supported file type. Every request still needs `X-API-Key`.

### CSV Upload
```bash
curl -s -X POST http://127.0.0.1:8000/files \
  -H "X-API-Key: dev-secret" \
  -F "file=@samples/data.csv;type=text/csv"
```

### PDF Upload (with optional OCR on the backend)
```bash
curl -s -X POST http://127.0.0.1:8000/files \
  -H "X-API-Key: dev-secret" \
  -F "file=@samples/report.pdf;type=application/pdf"
```

### Image Upload (any MIME detected as `image/*`)
```bash
curl -s -X POST http://127.0.0.1:8000/files \
  -H "X-API-Key: dev-secret" \
  -F "file=@samples/photo.jpg;type=image/jpeg"
```

### Queueing a Job for Any File
```bash
curl -s -X POST http://127.0.0.1:8000/jobs \
  -H "X-API-Key: dev-secret" \
  -H "Content-Type: application/json" \
  -d '{"file_id":"<file_uuid_from_upload>"}'
```

### Polling a Job and Downloading the Artifact
```bash
# job status
curl -s -H "X-API-Key: dev-secret" \
  http://127.0.0.1:8000/jobs/<job_id>

# artifact payload
curl -s -H "X-API-Key: dev-secret" \
  http://127.0.0.1:8000/artifacts/<artifact_id>
```

## API Reference

All endpoints require header `X-API-Key: <your secret>`.

| Method | Route                    | Payload / Query                       | Description                                          |
|--------|--------------------------|---------------------------------------|------------------------------------------------------|
| `POST` | `/files`                 | `multipart/form-data` file            | Uploads file, stores metadata, returns file record    |
| `POST` | `/jobs`                  | JSON `{ "file_id": "<uuid>" }`        | Enqueues parsing job for an existing file             |
| `GET`  | `/jobs/{job_id}`         | Path param                            | Returns status, linked file info, and artifacts       |
| `GET`  | `/artifacts/{artifact}`  | Path param                            | Streams JSON summary for completed job                |
| `GET`  | `/healthz`               | —                                     | Simple readiness probe                                |

Error responses follow FastAPI defaults (JSON with `detail` and HTTP status code).

## How Processing Works

1. **Upload** → `app/storage.save_upload` writes to `/data/storage`.
2. **Job creation** → row inserted into `jobs` table, and UUID queued via `enqueue_job`.
3. **Worker** (`rq worker fileproc`) receives job ID, loads file metadata, picks parser:
   - CSV → `pandas.read_csv` + `describe()` + sample rows.
   - PDF → `pdfplumber` text & tables, optional OCR via pytesseract.
   - Image → Pillow metadata + EXIF tags.
4. Result saved as `<job_id>.json` in `/data/storage/artifacts`.
5. Job marked `done` and artifact record stored for download.

If any step throws, the worker sets status to `failed` with the error string for easy debugging.

## Local Development Notes

- Install deps locally with `python -m venv .venv && pip install -r requirements.txt` if you prefer running outside Docker.
- Run API manually: `uvicorn app.main:app --reload`.
- Start worker manually: `rq worker fileproc --url redis://localhost:6379/0`.
- Use Alembic for schema changes (`alembic revision --autogenerate -m "..."`).

## Troubleshooting

- **Service won’t start**: `docker compose logs api` / `worker` / `db`.
- **Cannot reach API**: Ensure port `8000` is open; when using curl in restricted shells, target `127.0.0.1` instead of `localhost`.
- **Job stuck queued**: Check Redis connectivity and worker logs; ensure `worker` container is running.
- **Large files**: FastAPI default limit is generous, but adjust Traefik/NGINX/etc. if fronting with a proxy.

That’s it—bring up the stack, upload a file, create a job, and grab the JSON summary. Feel free to plug in additional parsers or storage layers as needed.
