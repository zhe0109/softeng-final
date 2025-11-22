from sqlalchemy import Column, Integer, String, DateTime, func
from sqlalchemy.orm import relationship
from app.core.db import Base
from app.models.project import Project  # ✅ 加這行以便引用 Project

class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String(20), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # ✅ 指定明確的外鍵，避免 AmbiguousForeignKeysError
    projects = relationship(
        "Project",
        back_populates="employer",
        foreign_keys="[Project.employer_id]"
    )

    bids = relationship("Bid", back_populates="bidder")
