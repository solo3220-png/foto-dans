import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

/// Colab'da çalışan Foto Dans sunucusuyla konuşan istemci.
class SunucuHatasi implements Exception {
  SunucuHatasi(this.mesaj);
  final String mesaj;
  @override
  String toString() => mesaj;
}

class IsDurumu {
  IsDurumu({required this.durum, required this.ilerleme, required this.mesaj});

  factory IsDurumu.jsondan(Map<String, dynamic> j) => IsDurumu(
        durum: j['durum'] as String? ?? 'bilinmiyor',
        ilerleme: (j['ilerleme'] as num?)?.toDouble() ?? 0,
        mesaj: j['mesaj'] as String? ?? '',
      );

  /// bekliyor | calisiyor | bitti | hata
  final String durum;
  final double ilerleme;
  final String mesaj;

  bool get bitti => durum == 'bitti';
  bool get hata => durum == 'hata';
}

class Baglanti {
  Baglanti(this.taban, this.anahtar);

  final Uri taban;
  final String anahtar;

  /// Colab'ın verdiği "https://xxx.trycloudflare.com?anahtar=..." satırını çözer.
  static Baglanti? coz(String metin) {
    final uri = Uri.tryParse(metin.trim());
    if (uri == null || !(uri.scheme == 'https' || uri.scheme == 'http') || uri.host.isEmpty) {
      return null;
    }
    final anahtar = uri.queryParameters['anahtar'];
    if (anahtar == null || anahtar.isEmpty) return null;
    final taban = Uri(scheme: uri.scheme, host: uri.host, port: uri.hasPort ? uri.port : null);
    return Baglanti(taban, anahtar);
  }

  Uri _adres(String yol) => taban.replace(path: yol);
  Map<String, String> get _basliklar => {'X-Anahtar': anahtar};

  static String _hataMesaji(http.BaseResponse yanit, String govde) {
    try {
      final detay = (jsonDecode(govde) as Map<String, dynamic>)['detail'];
      if (detay is String) return detay;
    } catch (_) {}
    if (yanit.statusCode == 404 || yanit.statusCode >= 500) {
      return 'Sunucuya ulaşılamadı (${yanit.statusCode}). Colab açık mı? Bağlantı değişmiş olabilir.';
    }
    return 'Sunucu hatası (${yanit.statusCode})';
  }

  Future<Map<String, dynamic>> _getJson(String yol) async {
    final http.Response yanit;
    try {
      yanit = await http.get(_adres(yol), headers: _basliklar).timeout(const Duration(seconds: 20));
    } on SocketException {
      throw SunucuHatasi('İnternet bağlantısı yok ya da sunucu kapalı.');
    } on TimeoutException {
      throw SunucuHatasi('Sunucu cevap vermedi. Colab sekmesi açık mı?');
    }
    if (yanit.statusCode != 200) throw SunucuHatasi(_hataMesaji(yanit, utf8.decode(yanit.bodyBytes)));
    return jsonDecode(utf8.decode(yanit.bodyBytes)) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> saglik() => _getJson('/saglik');

  Future<String> isOlustur({
    required String fotoYolu,
    required String muzikYolu,
    required String tur,
    String stil = 'zipla',
    int sureSiniri = 60,
    bool vokalAyir = true,
  }) async {
    final istek = http.MultipartRequest('POST', _adres('/isler'))
      ..headers.addAll(_basliklar)
      ..fields['tur'] = tur
      ..fields['stil'] = stil
      ..fields['sure_siniri'] = '$sureSiniri'
      ..fields['vokal_ayir'] = '$vokalAyir'
      ..files.add(await http.MultipartFile.fromPath('foto', fotoYolu))
      ..files.add(await http.MultipartFile.fromPath('muzik', muzikYolu));
    final http.StreamedResponse yanit;
    try {
      yanit = await istek.send().timeout(const Duration(minutes: 5));
    } on SocketException {
      throw SunucuHatasi('Dosyalar gönderilemedi: internet bağlantısını kontrol et.');
    } on TimeoutException {
      throw SunucuHatasi('Dosyalar gönderilirken zaman aşımı oldu.');
    }
    final govde = await yanit.stream.bytesToString();
    if (yanit.statusCode != 200) throw SunucuHatasi(_hataMesaji(yanit, govde));
    return (jsonDecode(govde) as Map<String, dynamic>)['id'] as String;
  }

  Future<IsDurumu> durum(String id) async => IsDurumu.jsondan(await _getJson('/isler/$id'));

  Future<File> videoIndir(String id, File hedef) async {
    final istemci = http.Client();
    try {
      final istek = http.Request('GET', _adres('/isler/$id/video'))..headers.addAll(_basliklar);
      final yanit = await istemci.send(istek);
      if (yanit.statusCode != 200) {
        throw SunucuHatasi(_hataMesaji(yanit, await yanit.stream.bytesToString()));
      }
      final cikis = hedef.openWrite();
      await yanit.stream.pipe(cikis);
      return hedef;
    } finally {
      istemci.close();
    }
  }
}
