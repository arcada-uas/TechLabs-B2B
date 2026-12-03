import shutil
from fastapi import FastAPI, HTTPException, Depends, APIRouter, status, Header, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from ..database.database import SessionLocal
from ..database.files_database import FileItem
from ..database.simulation_database import SimulationItem
from ..security.verify import verify_jwt_token  # Import the verify_jwt_token function
from ..security.create_token import create_access_token
from ..security.roles import require_staff, get_accessible_sim
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from ..config import UPLOAD_DIR
from pathlib import Path
from uuid import uuid4

router = APIRouter(
    prefix="/rooms",
    tags=["rooms-images"],
    dependencies=[Depends(verify_jwt_token)],
    responses={404: {"description": "Not found"}},
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/root")
async def root():
    return {'message': "Files root path!, Working maybe!"}

# Room id = simulation id. Only image types the browser shows as images
# (no .svg/.html, those could run scripts when opened from /images)
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def room_dir_for(db: Session, room_id: int) -> Path:
    """The upload folder of an existing simulation."""
    if not db.query(SimulationItem).filter(SimulationItem.id == room_id).first():
        raise HTTPException(status_code=404, detail="Simulation not found")
    return UPLOAD_DIR / str(room_id)


@router.post("/{room_id}/images")
async def upload_image(
    room_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: dict = Depends(require_staff),
):
    """
    Upload an image for a simulation. Teachers and admins only.
    """
    ext = Path(file.filename or "").suffix.lower()
    if not (file.content_type or "").startswith("image/") or ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only png, jpg, gif and webp images are allowed")

    room_dir = room_dir_for(db, room_id)
    room_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid4()}{ext}" # We create a uuid so that our file names are unique and no issues arise from it
    file_path = room_dir / filename

    with file_path.open('wb') as buffer:
        shutil.copyfileobj(file.file, buffer)

    image_url = request.url_for("images", path=f'{room_id}/{filename}')

    return { 'url': image_url }

@router.get("/{room_id}/images")
async def get_images(
    room_id: int,
    request: Request,
    db: Session = Depends(get_db),
    payload: dict = Depends(verify_jwt_token),
):
    """
    Returns all images for a simulation. Students must have joined it.
    """
    get_accessible_sim(db, payload.get('sub'), room_id)
    room_dir = UPLOAD_DIR / str(room_id)

    if not room_dir.is_dir():
        return { "room_id": room_id, "images": []}
    
    image_urls = []
    for file_path in sorted(room_dir.iterdir()):
        if file_path.is_file():
            url = request.url_for("images", path=f"{room_id}/{file_path.name}")
            image_urls.append(url)
    
    return {
        "room_id": room_id,
        "images": image_urls
    }

@router.delete("/{room_id}/images")
async def delete_images(
    room_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(require_staff),
):
    """Delete all images of a simulation. Teachers and admins only."""
    room_dir = room_dir_for(db, room_id)

    if not room_dir.is_dir():
        return { "room_id": room_id, "deleted": False, "reason": "Room has no images"}

    shutil.rmtree(room_dir)

    return { "room_id": room_id, "deleted": True }
