# AI Local Image Studio · Free v3.0.2

<table>
<tr>
<td width="44%" valign="middle">
<strong>Download Free</strong><br><br>
<a href="https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_Setup_v3.0.2_FREE.exe"><strong>Windows installer · Free v3.0.2 (EXE)</strong></a><br><br>
<a href="https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_3.0.2_FREE.zip"><strong>Free source code · v3.0.2 (ZIP)</strong></a><br><br>
<a href="https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/tag/v3.0.2">Release tag v3.0.2</a> · <a href="https://github.com/etemcankvrc/AI-Local-Image-Studio/releases">All releases</a>
</td>
<td width="56%" align="center" valign="middle">
<a href="https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143"><img src="media/pro-v3.gif" width="460" alt="PRO features · Illustrated tour"></a><br>
<a href="https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143"><strong>Explore the PRO edition</strong></a>
</td>
</tr>
</table>

[Installation and release notes in Turkish](BENIOKU.md)

Generate images locally, train LoRAs and refine faces and hands on your PC.

## Free v3.0.2 · Windows startup fix

Studio now skips invalid registry entries while detecting graphics cards. This fixes a startup crash that could occur before the main window opened on Windows.

Studio can now open the built-in engine even if the ComfyUI module fails to load. If the main window cannot start, the error dialog shows the log path. Check `logs\startup.log` in your data folder, then `%LOCALAPPDATA%\AI Local Image Studio\logs\startup.log` if the data folder was unavailable. Remove personal information before sharing error lines.

## ComfyUI in Free

Use a preset to make your first image, or open the node editor to control each step. These illustrated guides use the same alpine lake so you can compare the two workflows. Install the local ComfyUI server and compatible models separately.

### Automatic ComfyUI generation

![Studio connects an SD 1.5 landscape preset, sets the size and generates a sunrise over an alpine lake.](media/comfy-auto.gif)

1. Open **ComfyUI → Image generation** and choose an installed **SD 1.5** model.
2. Pick the cinematic landscape preset. Try `Alpine lake at sunrise, golden light, distant mountains` at **704 × 448**.
3. Select **Generate image**. Studio connects the nodes and submits the job. Follow its progress, then open the latest image or image history.

### Full ComfyUI node editor

![A simplified ComfyUI graph shows how changing the positive prompt turns the sunrise scene into a night scene.](media/comfy-editor.gif)

1. Open **Full ComfyUI** and load a text-to-image workflow that matches your checkpoint.
2. Find the text node connected to **KSampler → positive**. Change `sunrise` to `night under a bright moon`. For a closer comparison, keep the seed fixed.
3. Check that **KSampler** feeds **VAE Decode**, then **Save Image**. Select **Run** and open **Outputs** when the job finishes.

**More illustrated guides** · [Import a workflow with multiple images](COMFYUI_GUIDE.md#import-a-workflow) · [Turn an image into a video](COMFYUI_GUIDE.md#image-to-video)

## Free v3.0.0 features

### One character across eight views

![Illustrated guide to pairing reference angles](media/profiles-v3.0.0.gif)

Choose **ComfyUI → Image generation → FLUX.2 Klein 4B**. Open a character profile and pick a scene. Studio selects a matching view and can add a second reference. For a right-facing full-body shot, pair the right-side body view with the right portrait. Check the proposed inputs before you generate.

- **Eight scenes** cover portraits, full-body shots and front and back T-poses. Change the prompt or dimensions before submitting.
- **Up to three LoRAs** have independent strengths. Adjust portrait strength separately or compare a single shot with and without LoRA at the same seed.
- **Review individual shots** using the thumbnail strip. Edit the prompt or LoRA settings and retry one angle. Optional face refinement uses a 1024 × 1024 crop and skips rear views.
- **Full ComfyUI** accepts JSON and PNG workflows. Review detected image inputs and output nodes before sending a workflow to your local editor. External workflows may require additional nodes.

### A lighter Windows installer

![Illustrated setup guide](media/setup-v3.0.0.gif)

**Windows Setup · Build 9** fixes the white background, hard-to-read folder paths and missing checkbox labels. If you downloaded the earlier v3.0.0 installer, download the EXE again.

Choose English, Turkish, German or Korean. Pick separate app and data folders. Setup prepares 41 data paths, including empty model and reference folders. Upgrades keep the configured data path. Install Free and Pro in separate application folders.

**First launch** prepares the Python environment. Internet access may be needed. Model weights, the ComfyUI server and third-party nodes are separate downloads with their own licenses. Use only trusted workflows. The animations above illustrate the controls with sample data.

## Generation queue and gallery

![Dark desktop interface showing the image queue and a gallery of mountain lake illustrations](media/studio-v3.0.0.gif)

## Model manager

![Model manager switching from image models to face and hand components](media/models-v3.0.0.gif)

Check the model size, license and installation status before downloading. The **Face & hand** tab lists the detectors used by the correction tools.

## Face and hand correction

![Selecting a face, drawing a hand region and saving the edited portrait](media/refine-v3.0.0.gif)

- **Faces** · Select the numbered regions you want to redraw. Choose a LoRA for each face or keep **No LoRA** to sharpen it.
- **Hands** · Drag a box around a missed hand. Try a new seed for another version.
- **Compare** · Hold the comparison button to view the original before saving.

## Train from your phone

![Phone demo showing dataset selection, training progress and the results gallery](media/phone-v3.0.0.gif)

Choose a dataset, start training on your PC and follow the step count and sample previews from your phone. Open **Results** to save or share generated images.

### Phone controls and setup

**Use your PC from anywhere, straight from your phone.** Pair once — scan a QR code or paste a key — and the phone reaches your PC as long as it is on, over home Wi-Fi **or** mobile data. The menus mirror the desktop app: the work runs on the PC and the result lands on your phone, where **Save / Share** drops it into your gallery. It installs as a Progressive Web App (add it to your home screen) over a free Cloudflare tunnel — images travel directly between your phone and your PC, never through a third party, and everyone runs their own private relay.

**What you can do in the free version:**

- 🖼️ **Generate** — full controls: model, LoRA, aspect ratio, count, quality, creativity, and the model-specific 5th step.
- ⬆️ **Upscale** — enlarge any picture ×2 with Real-ESRGAN.
- 🙂 **Face & hand fix** — pick a picture; the PC finds faces / hands and redraws them.
- 🎓 **Train** — upload photos into a dataset and start LoRA training on the PC.
- 📁 **Results & gallery** — everything from the session, each with Save / Share.

*(Phone editor, image→video, and video upscale are part of the PRO build.)*

### 👉 [Set it up in ~5 minutes — step-by-step guide](PHONE_SETUP.md) &nbsp;·&nbsp; 🇹🇷 [Türkçe](TELEFON_BENIOKU.md)

---

## ✨ Features

### 🖼️ Image Generation & Low-VRAM Support
- **Multiple engines:** SD 1.5, SDXL 1.0, Z-Image-Turbo, FLUX.2 [klein] 4B, and FLUX.1 [schnell] — with quality presets, samplers, hires fix, aspect ratios, seed control, and 2× upscaling (Real-ESRGAN).
- **Runs on modest hardware:** Built-in memory guard with GPU, low-VRAM, and CPU profiles. When VRAM runs out, it offloads and slows down instead of crashing (tested on a **4 GB VRAM laptop GPU + 32 GB RAM**).
- **Face & Hand Refine Studio:** every face and hand is boxed and numbered (Y1, Y2… / E1, E2…). Pick a LoRA, weight and prompt per face, draw or move boxes around broken hands, and redraw only what you tick — one at a time, with a feathered blend, without regenerating the picture. A quick face fix can also run during generation.
- **Local prompt writer (Ollama):** Uses a local Ollama model (Qwen3, etc. — locally or over LAN) to write English prompts and settings, then unloads itself so the image model gets the VRAM. Translates faithfully without adding details you didn't ask for, validates nationality/details, and trims overly long prompts.

### 🧠 Built-in LoRA Training & Dataset Tools
- **Dataset creation:** Build datasets from folders, images, and **videos** (automatically picks sharp, varied frames), or optionally from openly licensed images (Openverse). Files are cleanly renamed after the dataset (`istanbul_street_0001.jpg`).
- **Auto-captioning:** Images without descriptions are captioned automatically via **Florence-2**.
- **Collage / split-screen splitter:** Detects multi-panel collages or split-screen video frames, previews cut lines, and splits them into separate training images in one click (trims separator bands, handles nested layouts). Originals are moved to the dataset's `excluded` folder, never deleted.
- **Dedicated teach modes:** Choose what to train — 🎨 **style**, 🏙️ **place / city** (blurs faces so surroundings come first), 🧸 **subject / object / character**, 🧍 **human anatomy / pose**, or 👤 **face** (learns only the face).
- **Light & Deep training modes:**
  - **Light mode** saves a word card.
  - **Deep mode** trains a LoRA on **SD 1.5** (4 GB VRAM or CPU), **SDXL** (≥ 10 GB), **FLUX.2 [klein] 4B** (≥ 12 GB; trained on Apache-2.0 *klein base 4B*), or **Z-Image** (≥ 16 GB; trained on Apache-2.0 *Z-Image base*).
  - **RAM-assisted training (block swapping):** If your GPU is smaller than the full-speed requirement (e.g., FLUX.2 on 4 GB VRAM), weights stay in system RAM and swap to the GPU piece by piece. Slower, but works with **≥ 3.5 GB VRAM** and enough RAM (**SDXL:** 16 GB, **FLUX.2:** 24 GB, **Z-Image:** 28 GB). Out-of-memory errors automatically retry at a lower resolution.
  - **Large datasets & self-learning:** Supports thousands of images (caches prepared data to disk when RAM is full and cleans up afterward) and includes **Diffusion-DPO** self-learning (SD 1.5) from 👍 / 👎 ratings.

### 📦 Custom Models & LoRA Management
- **Bring your own models:** Drop single-file SD 1.5 or SDXL `.safetensors` models (e.g., from Civitai or Hugging Face) into `addons\models\` to see them in the model list (📦). The app never downloads third-party checkpoints and refuses `.ckpt` / `.pt` files for safety. First-time use needs either the matching built-in model or a ~4 MB config pack (no weights, asked first). Model licenses are your responsibility.
- **Bring your own models:** add bigger or different image models yourself — **FLUX.2 [klein] 9B, FLUX.2 [dev], Qwen-Image, FLUX.3** or any **SD 1.5 / SDXL checkpoint** from Civitai. Put the model in `models\image\` or `addons\models\` and it appears as 📦 (never downloaded by the app). Video LoRAs for Wan2.1 1.3B / Wan2.2 5B can be added too (PRO). Step-by-step guide with Hugging Face download commands and what works with each model: **[ADDING_MODELS.md](ADDING_MODELS.md)** · 🇹🇷 **[MODEL_EKLEME.md](MODEL_EKLEME.md)**
- **LoRA picker:** Lists LoRAs from `addons\` alongside your trained LoRAs with search, weight sliders, and compatibility checks. Deleted LoRAs move safely to `loras\.trash` without overwriting existing files.

### 🌐 Local Network Image Server (LAN API)
Use one PC's GPU and models from other devices on your network (like Ollama, but for images). Enable via **Section 4 → 🌐 Network server…** (off by default):
- **Access modes:** *This computer only* (`127.0.0.1`, no key, browser requests blocked) or *Home / office network* (LAN only, access key required — also suitable for Docker apps).
- **Multi-PC Studio sync:** Another copy of AI Local Image Studio can connect via **Image engine → ➕ Add a server on the network…** (`192.168.x.x:7860` + key). The client needs no local image weights; prompts are still prepared locally, and `.safetensors` LoRAs are uploaded once to `addons\network\` (can be toggled off).
- **Compatible APIs:** Supports **Automatic1111** (`/sdapi/v1/txt2img`, `<lora:name:0.8>`) for Open WebUI, SillyTavern, and Krita plugins, plus **OpenAI Images** (`/v1/images/generations`). The access key works as a Bearer token or HTTP password.
- **Safe queueing:** Requests run one at a time through the memory guard and wait in line while training is active. Outputs are also saved in `outputs\network\`.
- **Firewall note:** Allow **private networks only** when Windows prompts. Never port-forward this server to the public internet.

---

## 🆕 Recent Updates

- **v2.1.1 — Phone QR code fixed:** The network window showed no QR code in some setups (Windows build, or when the tunnel tool was already downloaded). The QR code is now made through the program's own environment and appears again. Also new: step-by-step guides for adding your own models — **[ADDING_MODELS.md](ADDING_MODELS.md)** · 🇹🇷 **[MODEL_EKLEME.md](MODEL_EKLEME.md)**.
- **v2.1.0 — Model manager & phone training:** A tabbed model manager replaces the old download row; the phone can upload training photos, start LoRA training, use face fix, and run the face & hand fix card.
- **v2.0 — Face & Hand Refine Studio:** Redraws faces and hands at higher detail; FLUX.1 downloads fall back to a mirror automatically.
- **📱 Phone app (new):** Reach your PC from your phone anywhere — generate and ×2 upscale in the free version, with the menus mirroring the desktop app. One-time QR/key pairing over your own free Cloudflare relay. See the **[setup guide](PHONE_SETUP.md)**.
- **Tunnel reliability:** The phone tunnel now falls back to http2 automatically when a network blocks QUIC/UDP, so phone access no longer gets stuck on "opening the tunnel".
- **Fixed LoRA deletion:** You can now delete user-added LoRAs as well as trained ones. Loaded files are released before moving to `loras\.trash` so active LoRAs no longer block deletion.
- **Live training preview:** The training panel now displays the latest sample image with a **"next sample in ~X"** countdown.
- **Character-LoRA captions:** Trigger words are no longer duplicated when a caption already starts with the trigger word.
- **Stability improvements:** Auxiliary windows (training, network, etc.) open reliably, and unexpected errors display a dialog and log to `logs\gui_errors.log` instead of crashing silently.

---

## 📦 Requirements

- **OS:** Windows 10 / 11 (64-bit).
- **Hardware:** An NVIDIA GPU is recommended (4 GB+ VRAM with 24–32 GB system RAM for FLUX.2); CPU mode is also supported (slower).
- **Python:** Any Python 3.10+ to launch.
- **Self-contained environment:** On first start, the app asks for a **data folder** and creates its own isolated environment there (optionally installing its own ~45 MB Python 3.12 via `uv`). Nothing is installed into your system Python, and no large files are downloaded without confirmation.

---

## 🚀 Install & Run

### ⬇️ Download

**Option 1 — Windows installer**

**[Windows installer · Free v3.0.2 (EXE)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_Setup_v3.0.2_FREE.exe)**

Once installation is complete, open the app from the Start menu or desktop shortcut.

The free v3.0.2 build includes image generation, LoRA training, the 📦 model manager, the 🙂 face & hand fix studio and the phone app (including LoRA training from your phone). The editor, AI upscale, image → video and Dataset Studio are in the **[PRO build](https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143)**.

**Option 2 — Run from source**

**[Free source code · v3.0.2 (ZIP)](https://github.com/etemcankvrc/AI-Local-Image-Studio/releases/download/v3.0.2/AI_Local_Image_Studio_3.0.2_FREE.zip)**

Extract it anywhere, open the folder and run `python ai_local_image_studio.py` (Python 3.10+). On first start the app sets up its own environment in a data folder you choose.

### Run from Source (Python 3.10+)

**Quick install (Windows, one command):** open **CMD**, paste this line and press Enter. It downloads the latest source, extracts it and starts the program:

```bat
curl -L -o AILS.zip https://github.com/etemcankvrc/AI-Local-Image-Studio/archive/refs/heads/main.zip && tar -xf AILS.zip && cd AI-Local-Image-Studio-main && python ai_local_image_studio.py
```

`curl` and `tar` come with Windows 10 and 11. On first start the app sets up its own Python environment and image engine; models are downloaded from inside the app.

**With Git** (easy updates later with `git pull`):

```bash
git clone https://github.com/etemcankvrc/AI-Local-Image-Studio.git
cd AI-Local-Image-Studio
python ai_local_image_studio.py
```

### First-Time Setup
1. Choose a **data folder** (the drive with the most free space is suggested).
2. On your first generation, the app lists required downloads (engine, model, optional LLM) with sizes and asks for confirmation once.
3. Open **🧠 TRAINING / IMAGE ANALYSIS** to build datasets and train your own LoRAs.
4. Open **📦 Model manager** any time to download or delete models, sorted by what they do (engine, image, LLM, image analysis, upscale, face/hand).

All downloaded files stay inside your chosen data folder:
```text
<data folder>\
  runtime\        isolated environment (PyTorch, diffusers…) and optional Python
  models\         image models, upscaler, face/hand detectors, Florence-2
  datasets\       your datasets (images, video frames, captions)
  addons\         user-added LoRAs (never downloaded automatically)
  addons\models\  user-added full models (single-file SD 1.5 / SDXL .safetensors)
  loras\          trained LoRAs & word cards (deleted items: loras\.trash)
  outputs\        generated images
  logs\           ails.log, setup.log, startup.log, gui_errors.log
```

---

## 💛 Support & Early-Access Builds (Optional)

Everything in this repository is free and open source: **image generation, the prompt writer, LoRA training (all teach modes), the 📦 model manager, the 🙂 face & hand fix studio, the LAN API server and the phone app** (generate, upscale, face fix and LoRA training from your phone).

**AI Local Image Studio PRO** adds separate modules, available as a **one-time purchase — $15, no subscription**:
- ✏️ **Image editor** — change any picture with one sentence; only what you ask for changes. **Expand the frame** to any side and the AI paints the new area to match.
- 🔍 **AI upscale** — cleans blur, noise and JPEG blocks, then adds real detail with your own image model.
- 🎬 **Image → video** (runs locally), **video upscale** and **video LoRA training**.
- 🧰 **Dataset Studio** — an AI curator (Qwen3-VL) picks the pictures that fit your goal, searches the web for more, upscales the small good ones, writes detailed captions (including makeup) and shows a training-time suggestion.
- ⚖️ **Self-learning judge** — rates the output 1–10 against checks you write in any language (FLUX.2 / SDXL / Z-Image).
- 📱 **PRO on your phone** — editor, frame expand, image → video and video upscale, all running on your PC.

👉 **[Get PRO — $15 one-time](https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143)**

The PRO license is locked to one computer. You can also support development on **[patreon.com/GTEtemcan](https://www.patreon.com/GTEtemcan)**.

### PRO preview

![Animated preview of PRO tools](media/promo_pro_preview.gif)

---

## 📜 Licenses

The source code in this repository is licensed under the **[Apache License 2.0](./LICENSE)**.

Models and third-party components are downloaded separately and keep their own licenses:

| Component | License |
|---|---|
| Stable Diffusion 1.5 | CreativeML OpenRAIL-M |
| Stable Diffusion XL 1.0 | CreativeML OpenRAIL++-M |
| Z-Image-Turbo | Apache-2.0 |
| FLUX.2 [klein] 4B | Apache-2.0 |
| FLUX.1 [schnell] | Apache-2.0 |
| FLUX.2 [klein] base 4B (training only) | Apache-2.0 |
| Z-Image base (training only) | Apache-2.0 |
| Qwen3 / Qwen2.5 (via Ollama) | Apache-2.0 |
| Real-ESRGAN x2plus | BSD-3-Clause |
| OpenCV (incl. its LGPL FFmpeg build) | Apache-2.0 (+ LGPL-2.1) |
| YuNet face detector | MIT |
| MediaPipe palm detector | Apache-2.0 |
| lbpcascade_animeface | MIT |
| Florence-2 base | MIT |
| PEFT | Apache-2.0 |
| uv / CPython 3.12 (optional) | MIT or Apache-2.0 / PSF-2.0 |

⚠️ The **use restrictions** of the OpenRAIL licenses (Attachment A) apply to everyone who generates images with those models.

On first launch, the app displays model licenses and use restrictions for acceptance. Full license texts live in `LICENSES/` (`LICENSES/THIRD_PARTY_NOTICES.md`), and a copy is placed next to each downloaded model (`LICENSE_<name>.txt`).

---

## 🤝 Responsible Use

The *face* and *subject* training modes can learn a person's likeness. Use them only for yourself, people who have given consent, or fictional characters — never to imitate real people without permission. Only use training images you have the right to use; third-party LoRAs placed in `addons\` are your responsibility.
