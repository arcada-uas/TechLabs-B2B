from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint
from .database import Base
from .mixins import TimestampMixin

# Students who have joined a simulation with its passphrase
class SimulationParticipant(TimestampMixin, Base):
    __tablename__ = "simulation_participants"
    __table_args__ = (UniqueConstraint("simulation_id", "user_id", name="uq_participant"),)

    id = Column(Integer, primary_key=True, index=True)
    simulation_id = Column(Integer, ForeignKey("simulations.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
