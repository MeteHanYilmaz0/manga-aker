"""
Export Router — Ses yükleme + video indirme endpoint'leri.
"""

import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse

router = APIRouter(prefix="/api/export", tags=["export"])

OUTPUT_DIR = Path("outputs")
UPLOAD_DIR = Path("uploads")
AUDIO_DIR = UPLOAD_DIR / "audio"
OUTPUT_DIR.mkdir(exist_ok=True)
AUDIO_DIR.mkdir(exist_ok=True)

ALLOWED_AUDIO_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".aac"}


@router.get("/{job_id}")
async def download_video(job_id: str):
    """Tamamlanmış animasyon videosunu indir."""
    video_path = OUTPUT_DIR / f"{job_id}.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video bulunamadı")
    
    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename="animation.mp4",
    )


@router.post("/audio")
async def upload_audio(file: UploadFile = File(...)):
    """
    Kullanıcının seçtiği müzik/SFX dosyasını yükler.
    """
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Desteklenmeyen ses formatı: {ext}. Kabul edilenler: {ALLOWED_AUDIO_EXTENSIONS}",
        )
    
    audio_id = str(uuid.uuid4())
    save_path = AUDIO_DIR / f"{audio_id}{ext}"
    
    with open(save_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    
    return JSONResponse({
        "audio_id": audio_id,
        "filename": file.filename,
        "size_bytes": save_path.stat().st_size,
    })


@router.delete("/audio/{audio_id}")
async def delete_audio(audio_id: str):
    """Yüklenen ses dosyasını siler."""
    matches = list(AUDIO_DIR.glob(f"{audio_id}.*"))
    if not matches:
        raise HTTPException(status_code=404, detail="Ses dosyası bulunamadı")
    for f in matches:
        f.unlink()
    return {"deleted": audio_id}
