from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.core.db import SessionLocal
from app.models.bids import Bid
from app.models.project import Project
from app.models.user import User
import datetime

router = APIRouter(prefix="/api/bids", tags=["Bids"])

# =====================================================
# 建立 DB Session
# =====================================================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =====================================================
# Schema
# =====================================================
class BidCreate(BaseModel):
    project_id: int
    price: float
    message: str | None = None
    username: str | None = None

# =====================================================
# 接案人提出投標
# =====================================================
@router.post("/create", summary="接案人提出投標")
def create_bid(payload: BidCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="請先登入")
    if user.role != "freelancer":
        raise HTTPException(status_code=403, detail="只有接案人可投標")

    project = db.query(Project).filter(Project.project_id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="找不到該專案")
    if project.status != "open":
        raise HTTPException(status_code=400, detail="此專案已結標或中標，無法再投標")

    existing = db.query(Bid).filter(
        Bid.project_id == payload.project_id,
        Bid.bidder_id == user.user_id
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="您已對此專案投過標")

    new_bid = Bid(
        project_id=payload.project_id,
        bidder_id=user.user_id,
        amount=payload.price,
        proposal=payload.message,
        created_at=datetime.datetime.now()
    )
    db.add(new_bid)
    db.commit()
    db.refresh(new_bid)
    return {"ok": True, "msg": "投標成功！", "bid_id": new_bid.bid_id}

# =====================================================
# 接案人查看自己的投標（✅ 改進：附帶專案狀態與結案檔案）
# =====================================================
@router.get("/my", summary="接案人查看自己的投標")
def get_my_bids(username: str | None = Query(None), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="請先登入")
    if user.role != "freelancer":
        raise HTTPException(status_code=403, detail="只有接案人可查看自己的投標")

    # ✅ 同步 Project 表：帶出 status、winner_id、submission_file
    bids = (
        db.query(
            Bid,
            Project.status.label("project_status"),
            Project.winner_id,
            Project.submission_file
        )
        .join(Project, Bid.project_id == Project.project_id)
        .filter(Bid.bidder_id == user.user_id)
        .order_by(Bid.bid_id.desc())
        .all()
    )

    result = []
    for b, status, winner_id, submission_file in bids:
        is_winner = (winner_id == user.user_id)
        result.append({
            "bid_id": b.bid_id,
            "project_id": b.project_id,
            "price": b.amount,
            "message": b.proposal,
            "status": status,  # ✅ 回傳專案真實狀態
            "is_winner": is_winner,
            "submission_file": submission_file  # ✅ 加入這行
        })
    return result

# =====================================================
# 雇主查看某專案的所有投標
# =====================================================
@router.get("/project/{project_id}", summary="雇主查看某專案的所有投標")
def get_project_bids(project_id: int, db: Session = Depends(get_db)):
    bids = db.query(Bid).filter(Bid.project_id == project_id).order_by(Bid.bid_id.desc()).all()
    return [
        {
            "bid_id": b.bid_id,
            "project_id": b.project_id,
            "freelancer_id": b.bidder_id,
            "price": b.amount,
            "message": b.proposal
        }
        for b in bids
    ]

# =====================================================
# 查詢所有投標（除錯用）
# =====================================================
@router.get("/all", summary="查詢所有投標")
def get_all_bids(db: Session = Depends(get_db)):
    bids = db.query(Bid).order_by(Bid.bid_id.desc()).all()
    return [
        {
            "bid_id": b.bid_id,
            "project_id": b.project_id,
            "freelancer_id": b.bidder_id,
            "price": b.amount,
            "message": b.proposal
        }
        for b in bids
    ]
