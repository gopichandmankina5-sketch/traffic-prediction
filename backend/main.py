"""
FastAPI Main Application
AI-Powered Intelligent Navigation Platform
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import os
import sys
from pathlib import Path
import logging
from datetime import datetime

# Add parent directory to path
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Import routers
from backend.api.routes import geocoding, routing, prediction, tracking, analytics, weather

# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address)

# Create FastAPI app
app = FastAPI(
    title="AI-Powered Navigation Platform",
    description="Intelligent navigation with traffic prediction and multi-agent coordination",
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    debug=True
)

# Add rate limiter to app state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# GZip Middleware for response compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Mount static files
static_path = PROJECT_ROOT / "frontend" / "static"
if static_path.exists():
    app.mount("/static", StaticFiles(directory=str(static_path)), name="static")

# Templates
templates_path = PROJECT_ROOT / "frontend" / "templates"
templates = Jinja2Templates(directory=str(templates_path))

# Include API routers
app.include_router(geocoding.router, prefix="/api/geocoding", tags=["Geocoding"])
app.include_router(routing.router, prefix="/api/routing", tags=["Routing"])
app.include_router(prediction.router, prefix="/api/prediction", tags=["Traffic Prediction"])
app.include_router(tracking.router, prefix="/api/tracking", tags=["Live Tracking"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])
app.include_router(weather.router, prefix="/api", tags=["Weather"])

# Root endpoint
@app.get("/")
async def root(request: Request):
    """Serve main navigation interface (Google Maps Interface)"""
    return templates.TemplateResponse("gmaps.html", {"request": request})

# Production Navigation
@app.get("/navigation")
async def navigation(request: Request):
    """Serve production Mapbox navigation interface"""
    return templates.TemplateResponse("mapbox_navigation.html", {"request": request})

# Legacy dashboard
@app.get("/dashboard")
async def dashboard(request: Request):
    """Serve legacy dashboard"""
    return templates.TemplateResponse("dashboard.html", {"request": request})

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.0.0"
    }

# Startup event
@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    logger.info("Starting AI-Powered Navigation Platform...")
    
    # Create necessary directories
    os.makedirs("logs", exist_ok=True)
    os.makedirs("output", exist_ok=True)
    
    logger.info("Application started successfully")

# Shutdown event
@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down AI-Powered Navigation Platform...")

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "message": str(exc) if app.debug else "An unexpected error occurred"
        }
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
