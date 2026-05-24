# -*- coding: utf-8 -*-
"""
FrameFlow - FastAPI Ana Uygulama
Herhangi bir gorseli animasyona donusturur.
"""
import sys
import io

# Windows terminali UTF-8 yapıyoruz (charmap hatasını önler)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

from routers import upload, animate, export

app = FastAPI(
    title="MangaAker API",
    description="Görselleri animasyona dönüştüren AI destekli servis",
    version="1.0.0",
)

# CORS — Next.js frontend için
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Router'ları kaydet
app.include_router(upload.router)
app.include_router(animate.router)
app.include_router(export.router)

# Çıktı dizini oluştur
Path("uploads").mkdir(exist_ok=True)
Path("outputs").mkdir(exist_ok=True)
Path("temp").mkdir(exist_ok=True)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "MangaAker API"}


@app.get("/")
async def root():
    return {"message": "MangaAker API çalışıyor. /docs adresinden Swagger UI'ye erişebilirsiniz."}
