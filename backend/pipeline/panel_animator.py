"""
Panel Animator — Her manga paneline Ken Burns / Parallax animasyonu uygular.
Depth haritasını kullanarak 2.5D parallax efekti yaratır.
"""

import cv2
import numpy as np
from PIL import Image
from pathlib import Path
from typing import Literal
from .depth_estimator import estimate_depth

CameraMotion = Literal[
    "zoom_in", "zoom_out", "pan_left", "pan_right",
    "pan_up", "pan_down", "parallax", "cinematic_zoom_in",
    "ken_burns_tl_br",  # top-left to bottom-right
    "ken_burns_br_tl",  # bottom-right to top-left
]


def _ease_in_out(t: float) -> float:
    """Cubic ease-in-out interpolasyon."""
    return t * t * (3 - 2 * t)


def _warp_with_depth(
    image: np.ndarray,
    depth_map: np.ndarray,
    shift_x: float,
    shift_y: float,
    depth_scale: float = 30.0,
) -> np.ndarray:
    """
    Derinlik haritasına göre görüntü piksellerini kaydır (parallax efekti).
    
    Args:
        image: BGR görüntü (H x W x 3)
        depth_map: Normalleştirilmiş derinlik (H x W, 0-1, yakın=1)
        shift_x: X ekseni temel kayma miktarı (piksel)
        shift_y: Y ekseni temel kayma miktarı (piksel)
        depth_scale: Derinlik farkı çarpanı
    
    Returns:
        Warped görüntü
    """
    h, w = image.shape[:2]
    
    # Her piksel için flow map hesapla
    flow_x = (depth_map * shift_x * depth_scale).astype(np.float32)
    flow_y = (depth_map * shift_y * depth_scale).astype(np.float32)
    
    # Remap koordinatları
    grid_x, grid_y = np.meshgrid(np.arange(w, dtype=np.float32),
                                   np.arange(h, dtype=np.float32))
    map_x = grid_x - flow_x
    map_y = grid_y - flow_y
    
    # Sınırları kısıtla
    map_x = np.clip(map_x, 0, w - 1)
    map_y = np.clip(map_y, 0, h - 1)
    
    warped = cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE)
    return warped


def animate_panel(
    image_path: str,
    output_path: str,
    motion: CameraMotion = "zoom_in",
    duration_sec: float = 3.0,
    fps: int = 24,
    use_parallax: bool = True,
) -> str:
    """
    Tek bir manga paneline animasyon uygular ve MP4 olarak kaydeder.
    
    Args:
        image_path: Girdi panel yolu
        output_path: Çıktı video yolu (.mp4)
        motion: Kamera hareketi tipi
        duration_sec: Klip süresi (saniye)
        fps: Frame hızı
        use_parallax: Depth-based parallax kullan
    
    Returns:
        Oluşturulan video dosyasının yolu
    """
    # Goruntuyu yukle ve cozunurlugu sinirla (RAM kasmamasi icin)
    img_pil = Image.open(image_path).convert("RGB")
    img_np = np.array(img_pil)
    img_bgr = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
    
    # Maksimum boyut siniri: 1280 piksel (1080p civari)
    h, w = img_bgr.shape[:2]
    max_dim = 1280
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        new_w, new_h = int(w * scale), int(h * scale)
        img_bgr = cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
        h, w = img_bgr.shape[:2]
    
    # Depth haritası çıkar
    depth_map = None
    if use_parallax:
        try:
            depth_map = estimate_depth(image_path)
            # BGR görüntüyle aynı boyuta getir
            if depth_map.shape[:2] != (h, w):
                depth_map = cv2.resize(depth_map, (w, h), interpolation=cv2.INTER_LINEAR)
        except Exception as e:
            print(f"[Animator] Depth estimation başarısız, parallax devre dışı: {e}")
            depth_map = None
    
    # Video writer kur
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(output_path, fourcc, fps, (w, h))
    
    total_frames = int(duration_sec * fps)
    
    for frame_idx in range(total_frames):
        t = frame_idx / max(total_frames - 1, 1)  # 0.0 → 1.0
        t_ease = _ease_in_out(t)
        
        frame = _apply_motion(
            img_bgr, depth_map, motion, t_ease, w, h
        )
        out.write(frame)
    
    out.release()
    return output_path


def _apply_motion(
    img_bgr: np.ndarray,
    depth_map,
    motion: str,
    t: float,
    w: int,
    h: int,
) -> np.ndarray:
    """Belirli bir t anında (0-1) frame üret."""
    
    if motion == "zoom_in":
        # 1.0x → 1.25x zoom
        scale = 1.0 + 0.25 * t
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(img_bgr, (new_w, new_h))
        x1 = (new_w - w) // 2
        y1 = (new_h - h) // 2
        frame = resized[y1:y1+h, x1:x1+w]
    
    elif motion == "zoom_out":
        # 1.25x → 1.0x zoom
        scale = 1.25 - 0.25 * t
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(img_bgr, (new_w, new_h))
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        x1 = (w - new_w) // 2
        y1 = (h - new_h) // 2
        x1 = max(0, x1)
        y1 = max(0, y1)
        paste_w = min(new_w, w - x1)
        paste_h = min(new_h, h - y1)
        canvas[y1:y1+paste_h, x1:x1+paste_w] = resized[:paste_h, :paste_w]
        frame = canvas
    
    elif motion == "pan_left":
        # Sağdan sola pan
        max_shift = int(w * 0.15)
        shift = int(max_shift * t)
        M = np.float32([[1, 0, -shift], [0, 1, 0]])
        frame = cv2.warpAffine(img_bgr, M, (w, h),
                                borderMode=cv2.BORDER_REPLICATE)
    
    elif motion == "pan_right":
        max_shift = int(w * 0.15)
        shift = int(max_shift * t)
        M = np.float32([[1, 0, shift], [0, 1, 0]])
        frame = cv2.warpAffine(img_bgr, M, (w, h),
                                borderMode=cv2.BORDER_REPLICATE)
    
    elif motion == "pan_up":
        max_shift = int(h * 0.15)
        shift = int(max_shift * t)
        M = np.float32([[1, 0, 0], [0, 1, -shift]])
        frame = cv2.warpAffine(img_bgr, M, (w, h),
                                borderMode=cv2.BORDER_REPLICATE)
    
    elif motion == "pan_down":
        max_shift = int(h * 0.15)
        shift = int(max_shift * t)
        M = np.float32([[1, 0, 0], [0, 1, shift]])
        frame = cv2.warpAffine(img_bgr, M, (w, h),
                                borderMode=cv2.BORDER_REPLICATE)
    
    elif motion == "parallax" and depth_map is not None:
        # 2.5D parallax: derinliğe göre diferansiyel kayma
        shift_x = (t - 0.5) * 20.0
        shift_y = (t - 0.5) * 5.0
        frame = _warp_with_depth(img_bgr, depth_map, shift_x, shift_y)
    
    elif motion == "cinematic_zoom_in":
        # Zoom + hafif pan (sinematik his)
        scale = 1.0 + 0.2 * t
        pan_x = int(w * 0.05 * t)
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(img_bgr, (new_w, new_h))
        x1 = (new_w - w) // 2 + pan_x
        y1 = (new_h - h) // 2
        x1 = np.clip(x1, 0, new_w - w)
        y1 = np.clip(y1, 0, new_h - h)
        frame = resized[y1:y1+h, x1:x1+w]
    
    elif motion == "ken_burns_tl_br":
        # Sol üstten sağ alta doğru zoom + pan
        scale = 1.0 + 0.2 * t
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(img_bgr, (new_w, new_h))
        extra_w = new_w - w
        extra_h = new_h - h
        x1 = int(extra_w * t)
        y1 = int(extra_h * t)
        frame = resized[y1:y1+h, x1:x1+w]
    
    elif motion == "ken_burns_br_tl":
        # Sağ alttan sol üste doğru zoom + pan
        scale = 1.0 + 0.2 * t
        new_w, new_h = int(w * scale), int(h * scale)
        resized = cv2.resize(img_bgr, (new_w, new_h))
        extra_w = new_w - w
        extra_h = new_h - h
        x1 = int(extra_w * (1 - t))
        y1 = int(extra_h * (1 - t))
        frame = resized[y1:y1+h, x1:x1+w]
    
    else:
        # Fallback: statik frame
        frame = img_bgr.copy()
    
    return frame


# Animasyon tiplerine ait insan okunabilir açıklamalar
MOTION_LABELS = {
    "zoom_in": "Yakınlaş (Zoom In)",
    "zoom_out": "Uzaklaş (Zoom Out)",
    "pan_left": "Sola Kay",
    "pan_right": "Sağa Kay",
    "pan_up": "Yukarı Kay",
    "pan_down": "Aşağı Kay",
    "parallax": "2.5D Parallax",
    "cinematic_zoom_in": "Sinematik Zoom",
    "ken_burns_tl_br": "Ken Burns (Sol-Üst → Sağ-Alt)",
    "ken_burns_br_tl": "Ken Burns (Sağ-Alt → Sol-Üst)",
}
