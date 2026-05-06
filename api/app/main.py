from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import logs

app = FastAPI(
    title="SIEM Log Management API",
    description="A lightweight log management system with REST API",
    version="1.0.0"
)

# CORS middleware for web frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(logs.router)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "SIEM Log Management API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }
