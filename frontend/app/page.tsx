"use client";

import React, { useState, useCallback, useRef, useSyncExternalStore } from "react";
import { useDropzone } from "react-dropzone";
import { DragDropContext, Droppable, Draggable, DropResult } from "@hello-pangea/dnd";
import { API_BASE, WS_BASE } from "@/lib/constants";
import type { Panel, AudioFile, ProgressState, VideoInfo } from "@/lib/types";

// Küçük yardımcı
let _localIdCounter = 0;
const newLocalId = () => `panel_${Date.now()}_${_localIdCounter++}`;
const emptySubscribe = () => () => {};

export default function HomePage() {
  const [panels, setPanels]         = useState<Panel[]>([]);
  const [audio, setAudio]           = useState<AudioFile | null>(null);
  const [prompt, setPrompt]         = useState("Cinematic, smooth motion, high quality transition");
  const [progress, setProgress]     = useState<ProgressState | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [jobId, setJobId]           = useState<string | null>(null);
  const [videoInfo, setVideoInfo]   = useState<VideoInfo | null>(null);
  const [error, setError]           = useState<string | null>(null);
  const [uploadingPanels, setUploadingPanels] = useState(false);
  const isMounted = useSyncExternalStore(emptySubscribe, () => true, () => false);

  const audioInputRef = useRef<HTMLInputElement>(null);

  // ─── Panel yükleme ─────────────────────────────────────────────────────────
  const onDropImages = useCallback(async (acceptedFiles: File[]) => {
    if (!acceptedFiles.length) return;
    setUploadingPanels(true);
    setError(null);

    const newPanels: Panel[] = [];
    for (const file of acceptedFiles) {
      try {
        const form = new FormData();
        form.append("file", file);
        const res = await fetch(`${API_BASE}/api/upload/panel`, {
          method: "POST", body: form,
        });
        if (!res.ok) {
          const err = await res.json();
          throw new Error(err.detail || "Yükleme hatası");
        }
        const data = await res.json();
        newPanels.push({
          id: data.panel_id,
          localId: newLocalId(),
          filename: file.name,
          previewUrl: URL.createObjectURL(file),
        });
      } catch (e: unknown) {
        setError(`"${file.name}" yüklenemedi: ${(e as Error).message}`);
      }
    }
    setPanels(prev => [...prev, ...newPanels]);
    setUploadingPanels(false);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop: onDropImages,
    accept: { "image/*": [".jpg", ".jpeg", ".png", ".webp", ".bmp"] },
    multiple: true,
  });

  // ─── Panel silme ─────────────────────────────────────────────────────────
  const deletePanel = async (localId: string, panelId: string) => {
    URL.revokeObjectURL(panels.find(p => p.localId === localId)?.previewUrl || "");
    setPanels(prev => prev.filter(p => p.localId !== localId));
    // Backend'den de sil (fire & forget)
    fetch(`${API_BASE}/api/upload/panel/${panelId}`, { method: "DELETE" }).catch(() => {});
  };

  // ─── Sürükle & bırak sıralama ──────────────────────────────────────────────
  const onDragEnd = (result: DropResult) => {
    if (!result.destination) return;
    const arr = Array.from(panels);
    const [removed] = arr.splice(result.source.index, 1);
    arr.splice(result.destination.index, 0, removed);
    setPanels(arr);
  };

  // ─── Ses yükleme ─────────────────────────────────────────────────────────
  const onAudioFile = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    try {
      const res = await fetch(`${API_BASE}/api/export/audio`, { method: "POST", body: form });
      if (!res.ok) throw new Error((await res.json()).detail);
      const data = await res.json();
      setAudio({
        audioId: data.audio_id,
        filename: file.name,
        sizeBytes: data.size_bytes,
        localUrl: URL.createObjectURL(file),
      });
    } catch (e: unknown) {
      setError(`Ses yüklenemedi: ${(e as Error).message}`);
    }
  };

  const removeAudio = () => {
    if (audio) {
      URL.revokeObjectURL(audio.localUrl);
      fetch(`${API_BASE}/api/export/audio/${audio.audioId}`, { method: "DELETE" }).catch(() => {});
    }
    setAudio(null);
  };

  // ─── Animasyon başlat ─────────────────────────────────────────────────────
  const startAnimation = async () => {
    if (panels.length === 0) return;
    setError(null);
    setIsProcessing(true);
    setProgress({ step: 0, total: panels.length + 2, percent: 0, message: "Bağlanıyor..." });
    setJobId(null);
    setVideoInfo(null);

    // Önce job_id al
    try {
      const res = await fetch(`${API_BASE}/api/animate/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ panels: panels.map(p => ({ panel_id: p.id })) }),
      });
      if (!res.ok) throw new Error((await res.json()).detail);
      const { job_id } = await res.json();
      setJobId(job_id);

      // WebSocket aç
      const ws = new WebSocket(`${WS_BASE}/api/animate/ws/${job_id}`);

      ws.onopen = () => {
        ws.send(JSON.stringify({
          panels: panels.map(p => ({
            panel_id: p.id,
          })),
          prompt: prompt,
          audio_id: audio?.audioId ?? null,
        }));
      };

      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "progress") {
          setProgress({ step: msg.step, total: msg.total, percent: msg.percent, message: msg.message });
        } else if (msg.type === "complete") {
          setVideoInfo(msg.video_info);
          setJobId(msg.job_id);
          setProgress({ step: msg.total, total: msg.total, percent: 100, message: "Tamamlandı! 🎉" });
          setIsProcessing(false);
        } else if (msg.type === "error") {
          setError(msg.message);
          setIsProcessing(false);
        }
      };

      ws.onerror = () => {
        setError("WebSocket bağlantısı kesildi.");
        setIsProcessing(false);
      };
    } catch (e: unknown) {
      setError((e as Error).message);
      setIsProcessing(false);
    }
  };

  const resetAll = () => {
    panels.forEach(p => URL.revokeObjectURL(p.previewUrl));
    if (audio) URL.revokeObjectURL(audio.localUrl);
    setPanels([]);
    setAudio(null);
    setProgress(null);
    setIsProcessing(false);
    setJobId(null);
    setVideoInfo(null);
    setError(null);
  };

  const downloadUrl = jobId ? `${API_BASE}/api/export/${jobId}` : null;

  if (!isMounted) {
    return null; // Sunucu tarafı rendering (SSR) uyuşmazlıklarını önlemek için
  }

  // ─── Render ───────────────────────────────────────────────────────────────
  return (
    <>
      {/* Arka plan orb'ları */}
      <div className="bg-orb bg-orb-1" />
      <div className="bg-orb bg-orb-2" />

      <div className="app-container">

        {/* Header */}
        <header className="header fade-in">
          <div className="header-logo">
            <div className="logo-icon">🎬</div>
            <span className="logo-text">FrameFlow</span>
          </div>
          <p className="header-subtitle">
            Herhangi bir görseli yapay zeka destekli animasyona dönüştür.
            Müzik ekle, geçişleri özelleştir, MP4 olarak indir.
          </p>
        </header>

        {/* ─── BÖLÜM 1: Görsel Yükleme ─────────────────────────────────── */}
        <section className="card fade-in" style={{ marginBottom: 16 }}>
          <div className="section-label">
            <div className="section-num">1</div>
            <span className="section-title">Görsel Yükle</span>
            <span className="chip chip-cyan">İstediğin kadar</span>
          </div>
          <p className="section-desc">
            JPG, PNG, WEBP formatları desteklenir. Görselleri yükledikten sonra sürükleyerek sıralayabilirsin.
          </p>

          {/* Dropzone */}
          <div
            {...getRootProps()}
            className={`dropzone${isDragActive ? " active" : ""}`}
          >
            <input {...getInputProps()} />
            <div className="dropzone-icon">{uploadingPanels ? "⏳" : "🖼️"}</div>
            <div className="dropzone-text">
              {uploadingPanels ? "Yükleniyor..." : isDragActive ? "Bırak!" : "Görselleri buraya sürükle"}
            </div>
            <div className="dropzone-sub">veya tıklayarak dosya seç</div>
            <div className="dropzone-badge">JPG · PNG · WEBP · BMP</div>
          </div>

          {/* Panel kartları — sürükle & bırak */}
          {panels.length > 0 && (
            <DragDropContext onDragEnd={onDragEnd}>
              <Droppable droppableId="panels" direction="horizontal">
                {(provided) => (
                  <div
                    className="panel-grid"
                    ref={provided.innerRef}
                    {...provided.droppableProps}
                  >
                    {panels.map((panel, idx) => (
                      <Draggable key={panel.localId} draggableId={panel.localId} index={idx}>
                        {(drag, snapshot) => (
                          <div
                            ref={drag.innerRef}
                            {...drag.draggableProps}
                            {...drag.dragHandleProps}
                            className={`panel-card${snapshot.isDragging ? " dragging" : ""}`}
                          >
                            <div className="panel-img-wrap">
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img src={panel.previewUrl} alt={panel.filename} />
                              <div className="panel-num">{idx + 1}</div>
                              <button
                                className="panel-delete-btn"
                                onClick={(e) => { e.stopPropagation(); deletePanel(panel.localId, panel.id); }}
                                title="Sil"
                              >✕</button>
                              <div className="panel-overlay" />
                            </div>
                            <div className="panel-info">
                              <div className="panel-name" title={panel.filename}>{panel.filename}</div>
                              <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>Keyframe {idx + 1}</div>
                            </div>
                          </div>
                        )}
                      </Draggable>
                    ))}
                    {provided.placeholder}
                  </div>
                )}
              </Droppable>
            </DragDropContext>
          )}
        </section>

        {/* ─── BÖLÜM 3: Müzik / SFX ────────────────────────────────────── */}
        <section className="card fade-in" style={{ marginBottom: 16 }}>
          <div className="section-label">
            <div className="section-num">{panels.length > 1 ? 3 : 2}</div>
            <span className="section-title">Müzik / SFX</span>
            <span className="chip chip-purple">Opsiyonel</span>
          </div>
          <p className="section-desc">MP3, WAV, OGG, M4A, AAC desteklenir.</p>

          <div className="audio-grid">
            {/* Yükleme alanı */}
            <div>
              {audio ? (
                <div className="audio-file-info">
                  <span className="audio-icon">🎵</span>
                  <div>
                    <div className="audio-name">{audio.filename}</div>
                    <div className="audio-size">{(audio.sizeBytes / 1024).toFixed(1)} KB</div>
                  </div>
                  <button className="audio-remove-btn" onClick={removeAudio} title="Kaldır">✕</button>
                </div>
              ) : (
                <div
                  className="audio-upload-box"
                  onClick={() => audioInputRef.current?.click()}
                >
                  <div style={{ fontSize: 28, marginBottom: 8 }}>🎼</div>
                  <div style={{ fontSize: 14, fontWeight: 600, color: "var(--text-primary)", marginBottom: 4 }}>
                    Ses Dosyası Yükle
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Tıkla veya sürükle</div>
                </div>
              )}
              <input
                ref={audioInputRef}
                type="file"
                accept="audio/*"
                style={{ display: "none" }}
                onChange={e => { const f = e.target.files?.[0]; if (f) onAudioFile(f); }}
              />
            </div>

            {/* Ses yok seçeneği */}
            <div style={{ display: "flex", alignItems: "center" }}>
              <button
                className="no-audio-badge"
                onClick={removeAudio}
                style={{ width: "100%", justifyContent: "center" }}
              >
                🔇 Sessiz devam et
              </button>
            </div>
          </div>
        </section>

        {/* ─── BÖLÜM 3: Yapay Zeka Ayarları ────────────────────────────── */}
        <section className="card fade-in" style={{ marginBottom: 24 }}>
          <div className="section-label">
            <div className="section-num">{panels.length > 1 ? 3 : 2}</div>
            <span className="section-title">AI Video Ayarları</span>
          </div>
          <p className="section-desc">Gerçekçi resimler arası hareket için Fal.ai (Luma Ray-2) kullanılır.</p>
          
          <div className="settings-row" style={{ flexDirection: "column", gap: 16 }}>
            
            <div className="setting-box">
              <div className="setting-box-label">AI Promptu (Hareketi tarif et)</div>
              <textarea 
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Cinematic, smooth motion..."
                style={{ width: "100%", padding: "10px", background: "rgba(0,0,0,0.2)", border: "1px solid var(--border)", borderRadius: 6, color: "white", minHeight: "60px", resize: "vertical" }}
              />
              <div style={{ fontSize: 12, marginTop: 6, color: "var(--text-muted)" }}>
                Animasyonlar arka planda Fal.ai hesabındaki FAL_KEY ile çalışır.
              </div>
            </div>

          </div>
        </section>

        {/* Hata mesajı */}
        {error && (
          <div className="error-box fade-in">
            <span>⚠️</span>
            <span>{error}</span>
          </div>
        )}

        {/* ─── İşlem Butonu ─────────────────────────────────────────────── */}
        {!videoInfo && (
          <div className="btn-row" style={{ justifyContent: "center" }}>
            <button
              className="btn btn-primary btn-lg pulse"
              onClick={startAnimation}
              disabled={isProcessing || panels.length === 0}
            >
              {isProcessing
                ? <><span className="spin">⟳</span> İşleniyor...</>
                : <><span>🎬</span> Animasyon Üret</>}
            </button>
            {panels.length === 0 && (
              <span style={{ fontSize: 13, color: "var(--text-muted)" }}>
                En az 1 görsel yükle
              </span>
            )}
          </div>
        )}

        {/* ─── Progress ──────────────────────────────────────────────────── */}
        {isProcessing && progress && (
          <div className="card progress-section fade-in" style={{ marginTop: 16 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
              <span className="progress-msg">{progress.message}</span>
              <span className="progress-pct">{progress.percent}%</span>
            </div>
            <div className="progress-bar-wrap">
              <div className="progress-bar-fill" style={{ width: `${progress.percent}%` }} />
            </div>
            <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 6 }}>
              Adım {Math.max(progress.step, 0)} / {progress.total} — RTX 3060 ile hızlandırılıyor
            </div>
          </div>
        )}

        {/* ─── Sonuç ───────────────────────────────────────────────────── */}
        {videoInfo && downloadUrl && !isProcessing && (
          <div className="result-card fade-in" style={{ marginTop: 24 }}>
            <h2 style={{ fontFamily: "Space Grotesk", marginBottom: 8, fontSize: 22 }}>
              🎉 Animasyon Hazır!
            </h2>
            <p style={{ color: "var(--text-muted)", fontSize: 14, marginBottom: 20 }}>
              Videoyu aşağıdan önizleyip indirebilirsin.
            </p>

            <video
              className="result-video"
              controls
              autoPlay
              loop
              src={downloadUrl}
            />

            <div className="result-stats">
              <div className="stat-item">
                <div className="stat-val">{videoInfo.duration_sec}s</div>
                <div className="stat-key">Süre</div>
              </div>
              <div className="stat-item">
                <div className="stat-val">{videoInfo.width}×{videoInfo.height}</div>
                <div className="stat-key">Çözünürlük</div>
              </div>
              <div className="stat-item">
                <div className="stat-val">{videoInfo.fps}</div>
                <div className="stat-key">FPS</div>
              </div>
              <div className="stat-item">
                <div className="stat-val">{videoInfo.frame_count}</div>
                <div className="stat-key">Frame</div>
              </div>
            </div>

            <div className="btn-row" style={{ justifyContent: "center" }}>
              <a className="btn btn-success btn-lg" href={downloadUrl} download="frameflow_animation.mp4">
                ⬇ MP4 İndir
              </a>
              <button className="btn btn-secondary" onClick={resetAll}>
                🔄 Yeni Proje
              </button>
            </div>
          </div>
        )}

      </div>
    </>
  );
}
