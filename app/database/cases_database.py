from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, Text, Boolean, JSON
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import sessionmaker, relationship
from .database import Base
from .mixins import TimestampMixin

# Cases Item Model
class CaseItem(TimestampMixin, Base):
    __tablename__ = "cases"
 
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    case_name = Column(String(255), nullable=False)
    patient_name = Column(String(255), nullable=False)
    patient_id = Column(String(255), nullable=False)
    base_values = Column(MutableDict.as_mutable(JSON), nullable=False, default=dict)
    # Medical Diagnosis
    base_problem = Column(Text, nullable=False)
    learning_goals = Column(Text, nullable=False)
    # Current Status / Anamnesis
    start_point = Column(Text, nullable=False)
    # Added newly
    ai_summary = Column(Text, nullable=False)
    medication_list = Column(Text, nullable=False)
    lab_samples = Column(Text, nullable=False)

    simulations = relationship("SimulationItem", back_populates="case", passive_deletes="all")  # Leave it to the DB to block deleting a case in use
    user = relationship('UserItem', back_populates="cases") 