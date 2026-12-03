from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, Enum
from sqlalchemy.orm import sessionmaker, relationship
from ..constants import RoleEnum
from .database import Base
from .mixins import TimestampMixin

# Users Item Model
class UserItem(TimestampMixin, Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(255), nullable=False, unique=True)
    email = Column(String(255), nullable=False, unique=True)
    password = Column(String(255), nullable=False) # Hashed password
    role = Column(Enum(RoleEnum), default=RoleEnum.student, nullable=False) # I.E admin, student...

    simulations = relationship("SimulationItem", back_populates="user", cascade="all, delete")
    files = relationship("FileItem", back_populates="user", cascade="all, delete")
    cases = relationship("CaseItem", back_populates="user", cascade="all, delete")