"""Foto Dans sunucusu: uygulamadan gelen fotoğraf + şarkıyı alıp video üretir.

Google Colab'da çalışır, internete Cloudflare tüneliyle açılır.
Bütün istekler ANAHTAR ile korunur; anahtarı bilmeyen sunucunu kullanamaz.
"""
from __future__ import annotations

import os
import queue
import secrets
import shutil
import tempfile
import threading
import time
import traceback
import uuid

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

import dans_basit

ANAHTAR = os.environ.get("FOTO_DANS_ANAHTAR") or secrets.token_urlsafe(12)
IS_KLASORU = os.environ.get("FOTO_DANS_KLASOR") or tempfile.mkdtemp(prefix="foto_dans_")
EN_BUYUK_DOSYA = 50 * 1024 * 1024  # 50 MB
SAKLAMA_SURESI = 2 * 60 * 60  # biten işler 2 saat sonra silinir

app = FastAPI(title="Foto Dans")
isler: dict[str, dict] = {}
kuyruk: queue.Queue[str] = queue.Queue()
kilit = threading.Lock()


def anahtar_kontrol(
    x_anahtar: str | None = Header(default=None),
    anahtar: str | None = Query(default=None),
) -> None:
    verilen = x_anahtar or anahtar or ""
    if not secrets.compare_digest(verilen, ANAHTAR):
        raise HTTPException(status_code=401, detail="Anahtar yanlış. Colab'daki bağlantıyı yeniden kopyala.")


def _guncelle(is_id: str, **alanlar) -> None:
    with kilit:
        isler[is_id].update(alanlar)


def _gorevi_calistir(is_id: str) -> None:
    bilgi = isler[is_id]

    def ilerleme(oran: float, mesaj: str) -> None:
        _guncelle(is_id, ilerleme=round(oran, 3), mesaj=mesaj)

    _guncelle(is_id, durum="calisiyor", baslangic=time.time())
    try:
        if bilgi["tur"] == "dudak":
            import dudak  # SadTalker sadece Colab'da kurulu

            dudak.dudak_videosu(
                bilgi["foto"], bilgi["muzik"], bilgi["video"],
                sure_siniri=bilgi["sure_siniri"],
                vokal_ayir=bilgi["vokal_ayir"],
                ilerleme=ilerleme,
            )
        else:
            dans_basit.dans_videosu(
                bilgi["foto"], bilgi["muzik"], bilgi["video"],
                stil=bilgi["stil"], sure_siniri=bilgi["sure_siniri"], ilerleme=ilerleme,
            )
        _guncelle(is_id, durum="bitti", ilerleme=1.0, mesaj="Video hazır", bitis=time.time())
    except Exception as hata:
        traceback.print_exc()
        _guncelle(is_id, durum="hata", mesaj=str(hata)[-800:], bitis=time.time())


def _isci() -> None:
    while True:
        is_id = kuyruk.get()
        try:
            _gorevi_calistir(is_id)
        finally:
            kuyruk.task_done()


def _temizlikci() -> None:
    while True:
        time.sleep(600)
        simdi = time.time()
        with kilit:
            eskiler = [k for k, v in isler.items() if v.get("bitis") and simdi - v["bitis"] > SAKLAMA_SURESI]
            for k in eskiler:
                shutil.rmtree(isler.pop(k)["klasor"], ignore_errors=True)


threading.Thread(target=_isci, daemon=True).start()
threading.Thread(target=_temizlikci, daemon=True).start()


async def _kaydet(dosya: UploadFile, hedef: str) -> None:
    boyut = 0
    with open(hedef, "wb") as f:
        while parca := await dosya.read(1024 * 1024):
            boyut += len(parca)
            if boyut > EN_BUYUK_DOSYA:
                raise HTTPException(status_code=413, detail="Dosya 50 MB'tan büyük olamaz")
            f.write(parca)


def _uzanti(ad: str | None, varsayilan: str) -> str:
    uzanti = os.path.splitext(ad or "")[1].lower()
    return uzanti if uzanti.isascii() and 1 < len(uzanti) <= 6 else varsayilan


@app.get("/saglik")
def saglik(_: None = Depends(anahtar_kontrol)) -> dict:
    dudak_hazir = os.path.isdir(os.environ.get("SADTALKER_KLASORU", "/content/SadTalker"))
    return {
        "durum": "hazir",
        "dudak_senkronu": dudak_hazir,
        "dans_stilleri": dans_basit.STILLER,
        "kuyrukta": kuyruk.qsize(),
    }


@app.post("/isler")
async def is_olustur(
    foto: UploadFile = File(...),
    muzik: UploadFile = File(...),
    tur: str = Form("dudak"),
    stil: str = Form("zipla"),
    sure_siniri: float = Form(60),
    vokal_ayir: bool = Form(True),
    _: None = Depends(anahtar_kontrol),
) -> dict:
    if tur not in ("dudak", "dans"):
        raise HTTPException(status_code=400, detail="tur 'dudak' ya da 'dans' olmalı")
    if tur == "dans" and stil not in dans_basit.STILLER:
        raise HTTPException(status_code=400, detail="Bilinmeyen dans stili")
    sure_siniri = min(max(sure_siniri, 5), 300)

    is_id = uuid.uuid4().hex[:12]
    klasor = os.path.join(IS_KLASORU, is_id)
    os.makedirs(klasor)
    try:
        foto_yolu = os.path.join(klasor, "foto" + _uzanti(foto.filename, ".jpg"))
        muzik_yolu = os.path.join(klasor, "muzik" + _uzanti(muzik.filename, ".mp3"))
        await _kaydet(foto, foto_yolu)
        await _kaydet(muzik, muzik_yolu)
    except Exception:
        shutil.rmtree(klasor, ignore_errors=True)
        raise

    with kilit:
        isler[is_id] = {
            "id": is_id, "tur": tur, "stil": stil, "sure_siniri": sure_siniri, "vokal_ayir": vokal_ayir,
            "klasor": klasor, "foto": foto_yolu, "muzik": muzik_yolu,
            "video": os.path.join(klasor, "sonuc.mp4"),
            "durum": "bekliyor", "ilerleme": 0.0, "mesaj": "Sırada bekliyor", "olusturma": time.time(),
        }
    kuyruk.put(is_id)
    return {"id": is_id}


@app.get("/isler/{is_id}")
def is_durumu(is_id: str, _: None = Depends(anahtar_kontrol)) -> dict:
    with kilit:
        bilgi = isler.get(is_id)
        if not bilgi:
            raise HTTPException(status_code=404, detail="İş bulunamadı (sunucu yeniden başlamış olabilir)")
        return {k: bilgi.get(k) for k in ("id", "tur", "durum", "ilerleme", "mesaj")}


@app.get("/isler/{is_id}/video")
def is_videosu(is_id: str, _: None = Depends(anahtar_kontrol)) -> FileResponse:
    bilgi = isler.get(is_id)
    if not bilgi or bilgi["durum"] != "bitti":
        raise HTTPException(status_code=404, detail="Video henüz hazır değil")
    return FileResponse(bilgi["video"], media_type="video/mp4", filename=f"foto-dans-{is_id}.mp4")
