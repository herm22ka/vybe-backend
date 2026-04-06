from fastapi import APIRouter

router = APIRouter()


@router.post("/analyze")
async def analyze_track(spotify_id: str):
    """Analyze a track and extract its emotional arc."""
    # TODO: implement audio analysis pipeline
    return {"spotify_id": spotify_id, "status": "not_implemented"}


@router.get("/{spotify_id}/arc")
async def get_track_arc(spotify_id: str):
    """Get the emotional arc for a specific track."""
    # TODO: fetch from database or analyze on the fly
    return {"spotify_id": spotify_id, "arc_points": [], "arc_label": None}
