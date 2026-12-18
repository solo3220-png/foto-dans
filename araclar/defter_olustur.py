"""colab/FotoDans.ipynb dosyasını sunucu/ klasöründeki kodlardan üretir.

Sunucu kodunu değiştirdikten sonra çalıştır:  python araclar/defter_olustur.py
Not defteri tek başına çalışır (depoyu klonlamaz), böylece depo gizli olsa da kullanılabilir.
"""
import json
import pathlib

KOK = pathlib.Path(__file__).resolve().parent.parent
SUNUCU_DOSYALARI = ["app.py", "dans_basit.py", "dudak.py", "yamala.py"]


def md(metin: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": metin.strip().splitlines(keepends=True)}


def kod(metin: str, baslik: str | None = None) -> dict:
    hucre = {
        "cell_type": "code", "execution_count": None, "outputs": [],
        "metadata": {"cellView": "form"} if baslik else {},
        "source": metin.strip().splitlines(keepends=True),
    }
    return hucre


GIRIS = """
# 🎤💃 Foto Dans Sunucusu

Bu not defteri, telefonundaki **Foto Dans** uygulamasının video ürettiği ücretsiz sunucudur.

**Nasıl kullanılır?**
1. Üst menüden **Çalışma zamanı → Çalışma zamanı türünü değiştir → T4 GPU** seç.
2. **Çalışma zamanı → Tümünü çalıştır** de (ya da hücrelerin solundaki ▶ düğmelerine sırayla bas).
3. İlk kurulum ~5-10 dakika sürer. En son hücrede **🔗 BAĞLANTI** satırı çıkınca onu kopyala.
4. Uygulamada **Sunucu bağlantısı** kutusuna yapıştır. Hepsi bu!

⚠️ Bu sekme açık kaldığı sürece sunucu çalışır. Colab bir süre sonra (veya sekmeyi kapatınca) durur;
o zaman son hücreyi tekrar çalıştırıp **yeni bağlantıyı** uygulamaya yapıştır.
"""

GPU = """
#@title 1️⃣ GPU kontrolü
!nvidia-smi -L || echo "⚠️ GPU YOK! Çalışma zamanı → Çalışma zamanı türünü değiştir → T4 GPU"
"""

KURULUM = """
#@title 2️⃣ Kurulum (ilk seferde 5-10 dk)
%cd /content
!test -d SadTalker || git clone -q --depth 1 https://github.com/OpenTalker/SadTalker
# Her paketi tek tek kuruyoruz; biri hata verirse yedek yöntemi deniyoruz
import subprocess, sys
def kur(*paketler, ek=()):
    for deneme in (list(ek), list(ek) + ["--no-deps"]):
        sonuc = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *deneme, *paketler],
                               capture_output=True, text=True)
        if sonuc.returncode == 0:
            return
    print("⚠️ kurulamadı:", *paketler)
    print("\\n".join((sonuc.stderr or sonuc.stdout).strip().splitlines()[-12:]))

kur("cython")
kur("basicsr", ek=["--no-build-isolation"])
for paket in ["filterpy", "facexlib", "gfpgan", "face_alignment==1.3.5", "kornia", "yacs", "pydub",
              "safetensors", "av", "imageio", "imageio-ffmpeg", "scikit-image", "librosa", "demucs",
              "rembg[cpu]", "fastapi", "uvicorn[standard]", "python-multipart"]:
    kur(paket)
!cd SadTalker && bash scripts/download_models.sh > /dev/null 2>&1; ls SadTalker/checkpoints
!test -f /content/cloudflared || wget -q -O /content/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64
!chmod +x /content/cloudflared
!mkdir -p /content/foto_dans

import importlib, importlib.util, pathlib
# basicsr yeni torchvision'da kaldırılan bir modülü kullanıyor; içe aktarmadan önce düzelt
spec = importlib.util.find_spec("basicsr")
if spec and spec.origin:
    deg = pathlib.Path(spec.origin).parent / "data" / "degradations.py"
    deg.write_text(deg.read_text().replace("torchvision.transforms.functional_tensor", "torchvision.transforms.functional"))
eksik = []
for paket in ["basicsr", "kornia", "face_alignment", "facexlib", "gfpgan", "yacs", "pydub", "safetensors",
              "librosa", "demucs", "rembg", "fastapi", "uvicorn", "multipart"]:
    try:
        importlib.import_module(paket)
    except Exception as hata:
        eksik.append(f"{paket} ({hata.__class__.__name__}: {hata})")
if eksik:
    print("❌ Kurulamayan paketler:")
    print("\\n".join(eksik))
    print("Bu ekranın görüntüsünü at.")
else:
    print("✅ Bütün paketler kuruldu")
"""

BASLAT = """
#@title 4️⃣ Sunucuyu başlat ve bağlantıyı al
import os, re, secrets, subprocess, sys, time

os.chdir("/content/foto_dans")
!python yamala.py /content/SadTalker

if "FOTO_DANS_ANAHTAR" not in os.environ:
    os.environ["FOTO_DANS_ANAHTAR"] = secrets.token_urlsafe(12)
os.environ["SADTALKER_KLASORU"] = "/content/SadTalker"

for eski in ("uvicorn", "cloudflared"):
    subprocess.run(["pkill", "-f", eski])
time.sleep(1)

sunucu = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8000"],
    stdout=open("/content/sunucu.log", "w"), stderr=subprocess.STDOUT,
)
tunel = subprocess.Popen(
    ["/content/cloudflared", "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:8000"],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
)
adres = None
for satir in tunel.stdout:
    bulunan = re.search(r"https://[a-z0-9-]+\\.trycloudflare\\.com", satir)
    if bulunan:
        adres = bulunan.group(0)
        break
if not adres:
    raise SystemExit("Tünel açılamadı, bu hücreyi tekrar çalıştır.")

baglanti = f"{adres}?anahtar={os.environ['FOTO_DANS_ANAHTAR']}"
print("=" * 70)
print("🔗 BAĞLANTI (uygulamaya yapıştır):")
print()
print(baglanti)
print()
print("=" * 70)
print("Bu hücre çalıştığı sürece sunucu açık. Durdurmak için ⏹ düğmesine bas.")

try:
    import threading
    threading.Thread(target=lambda: [None for _ in tunel.stdout], daemon=True).start()
    while sunucu.poll() is None:
        time.sleep(30)
    print("Sunucu durdu! Günlük:")
    print(open("/content/sunucu.log").read()[-3000:])
except KeyboardInterrupt:
    sunucu.terminate(); tunel.terminate()
    print("Sunucu kapatıldı.")
"""

GUNLUK = """
#@title 🛠️ Sorun olursa: sunucu günlüğünü göster
print(open("/content/sunucu.log").read()[-5000:])
"""


def main() -> None:
    hucreler = [md(GIRIS), kod(GPU, "gpu"), kod(KURULUM, "kurulum")]
    dosya_hucreleri = []
    for ad in SUNUCU_DOSYALARI:
        icerik = (KOK / "sunucu" / ad).read_text(encoding="utf-8")
        dosya_hucreleri.append(f"%%writefile /content/foto_dans/{ad}\n{icerik}")
    hucreler.append(md("### 3️⃣ Sunucu dosyaları\nAşağıdaki hücreler sunucu kodunu diske yazar. Dokunmana gerek yok, sadece çalıştır."))
    hucreler += [kod(h) for h in dosya_hucreleri]
    hucreler += [kod(BASLAT, "baslat"), kod(GUNLUK, "gunluk")]

    defter = {
        "nbformat": 4, "nbformat_minor": 0,
        "metadata": {
            "accelerator": "GPU",
            "colab": {"provenance": [], "gpuType": "T4"},
            "kernelspec": {"name": "python3", "display_name": "Python 3"},
            "language_info": {"name": "python"},
        },
        "cells": hucreler,
    }
    hedef = KOK / "colab" / "FotoDans.ipynb"
    hedef.parent.mkdir(exist_ok=True)
    hedef.write_text(json.dumps(defter, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("yazıldı:", hedef)


if __name__ == "__main__":
    main()
