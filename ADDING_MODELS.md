# Adding your own models (FLUX.3 and other diffusers models)

AI Local Image Studio can use image models you download yourself — including **FLUX.3 Image Klein** and other
models that ship in the **Diffusers** or **Modular Diffusers** format. The app **never downloads these for you**.
You download the model once, drop the folder in the right place, and it shows up in the model list marked **📦**.
If the folder isn't there, nothing extra is listed.

Once a model is detected it can be used for **image generation**, the **hi‑res detail** pass, the **AI upscaler's
detail step** (PRO) and the **image editor** (PRO). A **FLUX.3 [klein] base** folder also shows up in **LoRA
training**.

---

## 1. Where to put the model

Put the model **folder** in either of these (inside your data folder — the one you chose during setup):

```
<data folder>\models\image\<your-model-name>
<data folder>\addons\models\<your-model-name>
```

Example (data folder on drive E:):

```
E:\AI Local Image Studio\models\image\flux3_klein
```

You can name the folder anything — the name you give it is the name shown in the app. Put it **next to** the other
model folders (`sd15`, `sdxl`, `flux2_klein_4b`, …); don't put it *inside* one of them.

## 2. What a valid model folder looks like

The folder must be a complete model in one of these two formats:

- **Diffusers format** — contains a `model_index.json` plus sub‑folders like `transformer/`, `text_encoder/`, `vae/`.
- **Modular Diffusers format** (this is what FLUX.3 uses) — contains a `modular_model_index.json` plus `transformer/`,
  `text_encoder/`, `vae/`.

A single `.safetensors` file (for example a ComfyUI checkpoint) is **not** enough on its own and will not be
detected. You need the full folder in one of the two layouts above.

---

## 3. Downloading a model from Hugging Face (step by step, Windows)

FLUX.3 is **gated** — you must accept its licence on the website and use an access token.

### 3a. Accept the licence and create a token on the site

1. Create a free account and sign in at **https://huggingface.co**.
2. Open the model page, e.g. **https://huggingface.co/black-forest-labs/flux-3-image-klein**, and click
   **"Agree and access repository"** to accept the licence. (Do this once per model.)
3. Go to **your avatar → Settings → Access Tokens** (direct link: **https://huggingface.co/settings/tokens**).
4. Click **Create new token**, choose type **Read**, give it a name, click **Create**, and **copy** the token
   (it looks like `hf_xxxxxxxx…`). Keep it private — treat it like a password.

### 3b. Download with CMD

Open **Command Prompt (cmd)** and run:

```bat
pip install -U "huggingface_hub[cli]"
```

Sign in with your token (paste the `hf_…` token when it asks):

```bat
huggingface-cli login
```

> On newer versions the command is `hf` instead of `huggingface-cli` — e.g. `hf auth login`. Either is fine.

Download the model straight into the app's models folder (change the path to your data folder):

```bat
huggingface-cli download black-forest-labs/flux-3-image-klein --local-dir "E:\AI Local Image Studio\models\image\flux3_klein"
```

That's it — the files land in `…\models\image\flux3_klein`, which is exactly where the app looks.

- **Distilled** (everyday use, 16 steps, no guidance): `black-forest-labs/flux-3-image-klein`
- **Base** (for LoRA training, 50 steps, guidance): `black-forest-labs/flux-3-image-klein-base`

The app only uses `modular_model_index.json`, `config.json` and the `transformer\`, `text_encoder\` and `vae\`
folders. The top-level `model.safetensors`, `ae.safetensors` and the `variants\` folder are not used (about 23 GB);
you can delete them after the download.

### 3c. Alternative: download with git

If you prefer git (needs **Git** and **Git LFS** installed — https://git-lfs.com):

```bat
git lfs install
git clone https://huggingface.co/black-forest-labs/flux-3-image-klein "E:\AI Local Image Studio\models\image\flux3_klein"
```

If the repo is gated, git will ask for your username and your **token** as the password.

---

## 4. Turn it on in the app

1. Fully **close and reopen** the app (so it rescans the models folder).
2. Open the model list — your model appears as **📦 \<folder name\>**.
3. Pick it and generate. For FLUX.3 the app uses the modular pipeline automatically (distilled: 16 steps, no
   guidance; base: 50 steps, guidance 3.5).
4. To train a LoRA on FLUX.3, open the training window and pick the FLUX.3 base folder as the model. The LoRA also
   works with the distilled model.

---

## 5. Requirements and troubleshooting

- **It doesn't appear at all** → check the folder is in `models\image\` or `addons\models\`, that it contains
  `model_index.json` **or** `modular_model_index.json`, and that you reopened the app.
- **It appears but fails to load with a message like "diffusers … lacks ModularPipeline / Flux3…"** → the
  installed **diffusers is too old** for this model (FLUX.3 needs a recent diffusers; 0.43 works). Reinstall / repair the
  image engine from section 6 of the app; it installs the current diffusers.
- **Nothing extra is downloaded** → the app loads FLUX.3 only from your folder and skips the separate ~9B prompt
  upsampler (`flux-3-image-klein-pup`). Older versions could download FLUX.3 parts (including that upsampler) into
  `<data folder>\cache\huggingface\hub\models--black-forest-labs--flux-3-image-klein*`; those folders can be deleted.
- **Disk space and memory** → a FLUX.3 klein folder needs about 20 GB on disk (transformer ~11 GB + text encoder
  ~9 GB) and about 21 GB of RAM. On small GPUs (4 GB) the app offloads automatically — it works, just slower.

---

Notes: you are responsible for complying with each model's licence. The app does not download these models on its
own; it only reads a folder you placed yourself.
