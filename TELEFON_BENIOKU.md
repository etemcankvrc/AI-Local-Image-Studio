# 📱 AI Local Image Studio — Telefon uygulaması

[English](PHONE_SETUP.md) · [Turkish](TELEFON_BENIOKU.md)

Telefondan, PC'deki programı **her yerden** kullanırsın (ev Wi-Fi'ı şart değil, mobil veri de olur).
Menüler PC'dekiyle aynı: **Üret · Düzenle · Video · Büyüt · Sonuçlar**. İş PC'de yapılır, sonuç telefona gelir;
telefonda **Kaydet / Paylaş** ile galeriye alınır. Galeriden seçtiğin resim doğrudan düzenleyiciye ya da
resimden videoya gider.

| Bölüm | Free | PRO |
|---|---|---|
| Görsel üretme (model, LoRA, oran, adet, kalite, yaratıcılık, 5. adım) | ✅ | ✅ |
| Görsel × 2 büyütme (Real-ESRGAN) | ✅ | ✅ |
| Galeriden düzenleyici | — | ✅ |
| Resimden video | — | ✅ |
| Video büyütme (galeriden ya da PC'deki son video) | — | ✅ |

## Kurulum (bir kez, yaklaşık 5 dakika, ücretsiz)

Telefon, PC'ni senin kendi küçük Cloudflare worker'ın üzerinden bulur. Worker yalnızca "PC'ye şu an hangi adresten
ulaşılır" bilgisini tutar; görseller asla içinden geçmez. Herkes kendi worker'ını kurar, kimse başkasınınkini kullanmaz.

1. cloudflare.com'da ücretsiz hesap aç.
2. **Workers & Pages → Create → Worker** → bir ad ver (ör. `ails-phone`) → **Deploy**.
3. Programda **Ağ sunucusu** penceresi → **💾 Worker kodunu kaydet**. Cloudflare'de **Edit code** → her şeyi
   kaydedilen dosyanın içeriğiyle değiştir → **Deploy**.
4. **Storage & Databases → KV → Create namespace** → ad: `AILS_PHONE`.
5. Worker'ın → **Settings → Bindings → Add → KV namespace** → *Variable name*: **`AILS_PHONE`** → namespace'i seç → **Save**.
6. Worker adresini (`https://ails-phone.<adın>.workers.dev`) programdaki **Telefon sunucun** alanına yapıştır →
   **Test** → **📱 Her yerden telefon erişimi**'ni işaretle → **Uygula**.
   İlk seferde *cloudflared* (Cloudflare'in ücretsiz tünel programı, ~60 MB, Apache-2.0) indirilir.
7. Çıkan **QR kodu** telefonla okut, açılan sayfayı ana ekrana ekle:
   - Android / Chrome: ⋮ → **Ana ekrana ekle**
   - iPhone / Safari: Paylaş → **Ana Ekrana Ekle**

Bundan sonra PC açık ve program çalıştığı sürece uygulama her yerden bağlanır. **Anahtar değiştirilmedikçe** bağlantı
aynı anahtarla devam eder; PC'de **Yeni anahtar** üretilirse telefon yeni anahtarı ister.

Güvenlik: Her istek anahtarla korunur, anahtarsız hiçbir şey çalışmaz. Görseller ve videolar doğrudan telefon ile PC
arasında (Cloudflare tüneli içinde, https) gider. Worker anahtarın kendisini bilmez, yalnızca ondan türetilmiş bir kimlik
ile PC'nin güncel adresini tutar.

## Tünel açılmıyorsa

- **"Tünel açılıyor"da takılı kalıyor:** Ağ günlüğüne bak. `cloudflared indirilemedi` ya da `Tünel adres alamıyor`
  yazıyorsa sebebi orada görürsün (çoğunlukla güvenlik programı/güvenlik duvarı ya da UDP engeli).
- **cloudflared indirmesi takılıyorsa:** İndirme artık kaldığı yerden sürer ve birkaç kez dener. Yine de inmezse,
  `cloudflared-windows-amd64.exe`'yi elle indirip (GitHub: cloudflare/cloudflared sürümleri) **`cloudflared.exe`** adıyla
  veri klasöründeki **`models\_tools\`** altına koy; program onu kullanır.
- **Güvenlik programı (ör. Kaspersky):** İmzasız kurulumun başka bir exe (cloudflared.exe) indirip çalıştırmasını
  engelleyebilir. Kurulum klasörü, veri klasörü ve `cloudflared.exe` için istisna ekle.

## Sınırlar

- PC kapalıysa ya da program çalışmıyorsa uygulama "PC'ye ulaşılamıyor" der ve 15 sn'de bir yeniden dener.
- Telefondan gönderilen dosya en fazla 70 MB (Cloudflare'in ücretsiz istek sınırı yüzünden).
- Düzenleyicide fırçayla alan boyama telefonda yok; onun yerine "Yalnızca ilgili yeri değiştir" otomatik bölge kullanılır.
- Video LoRA'sı telefondan seçilemez (PC'deki varsayılan ayarlar kullanılır).
- Sonuçlar ayrıca PC'de her zamanki klasörlere ve galeriye kaydedilir.
