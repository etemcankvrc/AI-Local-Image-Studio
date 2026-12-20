# Adding your own models — image models, LoRAs and video

[English](ADDING_MODELS.md) · [Turkish](MODEL_EKLEME.md)

The models in the app's **📦 Model manager** download with one click. Everything else — bigger FLUX.2 models,
Qwen-Image, FLUX.3, Civitai checkpoints — you download yourself and drop into a folder. The app **never downloads
these for you**: it only reads what you put there, and you are responsible for each model's licence.

**Contents**

1. [What you can add — quick table](#1-what-you-can-add--quick-table)
2. [Where the files go](#2-where-the-files-go)
3. [Downloading from Hugging Face (step by step)](#3-downloading-from-hugging-face-step-by-step-windows)
4. [Guides per model](#4-guides-per-model) — FLUX.2 klein 9B · FLUX.2 dev · Qwen-Image · FLUX.3 · SD 1.5 / SDXL checkpoints
5. [Image LoRAs](#5-image-loras)
6. [Video models and video LoRAs (PRO)](#6-video-models-and-video-loras-pro)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. What you can add — quick table

| What you add | Format | Generate | Face & hand fix · hi-res pass | Editor (PRO) | LoRA training |
|---|---|:-:|:-:|:-:|:-:|
| SD 1.5 / SDXL checkpoint (e.g. from Civitai) | one `.safetensors` file | ✅ | ✅ | ❌ | ❌ ¹ |
| FLUX.3 [klein] / [klein] base | folder with `modular_model_index.json` | ✅ | ✅ face & hand fix · ❌ hi-res | ✅ | ✅ (base) |
| FLUX.2 [klein] 9B, FLUX.2 [dev] | folder with `model_index.json` | ✅ | ❌ | ✅ (reference edit) | ❌ |
| Qwen-Image and other diffusers text-to-image models | folder with `model_index.json` | ✅ | ❌ | ❌ | ❌ |
| Image LoRA (made for a model you have) | one `.safetensors` file | ✅ | ✅ | ✅ | — |
| Video LoRA (Wan2.1 1.3B, Wan2.2 5B) — PRO | one `.safetensors` file | ✅ in Image → video | — | — | — |

- **Folder models** (rows 3–4) load with the pipeline written in their `model_index.json`, so any text-to-image model
  your installed diffusers knows can generate. The app has no "image → image" path for them yet, which is why face &
  hand fix and the hi-res pass don't work with them — use a built-in model or FLUX.3 for those steps.
- A single `.safetensors` file of a FLUX or Qwen model (a ComfyUI checkpoint) is **not** detected. Those need the full
  diffusers folder.
¹ Train on the built-in SD 1.5 / SDXL instead; the LoRA also works with your checkpoint.
- **Video models can't be added from a folder** — only the two Wan models in the Model manager are used (section 6).

---

## 2. Where the files go

Everything lives inside your **data folder** (the one you chose at first start, e.g. `E:\AI Local Image Studio`):

```text
<data folder>\models\image\<model-folder>      ← folder models (FLUX.2, Qwen-Image, FLUX.3…)
<data folder>\addons\models\<model-folder>     ← also works for folder models
<data folder>\addons\models\<file>.safetensors ← SD 1.5 / SDXL single-file checkpoints
<data folder>\addons\<file>.safetensors        ← LoRAs (or use "Add LoRA…" in the app)
```

- The folder name is the name shown in the app, marked **📦**.
- Put a model folder **next to** the others (`sd15`, `sdxl`, `flux2_klein_4b`…), never *inside* one.
- After adding something, **close and reopen** the app so it rescans.

---

## 3. Downloading from Hugging Face (step by step, Windows)

Many models are **gated**: you accept the licence on the website once and download with a personal token.

1. Create a free account at **https://huggingface.co** and sign in.
2. Open the model page and, if it asks, click **"Agree and access repository"**.
3. Create a token at **https://huggingface.co/settings/tokens** → **Create new token** → type **Read** → copy it
   (`hf_…`). Keep it private, like a password.
4. Open **Command Prompt (cmd)** and install the downloader:

   ```bat
   pip install -U "huggingface_hub[cli]"
   ```

5. Sign in and paste the token when asked:

   ```bat
   hf auth login
   ```

   (Older versions use `huggingface-cli login`; both work.)

6. Download straight into the app's folder — change the repo and the path:

   ```bat
   hf download <author/model> --local-dir "E:\AI Local Image Studio\models\image\<folder-name>"
   ```

> **Size rule of thumb:** a model needs about **2 GB of disk and RAM per billion parameters** (bf16), plus its text
> encoder. On small GPUs the app offloads to RAM automatically — it works, just slower. Make sure the drive has room
> before you start.

---

## 4. Guides per model

### FLUX.2 [klein] 9B — better faces and detail than the built-in 4B

- **Repo:** `black-forest-labs/FLUX.2-klein-9B` · about 9 billion parameters · gated
- **Licence:** FLUX non-commercial licence — fine for personal use, **not** for selling the images without a licence
  from Black Forest Labs. That's why the app doesn't ship it.

```bat
hf download black-forest-labs/FLUX.2-klein-9B --local-dir "E:\AI Local Image Studio\models\image\flux2_klein_9b"
```

Reopen the app and pick **📦 flux2_klein_9b**. Use it for generating and for the PRO editor (it edits by reference
image). For face & hand fix, finish the picture with the built-in **FLUX.2 [klein] 4B**.

### FLUX.2 [dev] — the large, top-quality FLUX.2

- **Repo:** `black-forest-labs/FLUX.2-dev` · about 32 billion parameters · gated · FLUX non-commercial licence
- Very large: plan on **64 GB+ RAM** and lots of disk. On a 4 GB card it runs, but slowly.

```bat
hf download black-forest-labs/FLUX.2-dev --local-dir "E:\AI Local Image Studio\models\image\flux2_dev"
```

### Qwen-Image — strong with text inside images, Apache-2.0

- **Repo:** `Qwen/Qwen-Image` · about 20 billion parameters · **Apache-2.0** (commercial use allowed) · not gated
- Very good at writing readable text (signs, posters) and at Chinese and English prompts. Large: plan on **48 GB+ RAM**.

```bat
hf download Qwen/Qwen-Image --local-dir "E:\AI Local Image Studio\models\image\qwen_image"
```

Reopen the app and pick **📦 qwen_image**. It generates; editor, face & hand fix and hi-res pass don't work with it
yet. **Qwen-Image-Edit** is an editing model, not a generator — the app doesn't use it.

### FLUX.3 [klein] — distilled and base

- **Distilled** (everyday use, 16 steps): `black-forest-labs/flux-3-image-klein`
- **Base** (for LoRA training, 50 steps): `black-forest-labs/flux-3-image-klein-base`
- Gated; check the licence on the model page.

```bat
hf download black-forest-labs/flux-3-image-klein --local-dir "E:\AI Local Image Studio\models\image\flux3_klein"
```

The app uses only `modular_model_index.json`, `config.json` and the `transformer\`, `text_encoder\` and `vae\`
folders. The top-level `model.safetensors`, `ae.safetensors` and the `variants\` folder (about 23 GB) are not used
and can be deleted. A FLUX.3 klein folder needs about 20 GB of disk and about 21 GB of RAM. To train a LoRA, pick the
**base** folder in the training window; the LoRA also works with the distilled model.

### SD 1.5 / SDXL checkpoints (Civitai and similar)

1. Download the `.safetensors` checkpoint (SD 1.5 or SDXL — the model page says which).
2. Put the file in `<data folder>\addons\models\`.
3. Reopen the app — it appears as **📦 \<file name\>** and generates like the built-in SD 1.5 / SDXL, including face
   & hand fix and the hi-res pass. For LoRA training pick the built-in SD 1.5 / SDXL; the LoRA also works with your
   checkpoint.

Not supported as single files: SD 2.x, SDXL refiner, inpainting checkpoints, and single-file FLUX / SD3 models (the
log says why when it skips one).

---

## 5. Image LoRAs

- Use **Add LoRA…** in the LoRA picker, or copy the `.safetensors` file into `<data folder>\addons\`.
- The LoRA must match the model family it was made for (an SD 1.5 LoRA with SD 1.5, an SDXL LoRA with SDXL, a
  FLUX.2 klein 4B LoRA with FLUX.2 klein 4B…). The picker shows only LoRAs that fit the selected model.
- Your own LoRAs from **🧠 TRAINING** are added automatically.

---

## 6. Video models and video LoRAs (PRO)

**Video models** come only from the **📦 Model manager → Video** tab:

| Model | Download | Runs on | Notes |
|---|---|---|---|
| **Wan2.1 VACE 1.3B** | ~7.7 GB (+ 11.4 GB shared text encoder) | ~6 GB VRAM (offload) | 16 fps, fast; best for small cards |
| **Wan2.2 TI2V 5B** | ~22.8 GB (+ text encoder) | ~12 GB VRAM (offload) | 24 fps, higher quality |

Both are Apache-2.0. Other video models (Wan 14B, LTX-Video, HunyuanVideo…) **can't be added from a folder** — the
app is built around these two.

**Video LoRAs** can be added:

1. Download a LoRA made for **Wan2.1 1.3B** or **Wan2.2 5B** (`.safetensors`).
2. In **Image → video** press **Add LoRA…** (or put it in the **LoRA folder**).
3. The app reads the LoRA's size and matches it to the right Wan model. LoRAs made for the 14B models don't fit.
4. Or train your own in the **Video LoRA training** tab.

---

## 7. Troubleshooting

- **The model doesn't appear** → it must be in `models\image\` or `addons\models\`, the folder must contain
  `model_index.json` or `modular_model_index.json` (single files: SD 1.5 / SDXL only), and you must reopen the app.
- **It appears but fails to load ("diffusers … lacks …Pipeline")** → your diffusers is too old for this model.
  Repair the image engine in section 6 of the app; it installs the current diffusers.
- **Out of memory / extremely slow** → the model is bigger than your RAM. Choose a smaller model (FLUX.2 klein 4B,
  Z-Image-Turbo) or add RAM / page file.
- **Face & hand fix says the model isn't supported** → expected for folder models (table in section 1). Generate with
  the folder model, then fix faces with a built-in model.
- **Nothing is downloaded on its own** → correct: models you add are read only from your folder.
