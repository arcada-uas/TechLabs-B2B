from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..constants import RoleEnum
from ..database.database import SessionLocal
from ..database.users_database import UserItem
from ..database.simulation_database import SimulationItem
from ..database.participants_database import SimulationParticipant
from .verify import verify_jwt_token

# Teachers and admins have the same rights
STAFF_ROLES = {RoleEnum.teacher, RoleEnum.admin}


def get_role(db: Session, user_id) -> RoleEnum | None:
    """
    The user's role from the database (not the token),
    so role changes apply without a new login.
    """
    user = db.get(UserItem, int(user_id))
    return user.role if user else None


def is_staff(db: Session, user_id) -> bool:
    return get_role(db, user_id) in STAFF_ROLES


def require_staff(payload: dict = Depends(verify_jwt_token)) -> dict:
    """Dependency: allow only teachers and admins."""
    db = SessionLocal()
    try:
        allowed = is_staff(db, payload["sub"])
    finally:
        db.close()

    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only teachers and admins can do this")
    return payload


def has_joined(db: Session, user_id, sim_id: int) -> bool:
    """Staff can open every simulation, students only the ones they joined with the passphrase."""
    if is_staff(db, user_id):
        return True
    return db.query(SimulationParticipant).filter(
        SimulationParticipant.simulation_id == sim_id,
        SimulationParticipant.user_id == int(user_id),
    ).first() is not None


def get_accessible_sim(db: Session, user_id, sim_id: int) -> SimulationItem:
    """Return the simulation, 404 if it doesn't exist, 403 if the user hasn't joined it."""
    sim = db.get(SimulationItem, sim_id)
    if not sim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Simulation not found")
    if not has_joined(db, user_id, sim_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Join the simulation with its passphrase first")
    return sim
