"""API Gateway server entry point."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from api.routes import upload, evaluation, dashboard, approval, reviewer
import logging

app = FastAPI(
    title="Proposal Evaluation API Gateway",
    version="1.0.0",
    description="API Gateway for proposal evaluation system",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify actual origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add logging middleware to debug requests
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log request details for debugging."""
    if request.url.path == "/api/v1/proposals/upload":
        print(f"\n{'='*60}")
        print(f"REQUEST: {request.method} {request.url.path}")
        print(f"Content-Type: {request.headers.get('content-type')}")
        print(f"Content-Length: {request.headers.get('content-length')}")
        print(f"{'='*60}\n")
    response = await call_next(request)
    return response

# Add exception handler for validation errors to see what's failing
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors and return detailed error messages."""
    error_details = exc.errors()
    print(f"\n{'='*60}")
    print(f"VALIDATION ERROR on {request.url.path}:")
    print(f"Errors: {error_details}")
    print(f"Request headers: {dict(request.headers)}")
    print(f"Request content-type: {request.headers.get('content-type')}")
    print(f"{'='*60}\n")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": error_details, "body": str(exc.body) if hasattr(exc, 'body') else None},
    )

# Include routers
app.include_router(upload.router, prefix="/api/v1/proposals", tags=["proposals"])
app.include_router(evaluation.router, prefix="/api/v1/proposals", tags=["evaluation"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["dashboard"])
app.include_router(approval.router, prefix="/api/v1/approvals", tags=["approvals"])
app.include_router(reviewer.router, prefix="/api/v1/reviewer", tags=["reviewer"])

# Serve static files (HTML test interface)
static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    
    # Serve HTML pages from root for cleaner URLs
    @app.get("/")
    async def serve_test_interface():
        """Serve the test interface HTML page."""
        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "Proposal Evaluation API Gateway", "version": "1.0.0", "test_interface": "/static/index.html"}
    
    @app.get("/index.html")
    async def serve_index_html():
        """Serve index.html (alias for root)."""
        index_file = static_dir / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        raise HTTPException(status_code=404, detail="Index page not found")
    
    @app.get("/parse.html")
    async def serve_parse():
        """Serve the parse page."""
        parse_file = static_dir / "parse.html"
        if parse_file.exists():
            return FileResponse(str(parse_file))
        raise HTTPException(status_code=404, detail="Parse page not found")
    
    @app.get("/approve.html")
    async def serve_approve():
        """Serve the approve page."""
        approve_file = static_dir / "approve.html"
        if approve_file.exists():
            return FileResponse(str(approve_file))
        raise HTTPException(status_code=404, detail="Approve page not found")
    
    @app.get("/evaluate.html")
    async def serve_evaluate():
        """Serve the evaluate page (legacy - redirects to reviewer dashboard)."""
        reviewer_file = static_dir / "reviewer-dashboard.html"
        if reviewer_file.exists():
            return FileResponse(str(reviewer_file))
        raise HTTPException(status_code=404, detail="Reviewer dashboard not found")
    
    @app.get("/applicant-dashboard.html")
    async def serve_applicant_dashboard():
        """Serve the applicant dashboard page."""
        applicant_file = static_dir / "applicant-dashboard.html"
        if applicant_file.exists():
            return FileResponse(str(applicant_file))
        raise HTTPException(status_code=404, detail="Applicant dashboard not found")
    
    @app.get("/reviewer-dashboard.html")
    async def serve_reviewer_dashboard():
        """Serve the reviewer dashboard page."""
        reviewer_file = static_dir / "reviewer-dashboard.html"
        if reviewer_file.exists():
            return FileResponse(str(reviewer_file))
        raise HTTPException(status_code=404, detail="Reviewer dashboard not found")
    
    @app.get("/view-evaluation.html")
    async def serve_view_evaluation():
        """Serve the view evaluation page."""
        view_eval_file = static_dir / "view-evaluation.html"
        if view_eval_file.exists():
            return FileResponse(str(view_eval_file))
        raise HTTPException(status_code=404, detail="View evaluation page not found")
    
    @app.get("/view-evaluation-all.html")
    async def serve_view_evaluation_all():
        """Serve the view evaluation all page."""
        view_eval_all_file = static_dir / "view-evaluation-all.html"
        if view_eval_all_file.exists():
            return FileResponse(str(view_eval_all_file))
        raise HTTPException(status_code=404, detail="View evaluation all page not found")
    
    @app.get("/view-evaluation-scrollable.html")
    async def serve_view_evaluation_scrollable():
        """Serve the view evaluation scrollable page."""
        view_eval_scrollable_file = static_dir / "view-evaluation-scrollable.html"
        if view_eval_scrollable_file.exists():
            return FileResponse(str(view_eval_scrollable_file))
        raise HTTPException(status_code=404, detail="View evaluation scrollable page not found")
    
    @app.get("/overview-dashboard.html")
    async def serve_overview_dashboard():
        """Serve the overview dashboard page."""
        overview_file = static_dir / "overview-dashboard.html"
        if overview_file.exists():
            return FileResponse(str(overview_file))
        raise HTTPException(status_code=404, detail="Overview dashboard not found")

    @app.get("/coming-soon.html")    
    async def serve_coming_soon():
        """Serve the coming soon page."""
        coming_soon_file = static_dir / "coming-soon.html"
        if coming_soon_file.exists():
            return FileResponse(str(coming_soon_file))
        raise HTTPException(status_code=404, detail="Coming soon page not found")
else:
    @app.get("/")
    async def root():
        """Root endpoint."""
        return {"message": "Proposal Evaluation API Gateway", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "api-gateway"}


if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting API Gateway...")
    print("📍 Access at: http://localhost:8000")
    print("📚 Docs at: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)

