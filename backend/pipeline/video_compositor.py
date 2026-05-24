"""
Video Compositor — Panel kliplerini geçişlerle birleştirip final video üretir.
"""

import cv2
import numpy as np
import gc
from pathlib import Path
from typing import Callable

from .panel_animator import animate_panel, CameraMotion
from .transition_engine import (
    apply_transitions_to_clips,
    TransitionType,
)


def _load_video_frames(video_path: str) -> list[np.ndarray]:
    """Video dosyasından tüm frame'leri yükler."""
    frames = []
    cap = cv2.VideoCapture(video_path)
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frames.append(frame)
    cap.release()
    return frames


def _normalize_frame_size(frames: list[np.ndarray], target_w: int, target_h: int) -> list[np.ndarray]:
    """Tüm frame'leri aynı boyuta getirir."""
    result = []
    for f in frames:
        if f.shape[:2] != (target_h, target_w):
            f = cv2.resize(f, (target_w, target_h))
        result.append(f)
    return result


def compose_video(
    panel_configs: list[dict],
    output_path: str,
    temp_dir: str,
    fps: int = 24,
    transition_duration_sec: float = 0.5,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> str:
    """
    Tüm panelleri animasyona çevirip tek video haline getirir.
    
    Args:
        panel_configs: Her panel için config listesi:
            [
              {
                "image_path": "...",
                "motion": "zoom_in",
                "duration": 3.0,
                "use_parallax": True,
              },
              ...
            ]
        output_path: Final video çıktı yolu
        temp_dir: Geçici klip dosyaları için dizin
        fps: Frame hızı
        transition_duration_sec: Geçiş süresi (saniye)
        progress_callback: İlerleme bildirimi (step, total, message)
    
    Returns:
        Oluşturulan final video yolu
    """
    total_steps = len(panel_configs) + 2  # Her panel + geçiş + encode
    step = 0
    
    def _progress(msg: str):
        nonlocal step
        step += 1
        if progress_callback:
            progress_callback(step, total_steps, msg)
        print(f"[Compositor] [{step}/{total_steps}] {msg}")
    
    Path(temp_dir).mkdir(parents=True, exist_ok=True)
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    # --- Adım 1: Her paneli animasyona çevir ---
    clip_paths = []
    for i, cfg in enumerate(panel_configs):
        _progress(f"Panel {i+1}/{len(panel_configs)} animasyona çevriliyor...")
        
        clip_path = str(Path(temp_dir) / f"clip_{i:02d}.mp4")
        animate_panel(
            image_path=cfg["image_path"],
            output_path=clip_path,
            motion=cfg.get("motion", "zoom_in"),
            duration_sec=cfg.get("duration", 3.0),
            fps=fps,
            use_parallax=cfg.get("use_parallax", True),
        )
        clip_paths.append(clip_path)
    
    # --- Adım 2: Frame'leri yükle ve boyutları normalize et ---
    _progress("Klip frame'leri yükleniyor...")
    all_clips: list[list[np.ndarray]] = []
    
    for cp in clip_paths:
        frames = _load_video_frames(cp)
        all_clips.append(frames)
    
    # Referans boyut: ilk klibin boyutu
    if not all_clips or not all_clips[0]:
        raise ValueError("Hiç frame üretilemedi!")
    
    ref_h, ref_w = all_clips[0][0].shape[:2]
    normalized_clips = [
        _normalize_frame_size(clip, ref_w, ref_h)
        for clip in all_clips
    ]
    
    # --- Adım 3: Geçişleri uygula ve birleştir ---
    _progress("Geçişler uygulanıyor ve video birleştiriliyor...")
    
    transitions: list[TransitionType] = []
    for cfg in panel_configs[1:]:
        transitions.append(cfg.get("transition", "fade"))
    
    final_frames = apply_transitions_to_clips(
        normalized_clips,
        transitions,
        fps=fps,
        transition_duration_sec=transition_duration_sec,
    )
    
    if not final_frames:
        raise ValueError("Final frame listesi boş!")
    
    # --- Adım 4: Video yaz ---
    _progress("Video encode ediliyor...")
    
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(output_path, fourcc, fps, (ref_w, ref_h))
    
    for frame in final_frames:
        out.write(frame)
    out.release()
    
    # RAM'i temizle
    all_clips.clear()
    final_frames.clear()
    gc.collect()
    
    print(f"[Compositor] DONE: Final video hazir: {output_path}")
    return output_path


def get_video_info(video_path: str) -> dict:
    """Video metadata döndürür."""
    cap = cv2.VideoCapture(video_path)
    info = {
        "fps": cap.get(cv2.CAP_PROP_FPS),
        "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
        "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
        "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        "duration_sec": 0,
    }
    if info["fps"] > 0:
        info["duration_sec"] = round(info["frame_count"] / info["fps"], 2)
    cap.release()
    return info
