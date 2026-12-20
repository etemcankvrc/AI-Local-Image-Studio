# Changelog

All notable changes to AI Local Image Studio are listed here. This repository is the free, open-source core
(image generation, prompt writer, LoRA training, network server, LoRA tools). The one-click Windows **PRO** build —
a one-time purchase, no subscription — adds separate advanced tools: image→video + video LoRA training, a standalone
editor/retouch tool, a batch upscaler, the judge for self-learning, and **Dataset Studio** —
at **[patreon.com/GTEtemcan](https://www.patreon.com/GTEtemcan)**.


## 3.0.2 · 20.12.2026

- Fixed a Windows startup crash during GPU detection when the registry contains numeric or binary values alongside device paths.
- Continue scanning for graphics cards after an unreadable entry. Added tests for Intel Arc, AMD Radeon and systems with no usable device paths.

## 3.0.1 · 20.12.2026

- Keep the gallery and built-in controls usable if the optional ComfyUI monitor fails to initialize.
- Show a localized warning if the ComfyUI module is missing. Keep the other advanced settings accessible.
- Record startup exceptions in `logs/startup.log` with the version, timestamp and traceback. Show the saved path if the main window fails to open.

## 3.0.0



![Illustrated guide to pairing reference angles](media/profiles-v3.gif)

Choose **ComfyUI → Image generation → FLUX.2 Klein 4B**. Open a character profile and pick a scene. Studio selects a matching view and can add a second reference. For a right-facing full-body shot, pair the right-side body view with the right portrait. Check the proposed inputs before you generate.

- **Eight scenes** cover portraits, full-body shots and front and back T-poses. Change the prompt or dimensions before submitting.
- **Up to three LoRAs** have independent strengths. Adjust portrait strength separately or compare a single shot with and without LoRA at the same seed.
- **Review individual shots** using the thumbnail strip. Edit the prompt or LoRA settings and retry one angle. Optional face refinement uses a 1024 × 1024 crop and skips rear views.
- **Full ComfyUI** accepts JSON and PNG workflows. Review detected image inputs and output nodes before sending a workflow to your local editor. External workflows may require additional nodes.

### Windows setup

![Illustrated setup guide](media/setup-v3.gif)

Choose English, Turkish, German or Korean. Pick separate app and data folders. Setup prepares 41 data paths, including empty model and reference folders. Upgrades keep the configured data path. Install Free and Pro in separate application folders.

**First launch** prepares the Python environment. Internet access may be needed. Model weights, the ComfyUI server and third-party nodes are separate downloads with their own licenses. Use only trusted workflows. The animations above illustrate the controls with sample data.

## 2.1.1

- **Phone QR code is back.** The network window showed no QR code when the QR library wasn't available to the
  program itself (for example in the Windows build, or when the phone tunnel tool had been downloaded before). The QR
  code is now made through the program's own environment, which installs the small library by itself if needed, and
  it no longer slows the window down.
- **New guides for adding models:** step-by-step downloads and what works with each model — FLUX.2 [klein] 9B,
  FLUX.2 [dev], Qwen-Image, FLUX.3, SD 1.5 / SDXL checkpoints, image LoRAs and video LoRAs. See `ADDING_MODELS.md`
  (English) and `MODEL_EKLEME.md` (Türkçe).
- Version 2.1.1.
## 2.1.0

- **Phone: two more tools.** Generate has a 🙂 face-fix tick (overrides the PC setting for that request). The
  Upscale tab has a face & hand fix card: pick a picture, choose faces / hands / both and the strength; the PC finds
  them by itself and redraws them. Results also get a 🙂 button to send them straight there.
- Code: leftover technical comment markers removed.
- Version 2.1.0.

## 2.0.9

- **Phone: training data and LoRA training.** A new 🎓 Train tab on the phone: pick photos and videos from the
  phone's gallery and send them into a dataset on the PC (a new one is created by name, later photos are added to it;
  photos are sent at up to 2048 px, duplicates are skipped). Then pick the base model and the training time and start
  LoRA training on the PC from the phone. The phone shows steps, elapsed time, progress and the latest sample, and can
  stop the training (the latest state is saved). If something is missing on the PC, the phone lists what to download
  there first; face datasets need the consent tick. No dialog pops up on the PC for phone requests.
- **Fix: starting SD 1.5 training when SD 1.5 was not downloaded yet crashed** before the download question appeared.
- Version 2.0.9.

## 2.0.4

- **New model manager.** The download row in the main window is now one button that opens a model manager: engine,
  image generators, LLM (text) and VLM (image analysis) each in their own tab, with installed state, size, license,
  fit for your PC and purpose; download, delete, stop and progress in the same window.
- **More models to download:** Qwen3-VL 2B / 4B / 8B / 30B-A3B, Qwen2.5-VL 7B (Apache-2.0), Gemma 3 4B / 12B (Gemma
  Terms) and Qwen3 14B (Apache-2.0). Models already in Ollama that are not on the list are shown too, so they can be
  deleted from here.
- Version 2.0.4.

## 2.0.1

- **Face & Hand Refine Studio fixes.** The quick face fix no longer skips normal-sized faces on 1024 px pictures (the
  "already large" limit now follows the picture size). Regions that barely changed are named in the log with a hint
  to raise Denoise. The panel also opens from a new button under the gallery and uses the newest picture when nothing
  is selected. LoRAs are swapped without reloading them from disk for every face.
- **Gallery:** with a narrow window the action buttons could vanish because the layout ran out of rows; fixed.
- **Face/hand detector:** keeps working with OpenCV 5 (the optional anime-face detector is skipped there).
- Version 2.0.1.

## 2.0.0

- **New: Face & Hand Refine Studio (free and PRO).** Open it from the 🧑‍🤝‍🧑 button under the prompt or let it open
  after every generation. Every face is boxed and numbered left to right (Y1, Y2 … works with 10+ faces); clicking a
  box highlights its row and the other way round. Each face gets its own LoRA (or "no LoRA, sharpen only"), weight
  (0–1.5) and trigger/prompt, filled from the LoRA's card. Faces are redrawn one by one at 512 px (768 px on SDXL)
  with 35–40 % padding and an elliptic, feathered blend, with only a plain portrait prompt — the scene prompt is not
  sent and the other character LoRAs are switched off while a face is processed. Denoise 0.20–0.70 (default 0.42),
  sensitivity and minimum size for small faces far away, scan again, back to original, hold to compare, save.
- **Hand fixing rebuilt from scratch.** The old automatic face & hand pass failed because it sent the whole scene
  prompt and the active face LoRA into every hand crop, used a high detector threshold (0.6) that missed broken hands,
  a tight crop and mask that left seams at the wrist, and the same seed on every retry. It is removed. The new Hands
  tab finds hands with MediaPipe on the CPU (threshold 0.30–0.35), lets you draw a box around a hand the detector
  missed, move or resize it, merge two hands holding the same object into one box, and only ticked hands are
  processed (off by default). 50–60 % padding, a default five-finger hand prompt you can extend, an optional
  anatomy LoRA, character/face LoRAs off, a new random seed by default and "Try again with a new seed".
- **Quick face fix while generating.** The 🙂 Face fix box redraws only the largest, confident face and skips the
  second pass (and logs it) when the face is already large. It ticks itself when the selected LoRA is a face or
  character LoRA and unticks for style or untagged LoRAs. The base model and VAE are never reloaded; only the LoRA
  adapters change, VRAM is freed after each region and your LoRA selection is restored afterwards.
- **FLUX.1 [schnell] downloads again.** The official repository became gated, so downloads stopped with an access
  error. The download now falls back to an ungated, unmodified Apache-2.0 mirror and no longer pulls the duplicate
  single-file checkpoint.
- Version 2.0.0.

## 1.9.41

- **Fix: a correctly trained LoRA was wrongly refused as "all weights are zero" on low-VRAM cards.** When the model
  is offloaded to fit in VRAM (e.g. a 4 GB card), its weights sit on the "meta" device while the LoRA is checked, so
  the zero/NaN check could not read them and reported a good LoRA as empty. The check now reads the LoRA file
  directly, so a correctly trained LoRA loads normally and a genuinely empty or NaN one is still caught.

## 1.9.40

- **LoRA loading understands more file formats.** Continuing training from a LoRA now reads kohya- and
  diffusers-style files, reads a trigger word from the LoRA's metadata when present, and reports a clear error if a
  file's format cannot be read instead of silently starting over.

## 1.9.39

- **1–10 scores in the gallery** next to 👍 / 👎. In self-learning a score of 6 or more counts as 👍 and 4 or less
  as 👎.
- **Phone: image upscale works even if Real-ESRGAN was never downloaded on the PC.** The PC downloads it (~64 MB) on
  the first request from the phone instead of answering with an error.
- **LoRA check after training, layer by layer:** counts layers that were never updated and layers with NaN / Inf
  (before, only the largest value was checked, and a NaN LoRA was reported as "all zero"). A LoRA with NaN / Inf is
  refused when loading.
- **Out of graphics memory during training:** first retries at the same resolution with more graphics memory kept
  free; dropping to 384 px is now the last resort.
- PRO is a one-time purchase, no subscription; the texts that pointed to PRO were updated.

## 1.9.31

- The AI video upscale screen no longer says the sound is not copied: the original sound is kept (FFmpeg is
  downloaded once if needed).

## 1.9.30

- **Fix: AI video upscale from the phone lost the sound.** Keeping the original sound needs FFmpeg; the PC window
  offers to download it, but the phone path never did, so phone upscales came out silent. The phone path now
  downloads FFmpeg the first time a video with sound is upscaled.
- If the sound still cannot be copied into the upscaled video, the log now says so instead of finishing silently.

## 1.9.29

- **Fix: phone access said "phone module missing" / stayed at "opening" in packaged builds.** The phone app files
  lived in a separate module that older packagers did not include in the EXE, so phone access never started there
  while it worked from source. The phone app is now part of the core module that every build contains, so phone
  access works in the packaged build no matter which packager made it.

## 1.9.28

- **Fix: a failed tunnel request could publish a wrong phone address.** When cloudflared's request to Cloudflare
  failed for a moment, its error message contains `https://api.trycloudflare.com`, which was mistaken for the tunnel
  address and sent to the phone. That address is now ignored; the real tunnel address is the only one published.
- **No more silent "opening the tunnel".** If the build is missing the phone module, the Network window and log now
  say so instead of showing "opening" forever.

## 1.9.27

- **Fix: phone tunnel stuck at "opening" in the packaged build while it worked from source.** cloudflared opens the
  tunnel fine, but in a windowed/armored EXE its output could not be read back through a pipe, so the address was
  never captured. cloudflared's output is now written to a file and read from there, which is reliable in a no-console
  packaged build — so the installed build behaves the same as running from source.

## 1.9.26

- **Phone tunnel uses http2 (TCP 443) only — no more QUIC/UDP.** cloudflared's default QUIC traffic can overwhelm or
  crash some home routers (whole-network drop-outs) and is also the protocol most often blocked, which left the tunnel
  stuck at "opening". The tunnel now connects over http2 from the start, so it is router-friendly and gets through
  restrictive networks without the UDP flood.

## 1.9.25

- **Phone tunnel never fails silently now.** The tunnel worker thread is fully guarded: it logs when cloudflared
  starts, and if anything unexpected stops the thread it is recorded instead of leaving phone access stuck at
  "opening the tunnel" with nothing in the log. This pins down the case where the tunnel works from source but an
  installed (Setup) build silently hangs.

## 1.9.24

- **Fix: cloudflared download could time out and leave phone access stuck.** The downloader now resumes an
  interrupted transfer from where it stopped and retries several times, so a brief network hiccup on the ~60 MB
  cloudflared download (common with the GitHub release CDN) no longer fails the whole download and leaves the tunnel
  stuck at "opening". If every attempt fails, the log says so clearly, and cloudflared.exe can also be placed by hand
  in `<data folder>\models\_tools\`.

## 1.9.23

- **Phone tunnel diagnostics.** When the tunnel will not open, the log now records the exact reason: cloudflared's
  own error line when no address is received, a clear success/failure line for the cloudflared download (with the
  error when a security program or firewall blocks it), so a stuck "opening the tunnel" is no longer silent. Helpful
  when the tunnel works from source but not from an installed (Setup) build.

## 1.9.22

- **Fix: phone access stuck at "opening the tunnel".** The Cloudflare quick tunnel uses QUIC (UDP) by default; when a
  router, ISP or security program blocks outbound UDP, cloudflared never gets an address and phone access stays at
  "opening…", so the phone reports "no PC found". The tunnel now detects this after a short wait and automatically
  retries over http2 (TCP 443), which gets through restrictive networks. If it still cannot open, a security program
  is likely blocking cloudflared itself — allow it in the firewall's application rules.

## 1.9.21

- **Fix: the packaged program could not open.** The phone module added in 1.9.19 was missing from the Dataset Studio
  build (and from builds made with the older packager). The packager (build 5) now includes it everywhere, and the
  program opens even if it is missing (phone access is then simply off).

## 1.9.20

- **Phone access now uses your own Cloudflare worker.** No phone server address is built into the program any more:
  in the Network server window you enter your own free worker address, and the phone section has '🛠 Setup steps',
  '💾 Save worker code' and 'Test'. Each user's phone finds only their own PC through their own worker. See
  `TELEFON_BENIOKU.md`.

## 1.9.19

- **Phone app (📱 phone access from anywhere).** Network server window → *Phone access* → scan the QR code once and
  add the page to the home screen. While the program runs, the phone reaches this PC from anywhere (mobile data too)
  through a free Cloudflare tunnel; the key protects every request and stays valid until a new key is made. The
  menus are the PC's own, in the PC's language: Generate (model, LoRA, ratio, count, quality, creativity/CFG,
  step 5 locked for models without a negative prompt), Upscale (picture × 2), Results (save / share). PRO adds:
  editor straight from the phone's gallery, image to video, and video upscale (gallery video or the PC's last video).
  Jobs run through the PC's own job system and also land in the PC's folders.

## 1.9.18

- **LoRA training on FLUX.3 Distilled (klein).** Distilled models are now in the training list too. The LoRA is trained
  directly on the Distilled transformer (its flow-map input is filled in), so it fits the model it is used on —
  a LoRA trained on Base and used on Distilled lost face detail in wide shots (misaligned eyes). Training samples use
  the Distilled pipeline (its own steps, CFG 1.0, no negative). Files end in `_flux3d`; Base LoRAs keep `_flux3`.

## 1.9.17

- **FLUX.3 Base: CFG and negative prompt work.** Base vs Distilled is now decided by the transformer itself
  (`flow_map` in its config), not by the folder or index name, and the matching pipeline is built even when the index
  file names the other variant. Base: the creativity slider is unlocked (default CFG 3.5, or the model's own value;
  range ≈ 5.3 … 1.3), the negative prompt is sent to the model and the LLM writes one. Distilled stays at CFG 1.0
  without a negative prompt. The custom model list shows `[FLUX.3 Base]` / `[FLUX.3 Distilled]`.
- **Step 5 (Special instructions / Things to avoid) is locked for models without a negative prompt**, with a note in
  the box. Text typed there for another model is kept but not sent. SD anatomy negatives stay SD 1.5 / SDXL only.
- **LoRA check in the log.** After a LoRA is loaded the log shows how many layers were bound (`bound / in file`), the
  strength actually applied and the LoRA's effect on the weights. 0 bound layers, all-zero LoRA weights or a strength
  that did not reach every layer are reported as errors instead of passing silently. A very weak LoRA gets a warning.
  Training ends with the same check on the trained LoRA.
- **Dataset Studio 1.2.7 (PRO): NSFW check.** Every exported picture is scanned (NudeNet 640m for exposed breasts,
  vagina, penis, anus, buttocks + a Falconsai ViT score), with or without captions, and the findings are written in
  detail to the captions, `dataset.json` and `_nsfw_report.txt`. If the check cannot run, `nsfw.checked = false`.

## 1.9.16

- **Dataset Studio 1.2.6 (PRO).**
  - **Caption LLM can be chosen:** Automatic (a vision model such as `qwen2.5vl` first), Off, or any installed Ollama
    model. Vision models also get the image and drop details that are not visible. The model stays loaded while
    captioning instead of reloading for every image (the reloads timed out on small GPUs and some captions fell back to
    a different style).
  - Captions no longer contain `<trigger>` or `<name>`: every caption starts the same way, `name woman …`, with the same
    subject noun (no mix of woman / girl / no subject). Measured hair color wins over a conflicting description; written
    text, signs and brand names are left out; the "bright skin spot" tag is only written when the skin is not shiny.
  - Face / person crops are at least 512 px (smaller crops are grown inside the photo, or the photo is used uncropped).
  - Video frames less than ~1.5 s apart from the same video count as near-duplicates; only the best one is kept.
  - Dataset statistics (`prep.selected`, `train_hint.images`, caption distribution) are counted from the items actually
    saved; duplicates skipped at import are reported. Red/ginger hair is no longer counted from "red lips" or "red
    dress", gray hair and bold lipstick are counted, and every item has `cropped: true/false`.

## 1.9.15

- **Video AI upscale keeps the sound (PRO).** Upscaled videos used to come out silent; the original sound is now
  copied into the result (AAC / MP3 as is, other formats converted to AAC, trimmed to the video if the upscale is
  stopped early). The full PRO build already includes ffmpeg; otherwise the program offers a one-time FFmpeg (LGPL)
  download (~80 MB) when the video may have sound.
- **Video LoRA training (PRO)** gets the same RAM-assisted memory fix as the image models.
- **FLUX.3 LoRA training no longer fills the RAM on small GPUs.** In RAM-assisted mode (4–8 GB cards) the weights
  of every transformer block stayed on the GPU until the end of the backward pass (PyTorch's checkpoint recompute stops
  early and skipped the hook that sends them back), so on Windows they spilled into system RAM and filled it within the
  first steps. Each block now goes back to RAM as soon as its backward pass is done. The same fix applies to FLUX.2
  [klein] and Z-Image training.
- **Fixed "Expected all tensors to be on the same device … mat2 is on cpu" during training.** The text encoder no
  longer runs its unused output layer (`lm_head`, which shares its weights with the input embeddings), and weight
  groups that are never called directly (ModuleList / ModuleDict) are no longer swapped out to RAM.
- **FLUX.3 training uses less memory.** The text encoder's image tower and the transformer's reference-image blocks
  (not used for text-to-image training) are dropped before training, and pinned RAM is only used when it really fits
  (PyTorch rounds every pinned block up to the next power of two).
- **New model: FLUX.1 [schnell]** (Apache-2.0, 12B, 4 steps) in the downloads. Its weights need about 34 GB of RAM,
  so it is marked "slow" on 32 GB PCs (it runs from the page file); 48 GB+ RAM is ideal. FLUX.1 LoRAs are matched to it
  automatically.

## 1.9.14

- **Image editor (PRO) now actually edits with FLUX.2.** The editor was sending the image to FLUX.2's text-to-image
  pipeline with no denoising strength, so the model returned the picture almost unchanged. It now edits through the
  model's own img2img/inpaint pipeline (the same path the detailer and hires fix use), driven by the "Change"
  setting. The strength selector (Subtle / Medium / Strong) is now available for FLUX.2 as well as InstructPix2Pix —
  raise it if an edit is too weak.

## 1.9.13

- FREE edition's "Get PRO" button now opens the PRO one-time purchase page directly.

## 1.9.12

- **Quality selector on the main screen** (next to the image model), showing the step count for the selected model.
- A model without its own saved quality now starts at Auto instead of inheriting the old global setting (FLUX.3 base
  no longer starts at Ultra / 50 steps).

## 1.9.11

- Round program icon (transparent corners) for the window, taskbar, Start menu and the built EXE.

## 1.9.10

- **Start menu / taskbar icon.** On first start the program adds an "AI Local Image Studio" shortcut to the Start
  menu with its own icon and app ID, so pinned tiles and the taskbar show the program icon instead of a blank one.
- **Faster RAM-assisted training on 32 GB PCs.** Swapped weights now use pinned memory when enough RAM is free
  (faster GPU copies every step).
- The training log names the actual model being loaded (it always said "SD 1.5").

## 1.9.9

- **FLUX.3 much faster on small GPUs.** Offloaded weights are now streamed to the GPU ahead of time instead of being
  copied back and re-allocated in system RAM after every layer, which made a 1344×768 image take ~84 s per step on a
  4 GB card.
- **Quality is remembered per model.** An "Ultra" chosen for a fast model (FLUX.2: 8 steps) no longer makes FLUX.3
  base start with 50 steps; each model keeps its own quality setting (default: Auto).
- FLUX.3 base step presets: 20 / 28 / 40 / 50 (fast / balanced / detailed / ultra).

## 1.9.8

- **FLUX.3 `apply_chat_template` crash: real cause found and fixed.** FLUX.3's Qwen3-VL processor needs
  `torchvision`, which the app's engine doesn't install, so the processor silently loaded as nothing. The app now
  falls back to a text-only processor (same tokenizer and chat template, identical prompt encoding).
- **FLUX.3 loads only from your folder, offline.** Its index points at the Hugging Face repo; every component is now
  read from the local folder (no hidden ~20 GB download into the Hugging Face cache). A missing part gives a clear
  error naming the folder.
- **Memory optimisation for FLUX.3 actually works.** Modular pipelines don't support the usual CPU-offload calls, so
  FLUX.3 was quietly running on the CPU. It now uses GPU group offloading (block-level for the transformer,
  layer-level for the text encoder and VAE) following the memory profile, so it runs on 4 GB cards with system RAM.
- **FLUX.3 base and distilled are told apart correctly.** Step presets come from the model's own `config.json`
  (base 28/36/50/50, distilled 8/12/16/16). The base model's guidance (3.5) is applied through the pipeline's guider —
  the old `guidance_scale` argument was silently ignored.
- **Live progress and an instant Stop** for FLUX.3 generation, editing and detail passes.
- **LoRA training on FLUX.3 [klein] base.** A FLUX.3 base folder now appears in the LoRA training list (nothing is
  downloaded). Training follows the official recipe (stacked Qwen3-VL hidden layers, flow matching with shift 6.93,
  LoRA on attention and feed-forward layers); the transformer is loaded only after the captions are encoded to keep
  RAM low. The LoRA works with FLUX.3 base and with the fast distilled model. On 4 GB GPUs it runs RAM-assisted.
- **FLUX.3 LoRAs** (your own and downloaded ones) are recognised and offered only for FLUX.3 models.
- **Training fix:** during FLUX.2 / Z-Image training the preview image could stop the run with
  "text encoder already released" when the dataset had many different captions.
- **Image editor (PRO) with FLUX.3:** fixed a `KeyError` when a folder model was selected; edited file names no longer
  contain `:` or `/`.
- If the engine ever reports "pipeline not loaded", the model is reloaded once automatically.

## 1.9.7

- **FLUX.3 prompt-upsampler crash fixed for good.** In addition to removing the upsampler block, the app now patches
  the upsampler call so that when the ~9B upsampler model isn't present it simply returns the prompt unchanged — so it
  can't crash with `apply_chat_template` regardless of the diffusers build. Distilled FLUX.3 also uses ~16 steps max
  (was up to 24), so it's faster on small GPUs.

## 1.9.6

- **FLUX.3 generation no longer crashes on the prompt upsampler.** FLUX.3's modular pipeline runs a prompt-upsampler
  step that needs a separate ~9B model (`flux-3-image-klein-pup`). The app doesn't download it, so that step crashed
  with `'NoneType' object has no attribute 'apply_chat_template'`. The upsampler step is now removed from the pipeline
  at load time (the documented `blocks.sub_blocks.pop(...)`), so generation works without it. Tip: write **detailed,
  full-caption prompts** for FLUX.3 — without the upsampler, very short prompts give generic results.

## 1.9.5

- **Big modular models (FLUX.3) no longer blow up memory in upscale / detail.** A detected modular model is now
  always loaded with CPU offload (never fully onto the GPU), and its memory estimate ignores the unused alternate
  quantizations in `variants/`. This fixes the AI upscaler and hi-res detail pass asking for far more VRAM/RAM than
  the model actually needs.

## 1.9.4

- **FLUX.3 in more places.** A detected FLUX.3 / diffusers-folder model can now also be used for the hi-res detail
  pass (and, in the PRO build, in the AI upscaler's detail step and the image editor) — it adds detail by editing the
  image with a prompt. Video and LoRA training still use their own model types (FLUX.3 is an image model, so it can't
  generate video, and training needs the base checkpoint with a dedicated trainer).

## 1.9.3

- **FLUX.3 Image Klein (Modular Diffusers) support.** FLUX.3 ships in the new Modular Diffusers format
  (`modular_model_index.json`, loaded with `ModularPipeline`), which is different from older models. The app now
  detects such a folder — in `addons\models\` **or** next to the built-in models in `models\image\` — loads it with
  `ModularPipeline` (distilled: 16 steps, no guidance; base: 50 steps), and generates with it. It appears only when
  the folder is present and is never downloaded. Needs a diffusers version new enough to include FLUX.3; otherwise the
  app shows a clear message instead of failing silently.

## 1.9.1

- **Local diffusers-format models (e.g. FLUX.3 Image Klein).** Drop a complete diffusers model folder (one with a
  `model_index.json`, FLUX.3 and similar) into `addons\models\` and it appears in the model list, marked 📦. The app
  never downloads these — they show up only when the folder is present, and nothing extra is listed otherwise. They
  load through the standard diffusers pipeline; if the installed diffusers version is too old for that model, you get
  a clear message instead of a crash.

## 1.9.0

- **Training preview now varies.** The live sample during LoRA training was locked to a fixed seed and the first
  caption, so every preview looked the same. It now picks a random seed and a random caption from the dataset at each
  checkpoint, so the preview reflects real progress.
- **Preview image shows at full size.** The training-screen preview box was clamped to a tiny area and the sample was
  barely visible; it now fills the box.
- **Window / taskbar icon fixed.** The app icon could be missing from the title bar and taskbar (it showed only on the
  .exe). The icon is now applied app-wide and falls back cleanly, so it shows in the title bar and taskbar too.
- **Nectar notch integration (optional).** If the [Nectar](https://github.com/kua8/Nectar) notch app (kua8) is running,
  the app reports its status there — working while generating or training, done when finished — shown with Nectar's own
  colors/mascot. It is best-effort and does nothing if Nectar is not running; toggle it in the network settings.

## 1.8.7

- **Training preview fixed.** The "next sample" countdown was resetting to when each sample *appeared*, which drifted
  from the real schedule (sample images take time to render, and step times vary), so it jumped around. It is now
  locked to the trainer's actual schedule — every *checkpoint* minutes from the start — so it counts down smoothly.
- The training preview now shows, at a glance: how often a sample is produced, how long until the next one, which
  dataset/trigger is training, and the last sample's step.

## 1.8.5 – 1.8.6

- **Fixed "could not load LoRA" (`requires_grad=True on inference tensor`).** Generating with a freshly trained LoRA
  (or the training preview) could fail because image generation ran under `inference_mode`, which taints tensors so a
  LoRA can't be injected afterwards. Generation now runs under `no_grad`, so trained LoRAs load and apply correctly.
- **Taskbar icon when run from source.** The window now sets an app identity so Windows shows the program's own icon
  in the taskbar instead of Python's (requires `simge.ico` next to the program).

## 1.8.2 – 1.8.4

- **Fixed a crash when loading a model (`OSError [Errno 22]`)** on console-less (windowed) launches: the image/text
  libraries could write their progress bars to an invalid console handle and bring the program down. Standard
  output/error are now hardened at the earliest point for every process, and model-load progress bars are disabled,
  so loading a model to generate or train no longer crashes.
- A few helper sub-processes now decode their output as UTF-8, avoiding rare errors on non-UTF-8 Windows locales.
- Internal: removed long top-of-file description blocks from the source (kept short section comments); the version
  lives only in `APP_VERSION`.

## 1.8.1

- **LoRA delete fixed:** you can now delete LoRAs you added yourself too (not only the ones the program trained). The
  file is released before deleting and the move is retried, so a LoRA that is still loaded no longer blocks deletion.
  Deleted LoRAs still go to `loras\.trash` and are never overwritten.
- **Training window — live preview:** the latest sample image now shows right in the training panel, with a
  **"next sample in ~X"** countdown so you can see when the next preview is coming.
- **Character-LoRA training:** when a caption already starts with the trigger word, the trigger is no longer added a
  second time (no more `trigger, trigger woman …` duplication).
- **More stable builds:** windows (training, network, etc.) open reliably; an unexpected error now shows a message
  instead of closing the program, and is written to `logs\gui_errors.log`.

## 1.4.8

- Dropdown lists no longer clip text — every picker widens to fit its longest line.
- Real training speed is measured and saved to `logs\train_speed.json`; dataset tools use it to estimate training time.
- Datasets can carry a training hint (model, duration, checkpoint interval, hide-faces) that fills the training settings.
- A dataset image's `tags` (e.g. "full body, side view, standing") are added to the training text; duplicates already in the caption are skipped.
- "Hide faces" now works in Anatomy mode too: faces are blurred and not learned while bodies are learned fully.
