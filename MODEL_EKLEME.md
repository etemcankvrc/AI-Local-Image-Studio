# Kendi modellerini ekleme — görsel modelleri, LoRA'lar ve video

[English](ADDING_MODELS.md) · [Turkish](MODEL_EKLEME.md)

Programın **📦 Model yöneticisi**ndeki modeller tek tıkla iner. Geri kalanını — daha büyük FLUX.2 modelleri,
Qwen-Image, FLUX.3, Civitai modelleri — kendin indirip bir klasöre koyarsın. Program bunları **asla kendisi
indirmez**: sadece senin koyduğunu okur. Her modelin lisansına uymak senin sorumluluğundadır.

**İçindekiler**

1. [Neler eklenebilir — kısa tablo](#1-neler-eklenebilir--kısa-tablo)
2. [Dosyalar nereye konur](#2-dosyalar-nereye-konur)
3. [Hugging Face'ten indirme (adım adım)](#3-hugging-faceten-indirme-adım-adım-windows)
4. [Modellere göre rehber](#4-modellere-göre-rehber) — FLUX.2 klein 9B · FLUX.2 dev · Qwen-Image · FLUX.3 · SD 1.5 / SDXL
5. [Görsel LoRA'ları](#5-görsel-loraları)
6. [Video modelleri ve video LoRA'ları (PRO)](#6-video-modelleri-ve-video-loraları-pro)
7. [Sorun giderme](#7-sorun-giderme)

---

## 1. Neler eklenebilir — kısa tablo

| Eklediğin | Biçim | Üretim | Yüz & el düzeltme · ikinci geçiş | Düzenleyici (PRO) | LoRA eğitimi |
|---|---|:-:|:-:|:-:|:-:|
| SD 1.5 / SDXL modeli (ör. Civitai) | tek `.safetensors` dosyası | ✅ | ✅ | ❌ | ❌ ¹ |
| FLUX.3 [klein] / [klein] base | içinde `modular_model_index.json` olan klasör | ✅ | ✅ yüz & el · ❌ ikinci geçiş | ✅ | ✅ (base) |
| FLUX.2 [klein] 9B, FLUX.2 [dev] | içinde `model_index.json` olan klasör | ✅ | ❌ | ✅ (referansla düzenleme) | ❌ |
| Qwen-Image ve diğer diffusers metinden görsel modelleri | içinde `model_index.json` olan klasör | ✅ | ❌ | ❌ | ❌ |
| Görsel LoRA'sı (elindeki bir model için yapılmış) | tek `.safetensors` dosyası | ✅ | ✅ | ✅ | — |
| Video LoRA'sı (Wan2.1 1.3B, Wan2.2 5B) — PRO | tek `.safetensors` dosyası | ✅ Görselden videoda | — | — | — |

¹ Bunun yerine hazır SD 1.5 / SDXL ile eğit; çıkan LoRA senin modelinle de çalışır.

- **Klasör modelleri** (3. ve 4. satır) kendi `model_index.json` dosyasında yazan boru hattıyla açılır; yüklü
  diffusers'ın bildiği her metinden görsel modeli üretim yapabilir. Program bunlar için henüz "görselden görsele"
  yolu tanımlamıyor; yüz & el düzeltme ve ikinci geçiş bu yüzden çalışmaz. O adımlar için hazır bir model ya da
  FLUX.3 kullan.
- FLUX ya da Qwen modelinin **tek dosyalık** `.safetensors` hali (ComfyUI modeli) tanınmaz; tam diffusers klasörü
  gerekir.
- **Video modelleri klasörden eklenemez** — sadece Model yöneticisindeki iki Wan modeli kullanılır (6. bölüm).

---

## 2. Dosyalar nereye konur

Hepsi **veri klasörünün** içinde (ilk açılışta seçtiğin klasör, ör. `E:\AI Local Image Studio`):

```text
<veri klasörü>\models\image\<model-klasörü>      ← klasör modelleri (FLUX.2, Qwen-Image, FLUX.3…)
<veri klasörü>\addons\models\<model-klasörü>     ← klasör modelleri için bu da olur
<veri klasörü>\addons\models\<dosya>.safetensors ← tek dosyalık SD 1.5 / SDXL modelleri
<veri klasörü>\addons\<dosya>.safetensors        ← LoRA'lar (ya da programdaki "LoRA ekle…")
```

- Klasörün adı programda **📦** işaretiyle görünen addır.
- Model klasörünü diğerlerinin (`sd15`, `sdxl`, `flux2_klein_4b`…) **yanına** koy, hiçbirinin *içine* koyma.
- Bir şey ekledikten sonra programı **kapatıp yeniden aç**, klasörü yeniden tarasın.

---

## 3. Hugging Face'ten indirme (adım adım, Windows)

Birçok model **kilitlidir**: lisansı sitede bir kez kabul edersin, kişisel bir anahtarla (token) indirirsin.

1. **https://huggingface.co** adresinde ücretsiz hesap aç ve giriş yap.
2. Model sayfasını aç; isterse **"Agree and access repository"**e tıkla.
3. **https://huggingface.co/settings/tokens** → **Create new token** → tür **Read** → anahtarı kopyala (`hf_…`).
   Şifre gibi kimseyle paylaşma.
4. **Komut İstemi'ni (cmd)** aç ve indiriciyi kur:

   ```bat
   pip install -U "huggingface_hub[cli]"
   ```

5. Giriş yap, sorunca anahtarı yapıştır:

   ```bat
   hf auth login
   ```

   (Eski sürümlerde `huggingface-cli login`; ikisi de olur.)

6. Doğrudan programın klasörüne indir — depo adını ve yolu kendine göre değiştir:

   ```bat
   hf download <yazar/model> --local-dir "E:\AI Local Image Studio\models\image\<klasör-adı>"
   ```

> **Boyut için kaba kural:** bir model **her milyar parametre için yaklaşık 2 GB disk ve RAM** ister (bf16), buna
> metin kodlayıcısı eklenir. Küçük ekran kartlarında program kendiliğinden RAM'e taşır — çalışır ama yavaştır.
> Başlamadan önce diskte yer olduğundan emin ol.

---

## 4. Modellere göre rehber

### FLUX.2 [klein] 9B — hazır 4B'den daha iyi yüz ve detay

- **Depo:** `black-forest-labs/FLUX.2-klein-9B` · yaklaşık 9 milyar parametre · kilitli
- **Lisans:** FLUX ticari olmayan lisans — kişisel kullanım serbest; görselleri Black Forest Labs'tan lisans almadan
  **satamazsın**. Program bu yüzden bu modeli kendisi indirmiyor.

```bat
hf download black-forest-labs/FLUX.2-klein-9B --local-dir "E:\AI Local Image Studio\models\image\flux2_klein_9b"
```

Programı yeniden aç ve **📦 flux2_klein_9b**'yi seç. Üretimde ve PRO düzenleyicide (referans görselle düzenler)
kullanılır. Yüz & el düzeltme için resmi hazır **FLUX.2 [klein] 4B** ile bitir.

### FLUX.2 [dev] — büyük, en kaliteli FLUX.2

- **Depo:** `black-forest-labs/FLUX.2-dev` · yaklaşık 32 milyar parametre · kilitli · FLUX ticari olmayan lisans
- Çok büyük: **64 GB+ RAM** ve bol disk gerekir. 4 GB kartta çalışır ama yavaştır.

```bat
hf download black-forest-labs/FLUX.2-dev --local-dir "E:\AI Local Image Studio\models\image\flux2_dev"
```

### Qwen-Image — görselin içine yazı yazmada güçlü, Apache-2.0

- **Depo:** `Qwen/Qwen-Image` · yaklaşık 20 milyar parametre · **Apache-2.0** (ticari kullanım serbest) · kilitli değil
- Okunabilir yazıda (tabela, afiş) ve Çince/İngilizce istemlerde çok iyi. Büyük: **48 GB+ RAM** gerekir.

```bat
hf download Qwen/Qwen-Image --local-dir "E:\AI Local Image Studio\models\image\qwen_image"
```

Programı yeniden aç ve **📦 qwen_image**'i seç. Üretim yapar; düzenleyici, yüz & el düzeltme ve ikinci geçiş bu
modelle henüz çalışmaz. **Qwen-Image-Edit** bir düzenleme modelidir, görsel oluşturucu değildir — program onu
kullanmaz.

### FLUX.3 [klein] — distilled ve base

- **Distilled** (günlük kullanım, 16 adım): `black-forest-labs/flux-3-image-klein`
- **Base** (LoRA eğitimi için, 50 adım): `black-forest-labs/flux-3-image-klein-base`
- Kilitli; lisansı model sayfasından kontrol et.

```bat
hf download black-forest-labs/flux-3-image-klein --local-dir "E:\AI Local Image Studio\models\image\flux3_klein"
```

Program sadece `modular_model_index.json`, `config.json` ve `transformer\`, `text_encoder\`, `vae\` klasörlerini
kullanır. En üstteki `model.safetensors`, `ae.safetensors` ve `variants\` klasörü (yaklaşık 23 GB) kullanılmaz,
silinebilir. FLUX.3 klein klasörü yaklaşık 20 GB disk ve 21 GB RAM ister. LoRA eğitmek için eğitim penceresinde
**base** klasörünü seç; çıkan LoRA distilled modelde de çalışır.

### SD 1.5 / SDXL modelleri (Civitai ve benzerleri)

1. `.safetensors` modelini indir (SD 1.5 mi SDXL mi, model sayfasında yazar).
2. Dosyayı `<veri klasörü>\addons\models\` içine koy.
3. Programı yeniden aç — **📦 \<dosya adı\>** olarak görünür ve hazır SD 1.5 / SDXL gibi üretir; yüz & el düzeltme ve
   ikinci geçiş dahil. LoRA eğitimi için hazır SD 1.5 / SDXL'i seç; çıkan LoRA senin modelinle de çalışır.

Tek dosya olarak desteklenmeyenler: SD 2.x, SDXL refiner, inpainting modelleri ve tek dosyalık FLUX / SD3 modelleri
(atlanırsa nedeni log'da yazar).

---

## 5. Görsel LoRA'ları

- LoRA seçicideki **LoRA ekle…** düğmesini kullan ya da `.safetensors` dosyasını `<veri klasörü>\addons\` içine
  kopyala.
- LoRA, yapıldığı model ailesiyle eşleşmeli (SD 1.5 LoRA'sı SD 1.5 ile, SDXL LoRA'sı SDXL ile, FLUX.2 klein 4B
  LoRA'sı FLUX.2 klein 4B ile…). Seçici sadece seçili modele uyan LoRA'ları gösterir.
- **🧠 EĞİTİM**'de eğittiğin LoRA'lar kendiliğinden eklenir.

---

## 6. Video modelleri ve video LoRA'ları (PRO)

**Video modelleri** sadece **📦 Model yöneticisi → Video** sekmesinden gelir:

| Model | İndirme | Çalıştığı kart | Not |
|---|---|---|---|
| **Wan2.1 VACE 1.3B** | ~7,7 GB (+ 11,4 GB ortak metin kodlayıcısı) | ~6 GB VRAM (RAM'e taşıyarak) | 16 fps, hızlı; küçük kartlar için en iyisi |
| **Wan2.2 TI2V 5B** | ~22,8 GB (+ metin kodlayıcısı) | ~12 GB VRAM (RAM'e taşıyarak) | 24 fps, daha kaliteli |

İkisi de Apache-2.0. Diğer video modelleri (Wan 14B, LTX-Video, HunyuanVideo…) **klasörden eklenemez** — program bu
ikisine göre yapıldı.

**Video LoRA'ları** eklenebilir:

1. **Wan2.1 1.3B** ya da **Wan2.2 5B** için yapılmış bir LoRA indir (`.safetensors`).
2. **Görselden video** penceresinde **LoRA ekle…**ye bas (ya da **LoRA klasörüne** koy).
3. Program LoRA'nın boyutuna bakıp doğru Wan modeline bağlar. 14B modeller için yapılmış LoRA'lar uymaz.
4. Ya da **Video LoRA eğitimi** sekmesinde kendininkini eğit.

---

## 7. Sorun giderme

- **Model görünmüyor** → `models\image\` ya da `addons\models\` içinde olmalı; klasörde `model_index.json` ya da
  `modular_model_index.json` bulunmalı (tek dosyalar: sadece SD 1.5 / SDXL) ve program yeniden açılmalı.
- **Görünüyor ama açılmıyor ("diffusers … lacks …Pipeline")** → diffusers bu model için eski. Programın 6. bölümünden
  görsel motorunu onar; güncel diffusers kurulur.
- **Bellek yetmiyor / aşırı yavaş** → model RAM'inden büyük. Daha küçük bir model seç (FLUX.2 klein 4B,
  Z-Image-Turbo) ya da RAM / sayfa dosyası ekle.
- **Yüz & el düzeltme "model desteklenmiyor" diyor** → klasör modellerinde beklenen durum (1. bölümdeki tablo).
  Klasör modeliyle üret, yüzleri hazır bir modelle düzelt.
- **Hiçbir şey kendiliğinden inmiyor** → doğru: eklediğin modeller sadece senin klasöründen okunur.
