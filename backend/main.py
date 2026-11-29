from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import rfqs_router

app = FastAPI(
    title="GoComet British Reverse Auction API",
    description="Backend API for managing RFQs, supplier bidding, automatic extensions, rankings, and audit logs.",
    version="1.0.0",
)

# Enable CORS for React frontend (Vite default is http://localhost:5173)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rfqs_router)


@app.get("/health", tags=["Health"])
def health_check():
    """Simple API health check endpoint."""
    return {"status": "ok", "app": "GoComet British Reverse Auction"}
