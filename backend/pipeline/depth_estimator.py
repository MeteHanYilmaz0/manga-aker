"""
Depth Estimator — Depth Anything V2 kullanarak manga panelinden derinlik haritası çıkarır.
Modeli ilk çalıştırmada HuggingFace'den indirir, sonraki çalıştırmalarda cache kullanır.
"""

import torch
import numpy as np
from PIL import Image
from pathlib import Path
from transformers import pipeline as hf_pipeline

# Singleton model instance (tekrar tekrar yüklememek için)
_depth_pipe = None


def _get_depth_pipeline():
    """Lazy-load depth estimation model."""
    global _depth_pipe
    if _depth_pipe is None:
        print("[DepthEstimator] Model yükleniyor (ilk kez HuggingFace'den indirilecek)...")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _depth_pipe = hf_pipeline(
            task="depth-estimation",
            model="depth-anything/Depth-Anything-V2-Small-hf",
            device=device,
        )
        print(f"[DepthEstimator] Model hazir. Cihaz: {device}")
    return _depth_pipe


def estimate_depth(image_path: str) -> np.ndarray:
    """
    Verilen görüntüden derinlik haritası çıkarır.
    
    Args:
        image_path: Girdi görüntü dosyasının yolu
        
    Returns:
        Normalleştirilmiş derinlik haritası (H x W, float32, 0.0-1.0)
    """
    pipe = _get_depth_pipeline()
    
    # Görüntüyü yükle
    image = Image.open(image_path).convert("RGB")
    original_size = image.size  # (W, H)
    
    # Depth estimation çalıştır
    result = pipe(image)
    depth = result["depth"]
    
    # PIL Image → numpy array
    depth_array = np.array(depth, dtype=np.float32)
    
    # Normalize et: 0.0 (uzak) → 1.0 (yakın)
    d_min, d_max = depth_array.min(), depth_array.max()
    if d_max - d_min > 1e-6:
        depth_norm = (depth_array - d_min) / (d_max - d_min)
    else:
        depth_norm = np.zeros_like(depth_array)
    
    # Orijinal boyuta resize et
    depth_pil = Image.fromarray((depth_norm * 255).astype(np.uint8))
    depth_pil = depth_pil.resize(original_size, Image.BILINEAR)
    depth_final = np.array(depth_pil, dtype=np.float32) / 255.0
    
    return depth_final


def get_layer_masks(depth_map: np.ndarray, num_layers: int = 3) -> list[np.ndarray]:
    """
    Derinlik haritasını N katmana böler (foreground, midground, background).
    
    Returns:
        List of alpha masks, one per layer (0.0-1.0)
    """
    masks = []
    step = 1.0 / num_layers
    for i in range(num_layers):
        low = i * step
        high = (i + 1) * step
        # Yumuşak maske (hard binary yerine)
        mask = np.clip((depth_map - low) / step, 0.0, 1.0)
        mask = mask * np.clip((high - depth_map) / step, 0.0, 1.0)
        masks.append(mask)
    return masks
