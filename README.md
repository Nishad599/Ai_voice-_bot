# AI Interviewer Platform

**Autonomous voice and coding interview simulation and assessment platform**

An intelligent interviewing system that conducts realistic, multi-round interviews with candidates using AI agents, voice interaction, and real-time code evaluation. The platform supports technical, coding, HR, and managerial interview types with intelligent question generation and comprehensive candidate assessment.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation & Setup](#installation--setup)
- [Configuration](#configuration)
- [Running the Application](#running-the-application)
- [Database](#database)
- [API Documentation](#api-documentation)
- [Development](#development)
- [Troubleshooting](#troubleshooting)

---

## Features

### 🎤 Voice-Based Interviewing
- **Speech-to-Text (STT)**: Whisper-based speech recognition for candidate responses
- **Text-to-Speech (TTS)**: Natural voice for AI interviewer questions
- **WebSocket Support**: Real-time bidirectional communication for interview sessions

### 🤖 AI-Powered Agents
- **Technical Agent**: Generates questions based on candidate skills and experience
- **Coding Agent**: Creates coding challenges and evaluates code submissions
- **HR Agent**: Behavioral and cultural fit questions
- **Managerial Agent**: Leadership and management scenario questions

### 📝 Interview Types
- **Technical**: Deep technical knowledge assessment (3 questions)
- **Coding**: Programming challenge with live code execution (1 challenge)
- **HR**: Behavioral and soft skills (3 questions)
- **Managerial**: Leadership and decision-making (3 questions)
- **Mixed**: Full comprehensive interview (all rounds)

### 📄 Resume Intelligence
- **PDF/DOCX Parsing**: Extract resume data from multiple formats
- **Skill Extraction**: Automatically identify technical and soft skills
- **Experience Analysis**: Parse work history, education, and certifications
- **Context Preservation**: Resume data informs interview question generation

### 💻 Code Sandbox
- **Isolated Execution**: Docker-based sandboxed code execution
- **Multiple Languages**: Support for various programming languages
- **Resource Limits**: CPU (0.5 cores) and memory (256MB) restrictions
- **Timeout Protection**: 30-second maximum execution time
- **Output Capture**: Complete STDOUT/STDERR collection for evaluation

### 🧠 Vector Search & RAG
- **Qdrant Integration**: Vector-based skill matching and document retrieval
- **Context Awareness**: Retrieve relevant past interview data and study materials
- **Semantic Search**: Find similar questions and answers
- **Embeddings**: OpenAI-compatible embedding service

### 📚 Study Mode (RAG-based Learning)
- **Document Upload**: Upload study materials (PDF, DOCX, TXT)
- **AI Study Assistant**: Chat with your documents using RAG
- **Multiple Modes**: Generate Notes, Create Flashcards, Quiz Generation, Concept Explanation
- **Automatic Cleanup**: Removes vector embeddings upon document deletion

### 👥 User Management
- **Role-Based Access Control**: Candidate, Recruiter, Admin roles
- **JWT Authentication**: Secure token-based authentication
- **Refresh Tokens**: Long-lived secure session management
- **Password Security**: Argon2 hashing with bcrypt

### 📊 Reporting
- **Interview Scores**: Comprehensive scoring across dimensions
- **Detailed Reports**: Question-by-question analysis and feedback
- **Candidate Profiles**: Historical interview data and trends
- **Export**: Generate report artifacts

---

## Tech Stack

### Backend Framework
- **FastAPI** 0.115.0+ - Modern async Python web framework
- **Uvicorn** - ASGI server with WebSocket support
- **Pydantic** - Data validation and configuration management

### Databases & Caching
- **PostgreSQL** 16 - Primary relational database
- **asyncpg** - Async PostgreSQL driver
- **Redis** 7 - Caching and session management
- **Qdrant** - Vector database for semantic search

### AI/ML Services
- **vLLM** - Large language model inference (Qwen/Qwen3-32B-AWQ)
- **Whisper API** - Speech-to-text service
- **TTS API** - Text-to-speech service
- **Embedding API** - Text embeddings (OpenAI-compatible)
- **Reranker API** - Answer reranking for better relevance

### Infrastructure
- **Docker** - Containerization and sandboxing
- **Docker Compose** - Multi-container orchestration
- **Alembic** - Database migrations

### Security & Authentication
- **python-jose** - JWT token management
- **pwdlib** - Password hashing and verification
- **Cryptography** - Encryption utilities

### Additional Libraries
- **SQLAlchemy** 2.0+ - ORM with async support
- **pypdf** - PDF file parsing
- **python-docx** - DOCX file parsing
- **Jinja2** - Template rendering
- **Tailwind CSS** - Styling with Picton Blue light theme UI
- **structlog** - Structured logging
- **httpx** - Async HTTP client

### Development & Testing
- **pytest** - Testing framework
- **pytest-asyncio** - Async test support
- **ruff** - Code linting and formatting
- **mypy** - Static type checking

---

## Architecture

### System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (HTML/JS)                       │
│         (WebSockets + REST API Communication)                │
└────────────────────────┬────────────────────────────────────┘
                         │
        ┌────────────────┴────────────────┐
        │                                 │
┌──────▼──────────────┐         ┌────────▼────────────┐
│    FastAPI App      │         │  WebSocket Manager  │
│  (API Endpoints)    │         │  (Real-time Events) │
└──────┬──────────────┘         └────────┬────────────┘
       │                                 │
       └────────────────┬────────────────┘
                        │
        ┌───────────────┼───────────────┐
        │               │               │
   ┌────▼─────┐  ┌─────▼─────┐  ┌─────▼─────┐
   │PostgreSQL│  │   Redis   │  │  Qdrant   │
   │   (Data) │  │  (Cache)  │  │(Vectors)  │
   └──────────┘  └───────────┘  └───────────┘
        │
   ┌────▼────────────────────────────────────┐
   │      GPU AI Services (Remote VM)         │
   ├─────────────┬──────────┬─────┬──────────┤
   │   vLLM      │ Whisper  │TTS  │Embeddings│
   │  (LLM)      │  (STT)   │     │          │
   └─────────────┴──────────┴─────┴──────────┘
        │
   ┌────▼──────────────────┐
   │  Docker Sandbox       │
   │  (Code Execution)     │
   └──────────────────────┘
```

### Request Flow for Interview

```
1. User authenticates → JWT Token issued
2. User uploads resume (optional) → Resume parsed, skills extracted
3. User initiates interview → Interview created, rounds configured
4. Interview orchestrator starts → Introduction question generated
5. User submits answer via voice → STT converts to text
6. Answer sent to agent → Evaluated + next question generated
7. Question returned → TTS converts to speech + streamed
8. Process repeats until all rounds complete
9. Report generated → Candidate receives comprehensive assessment
```

---

## Project Structure

```
ai_voice_bot/
├── app/                              # Main application package
│   ├── __init__.py
│   ├── main.py                       # FastAPI app initialization
│   ├── config.py                     # Configuration settings
│   │
│   ├── auth/                         # Authentication & Authorization
│   │   ├── models.py                 # User, Role models
│   │   ├── schemas.py                # Request/Response schemas
│   │   ├── router.py                 # Auth endpoints (login, register, token)
│   │   ├── service.py                # Authentication business logic
│   │   ├── security.py               # Password hashing, JWT utilities
│   │   └── dependencies.py           # FastAPI dependency injection
│   │
│   ├── users/                        # User Management
│   │   ├── models.py                 # User profile model
│   │   ├── schemas.py                # User request/response schemas
│   │   ├── router.py                 # User endpoints
│   │   └── service.py                # User operations
│   │
│   ├── resumes/                      # Resume Processing
│   │   ├── models.py                 # Resume data model
│   │   ├── parser.py                 # PDF/DOCX parsing logic
│   │   ├── schemas.py                # Resume schemas
│   │   ├── router.py                 # Resume upload/retrieval endpoints
│   │   └── service.py                # Resume operations
│   │
│   ├── interviews/                   # Interview Management
│   │   ├── models.py                 # Interview, Question, Answer models
│   │   ├── schemas.py                # Interview request/response schemas
│   │   ├── router.py                 # Interview endpoints
│   │   ├── service.py                # Interview business logic
│   │   ├── orchestrator.py           # Interview state machine & round management
│   │   └── agents/                   # AI Agent implementations
│   │       ├── technical.py          # Technical question generator
│   │       ├── hr.py                 # HR question generator
│   │       ├── managerial.py         # Managerial question generator
│   │       └── __init__.py
│   │
│   ├── coding/                       # Code Challenge Evaluation
│   │   ├── models.py                 # Coding challenge model
│   │   ├── schemas.py                # Challenge schemas
│   │   ├── router.py                 # Challenge endpoints
│   │   ├── service.py                # Challenge operations
│   │   ├── sandbox.py                # Docker sandbox execution
│   │   └── evaluator.py              # Code evaluation logic
│   │
│   ├── study/                        # Study Mode & RAG
│   │   ├── models.py                 # StudyDocument model
│   │   ├── schemas.py                # Study request/response schemas
│   │   ├── router.py                 # Study upload and chat endpoints
│   │   └── service.py                # Document processing & AI interaction logic
│   │
│   ├── reports/                      # Report Generation
│   │   ├── router.py                 # Report endpoints
│   │   └── service.py                # Report generation logic
│   │
│   ├── ai/                           # AI Service Clients
│   │   ├── llm_client.py             # vLLM client (question generation)
│   │   ├── stt_client.py             # Whisper client (speech-to-text)
│   │   ├── tts_client.py             # TTS client (text-to-speech)
│   │   ├── embedding_client.py       # Embedding service client
│   │   ├── reranker_client.py        # Reranker client
│   │   └── __init__.py
│   │
│   ├── services/                     # Shared Services
│   │   ├── qdrant_service.py         # Vector database operations
│   │   ├── redis_service.py          # Cache operations
│   │   ├── communication_analyzer.py # Analyze communication quality
│   │   ├── resume_analyzer.py        # Resume analysis utilities
│   │   └── __init__.py
│   │
│   ├── database/                     # Database Configuration
│   │   ├── engine.py                 # SQLAlchemy engine setup
│   │   ├── session.py                # Session factory & dependency
│   │   ├── base.py                   # Base model with UUID, timestamps
│   │   └── __init__.py
│   │
│   ├── websocket/                    # WebSocket Management
│   │   ├── manager.py                # WebSocket connection manager
│   │   ├── router.py                 # WebSocket endpoints
│   │   └── __init__.py
│   │
│   ├── frontend/                     # Frontend Routes
│   │   ├── router.py                 # HTML page serving
│   │   └── __init__.py
│   │
│   ├── scoring/                      # Interview Scoring
│   │   ├── service.py                # Scoring algorithms
│   │   └── __init__.py
│   │
│   ├── utils/                        # Utilities
│   │   ├── exceptions.py             # Custom exceptions
│   │   ├── responses.py              # Response formatting utilities
│   │   └── __init__.py
│   │
│   ├── static/                       # Static Assets
│   │   ├── uploads/
│   │   │   ├── resumes/              # Uploaded resume files
│   │   │   └── sandbox/              # Sandbox execution outputs
│   │   └── ...
│   │
│   └── templates/                    # HTML Templates
│       ├── base.html                 # Base template (Picton Blue theme)
│       ├── dashboard.html            # Candidate dashboard
│       ├── interview.html            # Interview interface
│       ├── login.html                # Login page
│       ├── results.html              # Interview results
│       ├── resume.html               # Resume upload
│       ├── setup.html                # Setup wizard
│       ├── study_dashboard.html      # Study module dashboard
│       └── study_room.html           # Interactive RAG chat room
│
├── migrations/                       # Alembic Database Migrations
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│
├── pyproject.toml                    # Project metadata & dependencies
├── docker-compose.yml                # Docker services composition
├── alembic.ini                       # Alembic configuration
├── create_admin.py                   # CLI script to create admin user
├── seed_questions.py                 # CLI script to populate questions
└── README.md                         # This file
```

---

## Prerequisites

- **Python** 3.12+
- **PostgreSQL** 16+
- **Redis** 7+
- **Docker** & **Docker Compose**
- **Git**

Optional:
- GPU VM with vLLM, Whisper, TTS, Embedding, and Reranker services running

---

## Installation & Setup

### 1. Clone the Repository

```bash
git clone <repository-url>
cd ai_voice_bot
```

### 2. Create Python Virtual Environment

```bash
# Using venv
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -e .
```

For development with testing and linting:

```bash
pip install -e ".[dev]"
```

### 4. Start Infrastructure Services

```bash
docker-compose up -d
```

This starts:
- **PostgreSQL** on port 5433
- **Redis** on port 6379
- **Qdrant** on port 6333

Verify services are running:

```bash
docker-compose ps
```

### 5. Initialize Database

```bash
# Run migrations
alembic upgrade head

# Create admin user
python create_admin.py

# Seed sample questions (optional)
python seed_questions.py
```

### 6. Configure Environment (Optional)

Create `.env` file in project root to override defaults:

```env
# Database
DATABASE_URL=postgresql+asyncpg://ai_user:ai_pass@localhost:5432/ai_interviewer

# Cache
REDIS_URL=redis://localhost:6379/0

# Vector DB
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=local-qdrant-dev-secret-key-123

# GPU AI Services (adjust IP if remote)
VLLM_BASE_URL=http://10.212.9.161:8000/v1
VLLM_MODEL_NAME=Qwen/Qwen3-32B-AWQ
WHISPER_API_URL=http://10.212.9.161:8001/v1
TTS_API_URL=http://10.212.9.161:8880/v1
EMBEDDING_API_URL=http://10.212.9.161:7997/v1
RERANKER_API_URL=http://10.212.9.161:8002

# Security
SECRET_KEY=your-secret-key-here
REFRESH_SECRET_KEY=your-refresh-secret-key-here
DEBUG=false
```

---

## Configuration

### Settings Reference

All settings are defined in `app/config.py` with the following key configurations:

| Setting | Default | Description |
|---------|---------|-------------|
| `APP_NAME` | `AI Interviewer Platform` | Application name |
| `DEBUG` | `true` | Debug mode (disable in production) |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant vector DB URL |
| `VLLM_MODEL_NAME` | `Qwen/Qwen3-32B-AWQ` | LLM model to use |
| `SANDBOX_TIMEOUT` | `30` | Code execution timeout (seconds) |
| `SANDBOX_CPU_LIMIT` | `0.5` | Container CPU cores |
| `SANDBOX_MEMORY_LIMIT` | `256m` | Container memory |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT token expiration |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token expiration |

### Database URL Format

```
postgresql+asyncpg://[user]:[password]@[host]:[port]/[database]
```

### Environment Variable Override

Any setting can be overridden via environment variable:

```bash
export DEBUG=false
export DATABASE_URL=postgresql+asyncpg://user:pass@prod-db:5432/ai_int
```

---

## Running the Application

### Development Server

```bash
# Using uvicorn directly
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Using Python module
python -m uvicorn app.main:app --reload
```

The API will be available at `http://localhost:8000`

Interactive API docs: `http://localhost:8000/docs`

### Production Server

```bash
# Using gunicorn with uvicorn workers
gunicorn app.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

### Docker Container

```bash
# Build image
docker build -t ai-interviewer .

# Run container
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql+asyncpg://ai_user:ai_pass@postgres:5432/ai_interviewer \
  -e REDIS_URL=redis://redis:6379/0 \
  ai-interviewer
```

### Health Checks

Once running, verify the application:

```bash
# API health check
curl http://localhost:8000/health

# GPU services health check
curl http://localhost:8000/health/gpu
```

---

## Database

### Schema Overview

#### Users
- `id` (UUID): Primary key
- `email` (String): Unique email address
- `password_hash` (String): Hashed password
- `role` (Enum): CANDIDATE, RECRUITER, ADMIN
- `full_name` (String): User's full name
- `created_at` (DateTime): Creation timestamp
- `updated_at` (DateTime): Last update timestamp
- `is_deleted` (Boolean): Soft delete flag

#### Resumes
- `id` (UUID): Primary key
- `user_id` (UUID): Foreign key to user
- `file_path` (String): Path to uploaded file
- `file_type` (String): pdf or docx
- `extracted_text` (Text): Full resume text
- `skills` (JSON): List of extracted skills
- `experience` (JSON): Work history
- `education` (JSON): Education entries
- `created_at` (DateTime): Upload timestamp

#### Interviews
- `id` (UUID): Primary key
- `candidate_id` (UUID): Foreign key to candidate
- `resume_id` (UUID): Optional resume reference
- `interview_type` (Enum): TECHNICAL, CODING, HR, MANAGERIAL, MIXED
- `difficulty` (String): Easy, Intermediate, Hard
- `duration_minutes` (Integer): Expected duration
- `overall_score` (Float): Calculated score
- `status` (Enum): CREATED, RUNNING, EVALUATING, COMPLETED, FAILED
- `current_round` (Enum): Active interview round
- `rounds_config` (JSON): Configured rounds sequence
- `current_round_question_count` (Integer): Questions asked in round
- `current_round_question_limit` (Integer): Questions per round

#### InterviewQuestions
- `id` (UUID): Primary key
- `interview_id` (UUID): Foreign key to interview
- `round_type` (Enum): Round this question belongs to
- `question_index` (Integer): Sequence in interview
- `question_text` (String): The question asked
- `candidate_answer` (Text): Candidate's response
- `answer_score` (Float): Question-level score
- `feedback` (Text): Detailed feedback
- `question_metadata` (JSON): Context and analysis

#### CodingChallenges
- `id` (UUID): Primary key
- `interview_id` (UUID): Foreign key to interview
- `prompt` (Text): Challenge description
- `starter_code` (Text): Initial code template
- `test_cases` (JSON): Test cases and expected output
- `candidate_solution` (Text): Submitted code
- `execution_result` (JSON): Execution output and errors
- `score` (Float): Code evaluation score

### Migrations

Run migrations with Alembic:

```bash
# Apply all pending migrations
alembic upgrade head

# Create a new migration
alembic revision --autogenerate -m "Description of changes"

# Revert to previous migration
alembic downgrade -1

# View migration history
alembic history
```

---

## API Documentation

### Authentication Endpoints

#### Register User
```http
POST /api/auth/register
Content-Type: application/json

{
  "email": "candidate@example.com",
  "password": "SecurePassword123!",
  "full_name": "John Doe",
  "role": "candidate"
}
```

Response: `User object with tokens`

#### Login
```http
POST /api/auth/login
Content-Type: application/x-www-form-urlencoded

username=candidate@example.com&password=SecurePassword123!
```

Response:
```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh_token": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "token_type": "bearer"
}
```

#### Refresh Token
```http
POST /api/auth/refresh
Authorization: Bearer <refresh_token>
```

### Interview Endpoints

#### Create Interview
```http
POST /api/interviews
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "interview_type": "technical",
  "difficulty": "Intermediate",
  "resume_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

Response: `Interview object`

#### Start Interview Session
```http
POST /api/interviews/{interview_id}/start
Authorization: Bearer <access_token>
```

Response: `Interview status and first question`

#### Submit Answer
```http
POST /api/interviews/{interview_id}/submit-answer
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "question_id": "550e8400-e29b-41d4-a716-446655440001",
  "answer_text": "Python is a high-level programming language..."
}
```

#### Get Next Question
```http
GET /api/interviews/{interview_id}/next-question
Authorization: Bearer <access_token>
```

Response: `Next question object`

#### Get Interview Results
```http
GET /api/interviews/{interview_id}/results
Authorization: Bearer <access_token>
```

Response: `Comprehensive interview report with scores`

### Resume Endpoints

#### Upload Resume
```http
POST /api/resumes/upload
Authorization: Bearer <access_token>
Content-Type: multipart/form-data

file: <PDF or DOCX file>
```

Response: `Resume object with extracted data`

#### Get Resume
```http
GET /api/resumes/{resume_id}
Authorization: Bearer <access_token>
```

#### List User Resumes
```http
GET /api/resumes/me
Authorization: Bearer <access_token>
```

### WebSocket Endpoint

#### Interview Stream
```
WS /api/ws/interview/{interview_id}
Authorization: Bearer <access_token>
```

Events:
- `question_received`: New question from AI
- `answer_submitted`: Acknowledgment of submission
- `round_changed`: Round transition
- `interview_completed`: Interview finished

---

## Development

### Code Quality

Run linting and type checking:

```bash
# Lint with ruff
ruff check app/

# Format code with ruff
ruff format app/

# Type checking with mypy
mypy app/ --config-file pyproject.toml
```

### Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_auth.py

# Run async tests
pytest --asyncio-mode=auto
```

### Creating New Features

1. **Add database model** in appropriate module
2. **Create Pydantic schemas** for request/response
3. **Write service layer** with business logic
4. **Create router endpoints** with dependencies
5. **Write tests** in `tests/` directory
6. **Update migrations** if schema changes

### Code Style Guidelines

- Follow PEP 8 naming conventions
- Use type hints for all functions
- Keep functions small and focused
- Document complex logic with docstrings
- Handle exceptions gracefully
- Use async/await for I/O operations

---

## Troubleshooting

### Common Issues

#### PostgreSQL Connection Error

```
Error: could not translate host name "localhost" to address
```

**Solution**: Ensure PostgreSQL is running
```bash
docker-compose ps postgres
docker-compose logs postgres
```

#### Redis Connection Error

```
Error: ConnectionError: Error 111 connecting to localhost:6379
```

**Solution**: Start Redis
```bash
docker-compose up -d redis
```

#### GPU Services Unavailable

```
/health/gpu returns "❌ connection refused"
```

**Solution**: Verify GPU VM is running and accessible
```bash
ping 10.212.9.161
curl http://10.212.9.161:8000/models
```

#### JWT Token Expired

```
Error: Could not validate credentials
```

**Solution**: Use refresh token to get new access token
```bash
POST /api/auth/refresh
Authorization: Bearer <refresh_token>
```

#### Database Migration Issues

```
Error: Target database is not up to date
```

**Solution**: Apply migrations
```bash
alembic upgrade head
```

#### Code Sandbox Timeout

```
Docker execution exceeded 30 seconds
```

**Solution**: Optimize candidate code or increase `SANDBOX_TIMEOUT` in config (not recommended)

### Debugging Tips

1. **Enable Debug Mode**: Set `DEBUG=true` in `.env`
2. **Check Logs**: `docker-compose logs -f <service>`
3. **Database Inspection**: Connect to PostgreSQL directly
4. **Cache Inspection**: Use Redis CLI `redis-cli`
5. **API Testing**: Use SwaggerUI at `/docs`

### Performance Optimization

- **Database**: Add indexes on frequently queried columns
- **Caching**: Use Redis for interview data and embeddings
- **Vector Search**: Tune Qdrant batch sizes
- **Async Tasks**: Offload heavy operations to background jobs

---

## API Reference

Interactive API documentation is available at:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI Schema**: `http://localhost:8000/openapi.json`

---

## Support

For issues, questions, or contributions:

1. Check existing issues
2. Create detailed bug reports
3. Follow contribution guidelines
4. Submit pull requests with tests

---

**Last Updated**: June 2026
