from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.core.db import SessionLocal
from app.models.project import Project
from app.models.bids import Bid
from app.models.user import User
from app.routers.auth import current_logged_in_user
import os, datetime, aiofiles
from reportlab.pdfgen import canvas  # ✅ 新增

router = APIRouter(prefix="/api/projects", tags=["Projects"])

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
# Schema 定義
# =====================================================
class ProjectCreate(BaseModel):
    title: str
    description: str
    username: str | None = None

class ProjectUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    username: str | None = None

# =====================================================
# 共用：取得使用者（支援登入狀態 or username）
# =====================================================
def get_current_user(db: Session, username: str | None):
    user = current_logged_in_user if current_logged_in_user else None
    if not user and username:
        user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="請先登入")
    return user

# =====================================================
# 雇主建立新專案
# =====================================================
@router.post("/create", summary="雇主建立新專案")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    user = get_current_user(db, payload.username)
    if user.role != "employer":
        raise HTTPException(status_code=403, detail="只有雇主可建立專案")

    project = Project(
        title=payload.title,
        description=payload.description,
        employer_id=user.user_id,
        status="open"
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return {"ok": True, "msg": f"專案『{payload.title}』建立成功", "project_id": project.project_id}

# =====================================================
# 雇主修改專案內容
# =====================================================
@router.put("/update/{project_id}", summary="雇主修改專案內容")
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(status_code=401, detail="請先登入")
    if user.role != "employer":
        raise HTTPException(status_code=403, detail="只有雇主可修改專案")

    project = db.query(Project).filter(Project.project_id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="找不到專案")

    if project.status != "open":
        raise HTTPException(status_code=400, detail="此專案已結標或中標，無法修改")

    if payload.title:
        project.title = payload.title
    if payload.description:
        project.description = payload.description

    db.commit()
    db.refresh(project)
    return {"ok": True, "msg": f"專案 #{project_id} 已更新成功"}

# =====================================================
# 接案人可見的可投標專案
# =====================================================
@router.get("/available", summary="接案人查看可投標專案")
def get_available_projects(db: Session = Depends(get_db)):
    return db.query(Project).filter(Project.status == "open").order_by(Project.project_id.desc()).all()

# =====================================================
# 雇主選擇中標投標
# =====================================================
@router.put("/award/{project_id}", summary="雇主選擇中標投標")
def award_project(project_id: int, bid_id: int, username: str | None = Query(None), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="請先登入")
    if user.role != "employer":
        raise HTTPException(status_code=403, detail="只有雇主可選擇中標")

    project = db.query(Project).filter(
        Project.project_id == project_id,
        Project.employer_id == user.user_id
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="找不到該專案，或您沒有權限操作此專案")

    if project.status in ["awarded", "completed", "rejected", "submitted"]:
        raise HTTPException(status_code=400, detail="此專案已結標或已中標，無法再次操作")

    bid = db.query(Bid).filter(Bid.bid_id == bid_id).first()
    if not bid:
        raise HTTPException(status_code=404, detail="找不到該投標")

    project.status = "awarded"
    project.winner_id = bid.bidder_id
    db.commit()
    db.refresh(project)
    return {"ok": True, "msg": f"✅ 專案 #{project_id} 已指定中標投標 #{bid_id}", "winner_id": project.winner_id}

# =====================================================
# 接案人上傳結案檔案（修正版）
# =====================================================
UPLOAD_DIR = os.path.join(os.getcwd(), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/submit/{project_id}", summary="接案人上傳結案檔案")
async def submit_project_file(
    project_id: int,
    username: str | None = Query(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    user = get_current_user(db, username)
    if user.role != "freelancer":
        raise HTTPException(status_code=403, detail="只有接案人可以上傳結案檔案")

    project = db.query(Project).filter(Project.project_id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="找不到此專案")
    if project.winner_id != user.user_id:
        raise HTTPException(status_code=403, detail="您不是此專案的中標者")

    safe_filename = file.filename.replace(" ", "_")
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    async with aiofiles.open(file_path, "wb") as f:
        content = await file.read()
        await f.write(content)

    project.submission_file = safe_filename
    project.status = "submitted"
    db.commit()
    db.refresh(project)
    return {"ok": True, "msg": f"檔案 {safe_filename} 上傳成功", "file_path": f"/uploads/{safe_filename}"}

# =====================================================
# 雇主審核結案（接受/退件）＋自動生成 PDF 報告
# =====================================================
@router.put("/close/{project_id}", summary="雇主審核結案（接受/退件）")
def close_project(project_id: int, status: str, username: str | None = Query(None), db: Session = Depends(get_db)):
    user = get_current_user(db, username)
    if user.role != "employer":
        raise HTTPException(status_code=403, detail="只有雇主可審核結案")

    project = db.query(Project).filter(Project.project_id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="找不到專案")

    if status == "accepted":
        project.status = "completed"
        project.completed_at = datetime.datetime.now()

        # ✅ 若沒有上傳結案檔案，自動產生 PDF 報告
        if not project.submission_file:
            pdf_name = f"project_{project.project_id}_summary.pdf"
            pdf_path = os.path.join(UPLOAD_DIR, pdf_name)

            c = canvas.Canvas(pdf_path)
            c.setFont("Helvetica", 14)
            c.drawString(100, 780, "📄 Pangolin 專案結案報告")
            c.drawString(100, 750, f"專案ID: {project.project_id}")
            c.drawString(100, 720, f"專案名稱: {project.title}")
            c.drawString(100, 690, f"雇主ID: {project.employer_id}")
            c.drawString(100, 660, f"中標接案人ID: {project.winner_id or '無'}")
            c.drawString(100, 630, f"結案時間: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            c.drawString(100, 600, "狀態: 結案完成（自動生成報告）")
            c.showPage()
            c.save()

            project.submission_file = pdf_name

    elif status == "rejected":
        project.status = "rejected"
    else:
        raise HTTPException(status_code=400, detail="status 必須是 accepted 或 rejected")

    db.commit()
    db.refresh(project)
    return {"ok": True, "msg": f"專案 #{project_id} 已更新為 {project.status}"}

# =====================================================
# 雇主查看自己的專案
# =====================================================
@router.get("/mine", summary="雇主查看自己的專案")
def get_my_projects(username: str | None = Query(None), db: Session = Depends(get_db)):
    user = get_current_user(db, username)
    projects = db.query(Project).filter(Project.employer_id == user.user_id).order_by(Project.project_id.desc()).all()
    result = []
    for p in projects:
        result.append({
            "project_id": p.project_id,
            "title": p.title,
            "description": p.description,
            "status": p.status,
            "winner_id": p.winner_id,
            "submission_file": p.submission_file
        })
    return result

# =====================================================
# 接案人查看歷史專案
# =====================================================
@router.get("/myhistory", summary="接案人查看歷史專案")
def freelancer_history(username: str | None = Query(None), db: Session = Depends(get_db)):
    user = get_current_user(db, username)
    return db.query(Project).filter(
        Project.winner_id == user.user_id,
        Project.status.in_(["completed", "rejected"])
    ).order_by(Project.project_id.desc()).all()

# =====================================================
# 🔽 強制下載結案檔案
# =====================================================
@router.get("/download/{filename}", summary="強制下載結案檔案")
def download_file(filename: str):
    file_path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="找不到檔案")
    return FileResponse(path=file_path, filename=filename, media_type="application/octet-stream")
