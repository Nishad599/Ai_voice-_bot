import os
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["Frontend Views"])

# Safe absolute path resolve for templates folder
TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "templates"
)
templates = Jinja2Templates(directory=TEMPLATES_DIR)

@router.get("/", response_class=HTMLResponse)
@router.get("/login", response_class=HTMLResponse)
async def get_login_page(request: Request) -> HTMLResponse:
    """Serve the login and registration page."""
    return templates.TemplateResponse(request, "login.html")

@router.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard_page(request: Request) -> HTMLResponse:
    """Serve the candidate/recruiter dashboard."""
    return templates.TemplateResponse(request, "dashboard.html")

@router.get("/resume", response_class=HTMLResponse)
async def get_resume_page(request: Request) -> HTMLResponse:
    """Serve the resume parsing & details upload page."""
    return templates.TemplateResponse(request, "resume.html")

@router.get("/interview/setup", response_class=HTMLResponse)
async def get_setup_page(request: Request) -> HTMLResponse:
    """Serve the interview configuration and settings page."""
    return templates.TemplateResponse(request, "setup.html")

@router.get("/interview/{interview_id}", response_class=HTMLResponse)
async def get_interview_room_page(request: Request, interview_id: str) -> HTMLResponse:
    """Serve the real-time simulation interview room (voice + coding)."""
    return templates.TemplateResponse(request, "interview.html", {"interview_id": interview_id})

@router.get("/interview/{interview_id}/results", response_class=HTMLResponse)
async def get_interview_results_page(request: Request, interview_id: str) -> HTMLResponse:
    """Serve the scorecard results page."""
    return templates.TemplateResponse(request, "results.html", {"interview_id": interview_id})

@router.get("/admin", response_class=HTMLResponse)
async def get_admin_page(request: Request) -> HTMLResponse:
    """Serve the system admin page."""
    return templates.TemplateResponse(request, "admin.html")

@router.get("/study", response_class=HTMLResponse)
async def get_study_dashboard(request: Request) -> HTMLResponse:
    """Serve the study dashboard page."""
    return templates.TemplateResponse(request, "study_dashboard.html")

@router.get("/study/{doc_id}", response_class=HTMLResponse)
async def get_study_room(request: Request, doc_id: str) -> HTMLResponse:
    """Serve the individual study room page."""
    return templates.TemplateResponse(request, "study_room.html", {"doc_id": doc_id})

