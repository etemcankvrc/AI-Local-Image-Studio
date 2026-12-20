# AI Local Image Studio · Free v3.0.2

**[Windows kurulumu · Free v3.0.2 (EXE)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_Setup_v3.0.2_FREE.exe)**
**[Free kaynak kodları · v3.0.2 (ZIP)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_3.0.2_FREE.zip)**

[Sürüm etiketi v3.0.2](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/tag/v3.0.2) · [Tüm sürümler](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases)

## Free v3.0.2 · Windows açılış düzeltmesi

Studio, ekran kartını algılarken geçersiz kayıt defteri girdilerini artık atlıyor. Böylece Windows’ta bu girdiler yüzünden ana pencere açılmadan yaşanan çökme giderildi.

ComfyUI modülü yüklenemediğinde de Studio açılır ve dahili motoru kullanabilirsin. Ana pencere başlatılamazsa hata iletisinde günlük dosyasının konumunu görebilirsin. Önce veri klasöründeki `logs\startup.log` dosyasına bak. Veri klasörüne erişilemediyse `%LOCALAPPDATA%\AI Local Image Studio\logs\startup.log` dosyasını kontrol et. Hata satırlarını paylaşmadan önce kişisel bilgilerini kaldır.

## Free v3.0.0 yenilikleri

### Tek karakter için sekiz açı

![Karakter açılarını eşleştirme örneği](media/profiles-v3.gif)

**ComfyUI → Görsel üretimi → FLUX.2 Klein 4B** yolunu izle. Karakter profilini açıp sahne şablonu seç. Örneğin sağdan boydan çekimde **İki referans** seçeneği sağ vücut görünümünü sağ portreyle eşleştirir. Üretimden önce kullanılacak açıları kontrol edebilirsin.

- Sekiz şablonla portre, boydan çekim ve önden ya da arkadan T pozu hazırla. İstemi ve çözünürlüğü değiştirebilirsin.
- Üç LoRA’ya kadar ayrı güç ayarla. Portre gücünü ayrıca belirle veya aynı seed ile tek çekimi LoRA açık ve kapalı karşılaştır.
- Alttaki küçük resimlerden birini seç. İstemi veya LoRA gücünü değiştirip yalnızca o açıyı tekrar üret. İsteğe bağlı yüz düzeltme 1024 × 1024 alanda çalışır ve arkadan çekimleri atlar.
- Tam ComfyUI ekranında JSON ve PNG şablonlarındaki görsel girişlerini ve çıktı düğümlerini kontrol et. Bazı şablonlar ek düğüm gerektirir.

### Windows kurulumu

![Kurulum adımları](media/setup-v3.gif)

**Windows kurulumu · Build 9** ile beyaz arka plan, zor okunan klasör yolları ve görünmeyen onay kutusu yazıları düzeltildi. İlk v3.0.0 kurulum dosyasını indirdiysen EXE’yi yeniden indir.

Türkçe, İngilizce, Almanca veya Korece seç. Uygulamayı ve verileri ayrı klasörlere kurabilirsin. Setup, boş model ve referans klasörleri dahil 41 yolu hazırlar. Güncelleme mevcut veri yolunu korur. Free ve Pro için ayrı uygulama klasörleri kullan.

Python ortamı ilk açılışta hazırlanır. İnternet gerekebilir. Modeller, ComfyUI sunucusu ve üçüncü taraf düğümleri ayrıca indirilir. Kendi lisansları geçerlidir. Yalnızca güvendiğin akışları kullan. GIF’ler örnek verilerle hazırlanmış temsili anlatımlardır.

> 🇬🇧 English overview: **[README.md](README.md)**

Görsel üretimi, LoRA eğitimi ve yüz ile el düzeltme işlemleri kendi bilgisayarında çalışır.

> 💛 **PRO sürüm (tek seferlik satın alma — 15 $, abonelik yok):** bu depoda olmayan ayrı araçlar ekler:
> - ✏️ **Görüntü düzenleyici** — resmi tek cümleyle değiştirir, sadece istediğin yer değişir; **kadrajı genişlet** ile resmi istediğin yöne büyütür, yapay zeka yeni alanı uyumlu boyar.
> - 🔍 **AI büyütme** — bulanıklığı, gürültüyü ve JPEG bloklarını temizler, kendi görsel modelinle gerçek detay ekler.
> - 🎬 **Görselden video** (yerelde çalışır), **video büyütme** ve **video LoRA eğitimi**.
> - 🧰 **Dataset Studio** — yapay zeka küratörü (Qwen3-VL) amacına uyan resimleri seçer, internetten daha fazlasını arar, küçük ama iyi olanları büyütür, ayrıntılı açıklamalar yazar (makyaj dahil) ve eğitim süresi önerir.
> - ⚖️ **Kendi kendine öğrenen hakem** — sonucu senin herhangi bir dilde yazdığın kontrollere göre 1–10 puanlar.
> - 📱 **Telefonda PRO** — düzenleyici, kadraj genişletme, görselden video ve video büyütme; iş bilgisayarında yapılır.
>
> Bu depodaki açık kaynak sürüm tek başına tamamen kullanılabilir: üretim, istem yazarı, LoRA eğitimi, 📦 model yöneticisi, 🙂 yüz ve el düzeltme stüdyosu, ağ sunucusu ve telefon uygulaması (telefondan LoRA eğitimi dahil). 👉 **[PRO'yu al — 15 $, tek seferlik](https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143)**
>
![PRO araçlarının hareketli önizlemesi](media/promo_pro_preview.gif)

## 🚀 Kurulum — hangisini çalıştırmalı?

**1. Windows kurulumu**

**[Windows kurulumu · Free v3.0.2 (EXE)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_Setup_v3.0.2_FREE.exe)**

Kurulumu tamamladıktan sonra programı Başlat menüsünden veya masaüstü kısayolundan açabilirsin.

**2. Kaynak kodu çalıştırma**

**[Free kaynak kodları · v3.0.2 (ZIP)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_3.0.2_FREE.zip)**

Zip'i bir yere çıkar, klasörün içinde `python ai_local_image_studio.py` çalıştır (Python 3.10+).

Free v3.0.2 içinde: görsel üretimi, LoRA eğitimi, 📦 model yöneticisi, 🙂 yüz ve el düzeltme stüdyosu ve telefon uygulaması (telefondan LoRA eğitimi dahil). Düzenleyici, AI büyütme, görselden video ve Dataset Studio **[PRO sürümde](https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143)**.

İlk açılışta program dosyaların nereye kaydedileceğini sorar ve kendi ortamını orada kurar.

## v2.1.1 — telefon QR kodu düzeltmesi

- **QR kod geri geldi:** Ağ penceresinde bazı kurulumlarda (Windows kurulumu ya da tünel aracı önceden inmişse) QR kod görünmüyordu. QR artık programın kendi ortamında çiziliyor ve yeniden görünüyor.
- **Model ekleme rehberleri:** FLUX.2, Qwen-Image, FLUX.3, SD 1.5 / SDXL modelleri ve video LoRA'ları için adım adım rehber: **[MODEL_EKLEME.md](MODEL_EKLEME.md)**

## 📦 Kendi modellerini ekle

FLUX.2 [klein] 9B, FLUX.2 [dev], Qwen-Image, FLUX.3 ya da Civitai'den herhangi bir SD 1.5 / SDXL modelini kendin ekleyebilirsin; video LoRA'ları da (PRO). Adım adım indirme komutları ve her modelde nelerin çalıştığı: **[MODEL_EKLEME.md](MODEL_EKLEME.md)**

## Arayüz örnekleri

![Koyu temalı görsel üretim ekranı, sıra ve galeri](media/studio-234.gif)

### Model yöneticisi

![Görsel modeller ve yüz ile el algılama bileşenleri](media/models-234.gif)

- **Model yöneticisi:** İndirilebilen her şey tek pencerede, sekmelere ayrılmış: Motor · Görsel · LLM (metin) · VLM (görsel analiz) · Büyütme · Yüz/el, açıklamalar. Her satırda boyut, lisans, bilgisayarında çalışıp çalışmayacağı ve ne işe yaradığı yazar. Daha fazla görsel analiz (Qwen3-VL 2B–30B, Qwen2.5-VL, Gemma 3) ve metin modeli eklendi.

### Telefondan LoRA eğitimi

![Veri seti seçimi, eğitim ilerlemesi ve sonuçları kaydetme](media/phone-234.gif)

- **Telefondan eğitim:** Yeni **Eğitim** sekmesi telefondaki fotoğrafları bilgisayardaki veri setine gönderir, LoRA eğitimini başlatır ve son örnek görselle ilerlemeyi gösterir.

### Yüz ve el düzeltme

![Yüz seçimi, elle kutu çizme ve sonucu kaydetme](media/refine-234.gif)

- **Yüz & El Düzeltme Stüdyosu (FREE'de de var):** Bulanık ya da bozuk yüz ve eller yeniden çizilir. Yüzler ve eller kendiliğinden bulunup kutulanır (Y1, Y2… / E1…); düzeltilecekleri işaretle, istersen her yüze bir LoRA seç ve **İşle**'ye bas. Sadece o bölge yeniden çizilir, resmin geri kalanı değişmez. **Basılı tut, karşılaştır** orijinali gösterir, kaçırılan eli fareyle kutulayabilirsin, **Yeni tohumla tekrar dene** başka bir sürüm verir.
- **Telefonda yüz düzeltme:** Oluştur ekranında 🙂 Yüz düzeltme kutusu, Büyütme sekmesinde yüz ve el düzeltme kartı.

## v1.8.1'de yeni — LoRA silme düzeltmesi, eğitimde canlı önizleme, kararlı yapılar

- **LoRA silme düzeltildi:** artık yalnızca programın eğittiği değil, **kendi eklediğiniz LoRA'ları da** silebilirsiniz. Dosya silmeden önce serbest bırakılıp taşıma birkaç kez denenir; yüklü bir LoRA artık silmeyi engellemez. Silinenler yine `loras\.trash`'e taşınır, üzerine yazılmaz.
- **Eğitim penceresi — canlı önizleme:** üretilen son örnek görsel artık doğrudan eğitim panelinde görünür; altında **"sonraki örnek ~X sonra"** geri sayımı vardır.
- **Karakter LoRA eğitimi:** açıklama zaten tetik kelimeyle başlıyorsa tetik **ikinci kez eklenmez** (`tetik, tetik woman …` tekrarı önlendi).
- **Daha kararlı yapılar:** pencereler (eğitim, ağ vb.) sorunsuz açılır; beklenmeyen bir hata artık programı kapatmak yerine mesaj gösterir ve `logs\gui_errors.log`'a yazılır.

## v1.4.8'de yeni — açılan listeler kesilmiyor, eğitim hızı ölçülüyor, anatomide yüz gizleme

- **Açılan listeler artık yazıyı kesmiyor:** programdaki bütün seçim listeleri açılınca en uzun satır kadar genişler (ekrana sığacak kadar). 6. bölümdeki model satırlarının sonu (boyut, uyum, açıklama) artık okunur.
- **Gerçek eğitim hızı ölçülür:** her derin eğitimde adım başına süre (hazırlık ve ara kayıtlar hariç) veri klasöründeki `logs\train_speed.json` dosyasına yazılır. Veri seti hazırlama araçları eğitim süresini buna göre önerebilir.
- **Veri setinden gelen eğitim önerisi:** bir veri setinde önerilen eğitim ayarları (`train_hint`: model, süre, ara kayıt, yüz gizleme) varsa, 🎓 Eğitim / Görsel Analiz'de seçilince mod "Derin" olur ve bu değerler ayarlara yazılır (log'da yazar, sonra değiştirebilirsiniz).
- **Etiketler eğitim metnine girer:** veri setindeki görsellerin `tags` alanı (ör. "full body, side view, standing") eğitim metnine eklenir; açıklamada zaten geçenler tekrar eklenmez.
- **Anatomi eğitiminde yüzleri gizle:** "🙈 Yüzleri gizle" artık Anatomi'de de çalışır. Yüzler bulanıklaştırılır ve öğretilmez, bedenler tam öğretilir; LoRA belirli bir yüzü öğrenmez. Mekân'da eskisi gibi insanlar az öğretilir.

## v1.4.7'de yeni — eğitim tüm görselleri kullanır, ilk açılışta lisans onayı

- **Eğitimde görsel sınırı kalktı.** Binlerce görsel yüklenince eğitim yalnızca ~956 görsel alıyordu: RAM'i korumak için 1000 görsellik bir sınır vardı (okunamayanlar da düşülünce 956 kalıyordu). Artık veri setindeki **her görsel** kullanılır.
  - Hazırlanan eğitim verisi önce RAM'de tutulur; RAM'e sığmayan kısmı geçici olarak veri klasöründeki `tmp\train_cache` içine yazılır ve eğitim bitince (ya da durdurulunca) silinir. Log'da "💾 Büyük veri seti: … diske yazılıyor" satırı görünür.
  - Aynı açıklama bir kez kodlanır; metin önbelleği de sınırlıdır, böylece binlerce görselde RAM dolmaz.
  - Disk dolmak üzereyse eğitim o ana kadar hazırlananlarla sürer ve log'da yazar.
- **İlk açılışta lisans onayı.** Program ilk açılışta (ve kullanım koşulları değişirse bir kez daha) modellerin lisanslarını ve **SD 1.5 / SDXL'in OpenRAIL kullanım kısıtlamalarını** (lisansın Ek A'sındaki 11 madde: yasa dışı kullanım, reşit olmayanlara zarar, karalama / taciz, kişisel veriyle zarar, ayrımcılık…) gösterir. "Okudum, kabul ediyorum" işaretlenmeden devam edilmez. Kabul tarihi saklanır ve Lisanslar penceresinde (başlığın yanındaki **📜** düğmesi) görünür.
- **`LICENSES` klasörü:** tüm lisans metinleri program klasöründe; `THIRD_PARTY_NOTICES.md` hangi bileşenin hangi lisansla nereden geldiğini listeler. İndirilen her modelin klasörüne de `LICENSE_<ad>.txt` konur (daha önce indirilmiş modellere de).
- İndirme onay penceresinde her modelin lisansı yazar; OpenRAIL modelleri için kısıtlamalar hatırlatılır.

## v1.4.6'da yeni — üretimde canlı sayaç

- Görsel üretilirken sayaç her saniye ilerler: "Adım 3/25 • geçen 2:40 • adım başı ~42 sn, kalan ~15:24". İlk adım bitene kadar "ilk adım hazırlanıyor…" yazar, böylece yavaş kartlarda program donmuş gibi görünmez.
- Bir adım 15 saniyeden uzun sürerse log'da tahmini süre ve hızlandırma önerisi çıkar (ör. 4 GB VRAM'de SDXL).

## v1.4.5'te yeni — model indirirken internet kesilmez

- Hugging Face'in yeni indirme yöntemi (Xet) her dosyayı aynı anda çok sayıda bağlantıyla parça parça indiriyordu. Bazı ev modemleri bu kadar bağlantıda tıkanıp bilgisayarın tüm internetini kesiyordu. Artık düz indirme kullanılıyor: dosya başına tek bağlantı, aynı anda en fazla 2 dosya.
- Bağlantı koparsa indirme hemen başarısız olmaz: 5 sn, 15 sn, 30 sn, sonra dakikada bir olmak üzere 6 kez kaldığı yerden yeniden denenir. Log'da "🌐 Bağlantı koptu — … kaldığı yerden devam edilecek" yazar. Durdur her an çalışır.
- Yarım kalan dosyalar silinmez; bir sonraki denemede kaldığı yerden devam edilir.

## v1.4.4'te yeni — "İşlem bittiğinde bilgisayarı kapat" eğitimde de çalışır

- Önceden yalnızca görsel üretiminden sonra kapatıyordu. Artık eğitim (hafif / derin / kendi kendine öğrenme) ve görsel okuma bitince de kapatır.
- Süreli eğitimde (ör. 500 dk) süre dolunca LoRA kaydedilir, sonra 60 saniyelik kapatma sayacı başlar; açılan pencereden ya da kutunun işaretini kaldırarak iptal edilebilir.
- **Durdur**'a basarsan ya da eğitim hatayla biterse bilgisayar kapatılmaz.

## v1.4.3'te yeni — kolajda her görsel ve her kare için sen karar verirsin

- Kolaj penceresinde artık her görselin kendi seçimi var:
  - **Kareye tıkla:** o kare alınmaz (gri ✕); tekrar tıkla, geri alınır. Örn. ikiye bölünmüş bir görselden yalnızca birini al.
  - **Görselin altındaki düğme:** ✂ Kes → 🖼 Kesme (tek görsel olarak kalsın) → ✕ Çıkar.
  - **Elle bölme:** kesim yanlışsa ya da hiç bulunamadıysa ┃ 2 (yan yana), ━ 2 (üst üste), ╋ 4 (2×2), ━ 3 (üst üste); ↺ otomatiğe döner. Elle kesim en yakın düz dikişe oturtulur.
  - Altta sonuç canlı görünür: "N yeni görsel • N kesilmeden kalır • N çıkarılır". **✂ Seçtiğim gibi uygula** ile uygulanır. "Hepsini çıkar" / "Hepsi kesilmeden kalsın" tek tıkla hepsine.
- **2×2 ızgaralar daha iyi bulunuyor:** seri çekim gibi birbirine çok benzeyen karelerde orta dikiş zayıf kaldığı için 4 yerine 2 kare çıkıyordu. Artık her satırda aynı yerde çıkan düz çizgi de kesim sayılıyor (test: 18 ızgaradan 6 → 17 doğru).
- Otomatik kesim tek kare bırakıyorsa (görselin neredeyse tamamı) artık kesim sayılmaz.
- Önizlemede gösterilen kutular, kesimde aynen kullanılır.

## v1.4.2'de yeni — kolajlar okunmadan önce sorulur

- **🔍 Şimdi oku** artık önce kolaj / bölünmüş ekran kontrolü yapar, sonra okur. Kes dersen yalnızca kareler okunur, asılları okunmaz.
- Kolaj sorusunun penceresini kapatmak artık "Kalsın" sayılmaz: karar verilmemiş kalır ve eğitim başlarken yeniden sorulur.
- Sıra her yerde aynı: **içe aktarma → kolaj sorusu → okuma**. İçe aktarmadan hemen sonraki otomatik okuma aynı soruyu ikinci kez sormaz.

## v1.4.1'de yeni — yapay zeka yazdığına sadık kalır

- Prompt'u hazırlayan yapay zeka (LLM) artık yazdığını aynen çevirir: kişi, sayı, renk, kıyafet, yaş, milliyet / köken ve yer aynı anlamda kalır. Söylemediğin yer, eşya, hikâye, kültür ya da milliyet eklemez.
- **Kısa istek → kısa prompt:** kelime sınırı yazdığın kelime sayısına göre ayarlanır (3 kelimeye en fazla ~20 kelime, uzun bir tarife ~60–90 kelime).
- Program yapay zekanın yazdığını ayrıca kendisi denetler:
  - "asyalı bir kadın" yazdın ve YZ "Turkish woman" dediyse "Asian woman" olarak düzeltilir. İstemediğin bir milliyet eklendiyse çıkarılır, istediğin atlandıysa geri eklenir. Türkçe, İngilizce, Almanca ve Korece yazılan ~30 milliyet / köken tanınır. "Japon bahçesi" gibi kişi olmayan kullanımlara dokunulmaz.
  - YZ kısa isteğe uzun yazarsa eklediği ayrıntıları aynı YZ'ye bir kez daha sildirir. Bu da olmazsa ana konu başta kalacak şekilde kısaltılır.
  - Her düzeltme log'da 🛠 / 🧹 / ✂ işaretiyle yazar.
- "Özel Talimat" alanına yazdığın milliyet de geçerli sayılır (ör. "asyalı olsun").
- Son prompt'u yine de görüp düzeltmek istersen: "👁️ Üretmeden önce prompt'u göster".

## v1.4.0'da yeni — görsel modelleri ve LoRA'lar ağda

LLM gibi görsel modelleri ve LoRA'lar da artık ağda paylaşılabilir. İki yön de var:

**1) Bu bilgisayar sunucu olsun** (4. bölüm → **🌐 Ağ sunucusu…**, varsayılan kapalı)
- **Yalnızca bu bilgisayar** (127.0.0.1, anahtarsız: bu PC'deki uygulamalar için; tarayıcıdaki web sayfalarından gelen istekler reddedilir) ya da **Ev / ofis ağım** (yalnızca 192.168.x / 10.x / 172.16–31.x adresleri, erişim anahtarı gerekir; Docker'da çalışan uygulamalar, ör. Open WebUI, için de bunu seçin).
- Port varsayılan **7860**. Anahtar "Yeni anahtar" ile değiştirilir, "Kopyala" ile alınır. Pencerede bağlanılacak adres yazar (ör. `http://192.168.1.20:7860`).
- Üretim bu bilgisayarın modelleri, ayarları, Bellek Koruyucusu ve LoRA'larıyla yapılır. İstekler sırayla işlenir; bilgisayar meşgulse (ör. eğitim) sırada bekler, iş yarıda kesilmez.
- Görseller sunucuda da `outputs\network\` klasörüne kaydedilir.
- **Diğer cihazlardan gönderilen LoRA'lar** (kapatılabilir): yalnızca geçerli `.safetensors` LoRA'lar kabul edilir, tam modeller reddedilir, sağlama toplamı kontrol edilir, en fazla 2 GB. `addons\network\` klasörüne kaydedilir; aynı LoRA ikinci kez gönderilmez.
- Windows ilk açılışta güvenlik duvarı izni sorar: yalnızca **Özel ağlar** işaretli olsun. Portu internete (modem port yönlendirme) asla açmayın.

**2) Bu program başka bilgisayarın sunucusunu kullansın** (4. bölüm → **Görsel motoru → ➕ Ağdaki bir sunucuyu ekle…**)
- Adres (`192.168.1.20:7860`) ve anahtar yazılır; seçim hatırlanır ve açılışta yeniden bağlanılır.
- Görsel modeli listesinde sunucunun kurulu modelleri **🌐** ile görünür. Bu bilgisayara model ya da motor indirilmez, hiçbir şey yüklenmez; zayıf bir dizüstü bile kullanabilir.
- Prompt yine bu bilgisayarın LLM'iyle hazırlanır (ya da ağdaki Ollama ile). LoRA / Kart seçiminde hem bu bilgisayarın hem sunucunun LoRA'ları görünür (sunucudakiler **🌐 ağdaki**). Buradaki bir LoRA seçilirse sunucuya **bir kez** gönderilir.
- Üretilen görseller bu bilgisayarın çıktı klasörüne kaydedilir (bilgilerinde hangi sunucuda üretildiği yazar). **Durdur** sunucudaki işi de durdurur.
- "Bu bilgisayar"a geri dönülünce her şey eskisi gibi yerelde çalışır.

**Diğer uygulamalar** (Open WebUI, SillyTavern, Krita eklentileri…) da bağlanabilir:
- **Automatic1111 uyumlu API:** `/sdapi/v1/txt2img`, `/sdapi/v1/sd-models`, `/sdapi/v1/loras`, `/sdapi/v1/progress`, `/sdapi/v1/interrupt`. LoRA prompt içinde `<lora:ad:0.8>` yazımıyla seçilir.
- **OpenAI görsel API'si:** `/v1/images/generations` ve `/v1/models`.
- Anahtar `Authorization: Bearer <anahtar>` olarak ya da parola olarak (kullanıcı adı fark etmez) verilir.

## v1.3.5'te yeni — kolaj / bölünmüş ekran kontrolü

- Tek görselde birden fazla kare olan görseller (kolajlar, yan yana ya da üst üste bölünmüş ekranlar, bölünmüş ekranlı videolardan çıkan kareler) eğitimi bozar: model bu düzeni de öğrenir ve görselleri bölmeli çizer.
- Program artık bu görselleri bulur ve küçük önizlemeleriyle gösterir (kırmızı çerçeveler = kesilecek kareler). Seçenekler:
  - **✂ Kes, ayrı görseller yap:** her kare ayrı bir görsel olarak veri setine eklenir (veri setinin adıyla), yani bir resimden birden fazla eğitim verisi çıkar. Ayırıcı beyaz/siyah şeritler kırpılır; iç içe düzenler (ör. solda büyük, sağda iki küçük) de ayrılır. "Şundan küçük görselleri atla" boyutundan küçük kareler alınmaz. Yeni kareler otomatik açıklanır.
  - **Çıkar:** eğitimden çıkarılır. **Kalsın:** kalır (bunlar için bir daha sorulmaz).
  - Kontrol, içe aktarma (klasör, dosya, video, internet) bittiğinde, **🔍 Şimdi oku**'ya basınca ve eğitim başlarken yapılır; her zaman okumadan önce. Eğitim başlarken **Eğitimi başlatma** da seçilebilir. Pencereyi kapatırsanız karar verilmemiş sayılır ve sonra yine sorulur.
  - Çıkarılan dosyalar silinmez, veri setinin `excluded` klasörüne taşınır. Kendi klasörünüzden bağlantı olarak eklenen dosyalara hiç dokunulmaz, yalnızca veri setinden çıkarılır.
  - Algılama ek model indirmez; görüntünün ortasındaki düz, tam boy sınırlara ve tek renkli ayırıcı şeritlere bakar. Tuğla, fayans gibi desenler kolaj sayılmaz. Nadiren yanılabilir; bu yüzden dosya adları gösterilir ve karar size bırakılır.

## v1.3.5'te yeni — eğitim modelini sen seçersin

- Derin modda **Model** seçimi eklendi. LoRA bir modelin iç yapısına göre öğrenildiği için yalnızca o model ailesinde çalışır; artık hangisi için eğitileceğini sen seçiyorsun:

| Model | Gereken | Not |
|---|---|---|
| SD 1.5 | 4 GB VRAM ya da CPU | Kendi eklediğin SD 1.5 modelleriyle de çalışır |
| SDXL | ≥ 10 GB VRAM | 1024 px'te eğitir |
| FLUX.2 [klein] 4B | ≥ 12 GB VRAM | *klein base 4B* üzerinde eğitilir (bir kez ~7.8 GB, Apache-2.0), hızlı FLUX.2 ile kullanılır |
| Z-Image | ≥ 16 GB VRAM | *Z-Image base* üzerinde eğitilir (bir kez ~12.3 GB, Apache-2.0), Z-Image-Turbo ile kullanılır |

  - **RAM destekli eğitim (🐢):** ekran kartı tam hız için yetmiyorsa (ör. 4 GB kartta FLUX.2) model RAM'de tutulur ve ekran kartına parça parça taşınır (blok takası). Metin modeli de aynı yöntemle okunur. Çalışır ama birkaç kat yavaştır. En az 3.5 GB VRAM'li NVIDIA kart ve yeterli RAM gerekir: SDXL 16 GB, FLUX.2 24 GB, Z-Image 28 GB.
  - Bunları da karşılamayan seçenek ⛔ ile gösterilir ve başlatılmaz (çökme yok). Eğitim sırasında bellek yetmezse daha düşük çözünürlükle yeniden denenir.
  - Base modelden yalnızca dönüştürücü indirilir; VAE ve metin kodlayıcı kurulu modelden alınır. Metin kodlayıcı metinler okunduktan sonra bellekten silinir, böylece FLUX.2 eğitimi 12 GB'a sığar.
  - Her modelin LoRA'sı ayrı dosyaya kaydedilir (`ad_sdxl`, `ad_flux2`, `ad_zimage`); aynı veri setiyle farklı modellerde eğitim birbirini ezmez.
- **LoRA uyumluluğu artık ağırlıklara bakılarak belirleniyor.** Önceden FLUX.1, Wan (video), Qwen-Image gibi başka modellerin LoRA'ları FLUX.2 / Z-Image için "uygun" görünebiliyordu. Şimdi FLUX.2 4B, FLUX.2 9B/dev, FLUX.1, Z-Image, Wan ve Qwen-Image LoRA'ları ayrılıyor; uymayanlar "Bu modele uyanlar" filtresinde gizleniyor.
- **LoRA çökmesi düzeltildi:** modelde karşılığı olmayan bir LoRA artık işi durdurmuyor; atlanıp log'a yazılıyor.
- **RAM:** Windows için ayrılan %20 sabit pay kaldırıldı (bkz. üstte).

## v1.3.5'te yeni — kendi modelin

- Civitai, Hugging Face ya da başka bir yerden indirdiğin **tek dosyalık SD 1.5 / SDXL modellerini** (`.safetensors`) `addons\models\` klasörüne koy. Model listesinde **📦 ad [SD 1.5]** gibi görünür.
  - Kalite ayarları, örnekleyiciler, LoRA'lar, yüz ve el düzeltici, ikinci geçiş ve büyütme bu modellerle de çalışır.
  - Program bu modelleri **indirmez**. Sitelere bağlantı ya da arama yoktur, yalnızca senin koyduğun dosyalar okunur.
  - `.ckpt` / `.pt` dosyaları içlerinde kod taşıyabildiği için **hiç açılmaz**. Log'da "kullanılmadı" yazar; aynı modelin `.safetensors` sürümünü indir.
  - Desteklenmeyenler (log'da nedeniyle yazar): SD 2.x, SDXL refiner, inpainting modelleri, tek dosyalık FLUX / SD3 modelleri, VAE'si olmayan eksik dosyalar.
  - İlk kullanımda bir kez lisans uyarısı çıkar: bu modellerin bir kısmı ticari kullanıma kapalıdır, lisansı kontrol etmek kullanıcının sorumluluğundadır.
  - Modeli açmak için aynı mimarideki programın modeli kuruluysa onun ayar dosyaları kullanılır. Kurulu değilse yalnızca ayar dosyalarından oluşan **~4 MB'lık bir paket** (ağırlık yok) onayınla indirilir: `models\configs\`.
  - Tam modeli yanlışlıkla `addons\` köküne koyarsan program onu LoRA sanmaz, yine model olarak gösterir ve log'da doğru yerini söyler.
- İngilizce arayüzde kolaj sorusunun metni görünmüyordu (yalnızca anahtar adı çıkıyordu); düzeltildi.

## v1.3.0'da yeni — yüz modu

- **👤 Yüz (bir kişi ya da karakter)** türü eklendi. Mekân modunun tersidir: her görselden yalnızca yüz (saçla birlikte) kesilip öğretilir.
  - Yüzler, Yüz ve El Düzeltici'nin YuNet algılayıcısıyla bulunur. Her görselden en büyük yüz alınır. Yüz bulunamayan ya da 40 pikselden küçük yüzü olan görseller atlanır ve log'da sayısı yazar.
  - Kesitte yüz ve saç tam ağırlıkla öğretilir; arka plan, boyun ve kıyafet çok az (0.2) öğretilir.
  - Ayna kullanılmaz: saç ayrımı, ben gibi asimetrik ayrıntılar kimliğin parçasıdır.
  - Eğitim açıklama kullanmaz; her kesit "tetikleyici, close-up face portrait" metniyle öğretilir. Bu yüzden derin modda Florence-2 gerekmez.
  - Derin modda, veri seti başına bir kez sorulur: yüzler sizin, izin veren kişilerin ya da hayali karakterlerin mi? Gerçek kişileri izinleri olmadan taklit etmek için kullanmayın.
  - Hafif modda kelime kartı yüz ve saç özelliklerini toplar (saç rengi, göz rengi, gözlük, çil…). LLM'den kişiyi tanımlaması istenmez.

## v1.2.1'de yeni — mekânda çevre öne çıkar, LoRA'lar korunur

- **Mekân eğitiminde yüzler gizlenir** ("🙈 Yüzleri gizle, çevreyi öne çıkar", Mekân + Derin modda varsayılan açık):
  - Her görseldeki yüzler bulunur (Yüz ve El Düzeltici'nin YuNet algılayıcısı; kurulu değilse onayla kurulur) ve tanınmayacak biçimde bulanıklaştırılır.
  - Yüz bölgeleri eğitimde hiç öğretilmez. Böylece LoRA ne gerçek yüzleri ne de bulanık yüzleri öğrenir.
  - İnsan gövdeleri az öğretilir (ağırlık 0.35), çevre tam ağırlıkla öğretilir. Sonuç: LoRA sokakları, binaları, ışığı öğrenir; yoldan geçenleri öğrenmez.
  - Mekânın kelime kartına insanla ilgili kelimeler (adam, kadın, yürüyen, kalabalık…) girmez.
  - Görsellerin büyük kısmı insan olan kesitler atlanır.
- **Var olan LoRA asla ezilmez.** Bir veri setinin türü değişince ya da aynı etiket başka bir veri setinde kullanılınca eğitim kaldığı yerden devam edemez. Önceki sürüm bu durumda eski LoRA'nın üstüne yazıyordu. Artık eski dosya olduğu gibi kalır, yeni eğitim yeni bir adla kaydedilir (ör. `istanbul_sokak_place.safetensors`) ve log'da yazar.
- **LoRA penceresinde "Sil" kalıcı silmez.** Dosya, bilgi dosyası ve örnek görselleriyle `loras\.trash\<tarih-saat>\` klasörüne taşınır; geri almak için oradan `loras\` içine taşımak yeterli. Onay penceresinde artık silinecek şeyin LoRA mı kelime kartı mı olduğu ve dosya adı yazıyor (kart ve LoRA aynı adı taşıyabildiği için).
- **Gizlenen LoRA'lar belirtilir.** "Bu modele uyanlar" filtresinde seçili modele uymayan LoRA'lar (ör. SDXL seçiliyken SD 1.5 LoRA'ları) gizlenir. Pencere artık kaç tanesinin gizlendiğini söylüyor; silinmiş sanılmasın.

## v1.2.0'da yeni — videodan veri seti, öğretilen tür, sağlam ilk kurulum

- **Ne öğretilecek?** Eğitim penceresinde her veri setinin türü seçilir: 🎨 Stil, 🏙️ Mekân / şehir, 🧸 Konu / nesne / karakter, 🧍 İnsan anatomisi / poz. Artık bir şehir ya da anatomi için "stil" denmez.
  - Tür, eğitimi de değiştirir. Stil ve anatomide görseller aynalanarak da öğretilir. Mekân ve konuda ayna kullanılmaz: tabelalar ve trafik ters dönmez, asimetrik detaylar korunur. Mekânda geniş video kareleri iki uçtan da öğretilir. Anatomi daha düşük öğrenme hızıyla, daha yumuşak öğretilir.
  - Tetikleyici kelime türe göre: stilde `manga_tarzi style`, diğerlerinde `istanbul_sokak`.
  - Hafif mod artık "kelime kartı" üretir ve türe uygun kelimeleri seçer: mekânda mimari, sokak ve ışık; anatomide poz ve bakış açısı (+ kaçınılacak anatomi hataları); konuda ortak görünüm özellikleri.
  - LoRA seçme penceresi ve ana ekran türü gösterir (ör. "🏙️ Program · Mekân", "📝 Kart · Mekân"). Arama kutusu tür adıyla da arar.
- **Videodan veri seti:** "Klasörden al…" ya da "Dosya seç…" ile seçilen yerde video varsa önce sorulur.
  - **Evet** derseniz her videodan en fazla seçilen sayıda (30–400, varsayılan 120) kare alınır. Video eşit parçalara bölünür ve her parçadan en net kare seçilir. Kararmış ya da düz geçişler, bulanık bölümler ve bir öncekiyle neredeyse aynı sahneler atlanır. 4K kareler 1920 piksele küçültülür.
  - **Hayır** derseniz videolar atlanır.
  - Video okumak için OpenCV gerekir (Apache-2.0, ~40 MB). Kurulu değilse onayla kurulur.
- **Dosyalar veri setinin adıyla kaydedilir:** `istanbul_sokak_0001.jpg`, `istanbul_sokak_0002.jpg` … Bilgisayardan, internetten ve videodan gelenlerin hepsi böyle adlandırılır. Var olan dosya asla ezilmez.
- **Otomatik açıklama:** İçe aktarma bitince açıklaması olmayan yeni görseller (video kareleri dahil) hemen Florence-2 ile okunur. Görsel motoru henüz kurulu değilse açıklamalar BAŞLAT'ta yazılır.
- **İlk kurulum (Python'u yeni kurulmuş bilgisayar):**
  - Program kendi ortamını kurmadan önce sorar: **programa özel Python 3.12** (önerilen; ~45 MB: `uv` aracı + Python, lisanslar MIT/Apache-2.0 ve PSF) ya da bilgisayardaki Python. Programa özel Python veri klasörüne (`runtime\python`) kurulur. Windows'a, PATH'e ve kayıt defterine bir şey yazılmaz. Microsoft Store'un Python güncellemeleri ya da çok yeni bir Python sürümü programın ortamını bozamaz.
  - Bilgisayardaki Python çok yeni, çok eski ya da 32 bit ise program bunu söyler ve programa özel Python'u önerir.
  - Bilgisayardaki Python'la kurulum başarısız olursa program programa özel Python'la yeniden denemeyi teklif eder.
  - pip önce güncellenir. Hazır paketler (wheel) tercih edilir, derleme gerektiren kaynak paketlere gidilmez. Antivirüs bir dosyayı kilitlerse bir kez daha denenir.
  - Her adım ve pip'in bütün çıktısı **`logs\setup.log`** dosyasına yazılır. Hata penceresinde pip'in asıl hata satırları ve olası çözüm görünür: uzun dosya yolu, antivirüs kilidi, bu Python için hazır paket olmaması, HTTPS tarama.
  - Hata sonrası konsolda çıkan "application has been destroyed" yazısı giderildi.
  - Veri klasörü taşınırsa programa özel Python'un yolu otomatik düzeltilir. Motorun yeniden indirilmesi gerekmez.
- **"HF_TOKEN" uyarısı gizlendi.** Bu bir hata değil: Hugging Face sunucusu hesapsız indirmelerde bu notu gönderiyor, indirme hesapsız da çalışıyor. Hugging Face hesabınız varsa isterseniz kendi `HF_TOKEN` ortam değişkeninizi tanımlayabilirsiniz; program onu kullanır.
- Ana ekrandaki turuncu buton artık "🧠 EĞİTİM / GÖRSEL ANALİZ". LoRA butonu "🧩 LoRA / Kart" oldu.

## v1.1.0'da yeni — LoRA, görsel okuma ve kendi kendine öğrenme

- **v2 / v3 ifadeleri kaldırıldı.** Görsel Düzenleme Stüdyosu butonları da kaldırıldı; ileride paketleyiciyle eklenecek.
- **🧩 LoRA / Stil** (1. bölüm): seçme penceresi açar.
  - Arama kutusu ve filtre var: bu modele uyanlar, programın ürettikleri, benim eklediklerim, stil kartları.
  - Her LoRA'nın gücü ayrı ayarlanır. En fazla 6 seçim yapılabilir.
  - LoRA'nın hangi modele ait olduğu dosyanın yalnızca başı okunarak anlaşılır (SD 1.5 / SDXL / diğer).
  - Uymayanlar ⚠ ile gösterilir ve üretimde atlanır.
  - Programın ürettiği LoRA'ların tetikleyici kelimesi prompt'a kendiliğinden eklenir. Stil kartlarının tarz kelimeleri de prompt'a, kaçınılacakları negatife eklenir.
  - LoRA kullanmak için küçük **PEFT** paketi (Apache-2.0, ~1 MB) gerekir; ilk kullanımda onayla kurulur. Program açıkken kurulursa bir kez yeniden başlatma ister.
- **Görselleri otomatik okuma:** Açıklaması olmayan görseller **Florence-2** (Microsoft, MIT, ~0,5–0,9 GB, onayla iner) ile yazıya dökülür. Elle açıklama yazmak gerekmez. 6. bölümden de indirilebilir/silinebilir.
- **Stil Öğrenme penceresi artık gerçekten çalışıyor.** Üç mod var:
  - **Hafif — stil kartı:** Görsellerin ortak tarzı kelimelere dökülür. LLM çalışıyorsa o yazar, yoksa en sık geçen tarz kelimeleri seçilir. Her modelle çalışır.
  - **Derin — stil eğitimi (LoRA):** Veri setiyle bir LoRA eğitilir (SD 1.5, 4 GB VRAM'de çalışır). Bitiş için "ben durdurana kadar" ya da süre sınırı seçilir. Her ara kayıtta LoRA kaydedilir ve istenirse örnek görsel galeriye düşer. Durdurunca son hâl kaydedilir; yeniden başlatınca kaldığı yerden devam eder.
  - **🧠 Kendi kendine öğrenme — ödül/ceza:**
    - Galerideki **👍 / 👎** butonlarıyla puan verilir (bir kez daha basınca puan geri alınır).
    - Aynı prompt için 👍 ve 👎 alan görseller **Diffusion-DPO** ile karşılaştırılır: 👍 ödül, 👎 ceza.
    - **Otomatik hakem** açıksa program aynı prompt'la iki görsel üretir, yüz netliği, el algısı, keskinlik ve pozlamaya bakarak iyisini ödüllendirir, kötüsünü cezalandırır.
    - Sonuç birikerek **"AILS tercih" LoRA'sına** kaydedilir. Gelişmiş Ayarlar'dan SD 1.5'e otomatik uygulanır (güç ayarlı).
- 4 GB için bellek dostu eğitim: görüntü kodları ve metinler önceden hesaplanır, VAE ve metin kodlayıcı RAM'e alınır, UNet fp16 + gradyan kontrol noktaları kullanılır. DPO, kazanan ve kaybeden için ayrı geri yayılımla yapılır; gradyan, klasik yöntemle birebir aynıdır (testte fark 0).
- Ekran kartı belleği yetmezse eğitim 384 px'te yeniden denenir. RAM azalırsa bellek koruyucu eğitimi durdurur ve son hâli kaydeder.
- 👍 / 👎 butonları galeride görsel bilgisinin sağında. Galeri butonları dar pencerede ya da uzun dillerde kesilmek yerine iki satıra geçer.

## v1.0.3'te yeni — v2 penceresinde internetten arama

- **🔎 Ara ve ekle** (3. İnternet bölümü): yazdığın konuyu **Openverse**'te arar ve bulunan görselleri veri setine ekler.
  - Openverse, Wikimedia, Flickr, müzeler gibi kaynaklardaki **açık lisanslı** görselleri içerir.
  - Varsayılan lisans filtresi yalnızca ticari kullanıma uygun olanlar: CC0, kamu malı, CC BY. İstenirse CC BY-SA da eklenir.
  - Tür seçilebilir: illüstrasyon, sanat eseri, fotoğraf.
  - Her görselin sahibi, lisansı, kaynak sayfası ve atıf metni `dataset.json`'a kaydedilir.
- Türkçe/Korece/Almanca yazılan arama, LLM **zaten çalışıyor ve kuruluysa** İngilizce anahtar kelimelere çevrilir. Bunun için hiçbir şey indirilmez. LLM yoksa metin olduğu gibi aranır.
- **Ağ kuralları:** tek bağlantı, istekler arasında en az 1 sn. Openverse'ün hesapsız kullanım sınırına uyulur: sayfa başına 20 sonuç, saatte yaklaşık 5 arama sayfası. Sınıra gelinince arama durur ve log'da yazar. Sınırı aşmaya çalışılmaz.
- Neden Google/Bing değil: Bing'in arama API'leri 11 Ağustos 2025'te kapatıldı. Google'ın Custom Search API'si yeni müşteri almıyor ve 1 Ocak 2027'de kapanıyor. Google Görseller'i kazımak hem kurallara aykırı hem de telifli görselleri programa çeker.
- Pencere yeniden düzenlendi. Sol sütunda veri seti, bilgisayardan ekleme, eklentiler ve ANALİZİ BAŞLAT var. Sağ sütunda internet ve analiz ayarları var. Pencere artık 125% ölçekli dizüstü ekranlara sığıyor.
- Derin mod açıklamasına not eklendi: gerçek kişilerle yalnızca kendiniz ya da izni olan kişiler için kullanın.

## v1.0.2'de yeni

**Yüz ve el bozulmalarına karşı:**

- **Adım sayıları yükseltildi** ve yeni **Ultra** kalite eklendi. SD 1.5: 20 / 30 / 40 / 50 adım. SDXL: 25 / 35 / 45 / 60 adım.
- **Elle adım sayısı** (Gelişmiş Ayarlar). 0 girilirse kalite ön ayarı kullanılır, 1–150 arası bir sayı ön ayarın yerine geçer.
- **Örnekleyici (sampler):** SD 1.5 / SDXL için varsayılan artık **DPM++ 2M Karras**. Euler a, Euler, UniPC ve modelin kendi örnekleyicisi de seçilebilir. Turbo modeller (Z-Image, FLUX.2 klein) kendi zamanlayıcısını kullanır. Bu modellerde 8–9 adım idealdir, çok daha fazlası genelde fark etmez.
- **İkinci geçiş (hires fix):** görsel ~1,5 kat büyütülüp aynı modelle düşük güçte yeniden çizilir. Küçük yüzler ve parmaklar çok daha düzgün çıkar. *Otomatik* ayarda SD 1.5'te Dengeli ve üstünde, SDXL'de Ultra'da (ve yeterli VRAM'de) açılır. CPU profilinde otomatik olarak kapalıdır.
- **🙂 Yüz ve El Düzeltme Stüdyosu (istem kutusunun altındaki 🧑‍🤝‍🧑 düğmesi):** bulunan her yüz ve el kutulanır ve numaralanır (Y1, Y2… / E1, E2…). Her yüze ayrı LoRA, ağırlık ve prompt seçilir; dedektörün kaçırdığı bozuk ele fareyle kutu çizilir, kutular taşınır ve büyütülür. Yalnızca işaretlenen bölgeler tek tek, yumuşak kenarlı maskeyle yeniden çizilir; ana resim baştan üretilmez. Üretim sırasında hızlı yüz düzeltme de açılabilir.
- **Anatomi negatifleri:** SD 1.5 / SDXL'de "bad hands, extra fingers, fused fingers, poorly drawn face…" gibi negatifler otomatik eklenir. Gelişmiş Ayarlar'dan kapatılabilir.
- LLM artık insan olan görsellerde yüz ve eller için kalite terimleri de ekliyor.
- **💾 Düzeltme öncesi hâlini de kaydet** seçeneğiyle önce/sonra karşılaştırılabilir. Galeride "düzeltme öncesi" diye işaretlenir.
- Görsel bilgisine (PNG) örnekleyici, ikinci geçiş ve düzeltilen yüz/el sayısı da yazılır.

**v2 hazırlığı: 🎨 Stil Öğrenme / Görsel Analiz penceresi** (turuncu buton):

- **Veri seti + stil etiketi** (ör. "manga tarzı") oluşturma ve silme.
- **Bilgisayardan görsel alma:** klasörden (alt klasörler dahil) ya da dosya seçerek.
  - Aynı görseller içeriğinden tanınır ve bir kez eklenir. Bozuk ve küçük görseller atlanır.
  - Görseller varsayılan olarak `datasets\<ad>\images` içine kopyalanır. İstenirse yalnızca dosya konumu tutulur.
- **İnternet, iki ayrı anahtarla:**
  - 🔌 **Çevrimdışı mod** (varsayılan açık): bu bölüm internete hiç bağlanmaz.
  - 🌐 **İnternetten görsel ekle:** yalnızca yapıştırılan doğrudan görsel bağlantılarını indirir. Web sayfası taramaz. Ağı yormamak için tek bağlantı kullanır, istekler arasında en az 1 sn bekler, bir seferde en fazla 500 bağlantı ve görsel başına en fazla 25 MB indirir. Üst üste 5 bağlantı hatasında durur. İlk kullanımda görsel hakları onayı istenir.
- **Analiz ayarları:** hafif (stil kartı) / derin (LoRA eğitimi), temel model, süre ("ben durdurana kadar" ya da dakika), ara kayıt sıklığı, her ara kayıtta örnek görsel. Ayarlar kaydedilir. Analiz motorunun kendisi v2 ile gelecek.
- **Eklentiler (LoRA) klasörü:** `addons\`. Program buraya hiçbir şey indirmez. Kullanıcının koyduğu dosyaların lisans sorumluluğu kullanıcıdadır.

## Çalıştırma

```
python ai_local_image_studio.py
```

Programı başlatmak için bilgisayarda herhangi bir Python 3.10+ (python.org ya da Microsoft Store) yeterlidir. Programın kendi ortamı için ilk açılışta **programa özel Python 3.12** önerilir (bkz. v1.2.0).

## İlk açılışta ne olur?

1. **"Dosyalar nereye kaydedilsin?" penceresi açılır.** Diskler boş alanlarıyla listelenir, en çok yeri olan disk önerilir (ör. `D:\AI Local Image Studio`). Dil de bu pencerede seçilir.
2. Program o klasörde **kendi Python ortamını** kurar (`runtime\venv`). Önce programa özel Python 3.12 isteyip istemediğinizi sorar (önerilen, ~45 MB). Ardından küçük temel paketleri yükler (~40 MB). **Bilgisayardaki genel Python'a hiçbir şey kurulmaz.** Her adım `logs\setup.log` dosyasına yazılır.
3. Arayüz açılır. **Açılışta büyük bir indirme yapılmaz.**
4. İlk görseli ürettiğinde program neyin indirileceğini boyutu ve konumuyla tek bir onay penceresinde gösterir: görsel motoru (PyTorch + diffusers), seçtiğin model ve gerekiyorsa LLM. Onaylarsan devam eder. Aynı şey 6. bölümden tek tek de yapılabilir.

## Tek konum kuralı

Programın indirdiği her şey seçilen veri klasörüne gider:

```
D:\AI Local Image Studio\
  runtime\venv\     ← görsel motoru (PyTorch, diffusers…)
  runtime\python\   ← programa özel Python 3.12 (seçildiyse)
  runtime\tools\    ← uv aracı (programa özel Python'u kuran araç)
  models\           ← görsel modelleri, Real-ESRGAN ve yüz/el algılayıcı (models\detect); her model klasöründe LICENSE_<ad>.txt
  datasets\         ← veri setleri (görseller, video kareleri, açıklamalar, tür — dataset.json)
  addons\           ← kullanıcının koyduğu LoRA eklentileri (program indirmez)
  addons\models\    ← kullanıcının koyduğu tam modeller (tek dosya SD 1.5 / SDXL .safetensors)
  models\configs\   ← kullanıcı modelleri için ayar paketleri (gerekirse, ~4 MB, ağırlık yok)
  loras\            ← programın ürettiği LoRA'lar, kelime kartları ve örnek görseller
  feedback\         ← 👍 / 👎 puanları (ratings.jsonl)
  outputs\          ← üretilen görseller
  cache\            ← Hugging Face önbelleği
  tmp\              ← pip ve indirmelerin geçici dosyaları
  logs\startup.log  ← açılış hataları
  logs\ails.log     ← ayrıntılı log
  logs\setup.log    ← ilk kurulum günlüğü (pip'in tüm çıktısı)
  settings.json
```

- Program klasörüne sadece küçük bir `location.json` yazılır (veri klasörünün yeri). Program klasörü yazılamıyorsa bu dosya `%LOCALAPPDATA%` içine yazılır.
- Veri klasörünü değiştirmek için **6. bölüm → 📁 Veri Klasörü**. Program yeniden başlar ve tüm verileri ilerleme çubuğuyla taşır. Taşıma yarıda kalırsa eski klasör aynen kalır.
- **Ollama'nın kendi model konumu ayarına uyulur.** Ollama kapalıysa program `ollama serve`'ü değil Ollama uygulamasının kendisini (pencere açmadan) başlatır, böylece "Model location" ayarı geçerli olur. LLM modellerinin indiği klasör ve oradaki boş alan 4. bölümde görünür.
- Ollama hâlâ varsayılan C: konumundaysa ve veri klasörü başka bir diskteyse program bir kez "LLM modelleri de veri klasörüne gitsin mi?" diye sorar.
- Ollama hiç kurulu değilse ilk kullanımda (onayla) veri klasörüne kurulur.

## Kurulum güvenliği

- Kurulum ve indirmeden önce **disk alanı kontrolü** yapılır (motor için ~9 GB).
- **Disk dolu** ya da **internet yok** ise program hemen durur ve başka PyTorch sürümü denemez. Sonraki CUDA sürümü yalnızca "bu bilgisayara uygun paket yok" durumunda denenir.
- PyTorch kartın nesline ve sürücü sürümüne göre seçilir: RTX 20/30/40 için cu126 (sürücü 580 ve üzeriyse cu130), RTX 50 için cu128 ve üzeri.
- Motor her kurulumdan sonra **ayrı bir süreçte doğrulanır**. Ana program bozuk bir PyTorch'u asla yüklemez.
- Yarım kalmış veya bozuk kurulum otomatik temizlenir. Program çalışırken motor bozulursa açılışta sıfırlanır ve tek tıkla yeniden kurulur.
- v1.0.0'ın C:'ye bıraktığı bozuk PyTorch ve pip önbelleği bulunursa program bir kez silmeyi teklif eder.

## Ağdaki Ollama (4. bölüm → LLM sunucusu)

> Görsel modelleri ve LoRA'ları ağda paylaşmak için yukarıdaki **"görsel modelleri ve LoRA'lar ağda"** bölümüne bakın.

- Seçenekler: **Bu bilgisayar**, **ağda bulunan bilgisayarlar** veya **elle IP**. Seçim hatırlanır.
- LLM başka bilgisayarda çalışınca bu PC'nin VRAM'inin tamamı görsel modeline kalır.
- Ağdaki bilgisayardaki modeller boşaltılmaz. Orada eksik olan bir model indirilecekse önce sorulur.
- Ağdaki bilgisayara ulaşılamazsa iş çökmez: model yerel Ollama'da da varsa ona geçer, yoksa prompt olduğu gibi kullanılır.
- Diğer bilgisayarda yapılması gerekenler **❔** butonunda yazıyor: Ollama → Settings → "Expose Ollama to the network" ve güvenlik duvarında 11434 portu.

**İnterneti koparmayan tarama kuralları:**
- 254 adresin tamamı taranmaz. Sadece daha önce bilinen sunucular ve Windows'un zaten tanıdığı komşu cihazlar (ARP tablosu, en fazla 10) sırayla, aralarında beklenerek denenir.
- Tarama yalnızca "🔍 Ağda ara"ya basınca yapılır. Bir tek istisna var: yerelde Ollama yoksa açılışta bir kez.
- Ollama'ya giden tüm istekler tek bir kalıcı bağlantıdan geçer. Testte 20 istek tek bağlantı kullandı.
- Ulaşılamayan sunucu 2 → 4 → 8 … en fazla 60 saniye aralıklarla yeniden denenir.
- Yalnızca 192.168.x / 10.x / 172.16–31.x adreslerine bağlanılır.

## Bellek Koruyucu (v1.0.0'dan)

- Profiller: 🟢 Tam GPU / 🔵 Normal / 🟡 Dengeli / 🟠 Düşük VRAM / ⚪ Sadece CPU.
- RAM tavanı ve bekçi thread aktif. VRAM yetmezse alt profile inip aynı görseli tekrar dener.
- Yerel LLM ile görsel modeli hiçbir zaman aynı anda VRAM'de durmaz.

## Modeller (hepsi ticari kullanıma uygun, onaysız indirilebilir)

| Model | Lisans | Not |
|---|---|---|
| Stable Diffusion 1.5 | CreativeML OpenRAIL-M | 4 GB'ta rahat |
| Stable Diffusion XL 1.0 | CreativeML OpenRAIL++-M | 4 GB'ta yavaş, 8 GB+ rahat |
| Z-Image-Turbo | Apache-2.0 | En yüksek kalite, 16 GB+ rahat |
| FLUX.2 [klein] 4B | Apache-2.0 | Çok hızlı, 12–14 GB+ rahat |
| FLUX.1 [schnell] | Apache-2.0 | Klasik FLUX.1, 4 adım; ağır (12B, ~34 GB), ideal 48 GB+ RAM |
| Qwen3 1.7B / 4B / 8B, Qwen2.5 7B (Ollama) | Apache-2.0 | Prompt çevirmeni |
| Real-ESRGAN x2plus | BSD-3-Clause | 2x büyütme |
| OpenCV (opencv-python-headless 4.14) | Apache-2.0 | Yüz/el düzeltici — algılama |
| YuNet yüz algılayıcı (opencv_zoo) | MIT | Yüz/el düzeltici |
| MediaPipe avuç içi algılayıcı (opencv_zoo) | Apache-2.0 | Yüz/el düzeltici |
| lbpcascade_animeface (nagadomi) | MIT | Anime/manga yüzleri |
| Florence-2 base (Microsoft, florence-community) | MIT | Görselleri okuma (açıklama) |
| PEFT (Hugging Face) | Apache-2.0 | LoRA yükleme ve eğitimi |
| uv (Astral) | MIT / Apache-2.0 | Programa özel Python'u kurar (isteğe bağlı) |
| CPython 3.12 (python-build-standalone) | PSF-2.0 | Programa özel Python (isteğe bağlı) |
| OpenCV (aynı paket) + içindeki FFmpeg | Apache-2.0 + LGPL-2.1 (dinamik) | Videodan kare çıkarma |

⚠️ OpenRAIL lisanslarının **kullanım kısıtlamaları** (Ek A) son kullanıcıya da geçer: bu modellerle görsel üreten herkes bu kısıtlamalara uymak zorundadır. Program bu kısıtlamaları ilk açılışta gösterip onaylatır; tüm lisans metinleri `LICENSES` klasöründedir (bkz. `LICENSES/THIRD_PARTY_NOTICES.md`). Programın kaynak kodu **Apache-2.0** lisanslıdır (depodaki [LICENSE](../LICENSE)).

## 4 GB VRAM + 32 GB RAM test listesi

1. İlk açılış: konum penceresinde D: önerildi mi? Seçince program birkaç saniyede açıldı mı?
2. C:'deki boş alanı not et. Testlerin sonunda C: değişmemiş olmalı.
3. SD 1.5 ile ilk görsel. Onay penceresinde motor ve modelin D:'ye ineceği yazmalı. Log'da "✅ Görsel motoru kuruldu: … (CUDA)" görünmeli.
4. SDXL (🟠 Düşük VRAM): sistem donmadan, yavaş ama sonuna kadar gidiyor mu?
5. LLM açıkken log'da "LLM modelleri: D:\…" görünmeli. Qwen3 4B D:'deki Ollama klasörüne inmeli.
6. Başka bir bilgisayarda Ollama varsa: "🔍 Ağda ara" ya da elle IP. İnternet bağlantın kopmamalı.
7. "⬆️ 2x Büyüt", "Bittiğinde bilgisayarı kapat", 4 dil.
8. **v1.0.2 — yüz/el:** SD 1.5, Dengeli, insan olan bir prompt ("sahilde el sallayan bir kadın, tam boy").
   - İlk üretimde onay penceresinde "Yüz ve El Düzeltici (~50 MB)" görünmeli.
   - Log'da sırayla şu satırlar görünmeli: "Kalite: … DPM++ 2M Karras … ikinci geçiş: açık … yüz/el düzeltme: açık", "İkinci geçiş (hires fix): 768×768…", "Yüz/el düzeltici: N yüz, M el bulundu."
   - Gelişmiş Ayarlar'da "Düzeltme öncesi hâlini de kaydet"i açıp önce/sonra karşılaştırın.
9. SDXL + Ultra ve Z-Image ile yüz/el düzeltici. Sistem donmamalı. Bellek yetmezse log'da "ek geçiş atlandı" yazmalı ve görsel yine kaydedilmeli.
10. **Stil Öğrenme penceresi:** bir klasörden görsel alın. Aynı klasörü tekrar alınca hepsi "tekrar" sayılmalı. Çevrimdışı mod açıkken internet bölümü kapalı olmalı.
11. **v1.1.0 — görsel okuma + hafif mod:** 20–30 görsellik bir veri seti → mod "Hafif" → BAŞLAT.
    - Florence-2 onayı çıkmalı.
    - Log'da "Yazılan açıklama: …" ve "🎨 stil kartı kaydedildi" görünmeli.
    - 🧩 LoRA / Stil penceresinde "Stil kartları" filtresinde çıkmalı.
12. **Derin mod (SD 1.5):** Süre sınırı 15–30 dk ile başlatın.
    - Sistem donmamalı.
    - Her ara kayıtta örnek görsel galeriye düşmeli.
    - Durdur'a basınca son hâl kaydedilmeli.
    - LoRA seçme penceresinde "🧠 Program" olarak görünmeli.
13. **Ödül/ceza:** Aynı prompt'la 4–6 görsel üretip bazılarına 👍, bazılarına 👎 verin → mod "🧠 Kendi kendine öğrenme" → BAŞLAT (otomatik hakem açık).
    - "AILS tercih" LoRA'sı oluşmalı.
    - Sonraki SD 1.5 görsellerinde log'da "🧩 LoRA: AILS tercih …" görünmeli.

14. **v1.2.0 — sıfır PC:** Python'u yeni kurulmuş bir bilgisayarda programı açın.
    - "Programa özel Python 3.12" sorusu gelmeli. Evet → `runtime\python` oluşmalı, program açılmalı.
    - Hata olursa pencerede pip'in hata satırları görünmeli. `logs\setup.log` dosyasını gönderin.
15. **Video:** İçinde 1–2 vlog videosu ve birkaç fotoğraf olan bir klasör seçin. Tür: "🏙️ Mekân", etiket: "istanbul sokak".
    - Video sorusu çıkmalı. Evet → log'da "🎬 … N kare eklendi" görünmeli. Dosyalar `istanbul_sokak_0001.jpg` gibi adlandırılmalı.
    - Ardından açıklamalar kendiliğinden yazılmalı.
    - Aynı klasörü tekrar seçip videoya Hayır deyin: "video atlandı" yazmalı.
16. **Türler:** Hafif mod → "🏙️ … kelime kartı (Mekân)" yazmalı. Derin mod → tetikleyici `istanbul_sokak` olmalı (sonunda "style" yok). LoRA penceresinde "🏙️ Program · Mekân" görünmeli.
17. **v1.2.1 — mekân:** İnsanlı sokak görüntülerinden oluşan bir veri seti → tür "🏙️ Mekân", mod "Derin", "🙈 Yüzleri gizle" açık → BAŞLAT.
    - Log'da "🙈 Yüzler gizleniyor: … yüz bulundu" yazmalı.
    - Daha önce aynı etiketle stil LoRA'sı eğittiyseniz log'da "… korunuyor" yazmalı ve eski dosya yerinde durmalı.
18. **Sil:** LoRA penceresinde bir LoRA'yı silin. Dosya `loras\.trash\…` içinde durmalı.
19. **v1.3.0 — yüz modu:** Kendi yüzünüzün 15–30 fotoğrafı → tür "👤 Yüz", mod "Derin" → BAŞLAT.
    - İzin sorusu bir kez çıkmalı.
    - Log'da "👤 N görselde yüz bulunup kesildi" yazmalı. LoRA penceresinde "👤 Program · Yüz" görünmeli.
20. **v1.3.5 — kolaj:** İki-üç kolaj ya da bölünmüş ekran görüntüsünü normal fotoğraflarla birlikte içe aktarın.
    - İçe aktarma bitince önizlemeli soru çıkmalı (kırmızı çerçeveler = kesilecek kareler).
    - "✂ Kes, ayrı görseller yap" → kareler veri setine ayrı görseller olarak eklenmeli ve açıklanmalı, asılları `excluded` klasörüne taşınmalı. "Çıkar" → yalnızca `excluded`'a taşınmalı.
    - Eğitimi başlatırken yeni kolaj varsa aynı soru "Eğitimi başlatma" seçeneğiyle çıkmalı. "Kalsın" dediklerinizi bir daha sormamalı.
21. **v1.3.5 — kendi modelin:** Bir SD 1.5 modelini (`.safetensors`) `addons\models\` içine koyup programı açın.
    - 4. bölümdeki model listesinde "📦 ad [SD 1.5]" görünmeli. LoRA penceresinde görünmemeli.
    - İlk üretimde lisans uyarısı bir kez çıkmalı; görsel üretilmeli ve dosya adında modelin adı olmalı.
22. **v1.4.0 — ağ (iki bilgisayar):** Güçlü PC'de 4. bölüm → "🌐 Ağ sunucusu…" → "Ağ sunucusunu aç" + "Ev / ofis ağım" → Uygula. Güvenlik duvarında yalnızca "Özel ağlar"a izin verin.
    - Log'da adres (ör. `http://192.168.1.20:7860`) yazmalı; 4. bölümde "🌐 sunuluyor: …" görünmeli.
    - Diğer PC'de "Görsel motoru → ➕ Ağdaki bir sunucuyu ekle…" → adres + anahtar. Model listesinde 🌐 modeller görünmeli; o PC'ye hiçbir şey indirilmemeli.
    - O PC'deki bir LoRA'yı seçip üretin: log'da "📤 … gönderiliyor (yalnızca bir kez)" bir kez yazmalı, görseller o PC'nin çıktı klasörüne kaydedilmeli. Sunucuda LoRA `addons\network\` içinde olmalı.
    - Üretim sırasında Durdur → sunucudaki iş de durmalı. Yanlış anahtarla bağlanma reddedilmeli.
23. **v1.4.1 — YZ sadakati:** "Prompt'u yapay zeka hazırlasın" açık, "👁️ Üretmeden önce prompt'u göster" açık.
    - "asyalı bir kadın" → prompt'ta "Asian woman" olmalı, başka milliyet ya da sizin yazmadığınız yer / eşya olmamalı, ~20 kelimeyi geçmemeli.
    - "bir kadın" → prompt'ta hiçbir milliyet olmamalı.
    - Log'da 🛠 / 🧹 / ✂ satırı çıktıysa YZ yanlış yazmış ve program düzeltmiş demektir; o satırları gönderin.

24. **v1.4.7 — lisans onayı:** `location.json` dosyasını yedekleyip içinden `"license_ack"` bölümünü silin, programı açın.
    - Lisans penceresi seçili dilde açılmalı; kutu işaretlenmeden "Kabul et ve devam et" çalışmamalı, "Çıkış" programı kapatmalı.
    - Kabulden sonra bir daha sorulmamalı; başlığın yanındaki 📜 düğmesiyle açılan Lisanslar penceresinde kabul tarihi yazmalı. `models\image\sd15` gibi klasörlerde `LICENSE_….txt` görünmeli.
25. **v1.4.7 — 956 sınırı:** 1000'den fazla görsellik bir veri setiyle Derin mod (SD 1.5, 10–15 dk).
    - Log'daki görsel sayısı veri setindeki sayıyla aynı olmalı; büyük sette "💾 … diske yazılıyor" görünmeli. Eğitim bitince `tmp\train_cache` silinmiş olmalı.

Sorun çıkarsa veri klasöründeki `logs\ails.log` (ilk kurulumda `logs\setup.log`) dosyasını gönderin.

## v1'in bilinen sınırları

- İndirme sırasında DURDUR'a basınca arayüz hemen serbest kalır, ancak o anki dosya arka planda tamamlanabilir. Yarım kalan indirme bir sonraki denemede kaldığı yerden devam eder.
- Paketleme (exe): exe'nin yanında gömülü bir Python gerekir (`python\python.exe`). Program kaynak koddan (`python ai_local_image_studio.py`) çalıştırılırken buna gerek yoktur.
- AMD/Intel ekran kartları v1'de CPU modunda çalışır.
- Programa özel Python, `uv` aracıyla GitHub'daki python-build-standalone sürümlerinden iner. İnternet ya da GitHub'a erişim yoksa program bilgisayardaki Python'la devam eder.
- Videodan kare çıkarma OpenCV'nin içindeki FFmpeg'i kullanır. Çok yeni ya da nadir codec'lerle kaydedilmiş bir video okunamazsa log'da "video okunamadı" yazar.
- Ödül/ceza ile kendi kendine öğrenme yalnızca **SD 1.5** için. Derin modda SDXL / FLUX.2 / Z-Image eğitimi büyük kartlarda tam hızda, küçük kartlarda RAM destekli ve birkaç kat yavaş çalışır.
- Otomatik hakem basit bir ölçüdür: bozuk yüz, bulanıklık, kapkara/bembeyaz gibi bariz hataları cezalandırır, "güzellik" ölçmez. En güçlü sinyal sizin 👍 / 👎 puanlarınızdır.
- Florence-2 için motorun güncel olması gerekir. Eski motorda program uyarır; 6. bölümden motor yeniden kurulabilir.
- Yüz/el düzeltici, algılayıcının yüz ya da el olarak görebildiği bölgeleri düzeltir. Çok bozuk bir el bazen hiç algılanmaz. El algılayıcı yanlışlıkla bir eşyayı el sanarsa oraya el çizmemesi için el bölgelerinde prompt'a "el" kelimesi eklenmez.
