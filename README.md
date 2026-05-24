# MangaAker

MangaAker, manga panellerini veya tekil görselleri kısa sinematik videolara dönüştüren web uygulamasıdır. Kullanıcı görselleri yükler, sıralar, hareket promptu ve isteğe bağlı ses dosyası ekler; backend görselleri AI video üretim pipeline'ından geçirip MP4 çıktı verir.

## Öne Çıkanlar

- Çoklu görsel yükleme: JPG, PNG, WEBP ve BMP desteği
- Sürükle-bırak sıralama: panellerin video akışını kullanıcı belirler
- AI hareket promptu: Luma/Fal.ai tabanlı video üretimi için hareket tarifi
- Ses desteği: MP3, WAV, OGG, M4A ve AAC dosyalarını videoya ekleme
- Gerçek zamanlı ilerleme: WebSocket üzerinden iş durumu takibi
- MP4 çıktı: üretilen videoyu tarayıcıdan önizleme ve indirme

## Teknoloji Yığını

**Frontend**

- Next.js 16
- React 19
- TypeScript
- React Dropzone
- @hello-pangea/dnd
- Lucide React

**Backend**

- FastAPI
- WebSocket
- Fal.ai / Luma Ray-2 entegrasyonu
- MoviePy / OpenCV / Pillow
- FFmpeg ses-video birleştirme

## Proje Yapısı

```text
manga-aker/
  backend/
    main.py                 # FastAPI uygulaması
    routers/
      upload.py             # Panel yükleme uçları
      animate.py            # Animasyon başlatma ve WebSocket akışı
      export.py             # Ses yükleme ve MP4 indirme uçları
    pipeline/
      luma_animator.py      # AI video üretim akışı
      video_compositor.py   # Video bilgisi ve çıktı yardımcıları
      panel_animator.py     # Panel animasyon yardımcıları
      transition_engine.py  # Geçiş yardımcıları
      depth_estimator.py    # Derinlik tahmini yardımcıları
  frontend/
    app/                    # Next.js App Router ekranları
    lib/                    # Tipler ve sabitler
  start.bat                 # Windows için hızlı başlatıcı
```

## Gereksinimler

- Python 3.10+
- Node.js 18+
- FFmpeg
- Fal.ai API anahtarı (`FAL_KEY`)

> AI video üretimi için geçerli bir `FAL_KEY` gerekir. Anahtarı repoya commit etmeyin.

## Kurulum

### 1. Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

`backend/.env` içine Fal.ai anahtarınızı ekleyin:

```env
FAL_KEY=your_fal_ai_key_here
```

### 2. Frontend

```powershell
cd frontend
npm install
```

## Çalıştırma

İki terminalle çalıştırabilirsiniz.

**Backend**

```powershell
cd backend
.\venv\Scripts\activate
uvicorn main:app --reload --port 8000
```

**Frontend**

```powershell
cd frontend
npm run dev
```

Arayüz: [http://localhost:3000](http://localhost:3000)  
API dokümantasyonu: [http://localhost:8000/docs](http://localhost:8000/docs)

Windows üzerinde hızlı başlatmak için kök dizindeki `start.bat` dosyasını da kullanabilirsiniz.

## Kullanım Akışı

1. Manga panellerini veya görselleri yükleyin.
2. Panelleri sürükle-bırak ile sıralayın.
3. Hareketi tarif eden AI promptunu düzenleyin.
4. İsteğe bağlı olarak müzik veya SFX dosyası ekleyin.
5. `Animasyon Üret` butonuna basın.
6. İşlem tamamlandığında MP4 çıktıyı önizleyin veya indirin.

## API Özeti

- `GET /health`: servis sağlık kontrolü
- `POST /api/upload/panel`: görsel panel yükleme
- `DELETE /api/upload/panel/{panel_id}`: yüklenen paneli silme
- `POST /api/export/audio`: ses dosyası yükleme
- `DELETE /api/export/audio/{audio_id}`: yüklenen sesi silme
- `POST /api/animate/start`: animasyon işi için `job_id` oluşturma
- `WS /api/animate/ws/{job_id}`: animasyon üretimi ve ilerleme akışı
- `GET /api/export/{job_id}`: üretilen MP4 dosyasını indirme

## Yayınlama Notları

Bu repo kaynak kodu paylaşmak için hazırlanmıştır. Aşağıdaki yerel/gizli dosyalar Git dışında bırakılır:

- `.env` ve API anahtarları
- Python sanal ortamları
- `node_modules`
- `.next`
- yüklenen görseller, ses dosyaları, geçici dosyalar ve üretilmiş MP4 çıktılar

## Lisans

Bu proje için henüz lisans dosyası eklenmemiştir. Public repoda yeniden kullanım koşullarını netleştirmek için bir `LICENSE` dosyası eklenmesi önerilir.
