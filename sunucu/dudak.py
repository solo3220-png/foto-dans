"""Fotoğraftaki yüzü şarkıya göre konuşturan / şarkı söyleten kısım (SadTalker)."""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Callable

SADTALKER_KLASORU = os.environ.get("SADTALKER_KLASORU", "/content/SadTalker")


def _calistir(komut: list[str], **kw) -> None:
    sonuc = subprocess.run(komut, capture_output=True, text=True, **kw)
    if sonuc.returncode != 0:
        son_satirlar = "\n".join((sonuc.stderr or sonuc.stdout).strip().splitlines()[-15:])
        raise RuntimeError(f"{os.path.basename(komut[0])} hata verdi:\n{son_satirlar}")


def vokali_ayir(muzik_yolu: str, klasor: str) -> str:
    """Demucs ile şarkıdaki sesi müzikten ayırır; ağız hareketleri sadece vokale göre olsun."""
    _calistir([sys.executable, "-m", "demucs", "--two-stems=vocals", "-o", klasor, muzik_yolu])
    bulunan = glob.glob(os.path.join(klasor, "*", "*", "vocals.wav"))
    if not bulunan:
        raise RuntimeError("Vokal dosyası bulunamadı")
    return bulunan[0]


def dudak_videosu(
    foto_yolu: str,
    muzik_yolu: str,
    cikti_yolu: str,
    sure_siniri: float | None = 60,
    vokal_ayir: bool = True,
    yuz_iyilestir: bool = True,
    ilerleme: Callable[[float, str], None] = lambda o, m: None,
) -> None:
    with tempfile.TemporaryDirectory() as gecici:
        ilerleme(0.03, "Şarkı hazırlanıyor")
        kirpilmis = os.path.join(gecici, "sarki.wav")
        sure = ["-t", str(sure_siniri)] if sure_siniri else []
        _calistir(["ffmpeg", "-loglevel", "error", "-y", "-i", muzik_yolu, *sure, "-ar", "44100", kirpilmis])

        surucu_ses = kirpilmis
        if vokal_ayir:
            ilerleme(0.08, "Vokal müzikten ayrılıyor")
            try:
                surucu_ses = vokali_ayir(kirpilmis, os.path.join(gecici, "demucs"))
            except Exception as hata:  # vokal ayrılamazsa şarkının kendisiyle devam et
                print("Vokal ayrılamadı, şarkının tamamı kullanılacak:", hata)

        sadtalker_ses = os.path.join(gecici, "surucu.wav")
        _calistir(["ffmpeg", "-loglevel", "error", "-y", "-i", surucu_ses, "-ac", "1", "-ar", "16000", sadtalker_ses])

        ilerleme(0.2, "Yüz canlandırılıyor (birkaç dakika sürebilir)")
        sonuc_klasoru = os.path.join(gecici, "sonuc")
        komut = [
            sys.executable, "inference.py",
            "--driven_audio", sadtalker_ses,
            "--source_image", foto_yolu,
            "--result_dir", sonuc_klasoru,
            "--still", "--preprocess", "full",
        ]
        if yuz_iyilestir:
            komut += ["--enhancer", "gfpgan"]
        _calistir(komut, cwd=SADTALKER_KLASORU)

        videolar = sorted(glob.glob(os.path.join(sonuc_klasoru, "*.mp4")), key=os.path.getmtime)
        if not videolar:
            raise RuntimeError("SadTalker video üretmedi. Fotoğrafta yüz net görünüyor mu?")

        ilerleme(0.95, "Orijinal şarkı videoya ekleniyor")
        # SadTalker videosunda sadece vokal var; şarkının tamamını geri koyuyoruz
        _calistir([
            "ffmpeg", "-loglevel", "error", "-y",
            "-i", videolar[-1], "-i", kirpilmis,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
            cikti_yolu,
        ])
        shutil.rmtree(sonuc_klasoru, ignore_errors=True)
    ilerleme(1.0, "Bitti")
