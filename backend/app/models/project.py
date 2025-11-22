from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.db import Base

class Project(Base):
    __tablename__ = "projects"

    project_id = Column(Integer, primary_key=True, index=True)
    title = Column(String(100), nullable=False)
    description = Column(String(500), nullable=False)
    status = Column(String(50), default="open")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    employer_id = Column(Integer, ForeignKey("users.user_id"))
    winner_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)

    # ✅ 新增：接案人上傳的結案檔案名稱
    submission_file = Column(String(255), nullable=True)

    employer = relationship("User", foreign_keys=[employer_id], backref="posted_projects")
    winner = relationship("User", foreign_keys=[winner_id], backref="awarded_projects")

    bids = relationship("Bid", back_populates="project")

    def __repr__(self):
        return f"<Project(id={self.project_id}, title={self.title}, status={self.status})>"
