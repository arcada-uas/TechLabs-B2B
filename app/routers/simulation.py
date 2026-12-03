from fastapi import FastAPI, HTTPException, Depends, APIRouter, status, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from ..database.database import SessionLocal
from ..database.simulation_database import SimulationItem
from ..database.cases_database import CaseItem
from ..security.verify import verify_jwt_token  # Import the verify_jwt_token function
from ..security.create_token import create_access_token
from ..security.roles import require_staff, is_staff, get_accessible_sim
from ..database.participants_database import SimulationParticipant
from ..config import UPLOAD_DIR
import secrets
import shutil
from pydantic import BaseModel, EmailStr, Field
from typing import Optional


router = APIRouter(
    prefix="/simulations",
    tags=["simulations"],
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
    return {'message': "Simulations root path!, Working maybe!"}

# Get all active simulations
@router.get("/", status_code=status.HTTP_200_OK)
async def get_all_active_sims(
    db: Session = Depends(get_db),
    payload: dict = Depends(verify_jwt_token)
):
    """
    Get all active Simulations.
    'joined' tells whether the user can open it: always true for teachers/admins,
    for students only after joining with the passphrase.
    """
    active_sims = db.query(SimulationItem).filter(SimulationItem.state == True).all()

    if not active_sims:
        return { "message": "No active simulations found" }

    user_id = int(payload.get('sub'))
    staff = is_staff(db, user_id)
    joined_ids = {
        p.simulation_id for p in
        db.query(SimulationParticipant).filter(SimulationParticipant.user_id == user_id).all()
    }
    
    return [
        {
            "id": sim.id,
            "user_id": sim.user_id,
            "case_id": sim.case_id,
            "name": sim.name,
            "nurse_notes": sim.nurse_notes,
            "ergo_notes": sim.ergo_notes,
            "phys_notes": sim.phys_notes,
            "state": sim.state,
            "case": sim.case,
            "joined": staff or sim.id in joined_ids
        }
        for sim in active_sims
    ]


# Get all simulations for a user
@router.get("/user", status_code=status.HTTP_200_OK)
async def get_user_simulations(
    db: Session = Depends(get_db), 
    payload: dict = Depends(verify_jwt_token)
):
    """Get all of the users made simulations"""
    sub = payload.get('sub')

    try:
        user_id = int(sub)
    except (TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token")

    user_sims = db.query(SimulationItem).filter(SimulationItem.user_id == user_id).all()

    if not user_sims:
        raise HTTPException(status_code=404, detail="No simulations found for user")
    
    return [
        {
            "id": sim.id,
            "case_id": sim.case_id,
            "name": sim.name,
            "nurse_notes": sim.nurse_notes,
            "ergo_notes": sim.ergo_notes,
            "phys_notes": sim.phys_notes,
            "passphrase": sim.passphrase,
            "state": sim.state
        }
        for sim in user_sims
    ]

# Get individual Simulation
@router.get("/{sim_id}", status_code=status.HTTP_200_OK)
async def get_single_sim(
    sim_id: int,
    db: Session = Depends(get_db),
    payload: dict = Depends(verify_jwt_token)
):
    """Get single simulation for id. Students must have joined it first."""
    sim = get_accessible_sim(db, payload.get('sub'), sim_id)

    response = {
            "id": sim.id,
            "user_id": sim.user_id,
            "case_id": sim.case_id,
            "name": sim.name,
            "nurse_notes": sim.nurse_notes,
            "ergo_notes": sim.ergo_notes,
            "phys_notes": sim.phys_notes,
            "state": sim.state,
            "case": sim.case
        }

    # Only teachers/admins get to see the passphrase
    if is_staff(db, payload.get('sub')):
        response["passphrase"] = sim.passphrase

    return response

class JoinRequest(BaseModel):
    passphrase: str

# Join a simulation (students)
@router.post("/{sim_id}/join", status_code=status.HTTP_200_OK)
async def join_simulation(
    sim_id: int,
    data: JoinRequest,
    db: Session = Depends(get_db),
    payload: dict = Depends(verify_jwt_token)
):
    """Join a simulation with its passphrase. Needed once per student, teachers/admins don't need to join."""
    sim = db.query(SimulationItem).filter(SimulationItem.id == sim_id).first()
    if not sim or not sim.state:
        raise HTTPException(status_code=404, detail="Simulation not found or not active")

    user_id = int(payload.get('sub'))
    if is_staff(db, user_id):
        return {"message": "Teachers and admins don't need to join", "simulation_id": sim_id}

    if not secrets.compare_digest(data.passphrase.encode(), sim.passphrase.encode()):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Wrong passphrase")

    already = db.query(SimulationParticipant).filter(
        SimulationParticipant.simulation_id == sim_id,
        SimulationParticipant.user_id == user_id,
    ).first()
    if not already:
        db.add(SimulationParticipant(simulation_id=sim_id, user_id=user_id))
        db.commit()

    return {"message": f"Joined simulation {sim.name}", "simulation_id": sim_id}

class SimulationCreate(BaseModel):
    case_id: int
    name: str
    nurse_notes: Optional[str] = None
    ergo_notes: Optional[str] = None
    phys_notes: Optional[str] = None
    passphrase: str = "beds2bytes"
    state: bool = True

# Create simulation
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_simulation(
    data: SimulationCreate,
    db: Session = Depends(get_db),
    payload: dict = Depends(require_staff)
):
    """Create a simulation"""

    case = db.query(CaseItem).filter(CaseItem.id == data.case_id).first()

    if not case:
        raise HTTPException(status_code=404, detail="Case doesn't exist, not creating simulation")

    user_id = payload.get('sub')
    new_sim = SimulationItem(
        user_id = user_id,
        **data.model_dump()
    )

    db.add(new_sim)
    db.commit()
    db.refresh(new_sim)

    return new_sim    

class SimUpdate(BaseModel):
    name: Optional[str] = None
    case_id: Optional[int] = None
    nurse_notes: Optional[str] = None
    ergo_notes: Optional[str] = None
    phys_notes: Optional[str] = None
    passphrase: Optional[str] = None
    state: Optional[bool] = None

# Update sims
@router.patch("/{sim_id}", status_code=status.HTTP_200_OK)
async def update_sim(
    sim_id: int,
    updates: SimUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(require_staff)
):
    """Update the sim, mostly meant for deactivating it"""
    sim = db.query(SimulationItem).filter(SimulationItem.id == sim_id).first()
    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    
    # Update only the fields sent, not all again
    for key, value in updates.model_dump(exclude_unset=True).items():
        setattr(sim, key, value)
    
    db.commit()
    db.refresh(sim)

    return {
        "message": f"Simulation {sim.name} updated successfully!",
        "simulation": {
            "id": sim.id,
            "case_id": sim.case_id,
            "name": sim.name,
            "nurse_notes": sim.nurse_notes,
            "ergo_notes": sim.ergo_notes,
            "phys_notes": sim.phys_notes,
            "passphrase": sim.passphrase,
            "state": sim.state
        }
    }

# Delete sim
@router.delete("/{sim_id}", status_code=status.HTTP_200_OK)
async def delete_sim(
    sim_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(require_staff)
):
    """Delete a simulation and its uploaded images"""
    sim = db.query(SimulationItem).filter(SimulationItem.id == sim_id).first()

    if not sim:
        raise HTTPException(status_code=404, detail="Simulation not found")
    
    db.delete(sim)
    db.commit()

    # Images are stored on disk per simulation id
    shutil.rmtree(UPLOAD_DIR / str(sim_id), ignore_errors=True)

    return {"message": f"Simulation {sim.name} removed"}
