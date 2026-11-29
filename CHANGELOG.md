# Changelog

All notable changes to AI Local Image Studio are listed here. This repository is the free, open-source core
(image generation, prompt writer, LoRA training, network server, LoRA tools). A one-click Windows **PRO** build for
supporters adds separate advanced tools — image→video + video LoRA training, a standalone editor/retouch tool, a
batch upscaler, and **Dataset Studio** — at **[patreon.com/GTEtemcan](https://www.patreon.com/GTEtemcan)**.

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
