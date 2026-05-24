"""
Animate Router — WebSocket üzerinden gerçek zamanlı animasyon üretimi.
"""

import uuid
import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from pipeline.luma_animator import process_luma_animation
from pipeline.video_compositor import get_video_info
import os
from dotenv import load_dotenv

load_dotenv()

router = APIRouter(prefix="/api/animate", tags=["animate"])

UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("outputs")
TEMP_DIR = Path("temp")
OUTPUT_DIR.mkdir(exist_ok=True)
TEMP_DIR.mkdir(exist_ok=True)


class PanelConfig(BaseModel):
    panel_id: str

class AnimateRequest(BaseModel):
    panels: list[PanelConfig]   # sıralı panel listesi
    prompt: str = "Cinematic, smooth motion, high quality transition"
    audio_id: str | None = None  # kullanıcının seçtiği ses dosyası


def _find_panel_path(panel_id: str) -> Path | None:
    matches = list(UPLOAD_DIR.glob(f"{panel_id}.*"))
    return matches[0] if matches else None


def _find_audio_path(audio_id: str) -> Path | None:
    audio_dir = UPLOAD_DIR / "audio"
    matches = list(audio_dir.glob(f"{audio_id}.*"))
    return matches[0] if matches else None


async def _merge_audio(video_path: str, audio_path: str, output_path: str):
    """ffmpeg ile video+ses birleştir."""
    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-i", audio_path,
        "-c:v", "copy",
        "-c:a", "aac",
        "-shortest",   # kısa olan bitince dur
        output_path,
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()


@router.post("/start")
async def start_animation(req: AnimateRequest):
    """
    Animasyon işini kuyruğa ekler, job_id döner.
    (WebSocket ile ilerleme takibi için)
    """
    # Panel dosyalarını doğrula
    for p in req.panels:
        path = _find_panel_path(p.panel_id)
        if path is None:
            raise HTTPException(
                status_code=404,
                detail=f"Panel bulunamadı: {p.panel_id}",
            )
    
    job_id = str(uuid.uuid4())
    return {"job_id": job_id, "panel_count": len(req.panels)}


@router.websocket("/ws/{job_id}")
async def animate_ws(websocket: WebSocket, job_id: str):
    """
    WebSocket bağlantısı — animasyon işlemini çalıştırır,
    gerçek zamanlı ilerleme gönderir.
    
    İstemci ilk mesajı JSON olarak gönderir:
    {
        "panels": [...],
        "fps": 24,
        "transition_duration": 0.5,
        "audio_id": null
    }
    """
    await websocket.accept()
    
    try:
        # İstemciden config al
        raw = await websocket.receive_text()
        req_data = json.loads(raw)
        req = AnimateRequest(**req_data)
        
        async def send_progress(step: int, total: int, message: str):
            pct = int((step / total) * 100)
            await websocket.send_json({
                "type": "progress",
                "step": step,
                "total": total,
                "percent": pct,
                "message": message,
            })
        
        image_paths = []
        for p in req.panels:
            path = _find_panel_path(p.panel_id)
            if path is None:
                await websocket.send_json({
                    "type": "error",
                    "message": f"Panel bulunamadı: {p.panel_id}",
                })
                return
            image_paths.append(str(path))
        
        output_path = str(OUTPUT_DIR / f"{job_id}_raw.mp4")
        temp_dir = str(TEMP_DIR / job_id)
        
        api_key = os.environ.get("FAL_KEY")
        if not api_key or api_key == "buraya_fal_ai_sitesinden_aldigin_sifreyi_yapisitir":
            await websocket.send_json({
                "type": "error",
                "message": "FAL_KEY .env dosyasinda bulunamadi veya gecerli degil!",
            })
            return

        # Async Luma pipeline'ı çalıştır
        result_path = await process_luma_animation(
            image_paths=image_paths,
            output_path=output_path,
            temp_dir=temp_dir,
            prompt=req.prompt,
            progress_callback=lambda s, t, m: asyncio.create_task(
                websocket.send_json({
                    "type": "progress",
                    "step": s,
                    "total": t,
                    "percent": s,
                    "message": m,
                })
            )
        )
        
        # Ses ekle (varsa)
        final_path = result_path
        if req.audio_id:
            audio_path = _find_audio_path(req.audio_id)
            if audio_path:
                await websocket.send_json({
                    "type": "progress",
                    "step": -1,
                    "total": -1,
                    "percent": 90,
                    "message": "Ses ekleniyor...",
                })
                final_path = str(OUTPUT_DIR / f"{job_id}.mp4")
                await _merge_audio(result_path, str(audio_path), final_path)
            else:
                final_path = result_path
        else:
            # Sadece isim değiştir
            final_path_obj = OUTPUT_DIR / f"{job_id}.mp4"
            Path(result_path).rename(final_path_obj)
            final_path = str(final_path_obj)
        
        # Video bilgisi al
        info = get_video_info(final_path)
        
        await websocket.send_json({
            "type": "complete",
            "job_id": job_id,
            "download_url": f"/api/export/{job_id}",
            "video_info": info,
        })
    
    except WebSocketDisconnect:
        print(f"[WS] İstemci bağlantıyı kapattı: {job_id}")
    except Exception as e:
        await websocket.send_json({
            "type": "error",
            "message": str(e),
        })
        raise


@router.get("/options")
async def get_options():
    """Kullanılabilir animasyon ve geçiş seçeneklerini döner."""
    return {
        "motions": [],
        "transitions": [],
    }
