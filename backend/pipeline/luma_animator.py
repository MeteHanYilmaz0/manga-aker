"""
Luma Animator — Gerçek AI Video (Image-to-Video Interpolation)
Luma AI Dream Machine (Ray-2) modelini kullanarak resimler arası morphing sağlar.
"""

import os
import asyncio
import requests
import subprocess
from pathlib import Path
from typing import Callable
import fal_client

def _sync_upload_catbox(file_path: str) -> str:
    """Görseli geçici olarak Catbox.moe'ye yükleyip açık URL alır."""
    url = "https://catbox.moe/user/api.php"
    try:
        with open(file_path, 'rb') as f:
            files = {'fileToUpload': f}
            data = {'reqtype': 'fileupload'}
            response = requests.post(url, data=data, files=files, timeout=30)
            
        if response.status_code == 200:
            return response.text.strip()
        raise Exception(f"Upload hatası: HTTP {response.status_code} - {response.text}")
    except Exception as e:
        raise Exception(f"Görsel public URL'ye dönüştürülemedi: {str(e)}")

async def upload_to_catbox(file_path: str) -> str:
    """Asenkron wrapper for Catbox upload."""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _sync_upload_catbox, file_path)

async def generate_segment(prompt: str, url0: str, url1: str) -> str:
    """Fal.ai'ye job gönderir ve video URL'sini alana kadar bekler."""
    try:
        # Fal.ai client otomatik olarak os.environ.get("FAL_KEY") kullanır
        result = await fal_client.subscribe_async(
            "fal-ai/luma-dream-machine/ray-2/image-to-video",
            arguments={
                "prompt": prompt,
                "image_url": url0,
                "end_image_url": url1,
                "aspect_ratio": "16:9",
            }
        )
        return result["video"]["url"]
    except Exception as e:
        raise Exception(f"Fal.ai üretim hatası: {str(e)}")

def _download_video(url: str, save_path: str):
    """URL'den videoyu indirir."""
    response = requests.get(url, stream=True, timeout=60)
    response.raise_for_status()
    with open(save_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)

async def download_video_async(url: str, save_path: str):
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _download_video, url, save_path)

async def concat_videos(video_paths: list[str], output_path: str):
    """FFmpeg ile MP4'leri sorunsuz uç uca ekler (sıkıştırmadan)."""
    if len(video_paths) == 1:
        Path(video_paths[0]).rename(output_path)
        return

    # FFmpeg concat listesi hazırla
    list_path = Path(video_paths[0]).parent / "concat_list.txt"
    with open(list_path, "w", encoding="utf-8") as f:
        for p in video_paths:
            # Path'i FFmpeg formatına uygun yaz
            abs_p = Path(p).resolve().as_posix()
            f.write(f"file '{abs_p}'\n")
    
    cmd = [
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", str(list_path),
        "-c", "copy",
        output_path
    ]
    
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    list_path.unlink(missing_ok=True)


async def process_luma_animation(
    image_paths: list[str],
    output_path: str,
    temp_dir: str,
    prompt: str = "Cinematic, smooth motion, high quality transition",
    progress_callback: Callable[[int, int, str], None] = None,
) -> str:
    """
    Ana Luma AI akışı:
    1. Resimleri Catbox'a yükle.
    2. Segmentleri Luma'ya gönder (paralel).
    3. MP4'leri indir.
    4. Uç uca ekle.
    """
    if len(image_paths) < 2:
        raise ValueError("Animasyon için en az 2 görsel gereklidir!")
    
    # Not: api_key fal_client tarafından ortam değişkeninden (FAL_KEY) otomatik alınıyor.
    
    def _prog(s, m):
        if progress_callback:
            progress_callback(s, 100, m)
            
    # --- 1. Resimleri public URL yap ---
    _prog(10, "Görseller güvenli buluta yükleniyor (Catbox.moe)...")
    upload_tasks = [upload_to_catbox(p) for p in image_paths]
    public_urls = await asyncio.gather(*upload_tasks)
    
    # --- 2. Luma API Job'larını başlat ---
    _prog(30, "Luma AI'ye animasyon görevleri gönderiliyor...")
    
    # Her ardışık resim çifti için bir görev (Image 1 -> 2, Image 2 -> 3 vb.)
    segment_tasks = []
    for i in range(len(public_urls) - 1):
        task = generate_segment(
            prompt=prompt,
            url0=public_urls[i],
            url1=public_urls[i+1]
        )
        segment_tasks.append(task)
    
    _prog(50, "Yapay zeka animasyonları üretiyor (Bu işlem biraz sürebilir)...")
    video_urls = await asyncio.gather(*segment_tasks)
    
    # --- 3. Videoları indir ---
    _prog(80, "Oluşturulan yüksek kaliteli videolar indiriliyor...")
    download_tasks = []
    local_mp4_paths = []
    
    for i, v_url in enumerate(video_urls):
        save_p = str(Path(temp_dir) / f"segment_{i}.mp4")
        local_mp4_paths.append(save_p)
        download_tasks.append(download_video_async(v_url, save_p))
        
    await asyncio.gather(*download_tasks)
    
    # --- 4. Videoları birleştir ---
    _prog(95, "Sahneler birbirine kusursuzca ekleniyor...")
    await concat_videos(local_mp4_paths, output_path)
    
    _prog(100, "Animasyon tamamlandı!")
    return output_path
