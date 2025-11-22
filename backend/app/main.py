from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from app.routers import auth, projects, bids

# ============================================
# 初始化 FastAPI
# ============================================
app = FastAPI()

# ============================================
# 啟用跨來源請求 (CORS)
# ============================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # 允許所有前端來源（若部署正式站可改成你的網域）
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================
# 掛載上傳檔案靜態目錄
# ============================================
upload_dir = os.path.join(os.getcwd(), "uploads")
if not os.path.exists(upload_dir):
    os.makedirs(upload_dir)

# 讓 http://127.0.0.1:8000/uploads/xxx.pdf 可直接訪問
app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

# ============================================
# 載入各個 Router
# ============================================
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(bids.router)

# ============================================
# 測試首頁（可選）
# ============================================
@app.get("/")
def read_root():
    return {"message": "Pangolin Backend Running Successfully!"}
