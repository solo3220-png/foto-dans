# 🎤💃 Foto Dans

Fotoğrafını ve bir şarkı yükle; uygulama fotoğraftaki kişiyi **şarkıyı söylerken** ya da **müziğin ritmine göre dans ederken** gösteren bir video üretsin.

- 📱 **Android** uygulaması ve 💻 **Windows** programı
- 💸 **Tamamen ücretsiz**: video, Google Colab'ın ücretsiz GPU'sunda üretilir
- 🖥️ Bilgisayar gerekmez, her şey telefondan yapılabilir

## Kurulum (telefondan)

### 1) Uygulamayı indir
GitHub'da bu deponun **Releases → son-surum** sayfasından:
- Android: `FotoDans.apk` dosyasını indir ve kur (bilinmeyen kaynaklara izin vermen gerekebilir)
- Windows: `FotoDans-Windows.zip` dosyasını indir, klasöre çıkar, `foto_dans.exe`'yi çalıştır

Koda her yeni değişiklik gönderildiğinde GitHub Actions uygulamayı otomatik olarak yeniden derler ve bu sayfayı günceller.

### 2) Ücretsiz sunucuyu başlat (Google Colab)
1. [colab/FotoDans.ipynb](colab/FotoDans.ipynb) dosyasını Colab'da aç:
   - Depo **herkese açıksa**: https://colab.research.google.com/github/solo3220-png/foto-dans/blob/main/colab/FotoDans.ipynb
   - Depo **gizliyse**: dosyayı GitHub'dan indir, sonra Colab'da **Dosya → Not defteri yükle** ile aç
2. **Çalışma zamanı → Çalışma zamanı türünü değiştir → T4 GPU**
3. **Çalışma zamanı → Tümünü çalıştır**
4. En altta çıkan **🔗 BAĞLANTI** satırını kopyala

### 3) Kullan
1. Uygulamada bağlantıyı **Sunucu bağlantısı** kutusuna yapıştır ve **Bağlan**'a bas
2. Fotoğraf ve şarkı seç
3. **Şarkı söylesin** ya da **Dans etsin**'i seç, **Videoyu Oluştur**'a bas
4. Video hazır olunca galeriye kaydet ya da paylaş

> Colab'ın ücretsiz sürümü bir süre kullanılmayınca (ya da sekme kapanınca) kapanır. O zaman son hücreyi yeniden çalıştırıp **yeni bağlantıyı** uygulamaya yapıştırman yeterli.

## Özellikler

| Mod | Ne yapar | Arkadaki teknoloji |
|---|---|---|
| Şarkı söylesin | Yüzü şarkıya göre canlandırır: dudaklar, baş ve göz hareketleri | [SadTalker](https://github.com/OpenTalker/SadTalker) + GFPGAN (yüz iyileştirme) + [Demucs](https://github.com/adefossez/demucs) (vokal ayırma) |
| Dans etsin | Kişiyi arka plandan ayırır, müziğin vuruşlarına göre zıplatır, sallar, disko ışıkları yakar | [rembg](https://github.com/danielgatis/rembg) + [librosa](https://librosa.org) (ritim bulma) |

## Proje yapısı

```
uygulama/   Flutter uygulaması (Android + Windows)
sunucu/     Colab'da çalışan FastAPI sunucusu
  app.py         API: /saglik, /isler, /isler/{id}, /isler/{id}/video
  dudak.py       Şarkı söyletme (SadTalker)
  dans_basit.py  Ritme göre dans
  yamala.py      SadTalker'ı güncel Python'la çalıştıran küçük düzeltmeler
colab/      Colab not defteri (araclar/defter_olustur.py ile üretilir)
```

Sunucu kodunu değiştirirsen not defterini yeniden üret: `python araclar/defter_olustur.py`

## Sorumlu kullanım
Sadece **kendi fotoğrafını** ya da **izni olan kişilerin** fotoğraflarını kullan. Başkalarını kandırmak için sahte video üretmek suç olabilir. Şarkıların telif hakları sahiplerine aittir.

Not: SadTalker ve GFPGAN'ın lisansları ticari kullanımı kısıtlayabilir; uygulamayı ticari olarak yayınlamadan önce lisanslarını kontrol et.
