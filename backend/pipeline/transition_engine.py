"""
Transition Engine — Panel klipleri arasına geçiş efektleri uygular.
"""

import cv2
import numpy as np
from typing import Literal

TransitionType = Literal[
    "fade", "fade_black", "crossfade",
    "swipe_left", "swipe_right",
    "iris_out", "zoom_blur",
    "cut",
]


def _ease_in_out(t: float) -> float:
    return t * t * (3 - 2 * t)


def create_transition(
    clip_a_frames: list[np.ndarray],
    clip_b_frames: list[np.ndarray],
    transition: TransitionType = "fade",
    duration_frames: int = 12,  # ~0.5 saniye @ 24fps
) -> list[np.ndarray]:
    """
    İki klip arasına geçiş efekti ekler.
    
    Args:
        clip_a_frames: İlk klibin son N frame'i
        clip_b_frames: İkinci klibin ilk N frame'i
        transition: Geçiş efekti tipi
        duration_frames: Geçiş süresi (frame sayısı)
    
    Returns:
        Geçiş frame'leri listesi
    """
    if transition == "cut":
        return []  # Sert kesim, geçiş yok
    
    n = duration_frames
    # Son ve ilk frame'leri al
    frame_a = clip_a_frames[-1] if clip_a_frames else None
    frame_b = clip_b_frames[0] if clip_b_frames else None
    
    if frame_a is None or frame_b is None:
        return []
    
    h, w = frame_a.shape[:2]
    
    # frame_b'yi aynı boyuta getir
    if frame_b.shape[:2] != (h, w):
        frame_b = cv2.resize(frame_b, (w, h))
    
    frames = []
    
    for i in range(n):
        t = _ease_in_out(i / max(n - 1, 1))
        
        if transition in ("fade", "fade_black"):
            # Siyaha uçuş + giriş
            if i < n // 2:
                # A → siyah
                alpha = 1.0 - _ease_in_out(i / (n // 2))
                frame = (frame_a.astype(np.float32) * alpha).astype(np.uint8)
            else:
                # Siyah → B
                alpha = _ease_in_out((i - n // 2) / (n - n // 2))
                frame = (frame_b.astype(np.float32) * alpha).astype(np.uint8)
        
        elif transition == "crossfade":
            # Doğrudan çapraz geçiş
            alpha = t
            frame = cv2.addWeighted(frame_a, 1 - alpha, frame_b, alpha, 0)
        
        elif transition == "swipe_left":
            # B soldan girer
            x_split = int(w * t)
            frame = frame_a.copy()
            frame[:, :x_split] = frame_b[:, :x_split]
        
        elif transition == "swipe_right":
            # B sağdan girer
            x_split = int(w * (1 - t))
            frame = frame_a.copy()
            frame[:, x_split:] = frame_b[:, x_split:]
        
        elif transition == "iris_out":
            # Daire şeklinde kapanma/açılma
            mask = np.zeros((h, w), dtype=np.uint8)
            radius = int(max(h, w) * t * 0.75)
            cx, cy = w // 2, h // 2
            cv2.circle(mask, (cx, cy), radius, 255, -1)
            mask_3c = cv2.merge([mask, mask, mask])
            frame = np.where(mask_3c > 0, frame_b, frame_a)
        
        elif transition == "zoom_blur":
            # A hızla büyür, B gelir
            if i < n // 2:
                scale = 1.0 + 0.5 * _ease_in_out(i / (n // 2))
                new_w, new_h = int(w * scale), int(h * scale)
                zoomed = cv2.resize(frame_a, (new_w, new_h))
                x1 = (new_w - w) // 2
                y1 = (new_h - h) // 2
                frame = zoomed[y1:y1+h, x1:x1+w]
                # Bulanıklaştır
                blur_k = max(1, i * 4) | 1  # tek sayı olsun
                frame = cv2.GaussianBlur(frame, (blur_k, blur_k), 0)
            else:
                alpha = _ease_in_out((i - n // 2) / (n - n // 2))
                frame = cv2.addWeighted(frame_a, 1 - alpha, frame_b, alpha, 0)
        
        else:
            frame = frame_b.copy()
        
        frames.append(frame)
    
    return frames


def apply_transitions_to_clips(
    clips: list[list[np.ndarray]],
    transitions: list[TransitionType],
    fps: int = 24,
    transition_duration_sec: float = 0.5,
) -> list[np.ndarray]:
    """
    Klip listesini geçişlerle birleştirir.
    
    Args:
        clips: Her panel için frame listeleri
        transitions: Klip sayısı - 1 kadar geçiş tipi listesi
        fps: Frame hızı
        transition_duration_sec: Her geçişin süresi
    
    Returns:
        Birleştirilmiş frame listesi
    """
    if not clips:
        return []
    
    dur_frames = int(transition_duration_sec * fps)
    result: list[np.ndarray] = []
    
    for i, clip in enumerate(clips):
        if i == 0:
            # İlk klibi olduğu gibi ekle (geçiş alanı hariç)
            result.extend(clip[:-dur_frames] if len(clip) > dur_frames else clip)
        else:
            # Geçiş frame'lerini oluştur
            prev_clip = clips[i - 1]
            trans_type = transitions[i - 1] if i - 1 < len(transitions) else "fade"
            
            trans_frames = create_transition(
                prev_clip, clip, trans_type, dur_frames
            )
            result.extend(trans_frames)
            
            # Mevcut klibi ekle (son klipse geçiş alanı hariç)
            is_last = (i == len(clips) - 1)
            if is_last:
                result.extend(clip)
            else:
                result.extend(clip[:-dur_frames] if len(clip) > dur_frames else clip)
    
    return result


TRANSITION_LABELS = {
    "fade": "Siyaha Geçiş (Fade to Black)",
    "fade_black": "Siyaha Geçiş",
    "crossfade": "Çapraz Geçiş (Crossfade)",
    "swipe_left": "Sola Kaydır",
    "swipe_right": "Sağa Kaydır",
    "iris_out": "Iris Out (Daire)",
    "zoom_blur": "Zoom Blur",
    "cut": "Sert Kesim",
}
