from fastapi import APIRouter

router = APIRouter()


@router.get("/tracks")
async def search_tracks(q: str, limit: int = 20):
    """Proxy music search (wraps Spotify search)."""
    # TODO: implement Spotify search proxy
    return {"query": q, "tracks": []}
