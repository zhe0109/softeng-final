from sqlalchemy import Column, Integer, Float, Text, ForeignKey, DateTime, func
from sqlalchemy.orm import relationship
from app.core.db import Base

class Bid(Base):
    __tablename__ = "bids"

    bid_id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.project_id"), nullable=False)
    bidder_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    amount = Column(Float, nullable=False)
    proposal = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # 雙向關聯
    project = relationship("Project", back_populates="bids")
    bidder = relationship("User", back_populates="bids")
