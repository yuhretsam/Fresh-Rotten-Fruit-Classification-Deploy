# Healthy Fruit Detection

AI-powered FastAPI application that classifies fruits and vegetables as **Healthy** or **Rotten**.  
Uploads are accepted through a polished web UI, queued via Celery, processed by a TensorFlow model, and persisted to MongoDB (or in-memory fallback). The stack is fully containerized with Docker and uses Redis as the Celery broker/result backend.

## Features
- FastAPI backend with HTML views (`Jinja2`) and REST-style endpoints.
- Celery worker that processes images asynchronously (default concurrency: 4).
- TensorFlow/Keras model (`weight_dat/dense.h5`) with optional TFLite acceleration.
- Frontend enhancements: multi-file upload, live previews, task polling, history listing.
- MongoDB Atlas integration with graceful degradation to in-memory storage.
- Docker/Docker Compose setup plus Windows helper scripts.

## Project Structure
```
.
├── main.py                  # FastAPI application
├── celery_worker.py         # Celery task definitions & TensorFlow inference
├── celeryconfig.py          # Celery broker/result settings
├── Database/
│   ├── db.py                # MongoDB client helper
│   └── sqlite_db.py         # Optional SQLite helpers (not wired in by default)
├── templates/               # Jinja2 templates (base, index, prediction)
├── frontend/
│   ├── css/style.css        # UI styling
│   ├── js/main.js           # Upload queue + polling logic
│   └── images/              # Background assets
├── weight_dat/dense.h5      # Pretrained classification model
├── data/                    # Sample dataset (healthy vs rotten per fruit type)
├── docker-compose.yml       # API + worker + Redis stack
├── Dockerfile               # API container
├── Dockerfile.worker        # Celery worker container
├── entrypoint*.sh           # Container bootstrap scripts
├── requirements.txt
└── README.md
```

## Requirements
- Python 3.9+
- Redis (for Celery broker/result backend)
- MongoDB Atlas (optional, recommended) or local MongoDB; falls back to memory.
- TensorFlow 2.17 (installed via `requirements.txt`)
- Node tooling is **not** required; frontend is static HTML/CSS/JS.

## Local Setup (without Docker)
1. **Create & activate virtualenv**
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate  # Windows PowerShell
   # or
   source .venv/bin/activate
   ```
2. **Install dependencies**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```
3. **Configure environment**
   - Copy `.env` (if provided) or export the following variables:
     - `MONGODB_DB_NAME`
     - `MONGODB_COLLECTION`
     - `ATLAS_PASS` (used by `Database/db.py`)
4. **Run Redis** (local Docker example):
   ```bash
   docker run --name redis -p 6379:6379 redis:latest
   ```
5. **Start FastAPI server**
   ```bash
   uvicorn main:app --reload
   ```
6. **Start Celery worker** (separate terminal):
   ```bash
   # Linux/macOS
   celery -A celery_worker worker --loglevel=info --concurrency=4

   # Windows fallback (solo pool)
   python start_celery_worker.py
   ```

The web UI will be available at `http://localhost:8000`.

## Docker & Compose
1. Ensure `docker` and `docker-compose` are installed.
2. (Optional) run `setup-frontend.bat` on Windows if you need to seed `frontend/`.
3. Build & run:
   ```bash
   docker-compose up --build
   ```
   - `api`: serves FastAPI + static assets.
   - `worker`: runs Celery with TensorFlow and the TFLite optimization step.
   - `redis`: broker/result backend.

Static files and templates are bind-mounted for rapid iteration. Logs will show detected frontend paths plus model load status.

## Celery & Task Flow
1. User uploads images via `/`.
2. FastAPI endpoint `/predict` stores the file bytes, creates a unique `prediction_id` and `task_id`, then dispatches `tasks.process_image`.
3. Celery worker:
   - Loads/optimizes TensorFlow model on startup.
   - Converts RGBA→RGB, resizes to 224×224, normalizes pixels.
   - Runs inference (prefers TFLite interpreter if available).
   - Returns a document containing prediction label, timestamp, and base64 image.
4. Frontend polls `/task/{task_id}` every second until `SUCCESS` or `FAILED`, then updates the UI and links to `/prediction/{prediction_id}`.

## API Endpoints
| Method | Path                          | Description |
|--------|-------------------------------|-------------|
| GET    | `/`                           | Upload form + recent predictions |
| POST   | `/predict`                    | Queue a prediction task (multipart image) |
| GET    | `/task/{task_id}`             | Check Celery task status |
| GET    | `/prediction/{prediction_id}` | Render prediction details |
| GET    | `/api/prediction/{id}`        | JSON prediction without base64 image |
| GET    | `/predictions`                | Paginated list (supports `limit`, `skip`, `prediction_id`) |
| GET    | `/api`                        | Health message |

All responses default to in-memory storage if MongoDB is unreachable; logs will warn accordingly.

## Environment Variables
| Variable | Purpose |
|----------|---------|
| `ATLAS_PASS` | MongoDB Atlas password (URL-encoded automatically). |
| `MONGODB_DB_NAME` | Database name for predictions. |
| `MONGODB_COLLECTION` | Collection storing prediction documents. |
| `TF_CPP_MIN_LOG_LEVEL` | (Optional) TensorFlow log verbosity (pre-set in worker Docker). |

Place them in `.env` (copied into containers) or export via shell/compose.

## Model & Data
- The pretrained dense model lives in `weight_dat/dense.h5`. On container start, alternative search paths (`/app/weight_dat/...`) ensure it can be located even when mounted differently.
- Sample training/validation data is under `data/`, organized by fruit + condition folders for reproducibility.
- If `weight_dat/dense.h5` is missing, download it from Google Drive and place it in `weight_dat/`:
  1. Visit the shared folder in your browser: [pretrained weights](https://drive.google.com/drive/folders/1LJMZocHhp4fRClzf1cNTWARo2Oh8sfDt?usp=sharing).
  2. Download `dense.h5` (≈29.7 MB).
  3. Create `weight_dat/` in the repo root (if it doesn’t exist) and copy the file there so both FastAPI and Celery containers can mount it.

## Troubleshooting
- **Static files missing**: `entrypoint.sh`/`entrypoint_worker.sh` create fallback CSS/JS if `frontend/` is empty.
- **MongoDB connection errors**: ensure your server IP is allowed in Atlas Network Access and `ATLAS_PASS` is set.
- **Redis authentication**: update `celeryconfig.py` if your Redis requires a password.
- **TensorFlow GPU**: worker script logs CUDA availability; default Docker image runs CPU mode.

## License
No license file is provided. Please clarify licensing before distributing or commercializing the model/data.

