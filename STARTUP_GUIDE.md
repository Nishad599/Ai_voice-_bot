# 🚀 AI Interviewer Platform: Windows Startup Guide

Welcome to the **AI Interviewer Platform**! This guide will walk you through setting up and running your local development environment on Windows.

---

## 📋 Prerequisites

Ensure you have the following installed on your Windows machine:
1. **Python 3.12+** (Verify with `python --version` in PowerShell)
2. **Docker Desktop for Windows** (Ensure it is running and WSL 2 backend is enabled)
3. **Git**

---

## ⚡ Quick Start (PowerShell)

Follow these steps sequentially to get your application up and running.

### Step 1: Clone & Navigate to Repository
Open **PowerShell** and navigate to your project folder:
```powershell
cd "d:\projects\AI_voice _bot"
```

### Step 2: Create and Activate Virtual Environment
```powershell
# Create the virtual environment
python -m venv .venv

# Activate it in PowerShell
.venv\Scripts\Activate.ps1
```
> [!NOTE]
> If you get an execution policy error while activating, run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process` and try activating again.

### Step 3: Install Dependencies
Install the package and all dependencies in editable mode:
```powershell
# Install core dependencies
pip install -e .

# (Optional) Install development tools (testing, linting)
pip install -e ".[dev]"
```

### Step 4: Configure Environment Variables
Copy the example environment file and verify settings:
```powershell
copy .env.example .env
```
Open `.env` to verify your configuration. The default local development settings are preconfigured:
* **PostgreSQL Port**: `5433` (Docker container maps local port `5433` to PostgreSQL container's default `5432`)
* **Redis**: `localhost:6379`
* **Qdrant Vector DB**: `localhost:6333`

---

## 🐳 Running Backing Services

Start the database, caching, and vector search containers using Docker Compose.

```powershell
# Run services in the background
docker-compose up -d
```

### Verify Containers are Running:
```powershell
docker-compose ps
```
You should see three active containers:
1. `ai-interviewer-postgres` (Port `5433`)
2. `ai-interviewer-redis` (Port `6379`)
3. `ai-interviewer-qdrant` (Port `6333`)

---

## 🗄️ Database Setup & Initialization

With your services running, initialize the PostgreSQL schema and seed questions.

```powershell
# 1. Apply database migrations using Alembic
alembic upgrade head

# 2. Create the default Admin User
python create_admin.py

# 3. Seed coding questions and templates
python seed_questions.py
```

> [!IMPORTANT]
> **Default Admin Account Credentials:**
> * **Email:** `admin@ai-interviewer.com`
> * **Password:** `adminpassword123`
*(You can modify these or add more users through the application dashboard or database later).*

---

## 🏃 Running the Application

Now, launch the FastAPI ASGI server with auto-reload:

```powershell
uvicorn app.main:app --reload
```

* **Interactive Swagger Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
* **ReDoc API Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
* **Frontend Web Dashboard**: [http://localhost:8000/](http://localhost:8000/)

---

## 🛠️ Diagnostics & Verification

### Health Check Endpoint
To check if the core application, PostgreSQL, and Redis are connected, run:
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health"
```
*Expected response:*
```json
{
  "status": "healthy",
  "database": "connected",
  "redis": "connected",
  "qdrant": "connected"
}
```

### GPU Server Check
To check the status of external AI inference servers (vLLM, Whisper, TTS, Embeddings):
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health/gpu"
```

---

## 🔍 Troubleshooting & Common Fixes

### 1. Docker Credential Store Error
If you receive a credentials store error when running Docker commands:
```
error getting credentials - err: exit status 1, out: ``
```
* **Solution**: The application automatically checks and fixes this by removing the `"credsStore": "desktop"` entry from your `~/.docker/config.json`. Ensure your Docker Desktop application is fully running.

### 2. Port Conflicts
If port `5433` (Postgres) or `6379` (Redis) is already in use:
1. Open `.env` and change the mapping (e.g., `DATABASE_URL` port).
2. Edit `docker-compose.yml` to change the host ports.
3. Restart containers: `docker-compose down && docker-compose up -d`.

### 3. Isolated Sandbox Failure
If Docker containers cannot execute the coding challenges:
* Ensure that the Docker daemon is accessible without root permissions (common on Windows with WSL 2 backend).
* The execution sandbox is configured to fall back gracefully to local subprocess execution when Docker is unavailable in dev mode.
