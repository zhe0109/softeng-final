from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from pydantic import BaseModel
from app.core.db import SessionLocal
from app.models.user import User

router = APIRouter(prefix="/api/auth", tags=["Auth"])

# =====================================================
# 密碼雜湊設定
# =====================================================
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str):
    # bcrypt 最多支援 72 bytes，避免報錯
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        password = password_bytes[:72].decode("utf-8", errors="ignore")
    return pwd_context.hash(password)

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =====================================================
# 模擬 Session 登入狀態
# =====================================================
current_logged_in_user = None  # 全域變數暫存目前登入的使用者

# =====================================================
# Schemas
# =====================================================
class UserRegister(BaseModel):
    username: str
    password: str
    role: str  # "employer" or "freelancer"

class UserLogin(BaseModel):
    username: str
    password: str

# =====================================================
# API 路由
# =====================================================
@router.post("/register", summary="註冊新帳號")
def register_user(payload: UserRegister, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username).first()
    if user:
        raise HTTPException(status_code=400, detail="此帳號已被註冊")

    new_user = User(
        username=payload.username,
        password_hash=get_password_hash(payload.password),
        role=payload.role
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return {
        "ok": True,
        "msg": "註冊成功",
        "user_id": new_user.user_id,
        "username": new_user.username,
        "user_role": new_user.role
    }

# =====================================================
# 登入
# =====================================================
@router.post("/login", summary="使用者登入")
def login(payload: UserLogin, db: Session = Depends(get_db)):
    global current_logged_in_user
    user = db.query(User).filter(User.username == payload.username).first()
    if not user:
        raise HTTPException(status_code=404, detail="帳號不存在")
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="密碼錯誤")

    current_logged_in_user = user
    return {
        "ok": True,
        "msg": f"{user.username} 登入成功",
        "user_id": user.user_id,      # ✅ 新增 user_id
        "user_role": user.role,       # ✅ 明確傳回角色
        "username": user.username     # ✅ 讓前端直接存入 localStorage
    }

# =====================================================
# 登出
# =====================================================
@router.post("/logout", summary="使用者登出")
def logout():
    global current_logged_in_user
    if current_logged_in_user is None:
        raise HTTPException(status_code=400, detail="目前沒有使用者登入")

    username = current_logged_in_user.username
    current_logged_in_user = None
    return {"ok": True, "msg": f"{username} 已登出成功"}

# =====================================================
# 檢查登入狀態
# =====================================================
@router.get("/status", summary="檢查目前登入狀態")
def check_login_status():
    global current_logged_in_user
    if current_logged_in_user:
        return {
            "logged_in": True,
            "username": current_logged_in_user.username,
            "role": current_logged_in_user.role,
            "user_id": current_logged_in_user.user_id
        }
    else:
        return {"logged_in": False, "msg": "目前沒有使用者登入"}
