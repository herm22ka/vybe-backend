from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import arc, history, saved_arcs, search, spotify, tracks

app = FastAPI(
    title="Vybe API",
    description="Find music by how it makes you feel.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(arc.router, prefix="/api/arc", tags=["arc"])
app.include_router(search.router, prefix="/api/search", tags=["search"])
app.include_router(spotify.router, prefix="/api/spotify", tags=["spotify"])
app.include_router(tracks.router, prefix="/api/tracks", tags=["tracks"])
app.include_router(saved_arcs.router, prefix="/api/saved-arcs", tags=["saved-arcs"])
app.include_router(history.router, prefix="/api/history", tags=["history"])


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "vybe"}
