from fastapi import FastAPI, HTTPException, Depends, APIRouter, status, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ..database.database import SessionLocal
from ..database.users_database import UserItem
from ..security.verify import verify_jwt_token  # Import the verify_jwt_token function
from ..security.create_token import create_access_token
from passlib.context import CryptContext
from ..constants import RoleEnum
from ..security.roles import require_staff
from typing import Optional

# Split the endpoints into public and private, eg you have to be able to login and register without authorization
public_router = APIRouter(
    prefix="/users",
    tags=["users-public"],
    responses={404: {"description": "Not found"}},
)

# Add a token verification to verify that user is allowed to a thing
protected_router = APIRouter(
    prefix="/users",
    tags=["users"],
    dependencies=[Depends(verify_jwt_token)],
    responses={404: {"description": "Not found"}},
)

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Users root endpoint
@public_router.get("/")
async def root():
    """Root endpoint"""
    return {'message': "Users root path!"}

# For being able to send params in the body, not as URL params
class UserCreate(BaseModel):
    username: str = Field(..., example="your_name")
    email: EmailStr = Field(..., example="your_email")
    password: str = Field(..., example="something_clever")

# Register new users endpoint
@public_router.post("/", status_code=status.HTTP_201_CREATED)
async def register_user(user: UserCreate, db: Session = Depends(get_db)):
    """
    Register a user within the service. New users are always students,
    a teacher or admin can change the role afterwards (PATCH /users/{user_id}/role).
    """
    # Check if email already exists
    existing_user = db.query(UserItem).filter(UserItem.email == user.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    # Check if username already exists
    existing_username = db.query(UserItem).filter(UserItem.username == user.username).first()
    if existing_username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already taken"
        )

    # Hash password before saving
    hashed_pw = pwd_context.hash(user.password)

    new_user = UserItem(
        username=user.username,
        email=user.email,
        password=hashed_pw,
        role=RoleEnum.student
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {"id": new_user.id, "username": new_user.username, "email": new_user.email, "role": new_user.role}

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

class UserLogin(BaseModel):
    email: str
    password: str

# Login user
@public_router.post("/login")
async def login(new_user: UserLogin, db: Session = Depends(get_db)):
    """Login user, returns a jwttoken"""

    user = db.query(UserItem).filter(UserItem.email == new_user.email).first()
    if not user or not verify_password(new_user.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(
        data={
            "sub": str(user.id), 
            "username": user.username,
            "email":user.email,
            "role": user.role
            }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": 7200,
        "user": {"name": user.username, "email": user.email, "role": user.role }
    }

# Get user information
@protected_router.get("/me", status_code=status.HTTP_200_OK)
async def get_user_data(db: Session = Depends(get_db), payload: dict = Depends(verify_jwt_token)):
    """Get the logged in users information"""

    user_id = int(payload.get('sub'))
    user = db.query(UserItem).filter(UserItem.id == user_id).first()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role
    }

class UserUpdate(BaseModel):
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = None

# Update users things
@protected_router.patch("/", status_code=status.HTTP_200_OK)
async def update_current_user(
    updates: UserUpdate, 
    db: Session = Depends(get_db), 
    payload: dict = Depends(verify_jwt_token)
):
    """Update the currently 'logged' in user based on the jwt token. Send the modified parameters in the body eg. if only username, then only send it"""
    user_id = int(payload.get('sub'))
    user = db.query(UserItem).filter(UserItem.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    if updates.email and db.query(UserItem).filter(UserItem.email == updates.email, UserItem.id != user_id).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    if updates.username and db.query(UserItem).filter(UserItem.username == updates.username, UserItem.id != user_id).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")

    if updates.password:
        updates.password = pwd_context.hash(updates.password)

    for key, value in updates.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    
    db.commit()
    db.refresh(user)
    
    return {
        "message": f"User {user.username} updated successfully",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        }
    }


# Delete user
@protected_router.delete("/", status_code=status.HTTP_200_OK)
async def delete_user(db: Session = Depends(get_db), payload: dict = Depends(verify_jwt_token)):
    """
    Delete a user based on the valid jwt token that is active when request is made. Removes the possibility of someone deleting other users.
    Returns: 
        A message confirming the deletion.
    """
    user_id = int(payload.get("sub"))
    user = db.query(UserItem).filter(UserItem.id == user_id).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User doesn't exist"
        )
    
    db.delete(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User has cases that other users' simulations still use, delete those simulations first"
        )

    return {'message': f'User: {user_id} removed'}

class RoleUpdate(BaseModel):
    role: RoleEnum = Field(..., example="teacher")

# Change another user's role, teachers and admins only
@protected_router.patch("/{user_id}/role", status_code=status.HTTP_200_OK)
async def update_user_role(
    user_id: int,
    data: RoleUpdate,
    db: Session = Depends(get_db),
    _: dict = Depends(require_staff)
):
    """Set a user's role (student, teacher or admin). Only teachers and admins can do this."""
    user = db.query(UserItem).filter(UserItem.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.role = data.role
    db.commit()

    return {"id": user.id, "username": user.username, "email": user.email, "role": user.role}

# Get all users
@protected_router.get("/all", status_code=status.HTTP_200_OK)
async def get_all_users(db: Session = Depends(get_db), _: dict = Depends(require_staff)):
    """List all users. Teachers and admins only."""
    users = db.query(UserItem).all()

    if not users:
        return {'message': 'No users'}
    
    user_response = []
    for user in users:
        user_response.append({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role
        })
    
    return user_response
