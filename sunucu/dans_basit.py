"""Müziğin ritmine göre fotoğraftaki kişiyi oynatan hafif dans motoru.

Ağır bir yapay zekâ modeli kullanmaz: kişiyi arka plandan ayırır (rembg),
müziğin vuruşlarını bulur (librosa) ve her vuruşta kişiyi zıplatıp sallar.
Bu yüzden GPU olmadan da birkaç dakikada tüm şarkı için video üretebilir.
"""
from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from typing import Callable

import librosa
import numpy as np
from PIL import Image, ImageFilter, ImageOps

FPS = 25
EN_FAZLA_YUKSEKLIK = 960

STILLER = {
    "zipla": "Zıpla: her vuruşta yukarı zıplar",
    "salla": "Salla: sağa sola sallanır",
    "disko": "Disko: zıplar, döner, ışıklar yanıp söner",
}


@dataclass
class Ritim:
    sure: float
    tempo: float
    vuruslar: np.ndarray  # saniye cinsinden vuruş zamanları
    enerji: np.ndarray  # her video karesi için 0..1 arası ses yüksekliği


def ritim_bul(muzik_yolu: str, sure_siniri: float | None) -> Ritim:
    y, sr = librosa.load(muzik_yolu, sr=22050, mono=True, duration=sure_siniri)
    sure = len(y) / sr
    tempo, vurus_kareleri = librosa.beat.beat_track(y=y, sr=sr)
    vuruslar = librosa.frames_to_time(vurus_kareleri, sr=sr)
    tempo = float(np.atleast_1d(tempo)[0]) or 120.0
    if len(vuruslar) < 2:  # vuruş bulunamadıysa tempodan üret
        vuruslar = np.arange(0, sure, 60.0 / tempo)

    rms = librosa.feature.rms(y=y, hop_length=512)[0]
    rms_zaman = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=512)
    kare_zaman = np.arange(int(sure * FPS)) / FPS
    enerji = np.interp(kare_zaman, rms_zaman, rms)
    if enerji.max() > 0:
        enerji = enerji / np.percentile(enerji, 95)
    enerji = np.clip(enerji, 0, 1)
    return Ritim(sure=sure, tempo=tempo, vuruslar=np.asarray(vuruslar), enerji=enerji)


def _vurus_evresi(t: float, vuruslar: np.ndarray) -> tuple[float, int]:
    """Son vuruştan bu yana geçen sürenin iki vuruş arasına oranı (0..1) ve vuruş sırası."""
    i = int(np.searchsorted(vuruslar, t, side="right")) - 1
    if i < 0:
        return 1.0, 0
    if i + 1 < len(vuruslar):
        aralik = vuruslar[i + 1] - vuruslar[i]
    else:
        aralik = vuruslar[-1] - vuruslar[-2] if len(vuruslar) > 1 else 0.5
    return min((t - vuruslar[i]) / max(aralik, 1e-3), 1.0), i


_rembg_oturumu = None


def _kisiyi_ayir(foto: Image.Image) -> tuple[Image.Image, bool]:
    global _rembg_oturumu
    from rembg import new_session, remove  # ağır içe aktarma, sadece gerektiğinde

    if _rembg_oturumu is None:
        _rembg_oturumu = new_session("u2net_human_seg")
    kisi = remove(foto, session=_rembg_oturumu)
    kutu = kisi.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
    if not kutu:
        raise RuntimeError("Fotoğrafta kişi bulunamadı")
    # kişi fotoğrafın altına değiyorsa vücut kesik demektir (ör. belden yukarı çekim)
    kesik = kutu[3] >= foto.height - 3
    return kisi.crop(kutu), kesik


def _boyut_ayarla(foto: Image.Image) -> Image.Image:
    foto = ImageOps.exif_transpose(foto).convert("RGB")
    if foto.height > EN_FAZLA_YUKSEKLIK:
        oran = EN_FAZLA_YUKSEKLIK / foto.height
        foto = foto.resize((int(foto.width * oran), EN_FAZLA_YUKSEKLIK), Image.LANCZOS)
    # video kodlayıcısı çift sayılı boyut ister
    return foto.crop((0, 0, foto.width // 2 * 2, foto.height // 2 * 2))


def dans_videosu(
    foto_yolu: str,
    muzik_yolu: str,
    cikti_yolu: str,
    stil: str = "zipla",
    sure_siniri: float | None = 60,
    ilerleme: Callable[[float, str], None] = lambda o, m: None,
) -> None:
    if stil not in STILLER:
        raise ValueError(f"Bilinmeyen dans stili: {stil}")

    ilerleme(0.02, "Fotoğraf hazırlanıyor")
    foto = _boyut_ayarla(Image.open(foto_yolu))
    G, Y = foto.size

    ilerleme(0.05, "Kişi arka plandan ayrılıyor")
    kisi, kesik = _kisiyi_ayir(foto)
    # kişi karenin büyük kısmını kaplasın; vücut kesikse kesik yer kadrajın altında kalsın
    olcek = min((0.95 if kesik else 0.8) * Y / kisi.height, 0.9 * G / kisi.width)
    kisi = kisi.resize((max(1, int(kisi.width * olcek)), max(1, int(kisi.height * olcek))), Image.LANCZOS)

    # arka plan: orijinal fotoğrafın bulanık ve biraz karartılmış hâli
    arka = foto.filter(ImageFilter.GaussianBlur(radius=max(G, Y) / 40))
    arka = Image.blend(arka, Image.new("RGB", arka.size, (0, 0, 0)), 0.35)

    ilerleme(0.12, "Müziğin ritmi bulunuyor")
    ritim = ritim_bul(muzik_yolu, sure_siniri)
    kare_sayisi = len(ritim.enerji)

    ilerleme(0.15, f"Dans ediliyor (tempo ≈ {ritim.tempo:.0f} BPM)")
    ffmpeg = subprocess.Popen(
        [
            "ffmpeg", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{G}x{Y}", "-r", str(FPS), "-i", "-",
            "-i", muzik_yolu, "-t", f"{ritim.sure:.3f}",
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
            cikti_yolu,
        ],
        stdin=subprocess.PIPE,
    )
    renkler = [(255, 60, 120), (60, 200, 255), (255, 210, 60), (120, 255, 120)]
    try:
        for k in range(kare_sayisi):
            t = k / FPS
            evre, sira = _vurus_evresi(t, ritim.vuruslar)
            e = float(ritim.enerji[k])
            vurus = math.exp(-6 * evre)  # vuruş anında 1, sonra hızla söner
            yon = 1 if sira % 2 == 0 else -1

            zipla = (0.06 if stil != "salla" else 0.015) * Y * (vurus * (0.5 + 0.5 * e))
            aci = 0.0
            if stil in ("salla", "disko"):
                aci = yon * (4 + 6 * e) * math.sin(math.pi * evre)
            ezilme = 1 - 0.07 * vurus * (0.4 + 0.6 * e)  # yere basınca hafif ezilir

            w = kisi.width * (2 - ezilme)
            h = kisi.height * ezilme
            parca = kisi.resize((max(1, int(w)), max(1, int(h))), Image.BILINEAR)
            if aci:
                parca = parca.rotate(aci, resample=Image.BICUBIC, expand=True)

            kare = arka.copy()
            if stil == "disko":
                renk = renkler[sira % len(renkler)]
                kare = Image.blend(kare, Image.new("RGB", kare.size, renk), 0.25 * vurus)
            x = (G - parca.width) // 2 + int(yon * 0.02 * G * math.sin(math.pi * evre)) * (stil != "zipla")
            yer = int(Y * 1.1) if kesik else int(Y * 0.95)  # ayakların bastığı çizgi
            y = yer - parca.height - int(zipla)
            kare.paste(parca, (x, y), parca)
            ffmpeg.stdin.write(kare.tobytes())

            if k % FPS == 0:
                ilerleme(0.15 + 0.8 * k / kare_sayisi, f"Dans ediliyor: {int(t)} / {int(ritim.sure)} sn")
    finally:
        ffmpeg.stdin.close()
        kod = ffmpeg.wait()
    if kod != 0:
        raise RuntimeError("Video kaydedilemedi (ffmpeg hatası)")
    ilerleme(1.0, "Bitti")
