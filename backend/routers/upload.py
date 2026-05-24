"""
Upload Router — Manga paneli yükleme endpoint'leri.
"""

import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/upload", tags=["upload"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


@router.post("/panel")
async def upload_panel(file: UploadFile = File(...)):
    """Tek bir manga paneli yükler."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Desteklenmeyen format: {ext}. Kabul edilenler: {ALLOWED_EXTENSIONS}",
        )
    
    panel_id = str(uuid.uuid4())
    save_path = UPLOAD_DIR / f"{panel_id}{ext}"
    
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    return JSONResponse({
        "panel_id": panel_id,
        "filename": file.filename,
        "path": str(save_path),
        "size_bytes": save_path.stat().st_size,
    })


@router.delete("/panel/{panel_id}")
async def delete_panel(panel_id: str):
    """Yüklenen paneli siler."""
    # panel_id ile eşleşen dosyayı bul
    matches = list(UPLOAD_DIR.glob(f"{panel_id}.*"))
    if not matches:
        raise HTTPException(status_code=404, detail="Panel bulunamadı")
    
    for f in matches:
        f.unlink()
    
    return {"deleted": panel_id}
