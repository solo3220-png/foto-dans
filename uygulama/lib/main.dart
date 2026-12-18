import 'dart:async';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:gal/gal.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:video_player/video_player.dart';

import 'sunucu.dart';

void main() => runApp(const FotoDansUygulamasi());

class FotoDansUygulamasi extends StatelessWidget {
  const FotoDansUygulamasi({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Foto Dans',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(colorSchemeSeed: Colors.deepPurple, brightness: Brightness.dark),
      home: const AnaSayfa(),
    );
  }
}

const dansStilleri = {
  'zipla': ('Zıpla', Icons.arrow_upward),
  'salla': ('Salla', Icons.swap_horiz),
  'disko': ('Disko', Icons.nightlife),
};

class AnaSayfa extends StatefulWidget {
  const AnaSayfa({super.key});

  @override
  State<AnaSayfa> createState() => _AnaSayfaDurumu();
}

class _AnaSayfaDurumu extends State<AnaSayfa> {
  static const _baglantiAnahtari = 'sunucu_baglantisi';

  final _baglantiKutusu = TextEditingController();
  Baglanti? _baglanti;
  String? _baglantiDurumu;
  bool _baglantiDeneniyor = false;

  String? _fotoYolu;
  String? _muzikYolu;
  String? _muzikAdi;
  String _tur = 'dudak';
  String _stil = 'zipla';
  double _sureSiniri = 30;
  bool _vokalAyir = true;

  bool _calisiyor = false;
  IsDurumu? _isDurumu;
  String? _hata;
  File? _video;
  VideoPlayerController? _oynatici;

  @override
  void initState() {
    super.initState();
    SharedPreferences.getInstance().then((ayarlar) {
      final kayitli = ayarlar.getString(_baglantiAnahtari);
      if (kayitli != null && mounted) {
        _baglantiKutusu.text = kayitli;
        _baglantiyiDene();
      }
    });
  }

  @override
  void dispose() {
    _baglantiKutusu.dispose();
    _oynatici?.dispose();
    super.dispose();
  }

  void _mesaj(String metin) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(metin)));

  Future<void> _baglantiyiDene() async {
    final b = Baglanti.coz(_baglantiKutusu.text);
    if (b == null) {
      setState(() {
        _baglanti = null;
        _baglantiDurumu = 'Bağlantı geçersiz. Colab\'daki 🔗 satırını olduğu gibi yapıştır.';
      });
      return;
    }
    setState(() => _baglantiDeneniyor = true);
    try {
      final bilgi = await b.saglik();
      (await SharedPreferences.getInstance()).setString(_baglantiAnahtari, _baglantiKutusu.text.trim());
      setState(() {
        _baglanti = b;
        _baglantiDurumu = bilgi['dudak_senkronu'] == true
            ? 'Bağlandı ✓'
            : 'Bağlandı ✓ (dudak senkronu kurulu değil, sadece dans çalışır)';
      });
    } catch (e) {
      setState(() {
        _baglanti = null;
        _baglantiDurumu = '$e';
      });
    } finally {
      if (mounted) setState(() => _baglantiDeneniyor = false);
    }
  }

  Future<void> _fotoSec() async {
    final dosya = await FilePicker.pickFile(type: FileType.image);
    if (dosya?.path != null) setState(() => _fotoYolu = dosya!.path);
  }

  Future<void> _muzikSec() async {
    final dosya = await FilePicker.pickFile(type: FileType.audio);
    if (dosya?.path != null) {
      setState(() {
        _muzikYolu = dosya!.path;
        _muzikAdi = dosya.name;
      });
    }
  }

  Future<void> _olustur() async {
    final b = _baglanti;
    if (b == null || _fotoYolu == null || _muzikYolu == null) return;
    await _oynatici?.dispose();
    setState(() {
      _calisiyor = true;
      _hata = null;
      _video = null;
      _oynatici = null;
      _isDurumu = IsDurumu(durum: 'bekliyor', ilerleme: 0, mesaj: 'Dosyalar gönderiliyor');
    });
    try {
      final id = await b.isOlustur(
        fotoYolu: _fotoYolu!,
        muzikYolu: _muzikYolu!,
        tur: _tur,
        stil: _stil,
        sureSiniri: _sureSiniri.round(),
        vokalAyir: _vokalAyir,
      );
      var hataSayisi = 0;
      while (true) {
        await Future<void>.delayed(const Duration(seconds: 3));
        if (!mounted) return;
        try {
          final d = await b.durum(id);
          hataSayisi = 0;
          setState(() => _isDurumu = d);
          if (d.bitti) break;
          if (d.hata) throw SunucuHatasi(d.mesaj);
        } on SunucuHatasi {
          rethrow;
        } catch (_) {
          // kısa internet kesintilerinde hemen vazgeçme
          if (++hataSayisi > 10) rethrow;
        }
      }
      setState(() => _isDurumu = IsDurumu(durum: 'bitti', ilerleme: 1, mesaj: 'Video indiriliyor'));
      final klasor = await getApplicationDocumentsDirectory();
      final video = await b.videoIndir(id, File('${klasor.path}${Platform.pathSeparator}foto-dans-$id.mp4'));
      VideoPlayerController? oynatici;
      if (Platform.isAndroid || Platform.isIOS) {
        oynatici = VideoPlayerController.file(video);
        await oynatici.initialize();
        await oynatici.setLooping(true);
        await oynatici.play();
      }
      setState(() {
        _video = video;
        _oynatici = oynatici;
      });
    } catch (e) {
      setState(() => _hata = '$e');
    } finally {
      if (mounted) setState(() => _calisiyor = false);
    }
  }

  Future<void> _galeriyeKaydet() async {
    final video = _video;
    if (video == null) return;
    try {
      if (!await Gal.hasPermission(toAlbum: true)) await Gal.requestPermission(toAlbum: true);
      await Gal.putVideo(video.path, album: 'Foto Dans');
      _mesaj('Galeriye kaydedildi 🎉');
    } catch (e) {
      _mesaj('Kaydedilemedi: $e');
    }
  }

  Future<void> _paylas() async {
    final video = _video;
    if (video == null) return;
    await SharePlus.instance.share(ShareParams(files: [XFile(video.path)]));
  }

  Future<void> _videoyuAc() async {
    final video = _video;
    if (video != null) await launchUrl(Uri.file(video.path));
  }

  @override
  Widget build(BuildContext context) {
    final hazir = _baglanti != null && _fotoYolu != null && _muzikYolu != null && !_calisiyor;
    return Scaffold(
      appBar: AppBar(title: const Text('🎤💃 Foto Dans')),
      body: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 600),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              _baglantiKarti(),
              const SizedBox(height: 12),
              _dosyalarKarti(),
              const SizedBox(height: 12),
              _ayarlarKarti(),
              const SizedBox(height: 16),
              FilledButton.icon(
                onPressed: hazir ? _olustur : null,
                icon: const Icon(Icons.auto_awesome),
                label: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Text(_calisiyor ? 'Hazırlanıyor…' : 'Videoyu Oluştur'),
                ),
              ),
              if (!hazir && !_calisiyor)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    _baglanti == null
                        ? 'Önce sunucuya bağlan.'
                        : 'Bir fotoğraf ve bir şarkı seç.',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ),
              const SizedBox(height: 16),
              _sonucBolumu(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _baglantiKarti() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('1. Sunucu bağlantısı', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            TextField(
              controller: _baglantiKutusu,
              decoration: const InputDecoration(
                hintText: 'https://….trycloudflare.com?anahtar=…',
                border: OutlineInputBorder(),
                isDense: true,
              ),
              onSubmitted: (_) => _baglantiyiDene(),
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                OutlinedButton(
                  onPressed: _baglantiDeneniyor ? null : _baglantiyiDene,
                  child: Text(_baglantiDeneniyor ? 'Deneniyor…' : 'Bağlan'),
                ),
                const SizedBox(width: 12),
                if (_baglantiDurumu != null)
                  Expanded(
                    child: Text(
                      _baglantiDurumu!,
                      style: TextStyle(color: _baglanti != null ? Colors.greenAccent : Colors.orangeAccent),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _dosyalarKarti() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('2. Fotoğraf ve şarkı', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                InkWell(
                  onTap: _calisiyor ? null : _fotoSec,
                  borderRadius: BorderRadius.circular(12),
                  child: Container(
                    width: 110,
                    height: 140,
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: Theme.of(context).colorScheme.outline),
                    ),
                    clipBehavior: Clip.antiAlias,
                    child: _fotoYolu == null
                        ? const Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [Icon(Icons.add_a_photo, size: 36), SizedBox(height: 6), Text('Fotoğraf')],
                          )
                        : Image.file(File(_fotoYolu!), fit: BoxFit.cover),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      OutlinedButton.icon(
                        onPressed: _calisiyor ? null : _muzikSec,
                        icon: const Icon(Icons.library_music),
                        label: const Text('Şarkı seç (MP3)'),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        _muzikAdi ?? 'Şarkı seçilmedi',
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        _tur == 'dudak'
                            ? 'İpucu: yüzün net ve karşıdan göründüğü bir fotoğraf seç.'
                            : 'İpucu: boydan ya da belden yukarı, tek kişilik bir fotoğraf seç.',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _ayarlarKarti() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('3. Ne yapsın?', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'dudak', icon: Icon(Icons.mic), label: Text('Şarkı söylesin')),
                ButtonSegment(value: 'dans', icon: Icon(Icons.music_note), label: Text('Dans etsin')),
              ],
              selected: {_tur},
              onSelectionChanged: _calisiyor ? null : (s) => setState(() => _tur = s.first),
            ),
            const SizedBox(height: 12),
            if (_tur == 'dans')
              Wrap(
                spacing: 8,
                children: [
                  for (final e in dansStilleri.entries)
                    ChoiceChip(
                      avatar: Icon(e.value.$2, size: 18),
                      label: Text(e.value.$1),
                      selected: _stil == e.key,
                      onSelected: _calisiyor ? null : (_) => setState(() => _stil = e.key),
                    ),
                ],
              )
            else
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Vokali müzikten ayır'),
                subtitle: const Text('Ağız sadece şarkıcının sesine göre hareket eder'),
                value: _vokalAyir,
                onChanged: _calisiyor ? null : (v) => setState(() => _vokalAyir = v),
              ),
            const SizedBox(height: 8),
            Text('Şarkının ilk ${_sureSiniri.round()} saniyesi'),
            Slider(
              value: _sureSiniri,
              min: 10,
              max: 180,
              divisions: 17,
              label: '${_sureSiniri.round()} sn',
              onChanged: _calisiyor ? null : (v) => setState(() => _sureSiniri = v),
            ),
            if (_tur == 'dudak' && _sureSiniri > 60)
              Text(
                'Uzun şarkılarda şarkı söyletme birkaç dakikadan uzun sürebilir.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
          ],
        ),
      ),
    );
  }

  Widget _sonucBolumu() {
    if (_hata != null) {
      return Card(
        color: Theme.of(context).colorScheme.errorContainer,
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: SelectableText('Olmadı 😕\n$_hata'),
        ),
      );
    }
    final d = _isDurumu;
    if (_calisiyor && d != null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          LinearProgressIndicator(value: d.durum == 'bekliyor' ? null : d.ilerleme),
          const SizedBox(height: 8),
          Text(d.mesaj, textAlign: TextAlign.center),
        ],
      );
    }
    final video = _video;
    if (video == null) return const SizedBox.shrink();
    final oynatici = _oynatici;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (oynatici != null)
          GestureDetector(
            onTap: () => setState(() => oynatici.value.isPlaying ? oynatici.pause() : oynatici.play()),
            child: AspectRatio(aspectRatio: oynatici.value.aspectRatio, child: VideoPlayer(oynatici)),
          ),
        const SizedBox(height: 12),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            if (Platform.isAndroid || Platform.isIOS)
              FilledButton.tonalIcon(
                onPressed: _galeriyeKaydet,
                icon: const Icon(Icons.download),
                label: const Text('Galeriye kaydet'),
              )
            else
              FilledButton.tonalIcon(
                onPressed: _videoyuAc,
                icon: const Icon(Icons.play_circle),
                label: const Text('Videoyu aç'),
              ),
            FilledButton.tonalIcon(
              onPressed: _paylas,
              icon: const Icon(Icons.share),
              label: const Text('Paylaş'),
            ),
          ],
        ),
        if (!(Platform.isAndroid || Platform.isIOS))
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: SelectableText('Kaydedildi: ${video.path}', textAlign: TextAlign.center),
          ),
      ],
    );
  }
}
