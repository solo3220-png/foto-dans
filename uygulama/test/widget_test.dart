import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:foto_dans/main.dart';
import 'package:foto_dans/sunucu.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  test('Colab bağlantısı çözülür', () {
    final b = Baglanti.coz('  https://abc-def.trycloudflare.com?anahtar=XyZ_12  ')!;
    expect(b.taban.toString(), 'https://abc-def.trycloudflare.com');
    expect(b.anahtar, 'XyZ_12');
    expect(Baglanti.coz('abc'), isNull);
    expect(Baglanti.coz('https://abc.trycloudflare.com'), isNull);
  });

  testWidgets('Ana sayfa açılır', (tester) async {
    SharedPreferences.setMockInitialValues({});
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(const FotoDansUygulamasi());
    await tester.pump();
    expect(find.text('Videoyu Oluştur'), findsOneWidget);
    expect(find.text('Önce sunucuya bağlan.'), findsOneWidget);
    await tester.tap(find.text('Dans etsin'));
    await tester.pump();
    expect(find.text('Disko'), findsOneWidget);
  });
}
