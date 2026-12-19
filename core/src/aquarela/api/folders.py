from fastapi import APIRouter

from aquarela.api.deps import Uow
from aquarela.services import folders

router = APIRouter(prefix="/api/folders")


@router.get("")
def browse(uow: Uow, path: str | None = None) -> dict:
    result = folders.browse(uow, path)
    listing = result.listing
    parent = listing.path.parent
    return {
        "path": str(listing.path),
        "parent": None if parent == listing.path else str(parent),
        "image_count": listing.image_count,
        "project_id": result.project_id(listing.path),
        "folders": [
            {"name": name, "path": str(p), "project_id": result.project_id(p)}
            for name, p in listing.folders
        ],
        "truncated": listing.truncated,
    }
