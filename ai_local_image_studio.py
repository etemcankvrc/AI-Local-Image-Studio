# -*- coding: utf-8 -*-
import os
import sys
import json
import re
import time
import random
import shutil
import threading
import queue
import traceback
import subprocess
import locale
import platform
import importlib
import importlib.util

APP_NAME = "AI Local Image Studio"
APP_VERSION = '3.0.2'
UI_EDITION = "Grafit 2"


def _startup_log(stage, error, paths=None):
    folders = []
    if paths is not None:
        folders.append(paths.logs)
    try:
        data = os.environ.get("AILS_DATA_ROOT") or load_pointer().get("data_root")
        if data:
            folders.append(os.path.join(data, "logs"))
    except Exception:
        pass
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("TEMP")):
        if base:
            folders.append(os.path.join(base, APP_NAME, "logs"))
    kind, value, tb = error
    for folder in dict.fromkeys(folders):
        try:
            os.makedirs(folder, exist_ok=True)
            name = os.path.abspath(os.path.join(folder, "startup.log"))
            with open(name, "a", encoding="utf-8", errors="replace") as out:
                out.write(time.strftime("%d.%m.%Y %H:%M:%S") + f" | {APP_NAME} {APP_VERSION} | Python {platform.python_version()} | {stage}\n")
                traceback.print_exception(kind, value, tb, file=out)
            return name
        except Exception:
            continue
    return ""


def _startup_error(kind, value, tb, paths=None):
    name = _startup_log("startup", (kind, value, tb), paths)
    detail = f"{kind.__name__}: {str(value)[:450]}"
    note = detail + ("\n\n" + name if name else "")
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, note, APP_NAME, 0x10)
        else:
            messagebox.showerror(APP_NAME, note)
    except Exception:
        pass
    sys.__excepthook__(kind, value, tb)


if __name__ == "__main__" and hasattr(sys, "excepthook"):
    sys.excepthook = _startup_error


def _app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _app_dir()


def _icon_file():
    seen = []
    for d in (APP_DIR, os.getcwd(), os.path.dirname(os.path.abspath(sys.argv[0] or ".")),
              getattr(sys, "_MEIPASS", "")):
        if d and d not in seen:
            seen.append(d)
            p = os.path.join(d, "simge.ico")
            if os.path.exists(p):
                return p
    return None


def apply_window_icon(win):
    p = _icon_file()
    if not p:
        return
    try:
        win.iconbitmap(default=p)
    except Exception:
        try:
            win.iconbitmap(p)
        except Exception:
            pass
    try:
        from PIL import Image, ImageTk
        win._icon_photo = ImageTk.PhotoImage(Image.open(p))
        win.iconphoto(True, win._icon_photo)
    except Exception:
        pass
SCRIPT_PATH = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import tkinter.font as tkfont

import ails_core as core
import ails_refine
try:
    import ails_phone
except ImportError:
    ails_phone = core

PRO_MODULE_NAMES = ()
PRO_MODULES = []
PRO_ERRORS = []
for _pro_name in PRO_MODULE_NAMES:
    try:
        PRO_MODULES.append(importlib.import_module(_pro_name))
    except ImportError as _pro_e:
        if getattr(_pro_e, "name", None) != _pro_name:
            PRO_ERRORS.append((_pro_name, traceback.format_exc()))
    except Exception:
        PRO_ERRORS.append((_pro_name, traceback.format_exc()))
EDITOR = next((m for m in PRO_MODULES if m.__name__ == "ails_editor"), None)
VIDEO_MOD = next((m for m in PRO_MODULES if m.__name__ == "ails_video"), None)
APP_EDITION = " PRO" if PRO_MODULES else ""
JUDGE = None
if PRO_MODULES:
    try:
        JUDGE = importlib.import_module("ails_judge")
    except Exception:
        PRO_ERRORS.append(("ails_judge", traceback.format_exc()))
JUDGE_LOAD_FAILED = bool(PRO_MODULES) and JUDGE is None
PRO_PAGE_URL = "https://www.patreon.com/GTEtemcan"


def pro_module_for(item):
    for m in PRO_MODULES:
        if item.startswith(m.PREFIX + ":"):
            return m
    return None


def ensure_std_streams():
    core.harden_std_streams()


class _ProNS:
    __slots__ = ("_g",)

    def __init__(self, g):
        object.__setattr__(self, "_g", g)

    def __getattr__(self, k):
        try:
            return self._g[k]
        except KeyError:
            raise AttributeError(k)

    def __setattr__(self, k, v):
        self._g[k] = v

IS_WIN = core.IS_WIN
LANG_DIR = os.path.join(APP_DIR, "lang")
LICENSES_DIR = os.path.join(APP_DIR, "LICENSES")
LICENSE_ACK_VERSION = "1"

GRAPHITE = True
BG, FRM, TXT, LBL, BTN = "#191A1C", "#252629", "#F3F4F5", "#C6C9CD", "#34363A"
BLUE, ORANGE, RED, WARN, GREEN = "#87DCCB", "#11765F", "#A83E48", "#EAC17E", "#77DAB2"
DEV_BG, DEV_BORDER = "#212326", "#3A3D40"
CARD_BG, CANVAS_BG = "#222326", "#111214"


def appearance(root,paths):
    root.configure(bg=BG)


UI_FONT = "Segoe UI" if IS_WIN else "DejaVu Sans"

LANGS = {"English": "en", "Türkçe": "tr", "한국어": "ko", "Deutsch": "de"}

EN = {
    "comfy_unavailable": "ComfyUI is unavailable. You can still use the built-in engine. Check startup.log for details.",
    "loc_title": "AI Local Image Studio — Storage Location",
    "loc_intro": "Choose where the program stores its files. The image engine (~6 GB), every model (2–21 GB each), caches and your images all go into this folder — large files are never written anywhere else. Pick the drive with the most free space.",
    "loc_lang": "Language:",
    "loc_drives": "Drives:",
    "loc_drive": "{drive}   {free:.1f} GB free of {total:.0f} GB",
    "loc_recommended": "✅ recommended",
    "loc_folder": "Folder:",
    "loc_browse": "Browse…",
    "loc_free": "Free space at this location: {free:.1f} GB",
    "loc_warn_space": "⚠️ Only {free:.1f} GB free here. At least {need} GB is recommended.",
    "loc_not_writable": "This folder cannot be written to. Please choose another one.",
    "loc_continue": "✅ Continue",
    "loc_exit": "Exit",
    "loc_continue_anyway": "Continue anyway?",
    "prep_title": "Preparing AI Local Image Studio…",
    "prep_venv": "Creating the program's own Python environment (one time — nothing is installed into your system Python)…",
    "prep_basic": "Installing small basic components (~40 MB)…",
    "prep_fail": "Preparation failed:\n\n{err}",
    "prep_no_venv": "This Python cannot create a virtual environment (the 'venv' / 'ensurepip' modules are missing). Open the program again and answer Yes to the program's own Python, or install 64-bit Python 3.12 from python.org.",
    "prep_old_python": "Python {ver} is too old. Python 3.10 or newer is required.",
    "move_title": "Moving data to the new folder…",
    "move_fail": "Moving failed — the old folder is still used.\n\n{err}",
    "cleanup_title": "Free up space",
    "cleanup_msg": "The previous version left a broken PyTorch installation and a download cache on drive {drive} (~{size:.1f} GB). They are not used anymore.\n\nDelete them to free up space?",
    "cleanup_done": "{size:.1f} GB freed.",
    "btn_style": "🧠 TRAINING / IMAGE ANALYSIS",
    "dev_lbl": "🖥️ Hardware:",
    "hw_gpu": "GPU: {name} ({vram:.1f} GB VRAM)",
    "hw_nogpu": "No NVIDIA GPU found → CPU mode",
    "hw_ram": "RAM: {ram:.0f} GB",
    "hw_page": "Page file: {pf:.0f} GB",
    "hw_disk": "💾 {drive} {free:.1f} GB free",
    "hw_engine_ok": "⚙️ Engine ✔ ({mode})",
    "hw_engine_missing": "⚙️ Engine not installed",
    "profile_lbl": "Profile:",
    "prof_auto": "🤖 Automatic (recommended)",
    "prof_full": "🟢 Full GPU",
    "prof_normal": "🔵 Normal",
    "prof_balanced": "🟡 Balanced",
    "prof_low": "🟠 Low VRAM",
    "prof_cpu": "⚪ CPU only",
    "prof_desc_full": "fast — the whole model stays in VRAM",
    "prof_desc_normal": "model parts are moved to the GPU one by one",
    "prof_desc_balanced": "parts move to the GPU one by one + memory-saving decoding",
    "prof_desc_low": "layer-by-layer loading — slow but stable",
    "prof_desc_cpu": "no GPU acceleration — very slow but works",
    "model_profile_info": "{model} → {profile}: {desc}",
    "sec1": "1. What should be drawn?  (English, Türkçe, 한국어, Deutsch)",
    "use_llm": "🤖 Prepare the prompt with AI (LLM)",
    "show_prompt": "👁️ Show the prompt before generating",
    "sec2": "2. Output Folder",
    "btn_folder": "Select Folder",
    "btn_open_folder": "📂 Open",
    "sec3": "3. Size & Count",
    "lbl_aspect": "Ratio:",
    "lbl_orient": "Orientation:",
    "lbl_res": "Resolution:",
    "lbl_count": "Count:",
    "btn_advanced": "🎛️ Advanced Settings",
    "auto": "🤖 Auto",
    "orient_landscape": "Landscape",
    "orient_portrait": "Portrait",
    "res_low": "Low",
    "res_normal": "Normal",
    "res_high": "High",
    "q_fast": "Fast",
    "q_balanced": "Balanced",
    "q_detailed": "Detailed",
    "sec4": "4. AI Settings",
    "lbl_image_model": "Image model:",
    "lbl_llm": "LLM:",
    "not_installed": "(not downloaded)",
    "lbl_llm_server": "LLM server:",
    "llm_local": "🖥️ This computer",
    "llm_manual": "✏️ Enter IP…",
    "btn_scan": "🔍 Search network",
    "llm_loc_local": "📂 LLM models: {path}  ({free:.1f} GB free)",
    "llm_loc_remote": "🌐 The LLM runs on {host} — this PC's VRAM stays free for images",
    "llm_loc_none": "📂 Ollama is not installed — it is installed on first use (after your approval)",
    "ask_ip_title": "Ollama on the network",
    "ask_ip": "IP address of the computer running Ollama (e.g. 192.168.1.50):",
    "bad_ip": "Please enter a local network address (192.168.x.x, 10.x.x.x or 172.16–31.x.x).",
    "remote_help_title": "Using Ollama on another computer",
    "remote_help": "On the other computer:\n1) Open Ollama → Settings → turn on 'Expose Ollama to the network'.\n2) Allow port 11434 in the Windows Firewall (click 'Allow' if Windows asks).\n3) Both computers must be on the same network.\n\nThen press '🔍 Search network' here or enter the IP manually. If it is not found automatically, entering the IP always works.\n\nBenefit: the LLM runs on the other computer, so all of this PC's VRAM stays free for the image model.",
    "scan_start": "🔍 Searching the network for Ollama (only known neighbour devices, at most {n}, one by one)…",
    "scan_found": "🌐 Ollama found on the network: {hosts} — select it under 'LLM server'.",
    "scan_none": "No Ollama found on the network. You can enter the IP manually.",
    "remote_ok": "🌐 Connected to {host} (Ollama {ver}, {n} models).",
    "remote_fail": "⚠️ {host} could not be reached. New attempts are made at growing intervals (max. 60 s).",
    "remote_fallback": "⚠️ Network Ollama unreachable → using the Ollama on this computer.",
    "sec5": "5. Special Instructions / Things to Avoid",
    "sec5_hint": "LLM on: write freely (e.g. 'no text, no people'). LLM off: used directly as the negative prompt.",
    "sec5_na": "🔒 {name} does not support a negative prompt — this field is locked for this model.",
    "sec6": "6. Download / Delete (Engine, Models — Size, PC Fit, License)",
    "btn_download": "Download",
    "btn_delete": "Delete",
    "btn_data_dir": "📁 Data Folder",
    "sec7": "7. Interface Language",
    "btn_start": "🚀 GENERATE IMAGE",
    "btn_stop": "⛔ STOP",
    "chk_shutdown": "🔌 Shut down PC when done",
    "log_title": "System Log",
    "gallery_title": "🖼️ Gallery",
    "gallery_empty": "Generated images will appear here.",
    "btn_show_file": "📂 Show in Folder",
    "btn_upscale": "⬆️ Upscale 2x",
    "btn_copy_prompt": "📋 Copy Prompt",
    "btn_reuse": "♻️ Reuse Settings",
    "progress": "Progress: {p}%",
    "counter": "Image: {i}/{n} | Step: {s}/{S}",
    "status_ready": "Ready.",
    "status_setup": "Checking…",
    "status_llm": "AI is preparing the prompt…",
    "status_loading": "Loading the image model…",
    "status_gen": "Generating…",
    "status_download": "Downloading…",
    "status_install": "Installing…",
    "status_upscale": "Upscaling…",
    "status_scan": "Searching the network…",
    "status_done": "Done.",
    "status_stopped": "Stopped.",
    "status_error": "Error — see the log.",
    "fit_ok": "✅ Runs comfortably",
    "fit_slow": "⚠️ Slow (uses RAM)",
    "fit_no": "❌ Not recommended on this PC",
    "kind_engine": "Engine",
    "kind_image": "Image",
    "kind_llm": "LLM",
    "ph_tab_train": "🎓 Train",
    "ph_tr_sec_data": "Training pictures",
    "ph_tr_sec_train": "Start LoRA training on the PC",
    "ph_tr_sec_state": "Training status",
    "ph_tr_set": "Dataset:",
    "ph_tr_new": "＋ New dataset",
    "ph_tr_name": "Name of the new dataset",
    "ph_tr_learn": "What it learns:",
    "ph_tr_add": "📷 Add photos / videos",
    "ph_tr_uploading": "Sending {i}/{n}…",
    "ph_tr_uploaded": "{n} added · the dataset now has {c} pictures",
    "ph_tr_upfail": "{n} failed",
    "ph_tr_count": "{n} pictures in this dataset",
    "ph_tr_base": "Base model:",
    "ph_tr_minutes": "Training time (minutes):",
    "ph_tr_consent": "This is my own face, or the person agreed to it",
    "ph_tr_start": "▶ Start training on the PC",
    "ph_tr_stop": "⏹ Stop training (saves the latest state)",
    "ph_tr_started": "Training started on the PC.",
    "ph_tr_idle": "No training running.",
    "ph_tr_running": "Training: {steps} steps · {time}",
    "ph_tr_done": "Finished: {name} · {steps} steps",
    "ph_tr_stopped_saved": "Stopped and saved: {name} · {steps} steps",
    "ph_tr_failed": "Training ended with an error — see the log on the PC.",
    "ph_tr_sample": "Latest sample (step {s})",
    "ph_tr_slow": "slow on this PC",
    "ph_tr_need_dl": "download it on the PC first",
    "ph_tr_need_consent": "Face training needs consent: tick “This is my own face, or the person agreed to it”.",
    "ph_tr_missing": "Missing on the PC: {items} — download it on the PC first.",
    "ph_tr_busy": "The PC is busy with another job — try again when it ends.",
    "ph_tr_badfile": "Not a picture or video: {name}",
    "ph_tr_noname": "Give the new dataset a name first.",
    "ph_tr_novideo": "Videos need OpenCV on the PC — add a video once on the PC, then try again.",
    "ph_tr_noset": "Dataset not found on the PC.",
    "ph_tr_empty": "This dataset has no pictures yet.",
    "btn_models": "📦 Model manager — download & delete",
    "kind_vlm": "VLM",
    "lbl_translator": "Translator:",
    "tr_off": "Off — the LLM translates",
    "tr_off_short": "off",
    "tr_same": "Same as main ({name})",
    "llm_same": "Same as main ({name})",
    "log_translated": "🌐 Translated with {name}: {text}",
    "log_tr_fail": "⚠️ Translation failed, continuing with the original text: {err}",
    "log_llm_gender": "⚧ The text doesn't say man or woman, so the prompt was kept gender-neutral (person / they).",
    "kind_translate": "Translator",
    "desc_tg_4b": "Google's translation model (55 languages). Translates your text to English before the prompt is written — fixes he/she guesses from Turkish, Korean and other languages. Fast.",
    "desc_tg_12b": "Bigger TranslateGemma — better with long or tricky sentences. Beats Gemma 3 27B at translation.",
    "desc_tg_27b": "Largest TranslateGemma — best translation quality, needs a big GPU or lots of RAM.",
    "mp_title": "Model manager",
    "mp_hint": "Every downloadable part of the program in one place, sorted by what it does. Select a row and press Download (or double-click); ✔ = installed. LLM and VLM models are downloaded through Ollama.",
    "mp_col_st": "✔",
    "mp_col_name": "Name",
    "mp_col_size": "Size",
    "mp_col_lic": "License",
    "mp_col_fit": "Your PC",
    "mp_col_desc": "What it does",
    "mp_tab_engine": "⚙ Engine",
    "mp_tab_img": "🖼 Image",
    "mp_tab_llm": "🧠 LLM (text)",
    "mp_tab_vlm": "👁 VLM (image analysis)",
    "mp_tab_up": "🔍 Upscale",
    "mp_tab_edit": "✏️ Editor",
    "mp_tab_fix": "🙂 Face/hand, captions",
    "mp_tab_vid": "🎬 Video",
    "mp_stop": "⏹ Stop",
    "mp_close": "Close",
    "mp_refresh": "🔄 Refresh",
    "mp_other_ollama": "Installed in Ollama (not from this list)",
    "desc_qwen3_14b": "🧠 Strongest prompt helper — needs ~11 GB VRAM",
    "desc_vlm_qwen3vl_2b": "👁 Small & fast image reader — weak PCs",
    "desc_vlm_qwen3vl_4b": "👁 Recommended — dataset curator & captions",
    "desc_vlm_qwen3vl_8b": "👁 More accurate image analysis — 8 GB+ VRAM",
    "desc_vlm_qwen3vl_30b": "👁 Top quality (MoE) — 24 GB VRAM or lots of RAM",
    "desc_vlm_qwen25vl_7b": "👁 Previous Qwen vision model — alternative",
    "desc_vlm_gemma3_4b": "👁 Google Gemma 3 — alternative image reader",
    "desc_vlm_gemma3_12b": "👁 Google Gemma 3 12B — detailed analysis",
    "kind_upscale": "Upscale",
    "engine_name": "Image engine (PyTorch + diffusers)",
    "engine_size": "{dl} download, {disk} on disk",
    "desc_engine": "⚙️ Needed for generating and upscaling",
    "desc_sd15": "🪶 Light & fast — runs even on 4 GB, 512 px",
    "desc_sdxl": "🖼️ Detailed 1024 px — huge ecosystem",
    "desc_zimage": "🔥 Top quality, photorealistic — 8 steps",
    "desc_klein": "⚡ Very fast & modern — 4 steps",
    "desc_flux1_schnell": "🌀 Classic FLUX.1 — 4 steps, heavy 12B (48 GB+ RAM ideal)",
    "desc_qwen3_4b": "🧠 Recommended prompt translator — 4 languages",
    "desc_qwen3_17b": "🪶 Smallest translator — very low VRAM",
    "desc_qwen3_8b": "🎯 Strongest translator — finer Korean/German nuance",
    "desc_qwen25_7b": "🌍 Alternative multilingual translator",
    "desc_esrgan": "⬆️ 2x upscaling — light, runs on 4 GB",
    "adv_title": "🎛️ Advanced Settings",
    "adv_size": "Resulting size:",
    "adv_creativity": "Creativity:",
    "adv_creat_low": "Faithful to prompt",
    "adv_creat_high": "Free interpretation",
    "adv_creat_na": "This model ignores this setting (turbo/distilled model).",
    "adv_quality": "Quality:",
    "adv_steps": "{n} steps",
    "adv_seed": "Seed:",
    "adv_seed_random": "🎲 Random",
    "adv_reset": "Reset to defaults",
    "adv_close": "Close",
    "adv_warn_high": "⚠️ High resolution on this profile can be very slow.",
    "preview_title": "Prompt Preview",
    "preview_pos": "Positive prompt (English):",
    "preview_neg": "Negative prompt:",
    "preview_neg_na": "Negative prompt: not used by this model.",
    "preview_ok": "✅ Generate",
    "preview_cancel": "✖ Cancel",
    "confirm_title": "Download confirmation",
    "confirm_head": "The following will be downloaded:",
    "confirm_item": "• {name} — {size}\n     → {path}",
    "confirm_free": "Free space: {drives}",
    "confirm_q": "Continue?",
    "ollama_name": "Ollama (LLM server)",
    "ollama_size": "~1–2 GB",
    "confirm_remote_pull": "{name} is not installed on {host}.\nDownload it to that computer ({size})?",
    "confirm_remote_delete": "{name} will be deleted from {host}. Continue?",
    "ollama_c_offer": "LLM models are currently saved to:\n{path}  ({free:.1f} GB free)\n\nSave LLM models to the program's data folder instead?\n{target}\n\nOllama is restarted once. Models already downloaded stay where they are.",
    "already_installed": "{name} is already installed.",
    "engine_reinstall_q": "The image engine is already installed. Reinstall / repair it?",
    "confirm_delete": "Delete {name} from disk?",
    "confirm_delete_engine": "The image engine is removed when the program restarts (it can be reinstalled with one click). Continue?",
    "log_hw": "Hardware: {txt}",
    "log_data": "📁 Data folder: {path}",
    "log_pagefile_warn": "⚠️ The Windows page file is small or disabled. If RAM fills up the system may freeze — set it to 'System managed size'.",
    "log_engine_missing": "⚙️ The image engine is not installed yet. It is installed after your approval when you first generate an image (or from section 6).",
    "log_engine_ready": "✅ Image engine ready: PyTorch {torch} ({mode}).",
    "log_engine_install": "⚙️ Installing the image engine into {path}…",
    "log_engine_libs": "Installing diffusers and helper libraries…",
    "log_engine_done": "✅ Image engine installed: PyTorch {torch} ({mode}).",
    "log_torch_index": "Installing PyTorch ({idx})…",
    "log_cuda_fail": "⚠️ The GPU could not be used with the engine — running on the CPU. Updating the NVIDIA driver usually fixes this.",
    "log_ollama_start": "Starting Ollama…",
    "log_ollama_restart": "Restarting Ollama so the new model folder takes effect…",
    "log_ollama_install": "Installing Ollama into {path}…",
    "log_ollama_fail": "⚠️ Ollama unavailable — the prompt is used as written (non-English prompts give weaker results).",
    "log_ollama_manual": "Please install Ollama from https://ollama.com and restart the program.",
    "log_ollama_env_set": "LLM models are now saved to {path}.",
    "log_llm_pull": "Downloading LLM {name}…",
    "log_llm_prompt": "AI prompt → {p}",
    "log_llm_neg": "AI negative → {n}",
    "log_llm_settings": "AI settings → {s}",
    "log_llm_cleaned": "🧹 The AI added details you didn't ask for ({n} words) — cleaned up ({m} words).",
    "log_llm_swap": "🛠 The AI wrote '{bad}' instead of '{good}' — corrected.",
    "log_llm_removed": "🛠 The AI added '{bad}', which you didn't ask for — removed.",
    "log_llm_added": "🛠 The AI left out '{good}' — added back.",
    "log_llm_trimmed": "✂ The AI wrote too much ({n} words for your {w}) — shortened to {m} words.",
    "log_llm_fail": "⚠️ AI prompt preparation failed — using the prompt as written. ({err})",
    "log_llm_unloaded": "Local Ollama models unloaded from VRAM: {names}",
    "log_profile": "Memory profile: {profile} ({desc})",
    "log_loading": "Loading {name}…",
    "log_loaded": "Model ready ({sec:.0f} s).",
    "gen_elapsed": "{t} elapsed",
    "gen_first_step": "preparing the first step…",
    "gen_eta": "~{per:.0f} s/step, ~{left} left",
    "log_gen_slow": "🐢 This model is slow on this card: ~{per:.0f} s per step, this image takes ~{mins:.0f} min. Faster: Resolution 'Low', fewer steps, or Stable Diffusion 1.5.",
    "log_gen_start": "Generating {i}/{n} — {w}×{h}, {steps} steps, seed {seed}",
    "log_saved": "Saved: {path} ({sec:.0f} s)",
    "log_oom": "⚠️ VRAM was not enough → switching to {profile} and retrying.",
    "log_oom_final": "❌ Not enough memory even in the lowest profile. Try a smaller model or lower resolution.",
    "log_ram_guard": "⛔ Memory Guard: free RAM dropped to {free:.1f} GB — the job was stopped safely to protect the system.",
    "err_ram": "❌ Not enough memory for this model: ~{need:.1f} GB needed, only {avail:.1f} GB available even with the Windows page file. Close other programs, enlarge the page file ('System managed size') or choose a smaller model.",
    "log_download_start": "Downloading {name} ({size}) → {path}",
    "log_download_done": "✅ {name} downloaded.",
    "log_deleted": "🗑️ {name} deleted.",
    "log_stopped": "⛔ Stopped by user.",
    "log_cancelled": "Cancelled.",
    "log_upscale_done": "✅ Upscaled: {path} ({sec:.0f} s)",
    "log_start": "{app} v{ver} started.",
    "err_disk_full": "❌ Not enough space on drive {drive} — ~{need:.1f} GB needed, {free:.1f} GB free. Free up space or choose another data folder (section 6 → 📁 Data Folder).",
    "log_net_retry": "🌐 Connection lost — continuing where it stopped in {s} s (attempt {n}/{m}).",
    "err_network": "❌ Internet / network connection problem — the download could not be completed. Check the connection and try again.",
    "err_engine_broken": "❌ The image engine is damaged. Restart the program — it is cleaned up at startup and can then be reinstalled with one click.",
    "err_hf_access": "❌ The model page could not be reached ({err}).",
    "err_generic": "❌ Error: {err}  (details: logs\\ails.log in the data folder)",
    "restart_title": "Restart required",
    "restart_q": "Restart the program now?",
    "data_dir_title": "Data Folder",
    "data_dir_info": "Current data folder:\n{path}\n({free:.1f} GB free)\n\nChoose a new folder? All data is moved there.",
    "data_dir_move_q": "Move ~{size:.1f} GB to:\n{path}\n\nThe program restarts. Ollama and its LLM models are not moved.",
    "data_dir_same": "That is already the current data folder.",
    "data_dir_inside": "The new folder cannot be inside the current data folder.",
    "shutdown_title": "⚠️ Shutdown Scheduled",
    "shutdown_msg": "🔌 Job finished! The PC will shut down in 60 seconds.\nPress the button below or untick the box to cancel.",
    "shutdown_cancel": "❌ CANCEL SHUTDOWN",
    "busy": "Another job is running. Please wait or press STOP.",
    "no_prompt": "Please describe the image first (section 1).",
    "no_image": "Select an image in the gallery first.",
    "licenses_title": "📜 Licenses & Third-Party Notices",
    "lic_intro": "AI Local Image Studio uses only components whose licenses allow commercial use. Models are downloaded by the user from their official sources; this program does not redistribute model weights.",
    "lic_rail": "CreativeML OpenRAIL-M / OpenRAIL++-M (SD 1.5, SDXL and models derived from them, e.g. InstructPix2Pix): commercial use is allowed, but the license's use-based restrictions (Attachment A) apply to every user and must be respected. Full texts: LICENSES folder of the program.",
    "lic_addons": "Add-ons (LoRA) that you place into the add-ons folder yourself are under your own license responsibility (v2).",
    "prompt_copied": "Prompt copied to clipboard.",
    "use_detailer": "🙂 Face fix",
    "kind_detailer": "Fixer",
    "detailer_name": "Face & Hand Fixer",
    "desc_detailer": "🩹 Finds faces & hands and redraws them sharper — detection on CPU, no extra VRAM",
    "q_ultra": "Ultra",
    "sampler_auto": "🤖 Auto (DPM++ 2M Karras)",
    "sampler_model": "model's own scheduler",
    "hires_on": "✅ On",
    "hires_off": "⛔ Off",
    "on": "on",
    "off": "off",
    "log_det_install": "Installing the face & hand fixer → {path}",
    "log_det_pip": "Installing OpenCV (only this package, ~41 MB download)…",
    "log_det_cv2": "OpenCV {ver} is ready.",
    "log_det_file": "Downloading {name} ({lic})…",
    "log_det_unavailable": "⚠️ The face & hand fixer could not be installed — images are generated without it. ({err})",
    "log_det_skip": "ℹ️ The face & hand fixer is not installed — skipped (you can download it in section 6).",
    "log_quality": "Quality: {q} — {steps} steps • sampler: {sampler} • second pass: {hires} • face/hand fix: {fix}",
    "log_turbo_steps": "ℹ️ This is a turbo (distilled) model: about {n} steps is ideal — many more steps rarely look better.",
    "log_hires": "Second pass (hires fix): {w}×{h}, strength {s}, {steps} steps…",
    "log_pass_unsupported": "⚠️ Second pass / face & hand fix is not available for {name} with this engine version — skipped.",
    "log_pass_oom": "⚠️ Not enough memory for the extra pass — skipped, the image is kept.",
    "log_pass_fail": "⚠️ Extra pass skipped: {err}",
    "log_saved_partial": "Stopped — the last finished version was saved: {path}",
    "status_hires": "Second pass (adding detail)…",
    "status_fix_detect": "Looking for the face…",
    "meta_fix": "🙂 {f} face(s)",
    "meta_base": "before fixing",
    "adv_grp_image": "📐 Image",
    "adv_grp_quality": "✨ Quality & fixing",
    "adv_steps_manual": "Steps (manual):",
    "adv_steps_zero": "0 = automatic",
    "adv_steps_manual_info": "✋ {n} steps (manual) — overrides the quality preset.",
    "adv_steps_preset_info": "Preset: {n} steps.",
    "adv_steps_turbo": "Turbo model: about {n} steps is ideal.",
    "adv_sampler": "Sampler:",
    "adv_sampler_info": "DPM++ 2M Karras gives the cleanest faces and hands at 25–40 steps.",
    "adv_sampler_na": "This model uses its own scheduler (turbo / flow model).",
    "adv_hires": "Second pass (hires fix):",
    "adv_hires_info": "→ redrawn at {w}×{h}, strength {s} (sharper faces & hands, ~1.5–2× time)",
    "adv_hires_off_info": "Off for this model / quality. Auto = on for SD 1.5 (Balanced and up) and SDXL (Ultra).",
    "adv_fix": "Face fix:",
    "btn_refine_panel": "🧑‍🤝‍🧑 Face/hand panel",
    "adv_face_panel": "Open the multi-face panel after generating",
    "log_fix_none": "🙂 Face refine: no confident face found — skipped.",
    "log_fix_big": "🙂 Face refine: the face is already large ({px} px) — second pass skipped.",
    "log_fix_done": "🙂 Face refine: {id} redrawn.",
    "adv_fix_on": "🙂 On",
    "adv_fix_ready": "✔ Installed — runs on the CPU, no extra VRAM.",
    "adv_fix_missing": "Not installed yet — it will be offered with your consent at the next generation ({size}).",
    "adv_fix_off_info": "Off.",
    "adv_auto_neg": "🛡️ Add anatomy negatives automatically (SD 1.5 / SDXL)",
    "adv_save_base": "💾 Also save the version before fixing (for comparison)",
    "adv_warn_hires_slow": "⚠️ The second pass can be very slow on this profile.",
    "v2_title": "🧠 Training / Image Analysis",
    "v2_intro": "Collect images and videos in a dataset (from your computer or, if you allow it, from openly licensed internet sources) and choose what it teaches: a style, a place, a subject or human anatomy. Images without a description are read by the program itself. Then choose: a light word card, a deep LoRA training or self-learning from your 👍/👎 ratings. Everything it creates appears under 🧩 LoRA on the main screen.",
    "v2_sec_dataset": "1. Dataset, type & tag",
    "v2_dataset": "Dataset:",
    "v2_new": "➕ New",
    "v2_delete": "🗑️ Delete",
    "v2_tag": "Tag:",
    "v2_tag_save": "💾 Save",
    "v2_tag_hint": "The name you will pick later when generating, e.g. 'manga style'.",
    "v2_stats": "{n} images • {mb:.1f} MB • from computer: {local}, from internet: {web}, from videos: {video} • created {date}",
    "v2_stats_none": "No dataset selected yet — click ➕ New.",
    "v2_no_dataset": "(no dataset yet)",
    "v2_new_title": "New dataset",
    "v2_new_prompt": "Name of the dataset (e.g. Manga covers):",
    "v2_delete_q": "Delete the dataset '{name}' and its {n} copied images?\n(Your original files are not touched.)",
    "v2_sec_local": "2. Add images from this computer",
    "v2_from_folder": "📁 From a folder…",
    "v2_from_files": "🖼️ Choose files…",
    "v2_recursive": "Include subfolders",
    "v2_copy": "Copy into the data folder (recommended)",
    "v2_min_side": "Skip images smaller than:",
    "v2_local_hint": "PNG, JPG, WEBP, BMP and videos (MP4, MOV, MKV, AVI, WEBM…). Identical images are recognised by their content. If you don't copy, only the file locations are stored (video frames are always saved).",
    "v2_images": "Images",
    "v2_sec_web": "3. Internet",
    "v2_offline": "🔌 Offline mode — this section never connects to the internet",
    "v2_web": "🌐 Allow adding images from the internet (open-licence search + direct links)",
    "v2_download": "⬇️ Download from links",
    "v2_web_limits": "One by one, at least 1 s apart, max {n} links per batch and {mb} MB per image.",
    "v2_web_off_offline": "Offline mode is on — no internet connection is made.",
    "v2_web_off": "Adding from the internet is off.",
    "v2_web_rights": "⚖️ Only add images you have the right to use. Copyright and licence responsibility for added images is yours.",
    "v2_web_rights_title": "Image rights",
    "v2_web_rights_q": "Images downloaded from the internet may be protected by copyright.\n\nI confirm that I have the right to use the images I add and that this responsibility is mine.\n\nContinue?",
    "v2_no_urls": "Paste direct image links (http/https), one per line.",
    "v2_download_q": "{n} link(s) will be downloaded one by one (about {sec:.1f} min or more, max {mb} MB per image).\n\nStart?",
    "v2_sec_analysis": "4. Analysis & learning",
    "v2_mode": "Mode:",
    "v2_mode_light": "Light — word card (fast)",
    "v2_mode_deep": "Deep — LoRA training",
    "v2_mode_light_info": "Reads the images and saves the {what} features they share as a word card; works with every image model.",
    "v2_mode_deep_info": "Trains a {what} LoRA on your images ({base}). {extra} It can also learn a person's face — use real people only with their consent (or yourself).",
    "v2_duration": "Duration:",
    "v2_until_stop": "Until I stop it",
    "v2_minutes": "Time limit",
    "v2_min_unit": "min",
    "v2_checkpoint": "Save progress every:",
    "v2_sample_each": "Generate a sample image at every save",
    "v2_sec_preview": "🖼️ Live preview",
    "v2_prev_idle": "The sample image will appear here during training.",
    "v2_prev_status": "📸 a sample every ~{mins} min · next in ~{time}",
    "v2_prev_set": "set: {name}",
    "v2_prev_last": "last: step {steps}",
    "v2_prev_off": "Sample images are off — turn on 'Generate a sample image at every save'.",
    "v2_prev_done": "✅ Training finished.",
    "v2_analysis_hint": "The longer it runs, the better the result. Stopping saves the latest state; starting again continues from there.",
    "v2_sec_addons": "📦 Add-ons (LoRA) folder",
    "v2_addons": "{path}\n{n} add-on file(s) (.safetensors) found.",
    "v2_addons_open": "📁 Open folder",
    "v2_addons_note": "The program never downloads add-ons. Files you place here are under your own licence responsibility; they appear under 🧩 LoRA on the main screen.",
    "v2_start": "▶ START",
    "v2_stop": "⏹ Stop",
    "v2_start_empty": "The selected dataset is empty. Add images first (section 2 or 3).",
    "v2_status_scan": "Scanning the folder…",
    "v2_status_import": "Adding images…",
    "v2_status_web": "Downloading images…",
    "v2_prog_import": "Adding images: {a}/{b}",
    "v2_prog_web": "Downloading: {a}/{b}",
    "v2_log_scan": "Scanning: {path}",
    "v2_log_found": "{n} image file(s) found.",
    "v2_log_import_done": "Added: {added} • duplicates: {dup} • too small: {small} • unreadable: {bad} • {mb:.1f} MB copied",
    "v2_log_web_start": "Downloading {n} link(s) one by one…",
    "v2_log_web_done": "Added: {added} • duplicates: {dup} • too small: {small} • not an image: {bad} • failed: {failed} • {mb:.1f} MB",
    "v2_log_web_stopped": "⚠️ Stopped after 5 failed connections in a row (the network is not being forced).",
    "v2_log_created": "Dataset created: {name} → {path}",
    "v2_log_tag": "Tag '{tag}' saved for {name}.",
    "v2_mode_self": "🧠 Self-learning — reward/penalty (👍/👎)",
    "v2_mode_self_info": "Learns from your 👍 (reward) and 👎 (penalty) in the gallery; with the auto-judge it also generates images itself and rewards the better one. Result: the 'AILS tercih' LoRA (SD 1.5).",
    "v2_captions": "Descriptions:",
    "v2_autocap": "🔍 Read images without a description automatically (Florence-2)",
    "v2_caption_now": "🔍 Read now",
    "v2_log_collage_later": "No decision for {n} collage-like image(s) — you'll be asked again when training starts.",
    "v2_caps_count": "{k} / {n} images have a description.",
    "v2_rewards": "Rewards:",
    "v2_rewards_count": "👍 {up}  ·  👎 {down}  ·  pairs: {pairs}  ·  scored: {scored}",
    "v2_auto_judge": "🤖 Auto-judge (generates and scores images itself)",
    "v2_self_empty": "There is nothing to learn yet: score images in the gallery (1–10 or 👍/👎), or turn on the auto-judge.",
    "v2_status_caption": "Reading images…",
    "v2_prog_caption": "Reading images: {a}/{b}",
    "v2_log_caption_load": "Loading the image reader (Florence-2) on the {device}…",
    "v2_log_caption_done": "Descriptions written: {done} • failed: {failed}",
    "v2_status_card": "Creating the word card…",
    "v2_log_card_nocap": "⚠️ No image has a description yet — turn on automatic reading (Florence-2).",
    "v2_log_card_heuristic": "ℹ️ No running LLM — the word card is built from the words most descriptions share.",
    "v2_log_card_empty": "⚠️ No clear common features were found in the descriptions.",
    "v2_log_card_done": "{icon} Word card '{name}' ({kind}) saved: {style}",
    "v2_log_card_avoid": "   avoid: {avoid}",
    "v2_status_train": "Training…",
    "tr_counter": "{steps} steps · {time}",
    "tr_log_load": "Loading SD 1.5 for training ({device})…",
    "tr_log_load_model": "Loading {model} for training ({device})…",
    "tr_log_resume": "Continuing the previous training ({steps} steps so far).",
    "tr_log_encode": "Preparing {n} image(s)…",
    "tr_log_train": "Training started — trigger word: '{trigger}'. Press ⏹ Stop whenever you like; the latest state is saved.",
    "tr_log_step": "Step {steps} — loss {loss:.4f}",
    "tr_log_saved": "💾 Saved (step {steps}, loss {loss:.4f}).",
    "tr_log_saved_final": "💾 Final state saved (step {steps}, loss {loss:.4f}).",
    "tr_log_lora_effect": "🧪 LoRA check: {n} layers trained, effect on the model weights ≈ {e:.3f}%.",
    "tr_log_lora_zero": "⛔ LoRA check: all LoRA weights are still zero — this LoRA cannot change the picture.",
    "tr_log_sample_oom": "⚠️ Not enough memory for the sample image — skipped.",
    "tr_log_pref": "Self-learning: {pairs} 👍/👎 pair(s), {singles} single 👍, auto-judge: {judge}.",
    "tr_log_pref_saved": "💾 Preference LoRA saved — step {steps}, auto-judged pairs {judged}, reward accuracy {acc:.0f}%.",
    "tr_log_sample": "🖼️ Sample image: {path}",
    "tr_log_nothing": "⚠️ Nothing to learn: the dataset is empty or there are no ratings.",
    "tr_log_oom": "⚠️ Not enough graphics memory — trying again at a lower resolution (384 px)…",
    "tr_log_done": "✅ '{name}' is ready ({steps} steps): {path} — choose it with 🧩 LoRA on the main screen.",
    "tr_log_stopped_saved": "⏹ Stopped — the latest state was saved.",
    "btn_lora": "🧩 LoRA / Card",
    "lora_none": "No LoRA or card selected.",
    "lora_incompat_note": "(⚠ doesn't fit this model)",
    "lp_title": "🧩 LoRA & Card Selection",
    "lp_model": "Image model: {model}",
    "lp_f_compatible": "Fits this model",
    "lp_f_all": "All",
    "lp_f_own": "Created by the program",
    "lp_f_external": "Added by me",
    "lp_f_cards": "Word cards",
    "lp_col_name": "Name",
    "lp_col_kind": "Source",
    "lp_col_base": "Model",
    "lp_col_size": "Size",
    "lp_col_info": "Trigger / tags",
    "lp_card": "📝 Word card",
    "lp_own": "🧠 Program",
    "lp_own_pref": "🧠 Preference (👍/👎)",
    "lp_external": "📦 Add-on",
    "lp_toggle": "✔ Select / remove",
    "lp_delete": "🗑️ Delete",
    "lp_open_addons": "📁 Add-ons folder",
    "lp_open_own": "📁 Program's LoRAs",
    "lp_selected": "Selected (strength)",
    "lp_card_note": "adds its words to the prompt",
    "lp_note": "{own} created by the program, {ext} added by you — {shown} shown. Double-click to select.",
    "lp_note_peft": "ℹ️ Using LoRAs needs the small PEFT package ({size}); it is installed with your consent at the next generation.",
    "lp_clear": "Clear selection",
    "lp_ok": "✅ OK",
    "lp_max": "You can select at most {n} LoRAs/cards.",
    "lp_delete_q": "Delete {kind} '{name}'?\nFile: {file}\n\nIt is not deleted permanently: it is moved to the loras\\.trash folder, where you can get it back.",
    "peft_name": "LoRA support (PEFT, Apache-2.0)",
    "log_peft_install": "Installing LoRA support (PEFT)…",
    "log_peft_done": "✅ LoRA support installed.",
    "log_peft_restart": "ℹ️ LoRA support is installed but becomes active after restarting the program.",
    "peft_restart_q": "LoRA support was installed. The program needs to restart once to use it.\n\nRestart now?",
    "log_lora_skip_missing": "⚠️ LoRA '{name}' was not found (deleted or moved) — skipped.",
    "log_lora_skip_incompatible": "⚠️ LoRA '{name}' does not fit the selected image model — skipped.",
    "log_lora_off": "ℹ️ This image is generated without LoRAs.",
    "log_lora_applied": "🧩 LoRA: {names}",
    "log_lora_fail": "⚠️ LoRA '{name}' could not be loaded: {err}",
    "log_lora_bound": "   ↳ '{name}': {m}/{n} layers bound, strength {w:.2f} applied",
    "log_lora_check": "   ↳ '{name}': {m}/{n} layers bound, strength {w:.2f} applied, effect on the weights ≈ {e:.3f}%",
    "log_lora_weak": "⚠️ LoRA '{name}' is very weak (≈ {e:.4f}%) — the picture will barely change. The training most "
                     "likely needs more steps.",
    "log_rated_up": "👍 Reward saved — used in self-learning.",
    "log_rated_down": "👎 Penalty saved — used in self-learning.",
    "gal_score": "Score",
    "log_scored": "⭐ Score {s}/10 saved — used in judged training.",
    "pro_judge_btn": "⚖ Judge settings  🔒 PRO",
    "pro_judge_q": "The judge — self-learning with your own checks, FLUX.2 / SDXL / Z-Image bases and the dataset check — is part of AI Local Image Studio PRO (one-time purchase, no subscription).\n\nOpen the PRO page?",
    "pro_judge_missing": "This is a PRO build, but the judge module (ails_judge.py) could not be loaded, so the judge is off. Put ails_judge.py next to the program and rebuild, or check logs/ails.log for the reason.",
    "tr_log_ds_skip": "⏭ {n} image(s) marked “leave out of training” were skipped.",
    "tr_log_oom_reserve": "⚠️ Not enough graphics memory — trying again at {res} px with more graphics memory kept free…",
    "tr_log_lora_nan": "⛔ LoRA check: {bad}/{n} layers contain NaN/Inf — the training diverged; do not use this LoRA, train again (lower learning rate or a cleaner dataset).",
    "tr_log_lora_partial": "⚠️ LoRA check: {z}/{n} layers were not updated (all-zero); the rest are trained.",
    "log_rated_clear": "Rating removed.",
    "meta_liked": "👍 liked",
    "meta_disliked": "👎 disliked",
    "gal_sample": "sample {steps}",
    "kind_caption": "Reader",
    "desc_captioner": "🔍 Reads images and writes descriptions (for training) — small, runs on 4 GB",
    "cap_unsupported": "The installed image engine is too old for the image reader (Florence-2). Reinstall the engine in section 6 (⚙️ Image engine → Download) and try again.",
    "adv_pref": "Preference LoRA:",
    "adv_pref_auto": "🧠 Apply automatically (SD 1.5)",
    "adv_pref_info": "✔ Trained: {steps} steps, {judged} auto-judged pairs ({date}).",
    "adv_pref_none": "Not trained yet — Training window → mode 🧠 Self-learning.",
    "adv_pref_sd15_only": "Only used with SD 1.5.",
    "v2_search_lbl": "🔎 Search:",
    "v2_search_btn": "🔎 Search & add",
    "v2_search_max": "Max:",
    "v2_cat": "Type:",
    "v2_cat_all": "All",
    "v2_cat_illustration": "Illustration",
    "v2_cat_digitized_artwork": "Artwork",
    "v2_cat_photograph": "Photo",
    "v2_lic": "Licence:",
    "v2_lic_commercial": "Commercial OK (CC0, PD, CC BY)",
    "v2_lic_commercial_sa": "+ share-alike (CC BY-SA)",
    "v2_search_note": "Source: Openverse (Wikimedia, Flickr, museums…) — openly licensed images only. Creator, licence and source of every image are saved with the dataset. Without an account Openverse allows about 5 search pages (100 results) per hour.",
    "v2_links_lbl": "Or direct image links (one per line):",
    "v2_no_query": "Type what to search for, e.g. 'watercolor landscape' or 'ukiyo-e'.",
    "v2_search_q": "Search Openverse for '{q}' and add up to {n} openly licensed images to the dataset?\n\nRequests are made one by one, at least 1 s apart.",
    "v2_log_search": "Openverse search: '{q}' — {lic}, {cat}",
    "v2_log_search_tr": "AI search words: {q}",
    "v2_log_search_found": "{n} suitable image(s) selected (Openverse found {total}) — downloading one by one…",
    "v2_log_search_none": "Openverse found no suitable images. Try other words (English works best) or another type.",
    "v2_log_rate": "⚠️ Openverse's hourly limit for searches without an account was reached — please try again in about an hour.",
    "v2_log_rate_left": "Openverse: {n} search request(s) left in the current window.",
    "v2_log_no_llm": "ℹ️ No running LLM — the search text is used as typed (English words find more).",
    "v2_log_search_fail": "⚠️ Openverse search failed: {err}",
    "v2_status_search": "Searching Openverse…",
    "rt_title": "Program environment",
    "rt_ask": "AI Local Image Studio sets up its own Python environment once.\n\nRecommended: download the program's own Python {pyv} (~{size} MB: the 'uv' tool + Python; licences MIT/Apache-2.0 and PSF). It goes into the data folder ({path}) — nothing is written to Windows, PATH or the registry — and it does not depend on the Python installed on this computer ({ver}) or its updates.\n\nYes: the program's own Python (recommended)\nNo: use this computer's Python {ver}",
    "rt_need_new": "The Python on this computer ({ver}) is too new: the image engine's packages (PyTorch etc.) are not available for it yet.\n\nThe program can download its own Python {pyv} (~{size} MB) into the data folder ({path}). Download it?",
    "rt_need_old": "The Python on this computer ({ver}) is too old for the image engine.\n\nThe program can download its own Python {pyv} (~{size} MB) into the data folder ({path}). Download it?",
    "rt_need_32bit": "The Python on this computer ({ver}) is 32-bit; the image engine needs 64-bit Python.\n\nThe program can download its own 64-bit Python {pyv} (~{size} MB) into the data folder ({path}). Download it?",
    "rt_dl": "Downloading the program's own Python {pyv} (~{size} MB)…",
    "rt_ok": "✅ The program's own Python is ready: {path}",
    "rt_fallback": "⚠️ The program's own Python could not be downloaded ({err}) — continuing with this computer's Python {ver}.",
    "rt_cancelled": "Setup was cancelled. You can open the program again at any time.",
    "prep_fail_try_portable": "Preparation with this computer's Python {ver} failed:\n\n{err}\n\nShould the program download its own Python {pyv} (~{size} MB) and try again?",
    "prep_details": "Details:",
    "prep_log_at": "Setup log: {path}",
    "err_install": "❌ Installation failed.",
    "err_install_nomatch": "❌ No compatible package was found for this computer.",
    "hint_longpath": "Windows long-path support is off. Fix: move the data folder to a short path (e.g. D:\\AILS) or turn on long paths in Windows (registry HKLM\\SYSTEM\\CurrentControlSet\\Control\\FileSystem → LongPathsEnabled = 1) and restart the computer.",
    "hint_access": "A file was locked or access was denied — usually by an antivirus scan. Open the program again in a few minutes; if it keeps happening, add the data folder to your antivirus exclusions.",
    "hint_build": "No ready-made package exists for this Python version (pip tried to compile one). Use the program's own Python — the program offers it.",
    "hint_nomatch": "No package exists for this Python version or processor type. Use 64-bit Python 3.11–3.13 or the program's own Python.",
    "hint_ssl": "The secure connection could not be verified — an antivirus 'HTTPS scanning' feature or a company proxy may be in the way. Turn HTTPS scanning off for a moment and try again.",
    "learn_style": "🎨 Style (watercolor, manga…)",
    "learn_place": "🏙️ Place / city (Istanbul streets…)",
    "learn_subject": "🧸 Subject / object / character",
    "learn_anatomy": "🧍 Human anatomy / pose",
    "learn_short_style": "Style",
    "learn_short_place": "Place",
    "learn_short_subject": "Subject",
    "learn_short_anatomy": "Anatomy",
    "learn_what_style": "style",
    "learn_what_place": "place",
    "learn_what_subject": "subject",
    "learn_what_anatomy": "anatomy and pose",
    "v2_learn": "What to teach:",
    "v2_tag_hint_style": "The name you will pick later when generating, e.g. 'manga style'.",
    "v2_tag_hint_place": "Name of the place, e.g. 'istanbul street' — it becomes the trigger word.",
    "v2_tag_hint_subject": "Name of the subject, e.g. 'red robot'.",
    "v2_tag_hint_anatomy": "A short name, e.g. 'correct hands'.",
    "v2_log_learn": "'{name}' now teaches: {kind}.",
    "v2_deep_note_style": "Images are also learned mirrored.",
    "v2_deep_note_place": "No mirroring (signs and traffic stay the right way round); wide video frames are also learned from both ends. With 'Hide faces' on, faces are blurred and not learned and people are learned less, so the surroundings come first.",
    "v2_deep_note_subject": "No mirroring, so asymmetric details stay correct.",
    "v2_deep_note_anatomy": "Learns more gently (lower learning rate) and also mirrored.",
    "lp_card_kind": "Card · {kind}",
    "lp_own_kind": "Program · {kind}",
    "tr_log_kind": "What is taught: {kind}",
    "tr_log_views": "({v} crops incl. mirrored/end crops)",
    "v2_vframes": "🎬 From each video at most:",
    "v2_vframes_unit": "frames",
    "v2_media": "Images and videos",
    "v2_videos": "Videos",
    "v2_log_found_media": "{n} image file(s) and {v} video(s) found.",
    "v2_videos_q": "The selection contains {n} video(s) ({gb:.2f} GB).\n\nSplit them into frames and add them to the dataset? From each video at most {k} sharp, varied frames are taken (blurry, dark and repeated scenes are skipped). The frames are named after the dataset and described automatically.\n\nNo: the videos are skipped.",
    "v2_log_videos_skipped": "{n} video(s) skipped.",
    "v2_log_videos_nocv2": "{n} video(s) skipped — OpenCV is needed to read videos.",
    "v2_status_video": "Extracting frames from videos…",
    "v2_log_video_start": "🎬 {i}/{n} {name} — choosing up to {k} frames…",
    "v2_prog_video": "Video {i}/{n}: {p}%",
    "v2_log_video_done": "🎬 {name}: {added} frame(s) added ({mb:.1f} MB, {min:.1f} min of video) — {similar} similar and {unusable} blurry/dark section(s) skipped.",
    "v2_log_video_small": "🎬 {name}: the video is smaller than {px} px — skipped (lower 'Skip images smaller than').",
    "v2_log_video_bad": "🎬 {name}: the video could not be read (unsupported or damaged).",
    "v2_log_video_fail": "⚠️ {name}: {err}",
    "v2_log_import_total": "✅ {added} new image(s) in the dataset.",
    "v2_log_named": "Files are named after the dataset: {base}_0001.jpg …",
    "v2_log_caption_auto": "📝 New images are being described automatically…",
    "v2_log_caption_later": "ℹ️ The descriptions will be written when you press ▶ START (or 🔍 Read now) — the image engine is installed then.",
    "v2_hide_faces": "🙈 Hide faces (Place, Anatomy)",
    "v2_hint_applied": "⏱ “{name}” was prepared with AI Local Dataset Studio: {model}, ~{m} min, checkpoint every "
                       "{ck} min — filled in (you can change it).",
    "tr_log_faces_anatomy": "🙈 Hiding faces: {faces} face(s) in {images} image(s) are blurred and not learned; "
                            "the bodies are learned fully (the LoRA does not learn a specific face).",
    "tr_log_faces": "🙈 Hiding faces: {faces} face(s) found in {images} image(s). Faces are blurred and not learned, people are learned less — the surroundings come first.",
    "tr_log_hide_off": "⚠️ This needs the face detector (installed with the Face & Hand Fixer); it isn't installed, so training was not started.",
    "tr_log_keep_old": "ℹ️ '{old}' belongs to another training (a different dataset or type) — it is kept. The new training is saved as '{new}'.",
    "lp_kind_card": "Word card",
    "lp_kind_lora": "LoRA",
    "log_trashed": "🗑️ {kind} '{name}' moved to the trash folder: {path}",
    "lp_hidden": "({n} LoRA(s) hidden because they don't fit this model — set the filter to 'All' to see them.)",
    "learn_face": "👤 Face (a person or character)",
    "learn_short_face": "Face",
    "learn_what_face": "face",
    "v2_tag_hint_face": "Name of the person or character, e.g. 'my face' — it becomes the trigger word.",
    "v2_deep_note_face": "Only the face (with hair) is cut out of each image and learned; background and clothes are barely learned. Images without a detected face are skipped.",
    "v2_face_consent_q": "Face mode learns what a person looks like.\n\nAre these faces yours, people who agreed to it, or fictional characters? Do not use it to imitate real people without their consent.\n\nYes: continue (not asked again for this dataset)",
    "tr_log_face_mode": "👤 Face found and cut out in {n} image(s); {skipped} image(s) without a face were skipped.",
    "v2_status_collage": "Checking images for collages…",
    "v2_prog_collage": "Checking layout {a}/{b}",
    "v2_log_collage_out": "{n} collage-like image(s) removed from the dataset (moved to: {folder})",
    "v2_log_collage_kept": "{n} collage-like image(s) kept, as you chose.",
    "v2_log_collage_cancel": "Training was not started.",
    "desc_custom": "📦 Your own model (single file) — its license is your responsibility",
    "log_custom_skip": "📦 '{name}' was not added as a model: {why}",
    "custom_why_unsafe": ".ckpt / .pt files can contain code and are never opened — use the .safetensors version",
    "custom_why_sd2": "SD 2.x models are not supported",
    "custom_why_flux": "single-file FLUX models are not supported yet",
    "custom_why_sd3": "SD 3 models are not supported",
    "custom_why_refiner": "the SDXL refiner is not a standalone model",
    "custom_why_inpaint": "inpainting models are not supported",
    "custom_why_novae": "the file has no VAE (incomplete model)",
    "custom_why_broken": "the file is damaged or only partly downloaded",
    "custom_why_unknown": "not recognised as an SD 1.5 / SDXL model",
    "custom_why_other": "this model type is not supported",
    "log_custom_misplaced": "📦 '{name}' is a full model, not a LoRA. It works where it is, but its place is: {folder}",
    "custom_license_q": "You are using a model you added yourself.\n\nThe program cannot check its license: some models do not allow commercial use or have other conditions. Checking the license and how you use the images is your responsibility.\n\nContinue? (not asked again)",
    "custom_cfg_name": "Settings files for {base} (no model weights)",
    "log_custom_cfg": "Downloading the small settings files for {base} (structure, scheduler, tokenizer — no weights)…",
    "log_ram_tight": "ℹ️ The model needs more than the RAM that is free right now — Windows frees cached memory and uses the page file, so loading may take a little longer.",
    "v2_base": "Model:",
    "v2_base_any": "4 GB+ or CPU",
    "v2_base_need": "≥ {gb:.0f} GB VRAM",
    "v2_base_note_sd15": "The LoRA works with SD 1.5 and your own SD 1.5 models.",
    "v2_base_note_sdxl": "Trains at 1024 px. The LoRA works with SDXL and your own SDXL models.",
    "v2_base_note_flux2_klein_4b": "Trains on FLUX.2 [klein] base 4B (downloaded once, ~7.8 GB, Apache-2.0); the LoRA is used with the fast FLUX.2 [klein] 4B.",
    "v2_base_note_zimage_turbo": "Trains on Z-Image base (downloaded once, ~12.3 GB, Apache-2.0); the LoRA is used with Z-Image-Turbo (raise its weight to 1.2–1.5 if the effect is weak).",
    "v2_base_note_flux3": "Trains on your FLUX.3 [klein] base folder (nothing is downloaded); the LoRA works with FLUX.3 [klein] base and the fast FLUX.3 [klein].",
    "v2_base_vram": "⛔ {name} training needs an NVIDIA card with at least {need:.1f} GB of VRAM (this PC: {have:.1f} GB).",
    "v2_base_vram_q": "{name} training needs an NVIDIA card with at least {need:.1f} GB of graphics memory; this PC has {have:.1f} GB.\n\nIt would not run here, so it is not started. Choose SD 1.5 (also works on the CPU) — or train on a PC with an NVIDIA card and copy the LoRA file into the loras folder.",
    "train_base_item": "{name} — for training only (transformer), {lic}",
    "tr_log_base": "Training model: {base}",
    "tr_log_oom_res": "⚠️ Not enough graphics memory — trying again at {res} px…",
    "tr_log_oom_final": "❌ Not enough graphics memory even at the lowest resolution. Close other programs that use the GPU (games, video in the browser) or choose a smaller training model.",
    "v2_base_swap": "RAM-assisted, slow",
    "v2_base_swap_note": "🐢 Your card has {have:.1f} GB (full speed needs {need:.0f} GB): the model stays in RAM and is moved to the card piece by piece — it works, but training is several times slower.",
    "v2_base_ram": "⛔ {name} training needs at least {need:.0f} GB of RAM (this PC: {have:.0f} GB).",
    "tr_log_swap": "🐢 RAM-assisted training: {gpu:.1f} GB of the model stays on the graphics card, {ram:.1f} GB is moved from RAM at every step (slower, but it fits).",
    "v2_base_need_ram": "≥ {gb:.0f} GB RAM",
    "v2_status_stopping": "Stopping — saving the latest state…",
    "tr_log_stopping": "⏹ Stopping: the current step is cancelled, the LoRA is saved as it is (no sample image)…",
    "v2_collage_q2": "{n} image(s) look like a collage or split screen (several pictures in one image). The model would learn this layout too and start drawing split images. The red frames show where the program would cut — {new} new images in total.",
    "v2_collage_panels": "✂ {n} frames",
    "v2_collage_nosplit": "can't be cut",
    "v2_collage_help": "Click a frame to leave it out (grey ✕), click again to take it back. The button under each image switches between ✂ Cut, 🖼 Don't cut (one image) and ✕ Remove. If the cut is wrong or missing, split it yourself: ┃ 2 side by side, ━ 2 stacked, ╋ 4 (2×2), ━ 3 stacked, ↺ back to automatic.",
    "v2_collage_mode_split": "✂ Cut · {k}/{n} frames",
    "v2_collage_mode_whole": "🖼 Don't cut (one image)",
    "v2_collage_mode_out": "✕ Remove",
    "v2_collage_sum": "Result: {new} new images • {whole} kept uncut • {out} removed",
    "v2_collage_apply": "✂ Apply my choices ({new} new images)",
    "v2_collage_rest": "…and {n} more images (no preview):",
    "v2_log_collage_dropped": "{n} frame(s) left out, as you chose.",
    "v2_collage_more": "…and {n} more",
    "v2_collage_btn_split": "✂ Cut into separate images ({new})",
    "v2_collage_btn_out": "Remove all",
    "v2_collage_btn_keep": "Keep all uncut",
    "v2_collage_btn_cancel": "Don't start training",
    "v2_collage_note": "Originals are never deleted: cut and removed images are moved to the dataset's 'excluded' folder. Frames smaller than 'Skip images smaller than' are not taken. Images you keep uncut are not asked about again.",
    "v2_status_collage_split": "Cutting collages into frames…",
    "v2_log_collage_split": "✂ {n} collage(s) cut into {new} separate images (originals moved to: {folder})",
    "v2_log_collage_split_failed": "{n} collage(s) could not be cut and were removed from the dataset.",
    "lbl_img_host": "Image engine:",
    "btn_net_server": "🌐 Network server…",
    "img_host_local": "This computer",
    "img_host_add": "➕ Add a server on the network…",
    "img_host_add_title": "Image server on the network",
    "img_host_add_text": "Enter the address of another computer running AI Local Image Studio with its server turned on (shown in its '🌐 Network server' window), plus its access key. On the same network use the local address, e.g. 192.168.1.20:7860; over the internet use the public address or domain, e.g. myserver.duckdns.org:7860.",
    "bad_server_host": "Please enter a valid address: a local IP (192.168.x.x), a public IP, or a domain name, optionally with :port (e.g. 192.168.1.20:7860 or myserver.duckdns.org:7860).",
    "img_host_addr": "Address:",
    "img_host_key": "Access key:",
    "img_host_connecting": "🌐 connecting…",
    "img_host_not_connected": "Not connected to the image server yet — connecting now. Try again in a moment.",
    "img_remote_info": "🌐 {model} is generated on {host} ({gpu}). Nothing is downloaded or loaded on this computer.",
    "img_remote_queued": "Waiting in the server's queue…",
    "img_log_local": "Image engine: this computer.",
    "img_log_connect_later": "The server will be connected when the current job finishes.",
    "img_log_connecting": "🌐 Connecting to the image server {host}…",
    "img_log_key_wrong": "❌ The server rejected the access key. Copy it from the server's '🌐 Network server' window.",
    "img_log_server_err": "❌ Image server: {err}",
    "img_log_unreachable": "❌ The image server {host} can't be reached. Is the program open there with the network server on? Check the address and that Windows Firewall allows it (private network).",
    "img_log_connected": "✅ Connected to {host} ({gpu}): {n} model(s), {l} LoRA(s).",
    "img_log_no_models": "⚠️ No image model is installed on the server yet — install one there first.",
    "img_log_upload": "📤 Sending LoRA '{name}' ({mb:.0f} MB) to {host} (only once)…",
    "img_log_remote_start": "🌐 Generating on {host}: {model}, {n} image(s)…",
    "img_log_remote_saved": "✅ Saved (generated on the server): {path}",
    "api_log_port_busy": "❌ The network server could not start on port {port} (another program may be using it): {err}",
    "api_log_started": "🌐 Network server is on: {urls}",
    "api_log_firewall": "ℹ️ If Windows asks, allow AI Local Image Studio on PRIVATE networks only (not public). Other devices need the access key.",
    "api_log_stopped": "🌐 Network server is off.",
    "api_log_request": "🌐 Request from {ip} ({kind}): {n} image(s), {model}",
    "api_log_lora_in": "📥 LoRA received over the network: {name} (addons\\network)",
    "api_log_llm_in": "🤖 Prompt request from {host} — writing with the local LLM",
    "api_log_caption_in": "🔍 Image description request from {host}",
    "api_log_upscale_in": "⬆️ Upscale request from {host}",
    "api_log_op": "📱 {kind} request from {ip}",
    "api_log_tunnel_missing": "📱 Phone access needs cloudflared (Cloudflare tunnel) — turn phone access on in the Network settings to download it.",
    "api_log_tunnel_start": "📱 Phone access: opening a secure Cloudflare tunnel…",
    "api_log_tunnel_proto_fallback": "📱 Phone access: the quick tunnel did not come up (UDP may be blocked) — retrying in compatibility mode (http2)…",
    "api_log_tunnel_ready": "📱 Phone access is ready — the phone finds this PC from anywhere with the key ({url}).",
    "api_log_tunnel_down": "📱 The tunnel closed — reconnecting in {s} s…",
    "api_log_tunnel_fail": "❌ The Cloudflare tunnel could not start: {err}",
    "api_log_tunnel_relay_fail": "⚠️ Phone access: the address could not be published ({err}). Retrying…",
    "api_log_tunnel_dl": "⬇️ Downloading cloudflared (Cloudflare tunnel, Apache-2.0, ~60 MB)…",
    "api_log_tunnel_dl_ok": "✅ cloudflared downloaded ({mb} MB).",
    "api_log_tunnel_dl_fail": "❌ cloudflared could not be downloaded: {err} — a security program or firewall may be blocking it.",
    "api_log_tunnel_no_addr": "📱 The tunnel is not getting an address — cloudflared: {detail} — a UDP/network block or a security program is the likely cause.",
    "api_log_tunnel_spawned": "📱 cloudflared started ({proto}); waiting for an address…",
    "api_log_tunnel_crash": "❌ The phone tunnel stopped unexpectedly: {err}",
    "net_phone": "📱 Phone access from anywhere (phone app)",
    "net_phone_note": "Connect your phone once with the QR code or the key; after that it reaches this PC from anywhere (mobile data too) while the program is running. A free Cloudflare tunnel is used and pictures go directly between phone and PC. Making a new key disconnects the phone.",
    "net_phone_copy": "📋 Copy phone link",
    "net_phone_dl_ask": "Phone access needs cloudflared (Cloudflare's free tunnel program, about 60 MB, Apache-2.0). Download it now?",
    "net_phone_off": "Off.",
    "net_phone_server_off": "The network server is off — press Apply.",
    "net_phone_missing": "cloudflared is not downloaded yet.",
    "net_phone_starting": "⏳ Opening the tunnel…",
    "net_phone_up": "⏳ Tunnel open, publishing the address…",
    "net_phone_ready": "✅ Ready — scan the QR code with your phone or open the copied link, then add it to the home screen.\n{detail}",
    "net_phone_relay_error": "⚠️ The tunnel is open, but the address could not be published: {detail}",
    "net_phone_down": "⏳ The tunnel is reconnecting…",
    "net_phone_error": "❌ Tunnel error: {detail}",
    "net_phone_nomodule": "This build does not include the phone module — repackage it with the current packager (build 5).",
    "api_log_tunnel_norelay": "📱 Phone access: enter your own Cloudflare worker address first (Network settings → Phone access → Setup).",
    "net_phone_relay": "Your phone server (Cloudflare worker):",
    "net_phone_setup": "🛠 Setup steps",
    "net_phone_setup_text": "Phone access uses a small, free Cloudflare worker of your own. It only stores where your PC can be reached right now; pictures never pass through it. One-time setup (about 5 minutes):\n\n1) Create a free account at cloudflare.com.\n2) Workers & Pages → Create → Worker → give it a name (e.g. ails-phone) → Deploy.\n3) Here, press '💾 Save worker code', then in Cloudflare: Edit code → replace everything with the saved file's content → Deploy.\n4) Storage & Databases → KV → Create namespace (name: AILS_PHONE).\n5) Your worker → Settings → Bindings → Add → KV namespace → Variable name: AILS_PHONE → choose the namespace → Save.\n6) Copy the worker address (https://ails-phone.<your-name>.workers.dev) into the field here → 'Test' → turn on phone access → Apply.\n\nThe address is yours alone; nobody else's PC uses it.",
    "net_phone_save_worker": "💾 Save worker code",
    "net_phone_saved": "Saved: {path}",
    "net_phone_test": "Test",
    "net_phone_testing": "Testing…",
    "net_phone_test_ok": "✅ The worker answers correctly.",
    "net_phone_test_fail": "⚠️ The worker does not answer as expected ({err}). Check the steps (code pasted? Deployed?).",
    "net_phone_bad_relay": "The address must look like https://name.yourname.workers.dev (or your own https domain).",
    "net_phone_need_relay": "Phone access needs your own Cloudflare worker address. Press '🛠 Setup steps' to see how to make one (free, about 5 minutes).",
    "net_phone_no_relay": "Enter your Cloudflare worker address first (🛠 Setup steps).",
    "ph_tab_gen": "🖼 Generate",
    "ph_tab_edit": "✏️ Edit",
    "ph_tab_video": "🎬 Video",
    "ph_tab_up": "⬆️ Upscale",
    "ph_tab_res": "📁 Results",
    "ph_pick": "📷 From gallery",
    "ph_last": "↩ Last result",
    "ph_pro_only": "This part is in AI Local Image Studio PRO.",
    "ph_get_pro": "Get PRO (one-time purchase)",
    "ph_offline": "The PC cannot be reached. Is it on, and is phone access enabled?",
    "ph_busy": "The PC is busy with another job — waiting…",
    "ph_save": "💾 Save",
    "ph_share": "↗ Share",
    "ph_to_edit": "✏️ Edit",
    "ph_to_video": "🎬 Video",
    "ph_to_up": "⬆️ Upscale",
    "ph_change_key": "🔑 Change key",
    "ph_reload": "🔄 Reload",
    "ph_no_results": "Results from this session appear here.",
    "ph_img_up": "Picture × 2 (Real-ESRGAN)",
    "ph_video_up": "Video upscale",
    "ph_last_video": "🎬 Last video on the PC",
    "ph_pick_video": "🎞 Video from gallery",
    "ph_too_big": "The file is too big to send (max {mb} MB).",
    "ph_err": "Error: {e}",
    "ph_done": "Done.",
    "ph_stopped": "Stopped.",
    "ph_queued": "Waiting in the PC's queue…",
    "ph_conn_lost": "Connection lost — retrying…",
    "ph_lora": "🧩 LoRA",
    "ph_lora_none": "No LoRA for this model on the PC.",
    "ph_need_image": "Choose a picture first.",
    "ph_need_text": "Write something first.",
    "ph_up_scale": "Enlarge:",
    "ph_up_kind": "Model:",
    "ph_not_installed": "not downloaded on the PC",
    "ph_creat_cfg": "CFG ≈ {v}",
    "ph_sending": "Sending…",
    "ph_downloading": "Receiving the video…",
    "ph_none_installed": "Nothing is downloaded on the PC for this yet — download it on the PC first.",
    "net_lbl_serving": "🌐 serving: {url}",
    "net_lbl_remote": "🌐 using {host}",
    "net_title": "Network server",
    "net_intro": "Let other devices use this computer's image models and LoRAs — like Ollama does for text models. Another copy of this program (Image engine → add a server), a phone or tablet browser app, Open WebUI, SillyTavern or Krita can send requests here. Generation runs with this computer's settings, memory protection and LoRAs. Nothing is opened to the internet.",
    "net_enable": "Turn on the network server",
    "net_only_me": "Only this computer (127.0.0.1) — for apps on this PC",
    "net_lan": "My home / office network — other devices can connect (access key required)",
    "net_internet": "Over the internet — reachable from anywhere with the address + key (access key required)",
    "net_internet_note": "⚠️ Internet mode: the server accepts connections from any address, protected only by the access key. Keep the key secret, use a strong one, and expose the port only through your router/port-forward or a tunnel. Everything (LLM, generation, upscale, simple video) runs here on this computer.",
    "net_need_key": "Internet mode requires an access key. Generate one first.",
    "net_start_fail": "The server could not be started. Check that the port is free and try again.",
    "api_log_internet": "🌐 Internet mode is ON: any address can connect with the access key. Make sure the port is forwarded/tunnelled and the key is strong and private.",
    "net_port": "Port:",
    "net_key": "Access key:",
    "net_key_new": "New key",
    "net_key_copy": "Copy",
    "net_uploads": "Accept LoRAs sent from other devices (saved to addons\\network; only .safetensors LoRAs)",
    "net_nectar": "Show status on the Nectar notch (kua8) if it is running",
    "net_compat": "Compatible: this program's own client, Automatic1111 API (/sdapi/v1/txt2img — Open WebUI, SillyTavern, Krita…; LoRA as <lora:name:0.8>) and OpenAI images API (/v1/images/generations). Use the key as 'Bearer' token or as the password (any user name). Requests wait while this computer is busy (e.g. training).",
    "net_state_on": "✅ Running — addresses:\n{urls}",
    "net_state_off": "Off.",
    "net_bad_port": "Enter a port between 1024 and 65535.",
    "net_apply": "Apply",
    "net_close": "Close",
    "lp_network": "🌐 On the server",
    "status_upload": "Sending to the server…",
    "log_custom_missing": "The model file is no longer there: {path}",
    "tr_log_disk_cache": "💾 Large data set: the prepared training data is written to disk instead of RAM, so every image fits ({path}).",
    "tr_log_disk_cap": "⚠️ The disk is almost full — training continues with the {n} image views prepared so far (of {total}). Free up disk space to use all of them.",
    "lic_dlg_title": "📜 Licenses and terms of use",
    "lic_dlg_intro": "AI Local Image Studio downloads AI models from their official sources only when you choose to. Every model comes with its own license, and by using the program you agree to follow these licenses. Please read the following and confirm.",
    "lic_dlg_rail_head": "1) Stable Diffusion 1.5, Stable Diffusion XL and every model derived from them ({derived}) are licensed under CreativeML OpenRAIL-M / OpenRAIL++-M. Commercial use is allowed, but the following use restrictions (Attachment A of the license) are mandatory. You agree NOT to use these models, their derivatives or their outputs:",
    "lic_dlg_derived": "including your own SD 1.5 / SDXL models and LoRAs in the add-ons folder",
    "lic_dlg_rail_items": "In any way that violates any applicable national, federal, state, local or international law or regulation;\nFor the purpose of exploiting, harming or attempting to exploit or harm minors in any way;\nTo generate or disseminate verifiably false information and/or content with the purpose of harming others;\nTo generate or disseminate personal identifiable information that can be used to harm an individual;\nTo defame, disparage or otherwise harass others;\nFor fully automated decision making that adversely impacts an individual's legal rights or otherwise creates or modifies a binding, enforceable obligation;\nFor any use intended to or which has the effect of discriminating against or harming individuals or groups based on online or offline social behavior or known or predicted personal or personality characteristics;\nTo exploit any of the vulnerabilities of a specific group of persons based on their age, social, physical or mental characteristics, in order to materially distort the behavior of a person pertaining to that group in a manner that causes or is likely to cause that person or another person physical or psychological harm;\nFor any use intended to or which has the effect of discriminating against individuals or groups based on legally protected characteristics or categories;\nTo provide medical advice and medical results interpretation;\nTo generate or disseminate information for the purpose to be used for administration of justice, law enforcement, immigration or asylum processes, such as predicting an individual will commit fraud/crime commitment.",
    "lic_dlg_rail_out": "The licensors claim no rights in the images you generate, but you are responsible for them and for how they are used, and outputs may not be used in violation of these restrictions either.",
    "lic_dlg_other_head": "2) The other models and components use permissive licenses that allow commercial use; their copyright and license notices are kept in the program's LICENSES folder:",
    "lic_dlg_resp": "3) Your responsibility: you are responsible for the content you create and share. Do not create images or videos of real people without their consent, do not infringe copyrights, trademarks or personality rights, and follow the laws of your country. Models and LoRAs that you put into the add-ons folder yourself are under your own license responsibility. Pictures collected from the web for training keep their own licenses (CC BY requires attribution when you share them).",
    "lic_dlg_binding": "The English license texts are binding; translations are provided for convenience. Full texts: LICENSES folder of the program (also via the 📜 Licenses window).",
    "lic_dlg_open": "📄 Open full license texts",
    "lic_dlg_check": "I have read the licenses and use restrictions and I accept them.",
    "lic_dlg_accept": "Accept and continue",
    "lic_dlg_exit": "Exit",
    "lic_accepted_on": "Terms of use accepted on {date}.",
    "lic_open_folder": "📄 License texts",
    "confirm_rail": "⚖️ Models marked OpenRAIL come with mandatory use restrictions (the terms you accepted; full text in the LICENSES folder).",
}


class I18N:
    def __init__(self):
        self.code = "en"
        self.data = {}

    def set(self, code):
        self.code = code
        self.data = {}
        if code != "en":
            try:
                with open(os.path.join(LANG_DIR, f"{code}.json"), encoding="utf-8") as f:
                    self.data = json.load(f)
            except Exception:
                self.data = {}

    def t(self, key, **kw):
        s = self.data.get(key) or EN.get(key) or key
        if kw:
            try:
                s = s.format(**kw)
            except Exception:
                pass
        return s


T = I18N()


def t(key, **kw):
    return T.t(key, **kw)


def ensure_en_json():
    try:
        os.makedirs(LANG_DIR, exist_ok=True)
        p = os.path.join(LANG_DIR, "en.json")
        cur = None
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                cur = json.load(f)
        if cur != EN:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(EN, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def detect_lang():
    try:
        loc = (locale.getlocale()[0] or "").lower()
    except Exception:
        loc = ""
    return ("Türkçe" if loc.startswith(("tr", "turkish")) else
            "한국어" if loc.startswith(("ko", "korean")) else
            "Deutsch" if loc.startswith(("de", "german")) else "English")


def _pointer_path():
    if core.is_writable_dir(APP_DIR):
        return os.path.join(APP_DIR, "location.json")
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "location.json")


POINTER_PATH = _pointer_path()


def load_pointer():
    try:
        with open(POINTER_PATH, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_pointer(cfg):
    try:
        with open(POINTER_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


DEFAULT_SETTINGS = {
    "lang": None, "model": "sdxl", "llm": core.DEFAULT_LLM, "llm_host": "local", "known_hosts": [],
    "translator": "", "llm_area": {}, "tr_area": {},
    "profile": "auto", "use_llm": True, "show_prompt": False,
    "aspect": "auto", "orient": "auto", "res": "auto", "quality": "auto", "quality_by_model": {},
    "creativity": 5, "creativity_auto": True, "seed_random": True, "seed": "12345", "count": "1",
    "output_dir": None, "ollama_offer_done": False,
    "model_tuning": {},
    "steps_manual": 0, "sampler": "auto", "hires": "auto", "detailer": False, "face_panel_auto": False,
    "auto_neg": True, "save_base": False,
    "loras": [], "pref_auto": True, "pref_weight": 0.6,
    "v2": {},
    "editor": {},
    "api": {}, "image_host": "local", "image_hosts": [],
    "nectar": True,
}
API_DEFAULTS = {"enabled": False, "lan": False, "internet": False, "port": 7860, "key": "", "uploads": True,
                "phone": False, "phone_relay": ""}
V2_DEFAULTS = {
    "offline": True, "web_import": False, "web_ack": False, "dataset": "", "recursive": True, "copy": True,
    "min_side": 256, "mode": "light", "base_model": "sd15", "duration": "until_stop", "minutes": 60,
    "checkpoint": 15, "sample_each": True, "last_folder": "",
    "last_query": "", "search_count": 40, "search_cat": "all", "search_lic": "commercial",
    "auto_caption": True, "auto_judge": True, "learn": "style", "video_frames": 120, "hide_faces": True,
}


def load_settings(paths):
    s = dict(DEFAULT_SETTINGS)
    try:
        core.refresh_custom_models(paths)
    except Exception:
        pass
    data, from_new = None, False
    for p, is_new in ((paths.settings, True), (os.path.join(APP_DIR, "settings.json"), False)):
        try:
            with open(p, encoding="utf-8") as f:
                data, from_new = json.load(f), is_new
            break
        except Exception:
            continue
    if isinstance(data, dict):
        for k in DEFAULT_SETTINGS:
            if k in data and k != "output_dir":
                s[k] = data[k]
        if from_new and data.get("output_dir"):
            s["output_dir"] = data["output_dir"]
    if not s.get("output_dir"):
        s["output_dir"] = paths.outputs
    if s.get("lang") not in LANGS:
        s["lang"] = load_pointer().get("lang") or detect_lang()
    if s["model"] not in core.IMAGE_MODEL_BY_KEY:
        s["model"] = "sdxl"
    if s["llm"] not in core.LLM_MODEL_BY_KEY:
        s["llm"] = core.DEFAULT_LLM
    if s.get("quality") not in ("auto",) + core.QUALITIES:
        s["quality"] = "auto"
    qb = s.get("quality_by_model")
    s["quality_by_model"] = {k: v for k, v in qb.items() if v in ("auto",) + core.QUALITIES} \
        if isinstance(qb, dict) else {}
    s["quality"] = s["quality_by_model"].get(s["model"], "auto")
    if s.get("sampler") not in core.SAMPLERS:
        s["sampler"] = "auto"
    if s.get("hires") not in ("auto", "on", "off"):
        s["hires"] = "auto"
    try:
        s["steps_manual"] = max(0, min(core.MAX_STEPS, int(s.get("steps_manual") or 0)))
    except (TypeError, ValueError):
        s["steps_manual"] = 0
    v2 = dict(V2_DEFAULTS)
    if isinstance(s.get("v2"), dict):
        v2.update({k: v for k, v in s["v2"].items() if k in V2_DEFAULTS})
    if v2.get("mode") not in ("light", "deep", "self"):
        v2["mode"] = "light"
    if v2.get("base_model") not in core.TRAIN_BASES:
        v2["base_model"] = "sd15"
    if v2.get("duration") not in ("until_stop", "minutes"):
        v2["duration"] = "until_stop"
    if v2.get("search_count") not in core.SEARCH_COUNTS:
        v2["search_count"] = 40
    if v2.get("search_cat") not in core.OPENVERSE_CATEGORIES:
        v2["search_cat"] = "all"
    if v2.get("search_lic") not in core.OPENVERSE_LICENSES:
        v2["search_lic"] = "commercial"
    v2["learn"] = core.norm_learn(v2.get("learn"))
    if v2.get("video_frames") not in core.VIDEO_FRAME_CHOICES:
        v2["video_frames"] = 120
    s["v2"] = v2
    clean = []
    for it in (s.get("loras") or [])[:8]:
        try:
            clean.append({"id": str(it["id"]), "w": max(0.0, min(2.0, float(it.get("w", 0.8))))})
        except Exception:
            continue
    s["loras"] = clean
    try:
        s["pref_weight"] = max(0.0, min(1.5, float(s.get("pref_weight", 0.6))))
    except (TypeError, ValueError):
        s["pref_weight"] = 0.6
    s["pref_auto"] = bool(s.get("pref_auto", True))
    hosts = [core.normalize_host(h) for h in (s.get("known_hosts") or []) if isinstance(h, str)]
    s["known_hosts"] = [h for h in hosts if h and not h.startswith("127.")][:12]
    if s.get("llm_host") != "local":
        h = core.normalize_host(str(s.get("llm_host", "")))
        s["llm_host"] = h if h and not h.startswith("127.") else "local"
        if s["llm_host"] != "local" and s["llm_host"] not in s["known_hosts"]:
            s["known_hosts"].insert(0, s["llm_host"])
    api = dict(API_DEFAULTS)
    if isinstance(s.get("api"), dict):
        api.update({k: v for k, v in s["api"].items() if k in API_DEFAULTS})
    try:
        api["port"] = int(api["port"]) if 1024 <= int(api["port"]) <= 65535 else 7860
    except (TypeError, ValueError):
        api["port"] = 7860
    api["enabled"], api["lan"], api["uploads"] = bool(api["enabled"]), bool(api["lan"]), bool(api["uploads"])
    api["internet"] = bool(api.get("internet"))
    api["phone"] = bool(api.get("phone"))
    api["phone_relay"] = core.normalize_relay(api.get("phone_relay"))
    api["key"] = str(api.get("key") or "")
    s["api"] = api
    hosts = []
    for h in s.get("image_hosts") or []:
        if isinstance(h, dict) and core.normalize_server_host(str(h.get("host", ""))):
            hosts.append({"host": core.normalize_server_host(h["host"]), "key": str(h.get("key") or "")})
    s["image_hosts"] = hosts[:12]
    if s.get("image_host") not in [h["host"] for h in hosts]:
        s["image_host"] = "local"
    return s


def save_settings(paths, s):
    try:
        with open(paths.settings, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def friendly_error(e):
    if isinstance(e, core.DiskFullError):
        return t("err_disk_full", drive=e.drive, need=e.need_gb, free=max(0.0, e.free_gb))
    if isinstance(e, core.NetworkError):
        return t("err_network")
    if isinstance(e, core.EngineBrokenError) or core.looks_like_engine_broken(e):
        return t("err_engine_broken")
    if isinstance(e, core.InstallError):
        parts = [t("err_install", err=str(e))]
        if getattr(e, "detail", ""):
            parts.append(t("prep_details") + "\n" + e.detail)
        if getattr(e, "hint", None):
            parts.append("💡 " + t("hint_" + e.hint))
        return "\n".join(parts)
    if isinstance(e, OSError) and getattr(e, "errno", None) == 28:
        return t("err_disk_full", drive="?", need=0.0, free=0.0)
    name = type(e).__name__
    lname, mod = name.lower(), (type(e).__module__ or "")
    if any(k in lname for k in ("connecterror", "connectionerror", "timeout", "networkerror", "remoteprotocol",
                                "localentrynotfound", "offline")) or \
            (mod.startswith(("httpx", "httpcore", "urllib3", "requests")) and "error" in lname):
        return t("err_network")
    if name in ("GatedRepoError", "RepositoryNotFoundError", "HfHubHTTPError", "HTTPError", "EntryNotFoundError"):
        return t("err_hf_access", err=str(e).strip().splitlines()[0][:160] if str(e).strip() else name)
    text = str(e).strip()
    msg = text.splitlines()[0][:200] if text else name
    return t("err_generic", err=f"{name}: {msg}")


def _dark_tk(title, geometry=None):
    root = tk.Tk()
    root.title(title)
    root.configure(bg=BG)
    if geometry:
        root.geometry(geometry)
    set_dark(root, Fonts(root))
    apply_window_icon(root)
    return root


def _box(kind, title, msg):
    root = tk.Tk()
    root.withdraw()
    try:
        if kind == "error":
            messagebox.showerror(title, msg, parent=root)
            return None
        if kind == "info":
            messagebox.showinfo(title, msg, parent=root)
            return None
        return messagebox.askyesno(title, msg, parent=root)
    finally:
        root.destroy()


class TaskWindow:

    def __init__(self, title, headline, paths=None):
        self.paths = paths
        self.root = _dark_tk(title, "660x320")
        self.root.resizable(False, False)
        tk.Label(self.root, text=headline, bg=BG, fg=BLUE, font=(UI_FONT, 11, "bold"), wraplength=620,
                 justify="left", anchor="w").pack(fill="x", padx=16, pady=(14, 8))
        self.pg = ttk.Progressbar(self.root, mode="indeterminate", maximum=100)
        self.pg.pack(fill="x", padx=16)
        self.lbl = tk.Label(self.root, text="", bg=BG, fg=LBL, font=(UI_FONT, 9), anchor="w")
        self.lbl.pack(fill="x", padx=16, pady=(4, 0))
        self.txt = tk.Text(self.root, height=9, bg="#161719", fg="#8DE0BE", font=("Consolas" if IS_WIN else "DejaVu Sans Mono", 9),
                           relief="flat", wrap="word")
        self.txt.pack(fill="both", expand=True, padx=16, pady=(6, 14))
        self.q = queue.Queue()
        self.result = ("err", RuntimeError("not run"))
        self.root.protocol("WM_DELETE_WINDOW", lambda: None)

    def log(self, s):
        self.q.put(("log", s))
        if self.paths is not None:
            core.setup_log(self.paths, s)

    def progress(self, done, total):
        self.q.put(("pg", (done, total)))

    def _poll(self):
        try:
            while True:
                kind, v = self.q.get_nowait()
                if kind == "log":
                    self.txt.insert(tk.END, str(v) + "\n")
                    self.txt.see(tk.END)
                elif kind == "pg":
                    done, total = v
                    if total and total > 0:
                        if str(self.pg["mode"]) != "determinate":
                            self.pg.stop()
                            self.pg.config(mode="determinate")
                        self.pg["value"] = min(100.0, done * 100.0 / total)
                        self.lbl.config(text=f"{done / core.GB:.2f} / {total / core.GB:.2f} GB")
                    else:
                        if str(self.pg["mode"]) != "indeterminate":
                            self.pg.config(mode="indeterminate")
                            self.pg.start(12)
                        self.lbl.config(text="")
                elif kind == "done":
                    try:
                        self.pg.stop()
                    except Exception:
                        pass
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def run(self, fn):
        def work():
            try:
                self.result = ("ok", fn(self))
            except BaseException as e:
                self.result = ("err", e)
            self.q.put(("done", None))

        threading.Thread(target=work, daemon=True).start()
        self.pg.start(12)
        self.root.after(100, self._poll)
        self.root.mainloop()
        return self.result


def _legacy_suggestion():
    try:
        with open(os.path.join(APP_DIR, "settings.json"), encoding="utf-8") as f:
            md = json.load(f).get("model_dir")
        if md and IS_WIN:
            drive = os.path.splitdrive(md)[0]
            if drive and os.path.exists(drive + "\\"):
                return os.path.join(drive + "\\", core.DEFAULT_ROOT_NAME)
    except Exception:
        pass
    return None


def open_folder(path):
    try:
        os.makedirs(path, exist_ok=True)
        if IS_WIN:
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


def license_groups():
    rail, free = [], {}

    def add(name, lic):
        if "OpenRAIL" in lic:
            if not lic.startswith("CreativeML"):
                rail.append(name)
            return
        free.setdefault(lic, [])
        if name not in free[lic]:
            free[lic].append(name)
    for m in core.IMAGE_MODELS:
        add(m["name"], m["license"])
    for m in core.LLM_MODELS + core.VLM_MODELS:
        add(m["name"] + " (Ollama)", m["license"])
    for sp in core.TRAIN_SPECS.values():
        if sp.get("base_name"):
            add(sp["base_name"], sp["license"])
    add(core.CAPTIONER["name"], core.CAPTIONER["license"])
    add(core.UPSCALER["name"], core.UPSCALER["license"])
    for f in core.DETECTOR_FILES:
        add({"face": "YuNet", "hand": "MediaPipe palm", "anime": "lbpcascade_animeface"}.get(f["key"], f["file"]),
            f["license"])
    for pm in PRO_MODULES + ([JUDGE] if JUDGE is not None else []):
        for name, lic in getattr(pm, "LICENSES", ()):
            add(name, lic)
    return rail, free


def license_text_parts():
    rail, free = license_groups()
    derived = t("lic_dlg_derived") + ("" if not rail else ", " + ", ".join(rail))
    parts = [(t("lic_dlg_intro") + "\n\n", "p"), (t("lic_dlg_rail_head", derived=derived) + "\n", "h")]
    for i, line in enumerate(t("lic_dlg_rail_items").split("\n"), 1):
        parts.append((f"  {i}. {line}\n", "li"))
    parts.append(("\n" + t("lic_dlg_rail_out") + "\n\n", "p"))
    parts.append((t("lic_dlg_other_head") + "\n", "h"))
    for lic in sorted(free):
        parts.append((f"  • {lic}: " + ", ".join(free[lic]) + "\n", "li"))
    parts.append(("\n" + t("lic_dlg_resp") + "\n\n", "h2"))
    parts.append((t("lic_dlg_binding") + "\n", "small"))
    return parts


def _fill_license_text(txt, base_font):
    txt.tag_configure("h", font=(base_font[0], base_font[1], "bold"), foreground=WARN, spacing1=4, spacing3=2)
    txt.tag_configure("h2", font=(base_font[0], base_font[1], "bold"), foreground=BLUE, spacing1=4)
    txt.tag_configure("li", lmargin1=10, lmargin2=30, spacing1=1)
    txt.tag_configure("small", foreground="#AFB3B8")
    for text, tag in license_text_parts():
        txt.insert("end", text, tag)


def license_dialog(cfg):
    root = _dark_tk(t("lic_dlg_title"), "860x700")
    root.minsize(700, 560)
    state = {"ok": False}
    v_ok = tk.BooleanVar(value=False)
    tk.Label(root, text=t("lic_dlg_title"), bg=BG, fg=BLUE, font=(UI_FONT, 14, "bold"), anchor="w").pack(
        fill="x", padx=18, pady=(12, 6))
    box = tk.Frame(root, bg=BG)
    box.pack(fill="both", expand=True, padx=18)
    sb = ttk.Scrollbar(box, orient="vertical")
    txt = tk.Text(box, bg="#161719", fg=TXT, font=(UI_FONT, 10), wrap="word", relief="flat", yscrollcommand=sb.set,
                  padx=10, pady=8)
    sb.config(command=txt.yview)
    sb.pack(side="right", fill="y")
    txt.pack(side="left", fill="both", expand=True)
    _fill_license_text(txt, (UI_FONT, 10))
    txt.config(state="disabled")
    bot = tk.Frame(root, bg=BG)
    bot.pack(fill="x", padx=18, pady=(8, 12))
    tk.Button(bot, text=t("lic_dlg_open"), bg=BTN, fg=TXT, relief="flat", font=(UI_FONT, 9), cursor="hand2",
              command=lambda: open_folder(LICENSES_DIR)).pack(anchor="w")
    tk.Checkbutton(bot, text=t("lic_dlg_check"), variable=v_ok, bg=BG, fg=GREEN, selectcolor=FRM, activebackground=BG,
                   activeforeground=GREEN, font=(UI_FONT, 10, "bold"), anchor="w",
                   command=lambda: b_ok.config(state="normal" if v_ok.get() else "disabled",
                                               bg=ORANGE if v_ok.get() else BTN)).pack(fill="x", pady=(8, 6))
    row = tk.Frame(bot, bg=BG)
    row.pack(fill="x")

    def accept():
        if v_ok.get():
            state["ok"] = True
            root.destroy()
    b_ok = tk.Button(row, text=t("lic_dlg_accept"), bg=BTN, fg="white", font=(UI_FONT, 12, "bold"), relief="flat",
                     cursor="hand2", command=accept, state="disabled", disabledforeground="#969BA2")
    b_ok.pack(side="left", fill="x", expand=True, ipady=6)
    tk.Button(row, text=t("lic_dlg_exit"), bg=BTN, fg=TXT, font=(UI_FONT, 10), relief="flat", cursor="hand2",
              command=root.destroy).pack(side="left", padx=(8, 0), ipady=6, ipadx=14)
    root.mainloop()
    return state["ok"]


def license_ack_needed(cfg):
    ack = cfg.get("license_ack")
    return not (isinstance(ack, dict) and ack.get("v") == LICENSE_ACK_VERSION)


def ensure_license_ack(cfg):
    if not license_ack_needed(cfg):
        return True
    if not license_dialog(cfg):
        return False
    cfg["license_ack"] = {"v": LICENSE_ACK_VERSION, "date": time.strftime("%Y-%m-%d %H:%M"),
                          "app": APP_VERSION + APP_EDITION}
    save_pointer(cfg)
    return True


def first_run_dialog(cfg):
    drives = core.list_drives()
    best_drive = max(drives, key=lambda d: d[1])[0] if drives else None
    root = _dark_tk(t("loc_title"), "700x560")
    root.minsize(640, 520)
    lang_var = tk.StringVar(value=cfg.get("lang") or detect_lang())
    path_var = tk.StringVar(value=(cfg.get("data_root") if cfg.get("setup_first_run") else None) or _legacy_suggestion() or core.suggest_root(drives))
    drive_var = tk.StringVar(value=core.drive_label(path_var.get()))
    state = {"result": None}
    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=18, pady=12)

    def on_drive(d):
        path_var.set(os.path.join(d, core.DEFAULT_ROOT_NAME))

    def update_free(*_a):
        try:
            free = core.disk_free_gb(path_var.get())
            if 0 <= free < 12:
                lbl_free.config(text=t("loc_warn_space", free=free, need=12), fg=WARN)
            else:
                lbl_free.config(text=t("loc_free", free=max(0.0, free)), fg=GREEN)
            drive_var.set(core.drive_label(path_var.get()))
        except Exception:
            pass

    def browse():
        d = filedialog.askdirectory(parent=root, initialdir=os.path.dirname(path_var.get()) or None)
        if d:
            d = os.path.abspath(d)
            if os.path.dirname(d) == d or (IS_WIN and len(d) <= 3):
                d = os.path.join(d, core.DEFAULT_ROOT_NAME)
            path_var.set(d)

    def on_continue():
        p = path_var.get().strip()
        if not p:
            return
        p = os.path.abspath(p)
        if not core.is_writable_dir(p):
            messagebox.showerror(t("loc_title"), t("loc_not_writable"), parent=root)
            return
        free = core.disk_free_gb(p)
        if 0 <= free < 12:
            if not messagebox.askyesno(t("loc_title"), t("loc_warn_space", free=free, need=12) + "\n\n" +
                                       t("loc_continue_anyway"), parent=root):
                return
        state["result"] = (p, lang_var.get())
        root.destroy()

    lbl_free = None

    def render():
        nonlocal lbl_free
        T.set(LANGS.get(lang_var.get(), "en"))
        root.title(t("loc_title"))
        for w in body.winfo_children():
            w.destroy()
        tk.Label(body, text="🎨 " + t("loc_title"), bg=BG, fg=BLUE, font=(UI_FONT, 14, "bold"), anchor="w").pack(fill="x")
        tk.Label(body, text=t("loc_intro"), bg=BG, fg=TXT, font=(UI_FONT, 10), wraplength=640, justify="left",
                 anchor="w").pack(fill="x", pady=(8, 10))
        lr = tk.Frame(body, bg=BG)
        lr.pack(fill="x", pady=(0, 8))
        tk.Label(lr, text=t("loc_lang"), bg=BG, fg=TXT, font=(UI_FONT, 10, "bold")).pack(side="left")
        cb = ttk.Combobox(lr, textvariable=lang_var, values=list(LANGS.keys()), state="readonly", width=16)
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e: render())
        tk.Label(body, text=t("loc_drives"), bg=BG, fg=TXT, font=(UI_FONT, 10, "bold"), anchor="w").pack(fill="x")
        for d, free, total in drives:
            txt = t("loc_drive", drive=d, free=free, total=total)
            if d == best_drive:
                txt += "   " + t("loc_recommended")
            tk.Radiobutton(body, text=txt, variable=drive_var, value=core.drive_label(d), command=lambda d=d: on_drive(d),
                           bg=BG, fg=GREEN if d == best_drive else LBL, selectcolor=FRM, activebackground=BG,
                           activeforeground=TXT, font=(UI_FONT, 10), anchor="w").pack(fill="x", padx=8)
        fr = tk.Frame(body, bg=BG)
        fr.pack(fill="x", pady=(12, 2))
        tk.Label(fr, text=t("loc_folder"), bg=BG, fg=TXT, font=(UI_FONT, 10, "bold")).pack(side="left")
        tk.Entry(fr, textvariable=path_var, bg=FRM, fg=TXT, insertbackground=TXT, font=(UI_FONT, 10),
                 relief="flat").pack(side="left", fill="x", expand=True, padx=8, ipady=3)
        tk.Button(fr, text=t("loc_browse"), bg=BTN, fg=TXT, relief="flat", font=(UI_FONT, 9), command=browse,
                  cursor="hand2").pack(side="left")
        lbl_free = tk.Label(body, text="", bg=BG, fg=GREEN, font=(UI_FONT, 9, "bold"), anchor="w")
        lbl_free.pack(fill="x", pady=(2, 10))
        update_free()
        btns = tk.Frame(body, bg=BG)
        btns.pack(fill="x", side="bottom", pady=(8, 0))
        tk.Button(btns, text=t("loc_continue"), bg=ORANGE, fg="white", font=(UI_FONT, 12, "bold"), relief="flat",
                  cursor="hand2", command=on_continue).pack(side="left", fill="x", expand=True, ipady=6)
        tk.Button(btns, text=t("loc_exit"), bg=BTN, fg=TXT, font=(UI_FONT, 10), relief="flat", cursor="hand2",
                  command=root.destroy).pack(side="left", padx=(8, 0), ipady=6, ipadx=14)

    path_var.trace_add("write", update_free)
    render()
    root.mainloop()
    return state["result"]


def _wait_pid(pid, timeout=30):
    if not pid:
        return
    t0 = time.time()
    if IS_WIN:
        try:
            import ctypes
            SYNCHRONIZE = 0x00100000
            h = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, int(pid))
            if h:
                ctypes.windll.kernel32.WaitForSingleObject(h, int(timeout * 1000))
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            time.sleep(2)
        return
    while time.time() - t0 < timeout:
        try:
            os.kill(int(pid), 0)
        except OSError:
            return
        time.sleep(0.3)


def _fix_settings_after_move(old_root, new_root):
    p = os.path.join(new_root, "settings.json")
    try:
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
        od = s.get("output_dir") or ""
        if od and os.path.normcase(os.path.abspath(od)).startswith(os.path.normcase(os.path.abspath(old_root))):
            s["output_dir"] = os.path.join(new_root, os.path.relpath(od, old_root))
            with open(p, "w", encoding="utf-8") as f:
                json.dump(s, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _file_size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def _outside(path, root):
    try:
        p, r = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(root))
        return not (p == r or p.startswith(r + os.sep))
    except Exception:
        return True


def _runtime_choice(paths):
    if core.portable_python_exe(paths):
        return "portable"
    if os.path.exists(paths.venv_python) and core.venv_ok(paths) and core.engine_status(paths):
        return "system"
    if not IS_WIN:
        return "system"
    fmt = dict(ver=platform.python_version(), pyv=core.PORTABLE_PY, size=core.PORTABLE_SIZE_MB,
               path=core.portable_root(paths))
    problem = core.system_python_problem()
    if problem:
        return "portable" if _box("ask", t("rt_title"), t("rt_need_" + problem, **fmt)) else None
    return "portable" if _box("ask", t("rt_title"), t("rt_ask", **fmt)) else "system"


def _prep_error_text(val):
    if isinstance(val, RuntimeError) and str(val).startswith("NO_VENV"):
        return t("prep_no_venv")
    return friendly_error(val)


def _prepare_runtime(paths, choice=None, force_new=False):
    core.setup_log(paths, "=== %s %s — setup" % (APP_NAME, APP_VERSION))
    core.setup_log(paths, core.python_report())
    choice = choice or _runtime_choice(paths)
    if choice is None:
        core.setup_log(paths, "cancelled by the user")
        _box("info", APP_NAME, t("rt_cancelled"))
        return False
    core.setup_log(paths, "runtime: " + choice)
    state = {"used": choice}

    def prep(w):
        py = None
        new_env = force_new
        if choice == "portable":
            py = core.portable_python_exe(paths)
            if not (py and core.check_python(py, paths)[0]):
                w.log(t("rt_dl", pyv=core.PORTABLE_PY, size=core.PORTABLE_SIZE_MB))
                try:
                    py = core.install_portable_python(paths, w.log, w.progress)
                    w.log(t("rt_ok", path=py))
                    new_env = True
                except core.AbortedError:
                    raise
                except Exception as e:
                    core.setup_log(paths, "portable python failed:\n" + traceback.format_exc())
                    if not _can_use_system():
                        raise
                    w.log(t("rt_fallback", ver=platform.python_version(), err=friendly_error(e)))
                    py = None
                    state["used"] = "system"
        if new_env or not core.venv_ok(paths):
            w.log(t("prep_venv"))
            core.check_space(paths.root, 0.5)
            try:
                core.create_venv(paths, w.log, python_exe=py)
            except Exception:
                if not py or not os.path.exists(core.uv_exe_path(paths)):
                    raise
                core.setup_log(paths, "python -m venv failed with the program's own Python — trying 'uv venv':\n" +
                               traceback.format_exc())
                core.create_venv_uv(paths, py, w.log)
        missing = core.missing_basic(paths)
        if missing:
            w.log(t("prep_basic"))
            core.install_basics(paths, missing, w.log, w.progress)
        return True

    kind, val = TaskWindow(t("prep_title"), t("prep_title"), paths).run(prep)
    if kind == "ok":
        core.setup_log(paths, "setup OK")
        return True
    core.setup_log(paths, "setup FAILED:\n" + "".join(traceback.format_exception(type(val), val, val.__traceback__)))
    msg = _prep_error_text(val)
    if state["used"] == "system" and IS_WIN and not core.portable_python_exe(paths) and \
            not isinstance(val, (core.DiskFullError, core.NetworkError, core.AbortedError)):
        if _box("ask", t("rt_title"), t("prep_fail_try_portable", err=msg, ver=platform.python_version(),
                                        pyv=core.PORTABLE_PY, size=core.PORTABLE_SIZE_MB)):
            return _prepare_runtime(paths, "portable", force_new=True)
    _box("error", APP_NAME, t("prep_fail", err=msg) + "\n\n" + t("prep_log_at", path=core.setup_log_path(paths)))
    return False


def _can_use_system():
    return core.system_python_problem() is None


def launcher_main():
    cfg = load_pointer()
    if cfg.get("lang") not in LANGS:
        cfg["lang"] = detect_lang()
    T.set(LANGS.get(cfg["lang"], "en"))
    if "--wait-pid" in sys.argv:
        try:
            _wait_pid(sys.argv[sys.argv.index("--wait-pid") + 1])
        except Exception:
            pass
    if sys.version_info < (3, 10):
        _box("error", APP_NAME, t("prep_old_python", ver=platform.python_version()))
        return 1

    if cfg.get("setup_first_run") or not cfg.get("data_root") or not core.is_writable_dir(cfg["data_root"]):
        res = first_run_dialog(cfg)
        if not res:
            return 0
        cfg["data_root"], cfg["lang"] = res
        cfg.pop("setup_first_run", None)
        T.set(LANGS.get(cfg["lang"], "en"))
        save_pointer(cfg)

    if not ensure_license_ack(cfg):
        return 0

    pm = cfg.get("pending_move")
    if isinstance(pm, dict) and pm.get("from") and pm.get("to"):
        win = TaskWindow(t("move_title"), t("move_title") + "\n" + pm["from"] + "  →  " + pm["to"])
        kind, val = win.run(lambda w: core.move_data_root(pm["from"], pm["to"], w.progress, w.log))
        if kind == "ok":
            cfg["data_root"] = pm["to"]
            _fix_settings_after_move(pm["from"], pm["to"])
            core.fix_venv_home(pm["to"], pm["from"])
        else:
            _box("error", APP_NAME, t("move_fail", err=friendly_error(val)))
        cfg.pop("pending_move", None)
        save_pointer(cfg)

    paths = core.DataPaths(cfg["data_root"])
    try:
        paths.ensure_dirs()
    except OSError as exc:
        _box("error", APP_NAME, str(exc))
        return 1

    if cfg.pop("pending_runtime_reset", False):
        save_pointer(cfg)
        for _i in range(15):
            shutil.rmtree(paths.venv, ignore_errors=True)
            if not os.path.exists(paths.venv):
                break
            time.sleep(1.0)
        core.remove_engine_marker(paths)

    if not cfg.get("cleanup_checked"):
        cfg["cleanup_checked"] = True
        save_pointer(cfg)
        try:
            info = core.legacy_user_site_torch()
            if info and info["size_gb"] > 0.05 and _box("ask", t("cleanup_title"),
                                                         t("cleanup_msg", drive=info["drive"], size=info["size_gb"])):
                freed = core.legacy_cleanup(info)
                _box("info", t("cleanup_title"), t("cleanup_done", size=freed))
        except Exception:
            pass

    if not _outside(sys.executable, paths.root):
        pass
    elif cfg.get("launcher_python") != sys.executable:
        cfg["launcher_python"] = sys.executable
        save_pointer(cfg)

    if not core.venv_ok(paths) or core.missing_basic(paths):
        if not _prepare_runtime(paths):
            return 1

    use_w = IS_WIN and os.path.basename(sys.executable).lower() == "pythonw.exe"
    py = paths.venv_pythonw if use_w and os.path.exists(paths.venv_pythonw) else paths.venv_python
    env = os.environ.copy()
    env.update(paths.env())
    return subprocess.call([py, os.path.abspath(__file__), "--ails-child"], env=env, cwd=APP_DIR)


def work_area(widget):
    if IS_WIN:
        try:
            import ctypes
            import ctypes.wintypes
            hwnd = 0
            try:
                hwnd = int(widget.winfo_toplevel().wm_frame(), 16)
            except Exception:
                hwnd = 0
            if hwnd:
                class MONITORINFO(ctypes.Structure):
                    _fields_ = [("cbSize", ctypes.wintypes.DWORD), ("rcMonitor", ctypes.wintypes.RECT),
                                ("rcWork", ctypes.wintypes.RECT), ("dwFlags", ctypes.wintypes.DWORD)]
                mon = ctypes.windll.user32.MonitorFromWindow(ctypes.wintypes.HWND(hwnd), 2)
                mi = MONITORINFO()
                mi.cbSize = ctypes.sizeof(MONITORINFO)
                if mon and ctypes.windll.user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                    w = mi.rcWork
                    return w.left, w.top, w.right - w.left, w.bottom - w.top
        except Exception:
            pass
        try:
            import ctypes
            import ctypes.wintypes
            rc = ctypes.wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
                return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top
        except Exception:
            pass
    sw, sh = widget.winfo_screenwidth(), widget.winfo_screenheight()
    return 0, 0, sw, max(400, sh - (0 if IS_WIN else 48))


FRAME_W, FRAME_H = 16, 40


def fit_window(win, want_w=None, want_h=None, min_w=None, min_h=None):
    if isinstance(win, ToolPage):
        return
    x0, y0, aw, ah = work_area(win)
    aw, ah = max(320, aw - FRAME_W), max(240, ah - FRAME_H)
    win.update_idletasks()
    w = min(int(want_w or win.winfo_reqwidth()), aw)
    h = min(int(want_h or win.winfo_reqheight()), ah)
    mw = min(int(min_w if min_w is not None else win.winfo_reqwidth()), aw)
    mh = min(int(min_h if min_h is not None else win.winfo_reqheight()), ah)
    win.minsize(mw, mh)
    x = x0 + max(0, (aw - w) // 2)
    y = y0 + max(0, (ah - h) // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")
    return w, h


def scroll_surface(win, min_width=0, min_height=0):
    box=tk.Frame(win,bg=BG)
    box.pack(fill="both",expand=True)
    box.columnconfigure(0,weight=1)
    box.rowconfigure(0,weight=1)
    cv=tk.Canvas(box,bg=BG,bd=0,highlightthickness=0,width=1,height=1)
    cv.grid(row=0,column=0,sticky="nsew")
    x=ttk.Scrollbar(box,orient="horizontal",command=cv.xview)
    y=ttk.Scrollbar(box,orient="vertical",command=cv.yview)
    cv.config(xscrollcommand=x.set,yscrollcommand=y.set)
    content=tk.Frame(cv,bg=BG)
    slot=cv.create_window(0,0,anchor="nw",window=content)
    def sync(event=None):
        w,h=box.winfo_width(),box.winfo_height()
        if min(w,h)<2:
            return
        rw=max(getattr(content,"minimum",min_width),content.winfo_reqwidth() if not min_width else 0)
        rh=max(min_height,content.winfo_reqheight()) if not min_height else min_height
        for _ in range(2):
            ww=w-(y.winfo_reqwidth() if rh>h else 0)
            hh=h-(x.winfo_reqheight() if rw>ww else 0)
            if rh>hh:
                ww=w-y.winfo_reqwidth()
        if rw>ww:
            x.grid(row=1,column=0,sticky="ew")
        else:
            x.grid_remove()
            cv.xview_moveto(0)
        if rh>hh:
            y.grid(row=0,column=1,sticky="ns")
        else:
            y.grid_remove()
            cv.yview_moveto(0)
        width,height=max(rw,ww),max(rh,hh)
        cv.itemconfigure(slot,width=width,height=height)
        cv.configure(scrollregion=(0,0,width,height))
    def schedule_sync(event=None):
        if not getattr(box,"sync_pending",None):
            box.sync_pending = box.after_idle(run_sync)
    def run_sync():
        box.sync_pending = None
        sync()
    box.bind("<Configure>",schedule_sync)
    box.bind("<Map>",schedule_sync)
    content.bind("<Configure>",schedule_sync)
    win.bind("<Shift-MouseWheel>",lambda e:cv.xview_scroll(-1 if e.delta>0 else 1,"units"),add="+")
    content.sync_surface=sync
    content.view=cv
    return content


def fit_minsize(win):
    if isinstance(win, ToolPage):
        return
    win.update_idletasks()
    rw, rh = win.winfo_reqwidth(), win.winfo_reqheight()
    x0, y0, aw, ah = work_area(win)
    aw, ah = max(320, aw - FRAME_W), max(240, ah - FRAME_H)
    win.minsize(min(rw, aw), min(rh, ah))
    if rw > aw or rh > ah:
        win.geometry(f"{min(rw, aw)}x{min(rh, ah)}+{x0}+{y0}")


class ScrollColumn:
    def __init__(self, parent, bg):
        self.outer = tk.Frame(parent, bg=bg)
        self.canvas = tk.Canvas(self.outer, bg=bg, highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(self.outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.item = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._last = None
        self.inner.bind("<Configure>", lambda e: self.sync())
        self.canvas.bind("<Configure>", lambda e: self.sync())
        self.outer.bind("<Enter>", lambda e: self._wheel(True))
        self.outer.bind("<Leave>", lambda e: self._wheel(False))
        self.outer.after(300, self._poll)

    def _poll(self):
        try:
            if not self.outer.winfo_exists():
                return
            self.sync()
            self.outer.after(300, self._poll)
        except tk.TclError:
            pass

    def sync(self):
        cw, ch = self.canvas.winfo_width(), self.canvas.winfo_height()
        rw, rh = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        state = (cw, ch, rw, rh)
        if state == self._last:
            return
        self._last = state
        if int(self.canvas.cget("width")) != rw:
            self.canvas.configure(width=rw)
        if int(self.canvas.cget("height")) != rh:
            self.canvas.configure(height=rh)
        h = max(ch, rh)
        self.canvas.itemconfigure(self.item, width=max(cw, 1), height=ch if rh < ch else 0)
        self.canvas.configure(scrollregion=(0, 0, max(cw, 1), h))
        need = rh > ch + 2 and ch > 1
        if need and not self.sb.winfo_ismapped():
            self.sb.pack(side="right", fill="y", before=self.canvas)
        elif not need and self.sb.winfo_ismapped():
            self.sb.pack_forget()
            self.canvas.yview_moveto(0)

    def overflow(self):
        self.outer.update_idletasks()
        self.sync()
        self.outer.update_idletasks()
        return self.inner.winfo_reqheight() - self.canvas.winfo_height()

    def _on_wheel(self, e):
        if not self.sb.winfo_ismapped():
            return
        w = e.widget
        if isinstance(w, str) or w.winfo_class() in ("Text", "Listbox", "Canvas", "TCombobox"):
            return
        if getattr(e, "num", None) == 4:
            step = -1
        elif getattr(e, "num", None) == 5:
            step = 1
        else:
            step = -1 if e.delta > 0 else 1
        self.canvas.yview_scroll(step * 2, "units")

    def _wheel(self, on):
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                if on:
                    self.outer.bind_all(seq, self._on_wheel)
                else:
                    self.outer.unbind_all(seq)
            except Exception:
                pass


class Fonts:
    def __init__(self, root):
        fam = UI_FONT
        self.n9 = tkfont.Font(root, family=fam, size=9)
        self.b9 = tkfont.Font(root, family=fam, size=9, weight="bold")
        self.n10 = tkfont.Font(root, family=fam, size=10)
        self.b10 = tkfont.Font(root, family=fam, size=10, weight="bold")
        self.b11 = tkfont.Font(root, family=fam, size=11, weight="bold")
        self.b12 = tkfont.Font(root, family=fam, size=12, weight="bold")
        self.b18 = tkfont.Font(root, family=fam, size=18, weight="bold")
        self.mono = tkfont.Font(root, family="Consolas" if IS_WIN else "DejaVu Sans Mono", size=10)
        self.base = {"n9": 9, "b9": 9, "n10": 10, "b10": 10, "b11": 11, "b12": 12, "b18": 18, "mono": 10}
        self.factor = 1.0

    def scale(self, factor):
        self.factor = max(0.7, min(1.0, float(factor)))
        for k, v in self.base.items():
            getattr(self, k).configure(size=max(7, int(round(v * self.factor))))

    def apply_lang(self, code):
        if code == "ko":
            fam = "Malgun Gothic" if IS_WIN else "Noto Sans CJK KR"
        else:
            fam = UI_FONT
        for f in (self.n9, self.b9, self.n10, self.b10, self.b11, self.b12, self.b18):
            f.configure(family=fam)


def set_dark(rt, fonts):
    rt._studio_fonts = fonts
    rt.configure(bg=BG)
    s = ttk.Style(rt)
    if s.theme_use() != "clam":
        s.theme_use("clam")
    edge, hover, selected, muted = "#424449", "#43464B", "#28554D", "#A7AAB0"
    field = "#28292C"
    focus = "#71DAC2"
    for cls in ("Entry","Text","Listbox","Spinbox","Menu","Button","Checkbutton","Radiobutton","Menubutton","LabelFrame","Scale"):
        options = dict(background=field,foreground=TXT,selectBackground=selected,selectForeground=TXT,
                       insertBackground=TXT,highlightBackground=edge,highlightColor=focus,
                       disabledForeground=muted,disabledBackground=FRM,activeBackground=hover,activeForeground=TXT,
                       borderWidth=0,relief="flat",selectColor=BG)
        if cls in ("Entry","Text","Spinbox","Listbox"):
            options["highlightThickness"]=1
        if cls in ("Button","Menubutton"):
            options.update(background=BTN,cursor="hand2",padX=7,padY=3)
        for opt,value in options.items():
            rt.option_add("*"+cls+"."+opt,value)
    rt.option_add("*TCombobox*Listbox.font",fonts.n9)
    rt.option_add("*TCombobox*Listbox.background",field)
    rt.option_add("*TCombobox*Listbox.foreground",TXT)
    rt.option_add("*TCombobox*Listbox.selectBackground",selected)
    rt.option_add("*TCombobox*Listbox.selectForeground",TXT)
    s.configure(".",font=fonts.n9,foreground=TXT,background=BG,fieldbackground=field,
                bordercolor=edge,lightcolor=BG,darkcolor=BG,troughcolor=FRM,focuscolor=focus,
                selectbackground=selected,selectforeground=TXT,arrowcolor=LBL)
    s.configure("TFrame",background=BG)
    s.configure("TLabel",foreground=LBL)
    s.configure("TLabelframe",bordercolor="#37393C",relief="solid",borderwidth=1)
    s.configure("TLabelframe.Label",foreground=TXT,font=fonts.b10)
    s.configure("TSeparator",background=edge)
    for cls in ("TCheckbutton","TRadiobutton"):
        s.configure(cls,foreground=LBL,indicatorbackground=field,indicatorforeground=TXT)
        s.map(cls,background=[("active",BG)],foreground=[("disabled",muted),("active",TXT)],
              indicatorbackground=[("selected","#117C65"),("active",hover)])
    for cls in ("TButton","TMenubutton","Treeview.Heading"):
        s.configure(cls,background=BTN,foreground=TXT,relief="flat",borderwidth=1,
                    lightcolor=BTN,darkcolor=BTN,padding=(6,3),font=fonts.b9)
        states=[("disabled",FRM),("pressed",selected),("active",hover)]
        s.map(cls,background=states,lightcolor=states,darkcolor=states,
              bordercolor=[("focus",focus),("active","#65696D")],
              foreground=[("disabled",muted),("active",TXT)],relief=[("pressed","flat")])
    for cls in ("TCombobox","TEntry","TSpinbox"):
        s.configure(cls,padding=(4,3),background=field,fieldbackground=field,
                    foreground=TXT,insertcolor=TXT,lightcolor=field,darkcolor=field)
        s.map(cls,fieldbackground=[("disabled",FRM),("readonly",field),("!disabled",field)],
              background=[("active",hover),("readonly",field)],foreground=[("disabled",muted),("!disabled",TXT)],
              arrowcolor=[("disabled",muted),("active",focus)],bordercolor=[("focus",focus),("active",muted)],
              selectbackground=[("!focus",field),("focus",selected)],selectforeground=[("!disabled",TXT)])
    s.configure("Treeview",background=FRM,fieldbackground=FRM,foreground=TXT,
                rowheight=max(22,int(fonts.n9.metrics("linespace")*1.55)))
    s.map("Treeview",background=[("selected",selected)],foreground=[("selected",TXT)])
    s.configure("TNotebook",background=BG,borderwidth=0,tabmargins=(0,2,0,3))
    s.configure("TNotebook.Tab",background=FRM,foreground=LBL,padding=(9,5),font=fonts.b9)
    s.map("TNotebook.Tab",background=[("selected",selected),("active",hover)],
          foreground=[("disabled",muted),("selected","#ACF7E5"),("active",TXT)])
    for orient in ("Horizontal","Vertical"):
        for name,fill in (("TProgressbar",focus),("TScrollbar","#55585D"),("TScale",focus)):
            cls=orient+"."+name
            s.configure(cls,background=fill,lightcolor=fill,darkcolor=fill,bordercolor=BG,
                        troughcolor="#2C2D30",arrowcolor=TXT,arrowsize=13,gripcount=0)
            s.map(cls,background=[("active","#707479" if name=="TScrollbar" else GREEN)])
    if IS_WIN and not getattr(rt,"_graphite_title",False):
        rt._graphite_title=True
        def titlebar(event):
            if isinstance(event.widget,(tk.Tk,tk.Toplevel)):
                try:
                    import ctypes as ct
                    hwnd=ct.windll.user32.GetParent(event.widget.winfo_id())
                    ct.windll.dwmapi.DwmSetWindowAttribute(ct.c_void_p(hwnd),20,ct.byref(ct.c_int(1)),4)
                except (AttributeError,OSError,tk.TclError):
                    pass
        rt.bind_class("Toplevel","<Map>",titlebar,add="+")
        rt.bind_class("Tk","<Map>",titlebar,add="+")





class KeyCombo:

    _n = 0

    def __init__(self, parent, var, items_fn, width=14, on_change=None):
        self.var, self.items_fn, self.on_change = var, items_fn, on_change
        self.keys = []
        KeyCombo._n += 1
        self._style = f"KC{KeyCombo._n}.TCombobox"
        self.cb = ttk.Combobox(parent, state="readonly", width=width, style=self._style,
                               postcommand=self._widen_popdown)
        self.cb.bind("<<ComboboxSelected>>", self._sel)
        self._tid = var.trace_add("write", lambda *a: self.refresh())
        self.cb.bind("<Destroy>", self._on_destroy, add="+")
        self.refresh()

    def _on_destroy(self, _e=None):
        if self._tid:
            try:
                self.var.trace_remove("write", self._tid)
            except Exception:
                pass
            self._tid = None

    def refresh(self):
        if not self._tid or not self.cb.winfo_exists():
            return
        items = self.items_fn()
        self.keys = [k for k, _ in items]
        self.cb["values"] = [lbl for _, lbl in items]
        k = self.var.get()
        if k in self.keys:
            i = self.keys.index(k)
            if self.cb.current() != i or self.cb.get() != items[i][1]:
                self.cb.current(i)
        elif self.keys:
            self.cb.set("")

    def _widen_popdown(self):
        try:
            vals = list(self.cb.cget("values") or ())
            if not vals:
                return
            pd = self.cb.tk.call("ttk::combobox::PopdownWindow", str(self.cb))
            fnt = tkfont.Font(root=self.cb, font=self.cb.tk.call(f"{pd}.f.l", "cget", "-font"))
            need = max(fnt.measure(str(v)) for v in vals) + 34
            have = self.cb.winfo_width()
            extra = max(0, need - have)
            x = self.cb.winfo_rootx()
            sw = self.cb.winfo_screenwidth()
            extra = min(extra, max(0, sw - 8 - x - have) + max(0, x - 8))
            dx = -max(0, x + have + extra - (sw - 8))
            ttk.Style().configure(self._style, postoffset=(dx, 0, extra, 0))
        except Exception:
            pass

    def _sel(self, _e=None):
        i = self.cb.current()
        if 0 <= i < len(self.keys):
            self.var.set(self.keys[i])
            if self.on_change:
                self.on_change()


def dark_check(parent, var, fonts, fg=LBL, bg=BG, command=None):
    return tk.Checkbutton(parent, variable=var, bg=bg, fg=fg, selectcolor=FRM, activebackground=bg,
                          activeforeground=fg, font=fonts.b9, command=command, anchor="w")


def fmt_duration(sec):
    sec = int(max(0, sec))
    h, rem = divmod(sec, 3600)
    m, s_ = divmod(rem, 60)
    return f"{h}:{m:02d}:{s_:02d}" if h else f"{m}:{s_:02d}"


class JobFail(Exception):
    pass


class StyleStudioWindow:
    MIN_SIDES = ("0", "256", "384", "512", "768", "1024")
    CHECKPOINTS = ("10", "15", "30", "60")

    def __init__(self, app):
        self.app = app
        self.f = app.f
        self.paths = app.paths
        self.v2 = app.st["v2"]
        w = self.w = app.tool_page()
        w.title(t("v2_title"))
        w.configure(bg=BG)
        if not isinstance(w, ToolPage):
            w.transient(app.r)
        self.combos = []
        self.prev_ref = None
        v = self.v2
        self.v_ds = tk.StringVar(value=v.get("dataset", ""))
        self.v_tag = tk.StringVar(value="")
        self.v_recursive = tk.BooleanVar(value=bool(v["recursive"]))
        self.v_copy = tk.BooleanVar(value=bool(v["copy"]))
        self.v_min_side = tk.StringVar(value=str(v["min_side"]))
        self.v_offline = tk.BooleanVar(value=bool(v["offline"]))
        self.v_web = tk.BooleanVar(value=bool(v["web_import"]))
        self.v_mode = tk.StringVar(value=v["mode"])
        self.v_base = tk.StringVar(value=v["base_model"])
        self.v_duration = tk.StringVar(value=v["duration"])
        self.v_minutes = tk.StringVar(value=str(v["minutes"]))
        self.v_ckpt = tk.StringVar(value=str(v["checkpoint"]))
        self.v_sample = tk.BooleanVar(value=bool(v["sample_each"]))
        self.v_query = tk.StringVar(value=v.get("last_query", ""))
        self.v_scount = tk.StringVar(value=str(v["search_count"]))
        self.v_scat = tk.StringVar(value=v["search_cat"])
        self.v_slic = tk.StringVar(value=v["search_lic"])
        self.v_autocap = tk.BooleanVar(value=bool(v.get("auto_caption", True)))
        self.v_judge = tk.BooleanVar(value=bool(v.get("auto_judge", True)))
        self.v_learn = tk.StringVar(value=core.norm_learn(v.get("learn")))
        self.v_hide = tk.BooleanVar(value=bool(v.get("hide_faces", True)))
        self.v_vframes = tk.StringVar(value=str(v.get("video_frames", 120)))
        self.jui = JUDGE.TrainUI(self) if JUDGE is not None else None
        self._loading_ds = False
        self._build()
        self.refresh_datasets()
        self.update_state()
        for var in (self.v_offline, self.v_web, self.v_mode, self.v_duration, self.v_base, self.v_judge):
            var.trace_add("write", lambda *a: self.update_state())
        self.v_ds.trace_add("write", lambda *a: self.on_dataset_change())
        self.v_learn.trace_add("write", lambda *a: self.on_learn_change())
        w.protocol("WM_DELETE_WINDOW", self.close)
        fit_minsize(w)

    def _lf(self, parent, key, row):
        lf = ttk.LabelFrame(parent, text=t(key))
        lf.grid(row=row, column=0, sticky="nsew", pady=(0, 8))
        body = tk.Frame(lf, bg=BG)
        body.pack(fill="both", expand=True, padx=10, pady=6)
        return body

    def _note(self, parent, fg="#A5A9AE", wrap=440):
        return tk.Label(parent, bg=BG, fg=fg, font=self.f.n9, anchor="w", justify="left", wraplength=wrap)

    def _build(self):
        self.scroll = ScrollColumn(self.w, BG)
        self.scroll.outer.pack(fill="both", expand=True)
        w, f = self.scroll.inner, self.f
        tk.Label(w, text=t("v2_title"), bg=BG, fg=ORANGE, font=f.b12).pack(pady=(10, 2))
        self._note(w, fg=LBL, wrap=1240).pack(fill="x", padx=16)
        w.winfo_children()[-1].config(text=t("v2_intro"))
        cols = tk.Frame(w, bg=BG)
        cols.pack(fill="both", expand=True, padx=12, pady=(8, 0))
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)
        left = tk.Frame(cols, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left.grid_columnconfigure(0, weight=1)
        right = tk.Frame(cols, bg=BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right.grid_columnconfigure(0, weight=1)

        b = self._lf(left, "v2_sec_dataset", 0)
        r1 = tk.Frame(b, bg=BG)
        r1.pack(fill="x")
        tk.Label(r1, text=t("v2_dataset"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        self.kc_ds = KeyCombo(r1, self.v_ds, self._ds_items, width=30)
        self.kc_ds.cb.pack(side="left", padx=(6, 6))
        self.combos.append(self.kc_ds)
        ttk.Button(r1, text=t("v2_new"), command=self.on_new).pack(side="left", padx=2)
        self.b_del = ttk.Button(r1, text=t("v2_delete"), command=self.on_delete)
        self.b_del.pack(side="left", padx=2)
        self.b_open = ttk.Button(r1, text="📁", width=3, command=self.on_open)
        self.b_open.pack(side="left", padx=2)
        rk = tk.Frame(b, bg=BG)
        rk.pack(fill="x", pady=(6, 0))
        tk.Label(rk, text=t("v2_learn"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        self.kc_learn = KeyCombo(rk, self.v_learn, lambda: [(k, t("learn_" + k)) for k in core.LEARN_KINDS], width=36)
        self.kc_learn.cb.pack(side="left", padx=(6, 0))
        self.combos.append(self.kc_learn)
        r2 = tk.Frame(b, bg=BG)
        r2.pack(fill="x", pady=(6, 0))
        tk.Label(r2, text=t("v2_tag"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        self.ent_tag = tk.Entry(r2, textvariable=self.v_tag, bg=FRM, fg=TXT, insertbackground=TXT, width=30,
                                font=f.n10, relief="flat")
        self.ent_tag.pack(side="left", padx=(6, 6))
        self.b_tag = ttk.Button(r2, text=t("v2_tag_save"), command=self.on_save_tag)
        self.b_tag.pack(side="left")
        self.lbl_tag_hint = self._note(b)
        self.lbl_tag_hint.config(text=t("v2_tag_hint_" + core.norm_learn(self.v_learn.get())))
        self.lbl_tag_hint.pack(fill="x", pady=(2, 0))
        self.lbl_stats = tk.Label(b, bg=BG, fg=GREEN, font=f.b9, anchor="w", justify="left")
        self.lbl_stats.pack(fill="x", pady=(4, 0))

        b = self._lf(left, "v2_sec_local", 1)
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x")
        self.b_folder = ttk.Button(r, text=t("v2_from_folder"), command=self.on_import_folder)
        self.b_folder.pack(side="left")
        self.b_files = ttk.Button(r, text=t("v2_from_files"), command=self.on_import_files)
        self.b_files.pack(side="left", padx=6)
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x", pady=(4, 0))
        c = dark_check(r, self.v_recursive, f, fg=TXT)
        c.config(text=t("v2_recursive"))
        c.pack(side="left")
        c = dark_check(r, self.v_copy, f, fg=GREEN)
        c.config(text=t("v2_copy"))
        c.pack(side="left", padx=(10, 0))
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x", pady=(4, 0))
        tk.Label(r, text=t("v2_min_side"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        ttk.Combobox(r, textvariable=self.v_min_side, values=self.MIN_SIDES, state="readonly", width=6).pack(
            side="left", padx=6)
        tk.Label(r, text="px", bg=BG, fg=TXT, font=f.n9).pack(side="left")
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x", pady=(4, 0))
        tk.Label(r, text=t("v2_vframes"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        ttk.Combobox(r, textvariable=self.v_vframes, values=[str(x) for x in core.VIDEO_FRAME_CHOICES],
                     state="readonly", width=5).pack(side="left", padx=6)
        tk.Label(r, text=t("v2_vframes_unit"), bg=BG, fg=TXT, font=f.n9).pack(side="left")
        self.lbl_local = self._note(b)
        self.lbl_local.config(text=t("v2_local_hint"))
        self.lbl_local.pack(fill="x", pady=(4, 0))

        b = self._lf(right, "v2_sec_web", 0)
        c = dark_check(b, self.v_offline, f, fg=GREEN)
        c.config(text=t("v2_offline"))
        c.pack(fill="x")
        self.chk_web = dark_check(b, self.v_web, f, fg=WARN)
        self.chk_web.config(text=t("v2_web"))
        self.chk_web.pack(fill="x")
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x", pady=(6, 0))
        tk.Label(r, text=t("v2_search_lbl"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        self.ent_query = tk.Entry(r, textvariable=self.v_query, bg=FRM, fg=TXT, insertbackground=TXT, font=f.n10,
                                  relief="flat", disabledbackground="#202124")
        self.ent_query.pack(side="left", fill="x", expand=True, padx=(6, 6))
        self.ent_query.bind("<Return>", lambda e: self.on_search())
        self.b_search = ttk.Button(r, text=t("v2_search_btn"), command=self.on_search)
        self.b_search.pack(side="left")
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x", pady=(4, 0))
        tk.Label(r, text=t("v2_search_max"), bg=BG, fg=TXT, font=f.n9).pack(side="left")
        self.cb_scount = ttk.Combobox(r, textvariable=self.v_scount, values=[str(x) for x in core.SEARCH_COUNTS],
                                      state="readonly", width=4)
        self.cb_scount.pack(side="left", padx=(4, 10))
        tk.Label(r, text=t("v2_cat"), bg=BG, fg=TXT, font=f.n9).pack(side="left")
        self.kc_scat = KeyCombo(r, self.v_scat, lambda: [(k, t("v2_cat_" + k)) for k in core.OPENVERSE_CATEGORIES],
                                width=14)
        self.kc_scat.cb.pack(side="left", padx=(4, 10))
        self.combos.append(self.kc_scat)
        tk.Label(r, text=t("v2_lic"), bg=BG, fg=TXT, font=f.n9).pack(side="left")
        self.kc_slic = KeyCombo(r, self.v_slic, lambda: [(k, t("v2_lic_" + k)) for k in core.OPENVERSE_LICENSES],
                                width=27)
        self.kc_slic.cb.pack(side="left", padx=(4, 0))
        self.combos.append(self.kc_slic)
        n = self._note(b, wrap=640)
        n.config(text=t("v2_search_note"))
        n.pack(fill="x", pady=(2, 0))
        tk.Label(b, text=t("v2_links_lbl"), bg=BG, fg=TXT, font=f.b9, anchor="w").pack(fill="x", pady=(8, 0))
        self.txt_urls = tk.Text(b, height=2, font=f.n9, bg=FRM, fg=TXT, insertbackground=TXT, wrap="none", relief="flat")
        self.txt_urls.pack(fill="x", pady=(2, 2))
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x")
        self.b_dl = ttk.Button(r, text=t("v2_download"), command=self.on_download)
        self.b_dl.pack(side="left")
        self.lbl_web = self._note(r, wrap=380)
        self.lbl_web.pack(side="left", padx=8)
        self.lbl_web_rights = self._note(b, fg=WARN, wrap=640)
        self.lbl_web_rights.config(text=t("v2_web_rights"))
        self.lbl_web_rights.pack(fill="x", pady=(4, 0))

        b = self._lf(right, "v2_sec_analysis", 1)
        b.grid_columnconfigure(1, weight=1)

        def lab(row, key):
            tk.Label(b, text=t(key), bg=BG, fg=TXT, font=f.b9, anchor="w").grid(row=row, column=0, sticky="w",
                                                                              pady=3, padx=(0, 8))
        lab(0, "v2_mode")
        mf = tk.Frame(b, bg=BG)
        mf.grid(row=0, column=1, sticky="w")
        kc = KeyCombo(mf, self.v_mode, lambda: [("light", t("v2_mode_light")), ("deep", t("v2_mode_deep")),
                                                ("self", self.jui.mode_label() if self.jui else t("v2_mode_self"))],
                      width=30)
        kc.cb.pack(side="top", anchor="w")
        self.combos.append(kc)
        bf = tk.Frame(mf, bg=BG)
        bf.pack(side="top", anchor="w", pady=(3, 0))
        self.lbl_base = tk.Label(bf, text=t("v2_base"), bg=BG, fg=TXT, font=f.b9)
        self.lbl_base.pack(side="left", padx=(0, 4))
        self.kc_base = KeyCombo(bf, self.v_base, self._base_items, width=34)
        self.kc_base.cb.pack(side="left")
        self.combos.append(self.kc_base)
        self.lbl_mode = self._note(b, wrap=560)
        self.lbl_mode.grid(row=1, column=1, sticky="w")
        lab(2, "v2_captions")
        cf = tk.Frame(b, bg=BG)
        cf.grid(row=2, column=1, sticky="w")
        c = dark_check(cf, self.v_autocap, f, fg=GREEN)
        c.config(text=t("v2_autocap"))
        c.pack(side="left")
        self.b_caption = ttk.Button(cf, text=t("v2_caption_now"), command=self.on_caption)
        self.b_caption.pack(side="left", padx=(8, 0))
        self.lbl_caps = self._note(b, wrap=560)
        self.lbl_caps.grid(row=3, column=1, sticky="w")
        lab(4, "v2_rewards")
        rf = tk.Frame(b, bg=BG)
        rf.grid(row=4, column=1, sticky="w")
        self.lbl_rewards = tk.Label(rf, bg=BG, fg=BLUE, font=f.b9)
        self.lbl_rewards.pack(side="left")
        self.chk_judge = dark_check(rf, self.v_judge, f, fg=WARN)
        self.chk_judge.config(text=t("v2_auto_judge"))
        self.chk_judge.pack(side="left", padx=(12, 0))
        if self.jui is not None:
            self.jui.build_rows(b, 5, self.combos)
        lab(6, "v2_duration")
        df = tk.Frame(b, bg=BG)
        df.grid(row=6, column=1, sticky="w")
        kc = KeyCombo(df, self.v_duration, lambda: [("until_stop", t("v2_until_stop")), ("minutes", t("v2_minutes"))],
                      width=20)
        kc.cb.pack(side="left")
        self.combos.append(kc)
        vcmd = (self.w.register(lambda s: s == "" or (s.isdigit() and int(s) <= 100000)), "%P")
        self.spin_min = tk.Spinbox(df, from_=5, to=100000, increment=5, textvariable=self.v_minutes, width=6,
                                   validate="key", validatecommand=vcmd, bg=FRM, fg=TXT, insertbackground=TXT,
                                   buttonbackground=BTN, font=f.n10, relief="flat")
        self.spin_min.pack(side="left", padx=6)
        tk.Label(df, text=t("v2_min_unit"), bg=BG, fg=TXT, font=f.n9).pack(side="left")
        tk.Label(df, text=t("v2_checkpoint"), bg=BG, fg=TXT, font=f.b9).pack(side="left", padx=(14, 4))
        ttk.Combobox(df, textvariable=self.v_ckpt, values=self.CHECKPOINTS, state="readonly", width=4).pack(side="left")
        tk.Label(df, text=t("v2_min_unit"), bg=BG, fg=TXT, font=f.n9).pack(side="left", padx=4)
        sf = tk.Frame(b, bg=BG)
        sf.grid(row=7, column=0, columnspan=2, sticky="w", pady=(4, 0))
        c = dark_check(sf, self.v_sample, f, fg=TXT)
        c.config(text=t("v2_sample_each"))
        c.pack(side="left")
        self.chk_hide = dark_check(sf, self.v_hide, f, fg=GREEN)
        self.chk_hide.config(text=t("v2_hide_faces"))
        self.chk_hide.pack(side="left", padx=(12, 0))
        n = self._note(b, wrap=640)
        n.config(text=t("v2_analysis_hint"))
        n.grid(row=8, column=0, columnspan=2, sticky="w", pady=(4, 0))

        b = self._lf(right, "v2_sec_preview", 2)
        self.prev_canvas = tk.Label(b, bg="#161719", width=44, height=16, anchor="center", justify="center",
                                    fg="#969BA2", font=f.n9, text=t("v2_prev_idle"), wraplength=300)
        self.prev_canvas.pack(fill="both", expand=True, pady=(0, 4))
        self.prev_status = tk.Label(b, bg=BG, fg=BLUE, font=f.b9, anchor="w", justify="left", wraplength=360)
        self.prev_status.config(text="—")
        self.prev_status.pack(fill="x")

        b = self._lf(left, "v2_sec_addons", 2)
        r = tk.Frame(b, bg=BG)
        r.pack(fill="x")
        self.lbl_addons = tk.Label(r, bg=BG, fg=TXT, font=f.n9, anchor="w", justify="left", wraplength=360)
        self.lbl_addons.pack(side="left", fill="x", expand=True)
        ttk.Button(r, text=t("v2_addons_open"), command=self.on_open_addons).pack(side="right")
        n = self._note(b, fg=WARN)
        n.config(text=t("v2_addons_note"))
        n.pack(fill="x", pady=(4, 0))

        pf = tk.Frame(left, bg=BG)
        pf.grid(row=3, column=0, sticky="ew", pady=(0, 4))
        self.pg = ttk.Progressbar(pf, mode="determinate", maximum=100)
        self.pg.pack(fill="x")
        self.lbl_prog = tk.Label(pf, bg=BG, fg=BLUE, font=f.b9, anchor="w")
        self.lbl_prog.pack(fill="x")
        self.b_start = tk.Button(left, text=t("v2_start"), bg=ORANGE, fg="white", font=f.b11, relief="flat",
                                 cursor="hand2", activebackground="#16836C", command=self.on_start)
        self.b_start.grid(row=4, column=0, sticky="ew", ipady=6)

        btns = tk.Frame(w, bg=BG)
        btns.pack(fill="x", padx=16, pady=10)
        self.b_stop = ttk.Button(btns, text=t("v2_stop"), command=self.on_stop)
        self.b_stop.pack(side="left")
        ttk.Button(btns, text=t("adv_close"), command=self.close).pack(side="right")
        if self.jui is not None:
            self.b_judge = self.jui.build_button(btns)
        else:
            self.b_judge = ttk.Button(btns, text=t("pro_judge_btn"), command=self.pro_upsell)
        self._judge_shown = False

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except Exception:
            return False

    def _ds_items(self):
        items = [(d["slug"], f"{d['name']}  ({d['count']})") for d in core.list_datasets(self.paths)]
        return items or [("", t("v2_no_dataset"))]

    def refresh_datasets(self, select=None):
        if select is not None:
            self.v_ds.set(select)
        keys = [k for k, _ in self._ds_items()]
        if self.v_ds.get() not in keys:
            self.v_ds.set(keys[0] if keys else "")
        for kc in self.combos:
            kc.refresh()
        self.on_dataset_change()

    def on_dataset_change(self):
        if not self.alive():
            return
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if data is None:
            self.v_tag.set("")
            self.lbl_stats.config(text=t("v2_stats_none"))
        else:
            self.v_tag.set(data.get("tag", ""))
            if data["learn"] != self.v_learn.get():
                self._loading_ds = True
                try:
                    self.v_learn.set(data["learn"])
                    self.kc_learn.refresh()
                finally:
                    self._loading_ds = False
            st = core.dataset_stats(self.paths, slug, data)
            self.lbl_stats.config(text=t("v2_stats", n=st["count"], mb=st["bytes"] / core.MB, local=st["local"],
                                         web=st["web"], video=st["video"], date=data.get("created", "")))
            self._apply_train_hint(slug, data)
        self.lbl_tag_hint.config(text=t("v2_tag_hint_" + core.norm_learn(self.v_learn.get())))
        self.update_state()

    def _apply_train_hint(self, slug, data):
        hint = data.get("train_hint") if isinstance(data.get("train_hint"), dict) else None
        if not hint or getattr(self, "_hint_slug", None) == slug:
            return
        self._hint_slug = slug
        self.v_mode.set("deep")
        if hint.get("model") in core.TRAIN_BASES:
            self.v_base.set(hint["model"])
        if hint.get("minutes"):
            self.v_duration.set("minutes")
            self.v_minutes.set(str(int(hint["minutes"])))
        if hint.get("checkpoint"):
            ck = min(self.CHECKPOINTS, key=lambda c: abs(int(c) - int(hint["checkpoint"])))
            self.v_ckpt.set(ck)
        if "hide_faces" in hint:
            self.v_hide.set(bool(hint["hide_faces"]))
        name = core.IMAGE_MODEL_BY_KEY.get(hint.get("model"), {}).get("name", hint.get("model", ""))
        if hint.get("minutes"):
            self.app.log(t("v2_hint_applied", name=data.get("name", slug), model=name, m=int(hint["minutes"]),
                           ck=self.v_ckpt.get()))
        for kc in self.combos:
            kc.refresh()

    def on_learn_change(self):
        if not self.alive():
            return
        learn = core.norm_learn(self.v_learn.get())
        self.v2["learn"] = learn
        self.lbl_tag_hint.config(text=t("v2_tag_hint_" + learn))
        if not self._loading_ds:
            slug = self.v_ds.get()
            data = core.load_dataset(self.paths, slug) if slug else None
            if data is not None and data.get("learn") != learn:
                data["learn"] = learn
                core.save_dataset(self.paths, slug, data)
                self.app.log(t("v2_log_learn", name=data.get("name", slug), kind=t("learn_" + learn)))
        self.update_state()

    def on_stop(self):
        if self.app.running() and not self.app.abort.is_set():
            self.app.abort.set()
            self.app.status("v2_status_stopping")
            self.app.log(t("tr_log_stopping"))

    def _base_items(self):
        out = []
        for k in core.TRAIN_BASES:
            m = core.IMAGE_MODEL_BY_KEY[k]
            sp = core.TRAIN_SPECS[k]
            ok, why = core.train_ready(self.app.hw, k)
            if sp["cpu_ok"]:
                need = t("v2_base_any")
            elif why == "swap":
                need = t("v2_base_swap")
            elif why == "ram":
                need = t("v2_base_need_ram", gb=sp["ram"])
            else:
                need = t("v2_base_need", gb=sp["vram"])
            icon = "🐢" if why == "swap" else ("✔" if ok else "⛔")
            out.append((k, f"{icon} {m['name']}  ({need})"))
        return out

    def pro_upsell(self):
        if JUDGE_LOAD_FAILED:
            messagebox.showwarning(APP_NAME, t("pro_judge_missing"), parent=self.w)
            return
        if messagebox.askyesno(APP_NAME, t("pro_judge_q"), parent=self.w):
            try:
                import webbrowser
                webbrowser.open(PRO_PAGE_URL)
            except Exception:
                pass

    def update_state(self):
        if not self.alive():
            return
        has_ds = bool(self.v_ds.get())
        busy = self.app.running()
        for btn in (self.b_del, self.b_open, self.b_tag):
            btn.state(["!disabled"] if has_ds else ["disabled"])
        for btn in (self.b_folder, self.b_files):
            btn.state(["disabled"] if busy else ["!disabled"])
        offline = self.v_offline.get()
        self.chk_web.config(state="disabled" if offline else "normal")
        web_ok = (not offline) and self.v_web.get()
        self.txt_urls.config(state="normal" if web_ok else "disabled", bg=FRM if web_ok else "#202124")
        self.b_dl.state(["!disabled"] if (web_ok and not busy) else ["disabled"])
        self.b_search.state(["!disabled"] if (web_ok and not busy) else ["disabled"])
        self.ent_query.config(state="normal" if web_ok else "disabled")
        for cb in (self.cb_scount, self.kc_scat.cb, self.kc_slic.cb):
            cb.config(state="readonly" if web_ok else "disabled")
        self.lbl_web.config(text=t("v2_web_limits", n=core.WEB_MAX_PER_BATCH, mb=core.WEB_MAX_MB) if web_ok
                            else (t("v2_web_off_offline") if offline else t("v2_web_off")))
        self.spin_min.config(state="normal" if self.v_duration.get() == "minutes" else "disabled")
        hw = self.app.hw
        mode = self.v_mode.get()
        learn = core.norm_learn(self.v_learn.get())
        what = t("learn_what_" + learn)
        gpu = core.train_device(hw) != "cpu"
        base = self.v_base.get() if self.v_base.get() in core.TRAIN_BASES else "sd15"
        base_ok, base_why = core.train_ready(hw, base)
        if mode == "deep":
            if base != "sd15":
                gpu = base_ok
            note = t("v2_base_note_" + core.train_note_key(base))
            if base_why == "swap":
                note += "  " + t("v2_base_swap_note", need=core.TRAIN_SPECS[base]["vram"], have=hw.vram_gb)
            elif base_why == "ram":
                note += "  " + t("v2_base_ram", name=core.IMAGE_MODEL_BY_KEY[base]["name"],
                                 need=core.TRAIN_SPECS[base]["ram"], have=hw.ram_total_gb)
            elif not base_ok:
                note += "  " + t("v2_base_vram", name=core.IMAGE_MODEL_BY_KEY[base]["name"],
                                 need=core.SWAP_MIN_VRAM, have=hw.vram_gb if hw.cuda_usable else 0.0)
            self.lbl_mode.config(text=t("v2_mode_deep_info", what=what, extra=t("v2_deep_note_" + learn),
                                        base=core.IMAGE_MODEL_BY_KEY[base]["name"]) + "  " + note + "  " +
                                 ((t("fit_slow") if base_why == "swap" else t("fit_ok")) if gpu
                                  else (t("fit_slow") if base == "sd15" else "")),
                                 fg=(WARN if base_why == "swap" else GREEN) if gpu else (WARN if base == "sd15" else RED))
        elif mode == "self" and self.jui is not None:
            txt, fg = self.jui.mode_info(base, base_ok, base_why, gpu, hw)
            self.lbl_mode.config(text=txt, fg=fg)
        elif mode == "self":
            self.lbl_mode.config(text=t("v2_mode_self_info") + "  " + (t("fit_ok") if gpu else t("fit_slow")),
                                 fg=GREEN if gpu else WARN)
        else:
            self.lbl_mode.config(text=t("v2_mode_light_info", what=what) + "  " + t("fit_ok"), fg=GREEN)
        self.kc_learn.cb.config(state="disabled" if busy else "readonly")
        base_modes = ("deep", "self") if self.jui is not None else ("deep",)
        self.kc_base.cb.config(state="readonly" if (mode in base_modes and not busy) else "disabled")
        if self.jui is not None:
            self.jui.update_state(mode, busy, bool(self.v_judge.get()))
        else:
            if mode == "self" and not self._judge_shown:
                self.b_judge.pack(side="right", padx=(0, 8))
                self._judge_shown = True
            elif mode != "self" and self._judge_shown:
                self.b_judge.pack_forget()
                self._judge_shown = False
        self.chk_judge.config(state="normal" if mode == "self" else "disabled")
        self.b_caption.state(["!disabled"] if (has_ds and not busy) else ["disabled"])
        self.b_start.config(state="normal" if not busy else "disabled")
        self._update_counts()
        adds = core.list_addons(self.paths)
        self.lbl_addons.config(text=t("v2_addons", path=core.addons_dir(self.paths), n=len(adds)))
        self.b_stop.state(["!disabled"] if busy else ["disabled"])

    def set_progress(self, done, total, text=""):
        if not self.alive():
            return
        self.pg["value"] = (done * 100.0 / total) if total else 0
        self.lbl_prog.config(text=text)

    def set_preview(self, path, steps=None):
        if not self.alive():
            return
        try:
            from PIL import Image, ImageTk
            with Image.open(path) as im:
                im.thumbnail((300, 300))
                self.prev_ref = ImageTk.PhotoImage(im.copy())
            self.prev_canvas.config(image=self.prev_ref, text="", width=0, height=0)
        except Exception:
            return
        if steps is not None:
            self._tr_last_sample_steps = steps

    def prev_status_set(self, text):
        if self.alive():
            self.prev_status.config(text=text)

    def collect(self):
        def num(var, default, lo, hi):
            try:
                return max(lo, min(hi, int(str(var.get()).strip())))
            except (TypeError, ValueError):
                return default
        self.v2.update({
            "offline": self.v_offline.get(), "web_import": self.v_web.get(), "dataset": self.v_ds.get(),
            "recursive": self.v_recursive.get(), "copy": self.v_copy.get(),
            "min_side": num(self.v_min_side, 256, 0, 4096), "mode": self.v_mode.get(), "base_model": self.v_base.get(),
            "duration": self.v_duration.get(), "minutes": num(self.v_minutes, 60, 5, 100000),
            "checkpoint": num(self.v_ckpt, 15, 1, 600), "sample_each": self.v_sample.get(),
            "last_query": self.v_query.get().strip()[:200], "search_count": num(self.v_scount, 40, 1, 100),
            "search_cat": self.v_scat.get(), "search_lic": self.v_slic.get(),
            "auto_caption": self.v_autocap.get(), "auto_judge": self.v_judge.get(),
            "learn": core.norm_learn(self.v_learn.get()), "video_frames": num(self.v_vframes, 120, 1, 400),
            "hide_faces": bool(self.v_hide.get()),
        })
        if self.jui is not None:
            self.jui.collect()
        if self.v2["video_frames"] not in core.VIDEO_FRAME_CHOICES:
            self.v2["video_frames"] = 120
        if self.v2["search_count"] not in core.SEARCH_COUNTS:
            self.v2["search_count"] = 40
        self.app.st["v2"] = self.v2
        self.app.save()

    def close(self):
        try:
            if self.jui is not None:
                self.jui.close()
            self.collect()
        finally:
            self.app.style_win = None
            for kc in self.combos:
                kc._on_destroy()
            self.w.destroy()

    def _need_dataset(self, suggested=""):
        slug = self.v_ds.get()
        if slug and core.load_dataset(self.paths, slug) is not None:
            return slug
        name = simpledialog.askstring(t("v2_new_title"), t("v2_new_prompt"), initialvalue=suggested, parent=self.w)
        if not name or not name.strip():
            return None
        slug = core.create_dataset(self.paths, name.strip(), learn=core.norm_learn(self.v_learn.get()))
        self.refresh_datasets(select=slug)
        return slug

    def on_new(self):
        name = simpledialog.askstring(t("v2_new_title"), t("v2_new_prompt"), parent=self.w)
        if name and name.strip():
            slug = core.create_dataset(self.paths, name.strip(), learn=core.norm_learn(self.v_learn.get()))
            self.refresh_datasets(select=slug)
            self.app.log(t("v2_log_created", name=name.strip(), path=os.path.join(core.datasets_root(self.paths), slug)))

    def on_delete(self):
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if data is None or self.app.running():
            return
        if not messagebox.askyesno(APP_NAME, t("v2_delete_q", name=data.get("name", slug), n=len(data["items"])),
                                   parent=self.w):
            return
        core.delete_dataset(self.paths, slug)
        self.app.log(t("log_deleted", name=data.get("name", slug)))
        self.refresh_datasets(select="")

    def on_open(self):
        slug = self.v_ds.get()
        if slug:
            self.app.open_path(os.path.join(core.datasets_root(self.paths), slug))

    def on_open_addons(self):
        d = core.addons_dir(self.paths)
        os.makedirs(d, exist_ok=True)
        self.app.open_path(d)
        self.update_state()

    def on_save_tag(self):
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if data is None:
            return
        data["tag"] = self.v_tag.get().strip()
        core.save_dataset(self.paths, slug, data)
        self.app.log(t("v2_log_tag", tag=data["tag"] or "—", name=data.get("name", slug)))
        self.refresh_datasets()

    def on_import_folder(self):
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        d = filedialog.askdirectory(parent=self.w, title=t("v2_from_folder"),
                                    initialdir=self.v2.get("last_folder") or os.path.expanduser("~"))
        if not d:
            return
        self.v2["last_folder"] = d
        slug = self._need_dataset(os.path.basename(os.path.normpath(d)))
        if slug:
            self.collect()
            self.app.start_job("import", self.job_import, slug, d, None)
            self.update_state()

    def on_import_files(self):
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        img_pat = " ".join("*" + e for e in core.IMAGE_EXTS)
        vid_pat = " ".join("*" + e for e in core.VIDEO_EXTS)
        files = filedialog.askopenfilenames(parent=self.w, title=t("v2_from_files"),
                                            initialdir=self.v2.get("last_folder") or os.path.expanduser("~"),
                                            filetypes=[(t("v2_media"), img_pat + " " + vid_pat),
                                                       (t("v2_images"), img_pat), (t("v2_videos"), vid_pat)])
        if not files:
            return
        self.v2["last_folder"] = os.path.dirname(files[0])
        slug = self._need_dataset()
        if slug:
            self.collect()
            self.app.start_job("import", self.job_import, slug, None, list(files))
            self.update_state()

    def on_download(self):
        if self.v_offline.get() or not self.v_web.get():
            return
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        urls = core.clean_url_list(self.txt_urls.get("1.0", "end"))
        if not urls:
            messagebox.showinfo(APP_NAME, t("v2_no_urls"), parent=self.w)
            return
        if not self._web_rights_ok():
            return
        slug = self._need_dataset()
        if not slug:
            return
        if not messagebox.askyesno(APP_NAME, t("v2_download_q", n=len(urls), sec=len(urls) * core.WEB_MIN_DELAY / 60.0,
                                               mb=core.WEB_MAX_MB), parent=self.w):
            return
        self.collect()
        self.app.start_job("import", self.job_download, slug, urls)
        self.update_state()

    def _web_rights_ok(self):
        if self.v2.get("web_ack"):
            return True
        if not messagebox.askyesno(t("v2_web_rights_title"), t("v2_web_rights_q"), parent=self.w):
            return False
        self.v2["web_ack"] = True
        return True

    def on_search(self):
        if self.v_offline.get() or not self.v_web.get():
            return
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        text = self.v_query.get().strip()
        if not text:
            messagebox.showinfo(APP_NAME, t("v2_no_query"), parent=self.w)
            return
        if not self._web_rights_ok():
            return
        slug = self._need_dataset(text)
        if not slug:
            return
        try:
            n = int(self.v_scount.get())
        except ValueError:
            n = 40
        if not messagebox.askyesno(APP_NAME, t("v2_search_q", q=text, n=n), parent=self.w):
            return
        self.collect()
        llm = (self.app.v_llm_host.get(), self.app.v_llm.get())
        self.app.start_job("import", self.job_search, slug, text, n, self.v_scat.get(), self.v_slic.get(), llm)
        self.update_state()

    def _translate_query(self, text, llm):
        host, name = llm
        app = self.app
        try:
            c = app.client(host)
            if not c.alive(timeout=1.0) or not core.model_in_list(name, c.installed_models()):
                app.log(t("v2_log_no_llm"))
                return text
            if c.is_local:
                app.engine.park()
            system, user, schema = core.search_query_request(text)
            q = core.sanitize_search_query(c.chat_json(name, system, user, schema, timeout=(10, 180)), text)
            if c.is_local:
                c.unload_all()
            if q.lower() != text.lower():
                app.log(t("v2_log_search_tr", q=q))
            return q
        except core.AbortedError:
            raise
        except Exception as e:
            app._write_file_log("query translation failed: %r" % (e,))
            app.log(t("v2_log_no_llm"))
            return text

    def job_search(self, slug, text, n, cat, lic, llm):
        if self.v2.get("offline", True):
            self.app.log(t("v2_web_off_offline"))
            raise JobFail()
        self.app.status("v2_status_search")
        query = self._translate_query(text, llm)
        self.app.log(t("v2_log_search", q=query, lic=t("v2_lic_" + lic), cat=t("v2_cat_" + cat)))
        try:
            results, info = core.openverse_search(query, max_results=n,
                                                  licenses=core.OPENVERSE_LICENSES.get(lic, "cc0,pdm,by"),
                                                  category=cat, min_side=self.v2.get("min_side", 256),
                                                  abort_event=self.app.abort)
        except (core.AbortedError, JobFail):
            raise
        except Exception as e:
            self.app._write_file_log(traceback.format_exc())
            self.app.log(t("v2_log_search_fail", err=friendly_error(e)))
            raise JobFail()
        if info.get("rate_limited"):
            self.app.log(t("v2_log_rate"))
        elif info.get("available") is not None:
            self.app.log(t("v2_log_rate_left", n=info["available"]))
        if not results:
            if not info.get("rate_limited"):
                self.app.log(t("v2_log_search_none"))
            self._finish(None)
            self.app.status("status_done")
            return
        self.app.log(t("v2_log_search_found", n=len(results), total=info.get("total", 0)))
        self.app.status("v2_status_web")
        try:
            st = core.download_images(self.paths, slug, results, offline=self.v2.get("offline", True),
                                      min_side=self.v2.get("min_side", 256),
                                      progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_web", a=a, b=b)),
                                      abort_event=self.app.abort, log_cb=self.app.log)
        except core.OfflineError:
            self.app.log(t("v2_web_off_offline"))
            raise JobFail()
        finally:
            self._finish(None)
        msg = t("v2_log_web_done", added=st["added"], dup=st["dup"], small=st["small"], bad=st["bad"],
                failed=st["failed"], mb=st["bytes"] / core.MB)
        self.app.log(msg)
        if st["stopped"]:
            self.app.log(t("v2_log_web_stopped"))
        self.app.post(self.set_progress, 1, 1, msg)
        if st["added"]:
            self._collage_check(slug, can_cancel=False)
        self.app.status("status_done")

    def _update_counts(self):
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if data:
            n = len(data["items"])
            k = sum(1 for it in data["items"] if it.get("caption"))
            self.lbl_caps.config(text=t("v2_caps_count", k=k, n=n), fg=GREEN if (n and k == n) else "#A5A9AE")
        else:
            self.lbl_caps.config(text="", fg="#A5A9AE")
        _p, _s, st = core.feedback_training_data(self.paths)
        scored = sum(1 for r in core.load_feedback(self.paths, with_scores=True).values() if r.get("score"))
        self.lbl_rewards.config(text=t("v2_rewards_count", up=st["liked"], down=st["disliked"], pairs=st["pairs"],
                                       scored=scored))

    def _need_captioner(self, slug):
        if not self.v_autocap.get():
            return False
        data = core.load_dataset(self.paths, slug)
        return bool(data) and any(not it.get("caption") for it in data["items"])

    def on_caption(self, after_import=False):
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if not data or not data["items"]:
            messagebox.showinfo(APP_NAME, t("v2_start_empty"), parent=self.w)
            return
        if not self.app.captioner_ok(parent=self.w):
            return
        plan = self.app._plan(engine=True, captioner=True)
        if plan is None:
            return
        self.collect()
        self.app.start_job("analysis", self.job_analysis, "caption", slug, plan, {"after_import": after_import})
        self.update_state()

    def on_start(self):
        if self.app.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.w)
            return
        self.collect()
        mode = self.v2["mode"]
        slug = self.v_ds.get()
        data = core.load_dataset(self.paths, slug) if slug else None
        if mode in ("light", "deep") and (not data or not data["items"]):
            messagebox.showinfo(APP_NAME, t("v2_start_empty"), parent=self.w)
            return
        if mode == "self" and self.jui is not None:
            JUDGE.open_window(self.app, "train", owner=self, cb=lambda: self._start(data, slug))
            return
        if mode == "self":
            _p, _s, st = core.feedback_training_data(self.paths)
            if not st["pairs"] and not st["liked"] and not self.v_judge.get():
                messagebox.showinfo(APP_NAME, t("v2_self_empty"), parent=self.w)
                return
        self._start(data, slug)

    def _start(self, data, slug, remote=None):
        mode = self.v2["mode"]
        if mode == "self" and self.jui is not None:
            sbase = self.v_base.get() if self.v_base.get() in core.TRAIN_BASES else "sd15"
            if not self.jui.check_start(sbase):
                return

        def say(txt, ask=False):
            if remote is not None:
                remote["error"] = txt
                return False
            if ask:
                return messagebox.askyesno(APP_NAME, txt, parent=self.w)
            messagebox.showinfo(APP_NAME, txt, parent=self.w)
            return False
        learn = (data or {}).get("learn")
        need_cap = (mode == "light" or (mode == "deep" and learn != "face")) and self._need_captioner(slug)
        if need_cap and remote is not None and core.engine_status(self.paths) and not os.path.isdir(
                os.path.join(self.paths.site_packages(), "transformers", "models", "florence2")):
            need_cap = False
        elif need_cap and remote is None and not self.app.captioner_ok(parent=self.w):
            need_cap = False
        train = mode in ("deep", "self")
        base = self.v_base.get() if (mode in ("deep", "self") and self.v_base.get() in core.TRAIN_BASES) else "sd15"
        if mode == "self" and self.jui is None:
            base = "sd15"
        ready, why = core.train_ready(self.app.hw, base) if mode in ("deep", "self") else (True, "")
        if not ready:
            hw = self.app.hw
            if why == "ram":
                txt = t("v2_base_ram", name=core.IMAGE_MODEL_BY_KEY[base]["name"], need=core.TRAIN_SPECS[base]["ram"],
                        have=hw.ram_total_gb)
            else:
                txt = t("v2_base_vram_q", name=core.IMAGE_MODEL_BY_KEY[base]["name"], need=core.SWAP_MIN_VRAM,
                        have=hw.vram_gb if hw.cuda_usable else 0.0)
            say(txt)
            return
        if mode == "deep" and learn == "face" and not data.get("face_ok"):
            if remote is not None:
                if not remote.get("consent"):
                    say(t("ph_tr_need_consent"))
                    return
            elif not messagebox.askyesno(APP_NAME, t("v2_face_consent_q"), parent=self.w):
                return
            data["face_ok"] = True
            core.save_dataset(self.paths, slug, data)
        hide = mode == "deep" and learn in ("place", "anatomy") and self.v2.get("hide_faces", True)
        need_det = hide or (mode == "deep" and learn == "face")
        extra, llm = [], None
        if mode == "self" and self.v_judge.get() and self.jui is not None:
            extra, llm = self.jui.plan_needs()
        plan = self.app._plan(engine=True, model=core.IMAGE_MODEL_BY_KEY[base] if train else None,
                              peft=train, captioner=need_cap, detailer=need_det,
                              train_base=base if mode in ("deep", "self") else None, llm=llm, extra=extra,
                              quiet=remote is not None)
        if plan is None:
            if remote is not None:
                say(t("ph_tr_missing", items=", ".join(self.app.plan_missing) or "?"))
            return
        opts = {"minutes": self.v2["minutes"] if self.v2["duration"] == "minutes" else None,
                "checkpoint": self.v2["checkpoint"], "sample": self.v2["sample_each"], "judge": self.v2["auto_judge"],
                "caption": need_cap, "tag": (data or {}).get("tag") or (data or {}).get("name") or slug,
                "llm": (self.app.v_llm_host.get(), self.app.v_llm.get()), "outdir": self.app.v_outdir.get(),
                "hide_faces": hide, "need_detector": need_det, "base": base, "autocap": bool(self.v_autocap.get()),
                "learn": learn}
        if self.jui is not None:
            opts.update(self.jui.opts())
        self.app.train_state = {"on": True, "slug": slug, "tag": opts["tag"], "base": base, "steps": 0, "frac": None,
                                "elapsed": 0.0, "sample": None, "sample_steps": None, "result": None,
                                "started": time.time(), "train": train}
        started = self.app.start_job("analysis", self.job_analysis, mode, slug, plan, opts)
        if not started:
            self.app.train_state["on"] = False
        self.update_state()
        return started

    def job_analysis(self, mode, slug, plan, opts):
        app = self.app
        if mode == "caption" and not opts.get("after_import"):
            self._collage_check(slug, can_cancel=False)
        if mode in ("light", "deep"):
            cc = self._collage_check(slug, can_cancel=True)
            if cc == "cancel":
                app.status("status_done")
                return
            if cc == "split" and opts.get("autocap") and not (mode == "deep" and opts.get("learn") == "face") \
                    and core.is_captioner_installed(app.paths.models):
                opts["caption"] = True
            if not (core.load_dataset(self.paths, slug) or {}).get("items"):
                app.log(t("v2_start_empty"))
                app.status("status_done")
                return
        if not core.engine_status(app.paths):
            if not plan.get("engine"):
                raise JobFail()
            app._install_engine()
        base = opts.get("base") or "sd15"
        if mode in ("deep", "self"):
            mb = core.IMAGE_MODEL_BY_KEY[base]
            if not core.is_image_model_installed(app.paths.models, mb):
                if not plan.get("model"):
                    raise JobFail()
                app._download_image_model(mb)
            if not core.is_train_base_installed(app.paths.models, base):
                if not plan.get("train_base"):
                    raise JobFail()
                sp = core.TRAIN_SPECS[base]
                app.status("status_download")
                app.log(t("log_download_start", name=sp["base_name"], size=f"~{sp['base_gb']:.1f} GB",
                          path=core.train_base_dir(app.paths.models, base)))
                core.download_train_base(app.paths.models, base, app.bytes_progress, app.abort)
                app.log(t("log_download_done", name=sp["base_name"]))
            if not app._ensure_peft(plan):
                raise JobFail()
        want_cap = mode == "caption" or opts.get("caption")
        if want_cap and not core.is_captioner_installed(app.paths.models):
            if not plan.get("captioner"):
                if mode == "caption":
                    raise JobFail()
                want_cap = False
            else:
                app._ensure_captioner()
        app.free_vram_for_training()
        if want_cap:
            self._caption(slug)
        if mode == "caption":
            app.status("status_done")
            return
        if mode == "light":
            self._style_card(slug, opts)
        elif mode == "deep":
            hide = bool(opts.get("hide_faces"))
            if opts.get("need_detector") and not core.is_detailer_installed(app.paths):
                if not plan.get("detailer"):
                    app.log(t("tr_log_hide_off"))
                    raise JobFail()
                app.status("status_install")
                core.install_detector(app.paths, app.log, t, app.bytes_progress, app.abort)
            self._train(core.run_style_training, slug=slug, tag=opts["tag"], minutes=opts["minutes"],
                        checkpoint_min=opts["checkpoint"], sample_each=opts["sample"], hide_faces=hide,
                        model_key=base)
        elif self.jui is None:
            pool = core.collect_prompt_pool(app.paths, opts["outdir"])
            self._train(core.run_preference_training, minutes=opts["minutes"], checkpoint_min=opts["checkpoint"],
                        sample_each=opts["sample"], auto_judge=opts["judge"], prompt_pool=pool)
        else:
            self.jui.train(plan, opts, base)
        app.post(app.update_lora_label)
        app.status("status_done")

    def _caption(self, slug):
        app = self.app
        app.status("v2_status_caption")
        device = app.hw.device if (app.hw.cuda_usable and app.hw.vram_gb >= 2) else "cpu"
        app.log(t("v2_log_caption_load", device="GPU" if device != "cpu" else "CPU"))
        try:
            cap = core.Captioner(core.captioner_dir(app.paths.models), device)
        except Exception as e:
            if device == "cpu" or not core.is_oom_error(e):
                raise
            core.free_gpu_memory()
            cap = core.Captioner(core.captioner_dir(app.paths.models), "cpu")
        try:
            st = core.caption_dataset(app.paths, slug, cap.caption, abort_event=app.abort,
                                      progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_caption", a=a, b=b)))
        finally:
            cap.close()
            self._finish(None)
        app.log(t("v2_log_caption_done", done=st["done"], failed=st["failed"]))

    def _style_card(self, slug, opts):
        app = self.app
        data = core.load_dataset(app.paths, slug) or {"items": [], "learn": "style"}
        learn = core.norm_learn(data.get("learn"))
        caps = [it.get("caption", "") for it in data["items"] if it.get("caption")]
        if not caps:
            app.log(t("v2_log_card_nocap"))
            raise JobFail()
        app.status("v2_status_card")
        card = None
        host, name = opts["llm"]
        try:
            c = app.client(host)
            if c.alive(timeout=1.0) and core.model_in_list(name, c.installed_models()):
                if c.is_local:
                    app.engine.park()
                system, user, schema = core.card_request(caps, opts["tag"], learn)
                d = c.chat_json(name, system, user, schema, timeout=(10, 600))
                card = {"style": str(d.get("style", "")), "avoid": str(d.get("avoid", "")),
                        "summary": str(d.get("summary", ""))}
                if c.is_local:
                    c.unload_all()
        except core.AbortedError:
            raise
        except Exception as e:
            app._write_file_log("card LLM failed: %r" % (e,))
        if not card or not card["style"].strip():
            app.log(t("v2_log_card_heuristic"))
            card = core.heuristic_card(caps, learn)
        if not card["style"]:
            app.log(t("v2_log_card_empty"))
            raise JobFail()
        _path, body = core.save_card(app.paths, opts["tag"], opts["tag"], card, slug, len(caps), learn)
        app.log(t("v2_log_card_done", icon=core.learn_icon(learn), kind=t("learn_short_" + learn), name=body["name"],
                  style=body["style"][:220]))
        if body.get("avoid"):
            app.log(t("v2_log_card_avoid", avoid=body["avoid"][:200]))

    def _train(self, fn, **kw):
        app = self.app
        app.status("v2_status_train")

        self._tr_start = time.time()
        self._tr_last_sample_steps = None
        self._tr_ckpt_min = float(kw.get("checkpoint_min") or 0)
        self._tr_sample_on = bool(kw.get("sample_each", True))
        self._tr_tag = (kw.get("tag") or "").strip()

        def reset_preview():
            if self.alive():
                self.prev_ref = None
                self.prev_canvas.config(image="", text=t("v2_prev_idle"), width=44, height=16)
                self.prev_status.config(text=t("v2_prev_off") if not self._tr_sample_on else "—")
        app.post(reset_preview)

        live = {"steps": 0, "elapsed": 0.0, "at": time.time(), "frac": None, "on": True}

        def show(frac, steps, elapsed):
            txt = t("tr_counter", steps=steps, time=fmt_duration(elapsed))
            if frac is None:
                app.post(app.set_indeterminate, txt)
            else:
                app.progress(frac * 100.0, txt)
            app.post(self.set_progress, frac or 0.0, 1, txt)

        def prog(frac, steps, elapsed):
            live.update(steps=steps, elapsed=elapsed, at=time.time(), frac=frac)
            app.train_state.update(steps=steps, elapsed=elapsed, frac=frac)
            show(frac, steps, elapsed)

        def tick():
            if not live["on"]:
                return
            if not app.abort.is_set():
                el = live["elapsed"] + (time.time() - live["at"])
                show(live["frac"], live["steps"], el)
                if self.alive() and self._tr_sample_on and self._tr_ckpt_min > 0:
                    ck = self._tr_ckpt_min * 60.0
                    remain = ck - ((time.time() - self._tr_start) % ck)
                    s = t("v2_prev_status", mins=int(self._tr_ckpt_min), time=fmt_duration(remain))
                    if self._tr_tag:
                        s += "  ·  " + t("v2_prev_set", name=self._tr_tag)
                    if self._tr_last_sample_steps is not None:
                        s += "  ·  " + t("v2_prev_last", steps=self._tr_last_sample_steps)
                    self.prev_status.config(text=s)
                elif self.alive() and not self._tr_sample_on:
                    self.prev_status.config(text=t("v2_prev_off"))
            app.r.after(1000, tick)
        app.post(lambda: app.r.after(1000, tick))

        def on_sample(path, info):
            meta = {"model": "LoRA: %s" % info.get("name", ""), "stage": "sample", "steps": info.get("steps"),
                    "width": info.get("res"), "height": info.get("res"), "prompt": info.get("trigger", "")}
            app.train_state.update(sample=path, sample_steps=info.get("steps"))
            app.post(app.add_to_gallery, path, meta, True)
            app.post(self.set_preview, path, info.get("steps"))
            app.log(t("tr_log_sample", path=path))

        info = None
        wd = core.RamWatchdog(app.abort, app.hw.ram_total_gb)
        base = kw.get("model_key") or "sd15"
        tries = [(None, None)] + ([(None, core.OOM_RESERVE_GB)] if base != "sd15" else []) + \
            [(r, core.OOM_RESERVE_GB) for r in core.TRAIN_SPECS[base]["fallback"]]
        try:
            info = self._train_loop(fn, kw, tries, wd, prog, on_sample)
        finally:
            live["on"] = False
            app.post(lambda: self.prev_status.config(text=t("v2_prev_done")) if self.alive() else None)
        self._train_done(info, wd)

    def _train_loop(self, fn, kw, tries, wd, prog, on_sample):
        app = self.app
        info = None
        for n_try, (res, reserve) in enumerate(tries):
            try:
                with wd:
                    info = fn(app.paths, app.hw, log_cb=app.log, msg=t, progress_cb=prog, abort_event=app.abort,
                              on_sample=on_sample, resolution=res, reserve_gb=reserve, **kw)
                break
            except core.NothingToTrainError:
                app.log(t("tr_log_nothing"))
                raise JobFail()
            except core.TrainVramError as e:
                key, _need, have = e.args[0]
                app.log(t("v2_base_vram", name=core.IMAGE_MODEL_BY_KEY[key]["name"], need=core.SWAP_MIN_VRAM, have=have))
                raise JobFail()
            except core.AbortedError:
                if wd.triggered:
                    app.log(t("log_ram_guard", free=wd.free_at_trigger))
                    raise core.AbortedError("ram")
                raise
            except Exception as e:
                if n_try + 1 < len(tries) and core.is_oom_error(e):
                    core.free_gpu_memory()
                    nres, nres_reserve = tries[n_try + 1]
                    if nres is None:
                        app.log(t("tr_log_oom_reserve", res=core.TRAIN_SPECS.get(kw.get("model_key") or "sd15",
                                                                                  {}).get("res", 512)))
                    else:
                        app.log(t("tr_log_oom_res", res=nres))
                    continue
                if core.is_oom_error(e):
                    core.free_gpu_memory()
                    app.log(t("tr_log_oom_final"))
                    raise JobFail()
                raise
        return info

    def _train_done(self, info, wd):
        app = self.app
        app.train_state["result"] = {"name": info.get("name", ""), "steps": info.get("steps", 0),
                                     "stopped": info.get("stop_reason") == "stop"}
        if wd.triggered:
            app.log(t("log_ram_guard", free=wd.free_at_trigger))
        app.log(t("tr_log_done", name=info.get("name", ""), steps=info.get("steps", 0), path=info.get("path", "")))
        if info.get("stop_reason") == "stop":
            app.log(t("tr_log_stopped_saved"))

    def _prog(self, done, total, text):
        self.app.progress(done * 100.0 / max(1, total), f"{done}/{total}")
        self.app.post(self.set_progress, done, total, text)

    def _finish(self, st):
        self.app.post(self.refresh_datasets)
        self.app.post(self.update_state)

    def job_import(self, slug, folder, files):
        app = self.app
        app.status("v2_status_scan")
        if folder:
            app.log(t("v2_log_scan", path=folder))
            images, videos = core.scan_media_files(folder, self.v2.get("recursive", True))
        else:
            images, videos = core.split_media_files(files)
        app.log(t("v2_log_found_media", n=len(images), v=len(videos)) if videos else t("v2_log_found", n=len(images)))
        use_videos = False
        n_max = int(self.v2.get("video_frames", 120))
        min_side = self.v2.get("min_side", 256)
        if videos:
            size_gb = sum(_file_size(p) for p in videos) / core.GB
            if app.call_ui(self._ask_videos, len(videos), size_gb, n_max):
                use_videos = self._ensure_cv2()
                if not use_videos:
                    app.log(t("v2_log_videos_nocv2", n=len(videos)))
            else:
                app.log(t("v2_log_videos_skipped", n=len(videos)))
        if not images and not use_videos:
            self._finish(None)
            app.status("status_done")
            return
        added = 0
        try:
            if images:
                app.status("v2_status_import")
                st = core.import_images(self.paths, slug, images, copy=self.v2.get("copy", True), min_side=min_side,
                                        progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_import", a=a, b=b)),
                                        abort_event=app.abort)
                added += st["added"]
                app.log(t("v2_log_import_done", added=st["added"], dup=st["dup"], small=st["small"], bad=st["bad"],
                          mb=st["bytes"] / core.MB))
            if use_videos:
                app.status("v2_status_video")
                for i, vp in enumerate(videos):
                    name = os.path.basename(vp)
                    app.log(t("v2_log_video_start", name=name, i=i + 1, n=len(videos), k=n_max))
                    try:
                        vs = core.extract_video_frames(
                            self.paths, slug, vp, max_frames=n_max, min_side=min_side, abort_event=app.abort,
                            progress_cb=lambda a, b, i=i: self._prog(a, b, t("v2_prog_video", i=i + 1, n=len(videos),
                                                                              p=int(a * 100 / max(1, b)))))
                    except core.AbortedError:
                        raise
                    except Exception as e:
                        app._write_file_log(traceback.format_exc())
                        app.log(t("v2_log_video_fail", name=name, err=friendly_error(e)))
                        continue
                    if not vs["added"] and vs["small"]:
                        app.log(t("v2_log_video_small", name=name, px=min_side))
                        continue
                    if not vs["added"] and vs["bad"]:
                        app.log(t("v2_log_video_bad", name=name))
                        continue
                    added += vs["added"]
                    app.log(t("v2_log_video_done", name=name, added=vs["added"], similar=vs["similar"] + vs["dup"],
                              unusable=vs["unusable"], mb=vs["bytes"] / core.MB, min=vs["seconds"] / 60.0))
        finally:
            self._finish(None)
        app.post(self.set_progress, 1, 1, t("v2_log_import_total", added=added))
        if added:
            data = core.load_dataset(self.paths, slug)
            app.log(t("v2_log_import_total", added=added) + "  " +
                    t("v2_log_named", base=core.dataset_file_base(data, slug)))
            self._collage_check(slug, can_cancel=False)
            if self.v2.get("auto_caption", True):
                app.after_job = lambda: self._auto_caption(slug)
        app.status("status_done")

    def _ask_videos(self, n, size_gb, k):
        parent = self.w if self.alive() else self.app.r
        return messagebox.askyesno(APP_NAME, t("v2_videos_q", n=n, gb=size_gb, k=k), parent=parent)

    def _ask_collage(self, previews, n_total, n_new, can_cancel):
        parent = self.w if self.alive() else self.app.r
        from PIL import ImageTk
        f = self.f
        dlg = tk.Toplevel(parent)
        dlg.title(APP_NAME)
        dlg.configure(bg=CARD_BG)
        dlg.transient(parent.winfo_toplevel())
        result = {"v": None}
        tk.Label(dlg, text=t("v2_collage_q2", n=n_total, new=n_new), bg=CARD_BG, fg=TXT, font=f.n10, justify="left",
                 wraplength=1060, anchor="w").pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(dlg, text=t("v2_collage_help"), bg=CARD_BG, fg=BLUE, font=f.b9, justify="left",
                 wraplength=1060, anchor="w").pack(fill="x", padx=14, pady=(0, 6))
        tiles = []
        for e in previews:
            name, th, k, boxes, sc, fpath, full = (list(e) + [None] * 7)[:7]
            boxes = list(boxes or [])
            tiles.append({"name": name, "th": th, "boxes": boxes, "auto": list(boxes), "s": sc or 1.0,
                          "file": fpath, "path": full, "mode": "split" if boxes else "out", "drop": set()})
        shown = [x for x in tiles if x["th"] is not None]
        rest = [x for x in tiles if x["th"] is None]
        COLS = 5
        outer = tk.Frame(dlg, bg=CARD_BG)
        outer.pack(fill="both", expand=True, padx=14)
        rows = (len(shown) + COLS - 1) // COLS
        view_h = min(2, max(1, rows)) * 300
        cv = tk.Canvas(outer, bg=CARD_BG, highlightthickness=0, height=view_h, width=COLS * 214)
        sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        if rows > 2:
            sb.pack(side="right", fill="y")
        inner = tk.Frame(cv, bg=CARD_BG)
        cv.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))

        def wheel(ev):
            d = -1 if (getattr(ev, "num", 0) == 4 or getattr(ev, "delta", 0) > 0) else 1
            cv.yview_scroll(d * 2, "units")
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            dlg.bind_all(seq, wheel)
        dlg._imgs = []
        lbl_sum = tk.Label(dlg, bg=CARD_BG, fg=GREEN, font=f.b10, anchor="w")
        btn_apply = {}

        def mode_text(x):
            if x["mode"] == "split":
                kept = len(x["boxes"]) - len(x["drop"])
                return t("v2_collage_mode_split", k=kept, n=len(x["boxes"])) if kept else t("v2_collage_mode_out")
            return t("v2_collage_mode_whole") if x["mode"] == "whole" else t("v2_collage_mode_out")

        def totals():
            new = whole = out = 0
            for x in tiles:
                kept = len(x["boxes"]) - len(x["drop"])
                if x["mode"] == "split" and kept:
                    new += kept
                elif x["mode"] == "whole":
                    whole += 1
                else:
                    out += 1
            return new, whole, out

        def refresh_sum():
            new, whole, out = totals()
            lbl_sum.config(text=t("v2_collage_sum", new=new, whole=whole, out=out))
            if btn_apply:
                btn_apply["b"].config(text=t("v2_collage_apply", new=new))

        def draw(x):
            c = x["cv"]
            c.delete("ov")
            W, H = x["th"].size
            sc = x["s"]
            if x["mode"] == "out":
                c.create_rectangle(0, 0, W, H, fill="#000000", stipple="gray50", outline="", tags="ov")
                c.create_text(W / 2, H / 2, text="✕", fill="#ff5555", font=f.b18, tags="ov")
            elif x["mode"] == "whole":
                c.create_rectangle(1, 1, W - 2, H - 2, outline=GREEN, width=3, tags="ov")
            else:
                for i, (x0, y0, x1, y1) in enumerate(x["boxes"]):
                    r = (x0 * sc, y0 * sc, x1 * sc - 1, y1 * sc - 1)
                    if i in x["drop"]:
                        c.create_rectangle(*r, fill="#000000", stipple="gray50", outline="#969BA2", width=1,
                                           tags="ov")
                        c.create_text((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, text="✕", fill="#C6C9CD",
                                      font=f.b12, tags="ov")
                    else:
                        c.create_rectangle(*r, outline="#ff3c3c", width=2, tags="ov")
            x["btn"].config(text=mode_text(x), bg={"split": GREEN, "whole": BLUE}.get(x["mode"], ORANGE)
                            if not (x["mode"] == "split" and len(x["drop"]) == len(x["boxes"])) else ORANGE)
            refresh_sum()

        def click(x, ev):
            if x["mode"] != "split":
                if not x["boxes"]:
                    return
                x["mode"] = "split"
            else:
                sc = x["s"]
                hit = [i for i, (x0, y0, x1, y1) in enumerate(x["boxes"])
                       if x0 * sc <= ev.x <= x1 * sc and y0 * sc <= ev.y <= y1 * sc]
                if not hit:
                    return
                i = min(hit, key=lambda j: (x["boxes"][j][2] - x["boxes"][j][0]) * (x["boxes"][j][3] - x["boxes"][j][1]))
                x["drop"] ^= {i}
            draw(x)

        def preset(x, rc):
            if rc is None:
                x["boxes"] = list(x["auto"])
            else:
                try:
                    from PIL import Image
                    with Image.open(x["path"]) as im:
                        x["boxes"] = core.collage_grid_boxes(im, rc[0], rc[1],
                                                             min_side=int(self.v2.get("min_side", 256) or 0))
                except Exception:
                    return
            x["drop"] = set()
            x["mode"] = "split" if x["boxes"] else "out"
            draw(x)

        def cycle(x):
            order = ["split", "whole", "out"] if x["boxes"] else ["whole", "out"]
            x["mode"] = order[(order.index(x["mode"]) + 1) % len(order)] if x["mode"] in order else order[0]
            if x["mode"] == "split" and len(x["drop"]) == len(x["boxes"]):
                x["drop"] = set()
            draw(x)

        for i, x in enumerate(shown):
            cell = tk.Frame(inner, bg=CARD_BG)
            cell.grid(row=i // COLS, column=i % COLS, padx=5, pady=5, sticky="n")
            ph = ImageTk.PhotoImage(x["th"])
            dlg._imgs.append(ph)
            c = tk.Canvas(cell, width=x["th"].width, height=x["th"].height, bg=CANVAS_BG, highlightthickness=0,
                          cursor="hand2")
            c.create_image(0, 0, image=ph, anchor="nw")
            c.pack()
            c.bind("<Button-1>", lambda ev, x=x: click(x, ev))
            x["cv"] = c
            nm = x["name"] or ""
            tk.Label(cell, text=(nm if len(nm) <= 28 else nm[:26] + "…"), bg=CARD_BG, fg=LBL, font=f.n9).pack()
            x["btn"] = tk.Button(cell, bg=GREEN, fg="#000000", font=f.b9, relief="flat", cursor="hand2",
                                 command=lambda x=x: cycle(x))
            x["btn"].pack(fill="x", pady=(2, 0))
            if x["path"]:
                pr = tk.Frame(cell, bg=CARD_BG)
                pr.pack(fill="x", pady=(2, 0))
                for txt, rc in (("┃ 2", (1, 2)), ("━ 2", (2, 1)), ("╋ 4", (2, 2)), ("━ 3", (3, 1)), ("↺", None)):
                    if rc is None and not x["auto"]:
                        continue
                    tk.Button(pr, text=txt, bg=BTN, fg=TXT, font=f.n9, relief="flat", cursor="hand2", padx=2,
                              command=lambda x=x, rc=rc: preset(x, rc)).pack(side="left", fill="x", expand=True,
                                                                          padx=(0, 2))
        if rest:
            rf = tk.Frame(dlg, bg=CARD_BG)
            rf.pack(fill="x", padx=14, pady=(4, 0))
            tk.Label(rf, text=t("v2_collage_rest", n=len(rest)), bg=CARD_BG, fg=LBL, font=f.n9).pack(side="left")
            rest_mode = {"v": "split"}

            def cycle_rest():
                order = ["split", "whole", "out"]
                rest_mode["v"] = order[(order.index(rest_mode["v"]) + 1) % 3]
                for x in rest:
                    x["mode"] = rest_mode["v"] if (x["boxes"] or rest_mode["v"] != "split") else "out"
                b_rest.config(text={"split": t("v2_collage_mode_split", k="✓", n="✓").split("·")[0].strip(),
                                    "whole": t("v2_collage_mode_whole"),
                                    "out": t("v2_collage_mode_out")}[rest_mode["v"]])
                refresh_sum()
            b_rest = tk.Button(rf, text=t("v2_collage_mode_split", k="✓", n="✓").split("·")[0].strip(), bg=BTN, fg=TXT,
                               font=f.b9, relief="flat", cursor="hand2", command=cycle_rest)
            b_rest.pack(side="left", padx=8)
        lbl_sum.pack(fill="x", padx=14, pady=(8, 0))
        btns = tk.Frame(dlg, bg=CARD_BG)
        btns.pack(fill="x", padx=14, pady=10)

        def choose(v):
            result["v"] = v
            dlg.destroy()

        def apply():
            out = {"split": {}, "keep": [], "exclude": []}
            for x in tiles:
                if not x["file"]:
                    continue
                if x["mode"] == "split" and x["boxes"]:
                    out["split"][x["file"]] = [b for i, b in enumerate(x["boxes"]) if i not in x["drop"]]
                elif x["mode"] == "whole":
                    out["keep"].append(x["file"])
                else:
                    out["exclude"].append(x["file"])
            choose(out)

        b_split = tk.Button(btns, text=t("v2_collage_apply", new=n_new), bg=GREEN, fg="#000000", font=f.b11,
                            activebackground="#33ff99", activeforeground="#000000", relief="flat", cursor="hand2",
                            command=apply)
        b_split.pack(side="left", fill="x", expand=True, ipady=5)
        btn_apply["b"] = b_split
        tk.Button(btns, text=t("v2_collage_btn_out"), bg=ORANGE, fg="white", font=f.b10, relief="flat", cursor="hand2",
                  command=lambda: choose("exclude")).pack(side="left", padx=(8, 0), ipady=5, ipadx=10)
        tk.Button(btns, text=t("v2_collage_btn_keep"), bg=BTN, fg=TXT, font=f.b10, relief="flat", cursor="hand2",
                  command=lambda: choose("keep")).pack(side="left", padx=(8, 0), ipady=5, ipadx=10)
        if can_cancel:
            tk.Button(btns, text=t("v2_collage_btn_cancel"), bg=RED, fg="white", font=f.b10, relief="flat",
                      cursor="hand2", command=lambda: choose(None)).pack(side="left", padx=(8, 0), ipady=5, ipadx=10)
        tk.Label(dlg, text=t("v2_collage_note"), bg=CARD_BG, fg="#A5A9AE", font=f.n9, justify="left", wraplength=1060,
                 anchor="w").pack(fill="x", padx=14, pady=(0, 12))
        for x in shown:
            draw(x)
        refresh_sum()

        def close():
            for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                try:
                    dlg.unbind_all(seq)
                except Exception:
                    pass
            dlg.destroy()
        dlg.protocol("WM_DELETE_WINDOW", close)
        dlg.bind("<Destroy>", lambda e: e.widget is dlg and [dlg.unbind_all(q) for q in
                                                              ("<MouseWheel>", "<Button-4>", "<Button-5>")])
        dlg.update_idletasks()
        try:
            x = parent.winfo_rootx() + max(0, (parent.winfo_width() - dlg.winfo_width()) // 2)
            y = parent.winfo_rooty() + max(0, (parent.winfo_height() - dlg.winfo_height()) // 4)
            dlg.geometry(f"+{x}+{max(0, y)}")
        except Exception:
            pass
        dlg.grab_set()
        dlg.focus_set()
        b_split.focus_set()
        parent.wait_window(dlg)
        return result["v"]

    def _collage_check(self, slug, can_cancel):
        app = self.app
        app.status("v2_status_collage")
        try:
            found = core.find_collage_items(self.paths, slug, abort_event=app.abort,
                                            progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_collage", a=a, b=b)))
        finally:
            self._finish(None)
        if not found:
            return "ok"
        files = [it.get("file") for it in found]
        previews, n_new = [], 0
        min_side = max(64, int(self.v2.get("min_side", 256) or 0))
        for k, it in enumerate(found):
            if app.abort.is_set():
                raise core.AbortedError("user")
            p = core.dataset_item_path(self.paths, slug, it)
            name = os.path.basename(it.get("file") or "")
            try:
                if k < 120:
                    th, bx, sc = core.collage_preview_data(p, max_side=200, min_side=min_side)
                else:
                    from PIL import Image
                    with Image.open(p) as im:
                        bx, th, sc = core.collage_boxes(im.convert("RGB"), min_side), None, 1.0
            except Exception:
                th, bx, sc = None, [], 1.0
            previews.append((name, th, len(bx), bx, sc, it.get("file"), p))
            n_new += len(bx)
            if k % 5 == 0:
                self._prog(k + 1, len(found), t("v2_prog_collage", a=k + 1, b=len(found)))
        self._finish(None)
        ans = app.call_ui(self._ask_collage, previews, len(files), n_new, can_cancel)
        if ans is None:
            if can_cancel:
                app.log(t("v2_log_collage_cancel"))
                return "cancel"
            app.log(t("v2_log_collage_later", n=len(files)))
            self._finish(None)
            return "ok"
        if ans == "split":
            ans = {"split": {fp: None for fp in files}, "keep": [], "exclude": []}
        elif ans == "exclude":
            ans = {"split": {}, "keep": [], "exclude": list(files)}
        elif ans == "keep":
            ans = {"split": {}, "keep": list(files), "exclude": []}
        result = "ok"
        to_split = ans.get("split") or {}
        if to_split:
            app.status("v2_status_collage_split")
            chosen = {fp: b for fp, b in to_split.items() if b is not None}
            n_drop = sum(len(pv[3]) - len(chosen[pv[5]]) for pv in previews if pv[5] in chosen)
            st = core.split_collage_items(self.paths, slug, list(to_split), min_side=self.v2.get("min_side", 256),
                                          abort_event=app.abort, boxes=chosen,
                                          progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_collage", a=a, b=b)))
            app.log(t("v2_log_collage_split", n=st["split"], new=st["new"],
                      folder=os.path.join(core._ds_dir(self.paths, slug), core.EXCLUDED_DIR)))
            if n_drop:
                app.log(t("v2_log_collage_dropped", n=n_drop))
            if st["failed"]:
                core.exclude_dataset_items(self.paths, slug, st["failed"])
                app.log(t("v2_log_collage_split_failed", n=len(st["failed"])))
            result = "split" if st["new"] else "ok"
        if ans.get("exclude"):
            n = core.exclude_dataset_items(self.paths, slug, ans["exclude"])
            app.log(t("v2_log_collage_out", n=n, folder=os.path.join(core._ds_dir(self.paths, slug), core.EXCLUDED_DIR)))
        if ans.get("keep"):
            core.keep_dataset_items(self.paths, slug, ans["keep"])
            app.log(t("v2_log_collage_kept", n=len(ans["keep"])))
        self._finish(None)
        return result

    def _ensure_cv2(self):
        app = self.app
        if core.cv2_installed(self.paths):
            try:
                importlib.invalidate_caches()
                importlib.import_module("cv2")
                return True
            except Exception:
                pass
        plan = app.call_ui(lambda: app._plan(cv2=True))
        if not plan or not plan.get("cv2"):
            return bool(plan is not None and core.cv2_installed(self.paths))
        app.status("status_install")
        core.install_cv2(self.paths, app.log, t, app.bytes_progress, app.abort)
        importlib.invalidate_caches()
        try:
            importlib.import_module("cv2")
            return True
        except Exception as e:
            app._write_file_log(traceback.format_exc())
            app.log(t("v2_log_video_fail", name="OpenCV", err=friendly_error(e)))
            return False

    def _auto_caption(self, slug):
        if not self.alive() or self.app.running() or self.v_ds.get() != slug:
            return
        data = core.load_dataset(self.paths, slug)
        if not data or all(it.get("caption") for it in data["items"]):
            return
        if not core.engine_status(self.paths):
            self.app.log(t("v2_log_caption_later"))
            return
        self.app.log(t("v2_log_caption_auto"))
        self.on_caption(after_import=True)

    def job_download(self, slug, urls):
        self.app.status("v2_status_web")
        self.app.log(t("v2_log_web_start", n=len(urls)))
        try:
            st = core.download_images(self.paths, slug, urls, offline=self.v2.get("offline", True),
                                      min_side=self.v2.get("min_side", 256),
                                      progress_cb=lambda a, b: self._prog(a, b, t("v2_prog_web", a=a, b=b)),
                                      abort_event=self.app.abort, log_cb=self.app.log)
        except core.OfflineError:
            self.app.log(t("v2_web_off_offline"))
            raise JobFail()
        finally:
            self._finish(None)
        msg = t("v2_log_web_done", added=st["added"], dup=st["dup"], small=st["small"], bad=st["bad"],
                failed=st["failed"], mb=st["bytes"] / core.MB)
        self.app.log(msg)
        if st["stopped"]:
            self.app.log(t("v2_log_web_stopped"))
        self.app.post(self.set_progress, 1, 1, msg)
        self.app.status("status_done")


MODEL_TABS = ("engine", "img", "llm", "vlm", "up", "edit", "fix", "vid")


def model_tab(key):
    pre = key.split(":", 1)[0]
    if key == "engine":
        return "engine"
    if pre == "llm":
        return "vlm" if core.looks_like_vlm(key[4:]) else "llm"
    return {"img": "img", "up": "up", "aiup": "up", "edit": "edit", "vid": "vid"}.get(pre, "fix")


def split_manage_label(label):
    parts = [x.strip() for x in str(label).split(" | ")]
    head = parts[0]
    status = head[:1] if head[:1] in ("✔", "⬇", "⚠") else ""
    name = re.sub(r"^[✔⬇⚠]\s*", "", head)
    name = re.sub(r"^\[[^\]]*\]\s*", "", name)
    rest = (parts[1:] + ["", "", "", ""])[:4]
    return [status, name] + rest


class ModelPanel:
    COLS = ("st", "name", "size", "lic", "fit", "desc")

    def __init__(self, app):
        self.app = app
        f = app.f
        w = self.w = app.tool_page()
        w.configure(bg=BG)
        if not isinstance(w, ToolPage):
            w.geometry("1280x620")
            w.minsize(820, 420)
        self.lbl_title = tk.Label(w, bg=BG, fg=BLUE, font=f.b12)
        self.lbl_title.pack(pady=(10, 0))
        self.lbl_hint = tk.Label(w, bg=BG, fg=LBL, font=f.n9, wraplength=1100, justify="center")
        self.lbl_hint.pack(pady=(2, 6))
        self.nb = ttk.Notebook(w)
        self.nb.pack(fill="both", expand=True, padx=12)
        self.frames, self.trees = {}, {}
        widths = {"st": 34, "name": 250, "size": 85, "lic": 130, "fit": 165, "desc": 420}
        for tab in MODEL_TABS:
            fr = tk.Frame(self.nb, bg=BG)
            tree = ttk.Treeview(fr, columns=self.COLS, show="headings", selectmode="browse")
            for c in self.COLS:
                tree.column(c, width=widths[c], anchor="center" if c == "st" else "w",
                            stretch=c in ("name", "desc"))
            tree.tag_configure("on", foreground=GREEN)
            sb = ttk.Scrollbar(fr, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=sb.set)
            tree.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            tree.bind("<Double-1>", lambda e: self.download())
            tree.bind("<<TreeviewSelect>>", lambda e: self._sync_buttons())
            self.nb.add(fr, text=tab)
            self.frames[tab], self.trees[tab] = fr, tree
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._sync_buttons())
        bar = tk.Frame(w, bg=BG)
        bar.pack(fill="x", padx=12, pady=(6, 2))
        self.pg = ttk.Progressbar(bar, mode="determinate", maximum=100)
        self.pg.pack(side="left", fill="x", expand=True)
        self.lbl_prog = tk.Label(bar, bg=BG, fg=LBL, font=f.n9, width=26, anchor="e")
        self.lbl_prog.pack(side="left", padx=(8, 0))
        tk.Label(w, textvariable=app.v_status, bg=BG, fg=BLUE, font=f.b9).pack(fill="x", padx=12)
        btns = tk.Frame(w, bg=BG)
        btns.pack(fill="x", padx=12, pady=(4, 10))
        self.b_dl = ttk.Button(btns, command=self.download)
        self.b_dl.pack(side="left")
        self.b_del = ttk.Button(btns, command=self.delete)
        self.b_del.pack(side="left", padx=6)
        self.b_stop = ttk.Button(btns, command=self.stop)
        self.b_stop.pack(side="left")
        self.b_close = ttk.Button(btns, command=self.close)
        self.b_close.pack(side="right")
        self.b_dir = ttk.Button(btns, command=app.on_data_dir)
        self.b_dir.pack(side="right", padx=6)
        self.b_ref = ttk.Button(btns, command=self.reload)
        self.b_ref.pack(side="right")
        ttk.Button(btns, text="ComfyUI", command=app.open_comfy).pack(side="left", padx=4)
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.retext()
        self.refresh()

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except Exception:
            return False

    def close(self):
        self.app.model_panel = None
        try:
            self.w.destroy()
        except Exception:
            pass

    def retext(self):
        self.w.title(t("mp_title"))
        self.lbl_title.config(text=t("mp_title"))
        self.lbl_hint.config(text=t("mp_hint"))
        for c in self.COLS:
            for tree in self.trees.values():
                tree.heading(c, text=t("mp_col_" + c))
        self.b_dl.config(text=t("btn_download"))
        self.b_del.config(text=t("btn_delete"))
        self.b_stop.config(text=t("mp_stop"))
        self.b_close.config(text=t("mp_close"))
        self.b_dir.config(text=t("btn_data_dir"))
        self.b_ref.config(text=t("mp_refresh"))
        if hasattr(self, "counts"):
            self._tab_titles()

    def items(self):
        app = self.app
        out = list(app._manage_items())
        known = {k for k, _ in out}
        for name in app._host_names():
            key = "llm:" + name
            if key in known or any(core.model_in_list(k[4:], [name]) for k in known if k.startswith("llm:")):
                continue
            kind = t("kind_vlm") if core.looks_like_vlm(name) else t("kind_llm")
            out.append((key, f"✔ [{kind}] {name} | — | — | — | {t('mp_other_ollama')}"))
        return out

    def refresh(self):
        keep = self.selected()
        self.counts = {tab: [0, 0] for tab in MODEL_TABS}
        for tree in self.trees.values():
            tree.delete(*tree.get_children())
        for key, label in self.items():
            tab = model_tab(key)
            vals = split_manage_label(label)
            on = vals[0] == "✔"
            self.trees[tab].insert("", "end", iid=key, values=vals, tags=("on",) if on else ())
            self.counts[tab][1] += 1
            self.counts[tab][0] += 1 if on else 0
        self._tab_titles()
        if keep:
            tree = self.trees[model_tab(keep)]
            if tree.exists(keep):
                tree.selection_set(keep)
                tree.see(keep)
        self._sync_buttons()

    def _tab_titles(self):
        for tab in MODEL_TABS:
            have, total = self.counts.get(tab, (0, 0))
            self.nb.tab(self.frames[tab], text=f"{t('mp_tab_' + tab)}  {have}/{total}",
                        state="normal" if total else "hidden")

    def reload(self):
        if self.app.v_llm_host.get() == "local":
            try:
                self.app._refresh_local_models()
            except Exception:
                pass
        self.refresh()

    def show_tab(self, tab):
        if tab in self.frames and self.counts.get(tab, (0, 0))[1]:
            self.nb.select(self.frames[tab])

    def current_tree(self):
        try:
            cur = self.nb.select()
        except Exception:
            return None
        for tab, fr in self.frames.items():
            if str(fr) == str(cur):
                return self.trees[tab]
        return None

    def selected(self):
        tree = self.current_tree()
        sel = tree.selection() if tree is not None else ()
        return sel[0] if sel else None

    def _sync_buttons(self):
        key = self.selected()
        busy = self.app.running()
        st = self.trees[model_tab(key)].set(key, "st") if key else ""
        self.b_dl.state(["!disabled"] if key and not key.startswith("vid:local_") and not busy and st != "✔" else ["disabled"])
        self.b_del.state(["!disabled"] if key and not key.startswith("vid:local_") and not busy and st == "✔" else ["disabled"])
        self.b_stop.state(["!disabled"] if busy else ["disabled"])

    def set_progress(self, pct, counter=None):
        if pct is None:
            if str(self.pg["mode"]) != "indeterminate":
                self.pg.config(mode="indeterminate")
                self.pg.start(12)
        else:
            if str(self.pg["mode"]) != "determinate":
                self.pg.stop()
                self.pg.config(mode="determinate")
            self.pg["value"] = pct
        if counter is not None:
            self.lbl_prog.config(text=counter)
        self._sync_buttons()

    def stop(self):
        if self.app.running() and not self.app.abort.is_set():
            self.app.abort.set()
            self.app.status("v2_status_stopping")

    def download(self):
        key = self.selected()
        if not key or key.startswith("vid:local_") or self.app.running():
            return
        self.app.v_manage.set(key)
        self.app.on_download()
        self._sync_buttons()

    def delete(self):
        key = self.selected()
        if not key or key.startswith("vid:local_") or self.app.running():
            return
        self.app.v_manage.set(key)
        self.app.on_delete()
        self._sync_buttons()


class LoraPickerWindow:
    FILTERS = ("compatible", "all", "own", "external", "cards")
    MAX_SEL = 6

    def __init__(self, app):
        self.app = app
        self.paths = app.paths
        f = self.f = app.f
        w = self.w = app.tool_page()
        w.title(t("lp_title"))
        w.configure(bg=BG)
        if not isinstance(w, ToolPage):
            w.transient(app.r)
        self.sel = [dict(x) for x in app.st.get("loras", [])]
        self.items = []
        self.v_search = tk.StringVar()
        self.v_filter = tk.StringVar(value="compatible")
        self.weight_vars = {}

        self.lbl_model = tk.Label(w, bg=BG, fg=LBL, font=f.n9)
        self.lbl_model.pack()
        top = tk.Frame(w, bg=BG)
        top.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(top, text=t("v2_search_lbl"), bg=BG, fg=TXT, font=f.b9).pack(side="left")
        ent = tk.Entry(top, textvariable=self.v_search, bg=FRM, fg=TXT, insertbackground=TXT, font=f.n10, relief="flat")
        ent.pack(side="left", fill="x", expand=True, padx=(6, 10))
        self.kc_filter = KeyCombo(top, self.v_filter, lambda: [(k, t("lp_f_" + k)) for k in self.FILTERS], width=22)
        self.kc_filter.cb.pack(side="left")
        ttk.Button(top, text="🔄", width=3, command=self.reload).pack(side="left", padx=(6, 0))
        split=tk.Frame(w,bg=BG)
        split.pack(fill="both",expand=True,padx=12)
        pane=tk.Frame(split,bg=CARD_BG,width=256,height=448)
        pane.pack(side="right",fill="y",padx=(10,0))
        pane.pack_propagate(False)
        mid=tk.Frame(split,bg=BG,width=360,height=302)
        mid.pack(side="left",fill="both",expand=True)
        mid.pack_propagate(False)
        cols=("name","kind","base","size","info")
        self.tree=ttk.Treeview(mid,columns=cols,show="headings",height=9,selectmode="browse")
        self.sample_modes={"tr":("Otomatik","Kadın","Erkek","Mekân"),"de":("Auto","Frau","Mann","Ort"),"ko":("자동","여성","남성","장소")}.get(T.code,("Auto","Woman","Man","Place"))
        labels={"tr":("İstem","Yeniden üret","Otomatik istem"),"de":("Prompt","Neu generieren","Automatisch"),"ko":("프롬프트","다시 생성","자동")}.get(T.code,("Prompt","Regenerate","Auto prompt"))
        self.redraw=tk.Button(pane,text="↻  "+labels[1],bg=ORANGE,fg="white",relief="flat",font=f.b10,command=lambda:self._preview(True),state="disabled")
        self.redraw.pack(side="bottom",fill="x",padx=12,pady=(0,10),ipady=5)
        self.sample_text=tk.Text(pane,width=10,height=4,wrap="word",bg=BG,fg=TXT,insertbackground=TXT,font=f.n9,padx=7,pady=5,relief="flat")
        self.sample_text.pack(side="bottom",fill="x",padx=12,pady=(0,8))
        caption=tk.Frame(pane,bg=CARD_BG)
        caption.pack(side="bottom",fill="x",padx=12,pady=4)
        tk.Label(caption,text=labels[0],bg=CARD_BG,fg=BLUE,font=f.b9).pack(side="left")
        self.auto_text=""
        ttk.Button(caption,text=labels[2],command=lambda:self._fill_prompt(self.auto_text)).pack(side="right")
        self.mode=ttk.Combobox(pane,state="readonly",values=self.sample_modes,width=16)
        self.mode.current(0)
        self.mode.pack(side="bottom",fill="x",padx=12,pady=(0,10))
        self.mode.bind("<<ComboboxSelected>>",lambda e:self._on_select(True))
        self.modes={}
        self.preview=tk.Label(pane,bg=CARD_BG,fg=LBL,font=f.b10,compound="top",cursor="hand2",justify="center")
        self.preview.pack(fill="both",expand=True,padx=10,pady=10)
        self.preview.bind("<Button-1>",lambda e:self._preview(True))
        self._preview_task=None
        self._sample_image=None
        self._sample_side=0
        self._selection_version=0
        def resize(e):
            pane.configure(width=min(560,max(238,int(e.width*.34))))
        split.bind("<Configure>",resize)
        self.preview.bind("<Configure>",lambda e:self._fit_sample())
        self.tree.bind("<<TreeviewSelect>>",lambda e:self._on_select())
        widths = {"name": 200, "kind": 165, "base": 85, "size": 70, "info": 310}
        for c in cols:
            self.tree.heading(c, text=t("lp_col_" + c))
            self.tree.column(c, width=widths[c], anchor="w", stretch=(c in ("name", "info")))
        self.tree.tag_configure("sel", foreground=GREEN)
        self.tree.tag_configure("bad", foreground="#969BA2")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        horizontal = ttk.Scrollbar(mid,orient="horizontal",command=self.tree.xview)
        self.tree.configure(xscrollcommand=horizontal.set)
        horizontal.pack(side="bottom",fill="x")
        sb.pack(side="right",fill="y")
        self.tree.pack(side="left",fill="both",expand=True)
        self.tree.bind("<Double-1>",lambda e:self.toggle())
        self.tree.bind("<Return>", lambda e: self.toggle())
        btns = tk.Frame(w, bg=BG)
        btns.pack(fill="x", padx=12, pady=6)
        ttk.Button(btns, text=t("lp_toggle"), command=self.toggle).pack(side="left")
        self.b_del = ttk.Button(btns, text=t("lp_delete"), command=self.on_delete)
        self.b_del.pack(side="left", padx=6)
        ttk.Button(btns, text=t("lp_open_addons"), command=lambda: self._open(core.addons_dir(self.paths))).pack(side="right")
        ttk.Button(btns, text=t("lp_open_own"), command=lambda: self._open(core.own_lora_dir(self.paths))).pack(
            side="right", padx=6)
        self.sel_fr = ttk.LabelFrame(w, text=t("lp_selected"))
        self.sel_fr.pack(fill="x", padx=12, pady=(2, 4))
        self.lbl_note = tk.Label(w, bg=BG, fg="#A5A9AE", font=f.n9, anchor="w", justify="left", wraplength=820)
        self.lbl_note.pack(fill="x", padx=14)
        self.lbl_note.configure(wraplength=680)
        bot = tk.Frame(w, bg=BG)
        bot.pack(fill="x", padx=12, pady=10)
        ttk.Button(bot, text=t("lp_clear"), command=self.clear).pack(side="left")
        tk.Button(bot, text=t("lp_ok"), bg=ORANGE, fg="white", font=f.b10, relief="flat", cursor="hand2",
                  activebackground="#16836C", command=self.ok).pack(side="right", ipadx=18, ipady=2)
        for v in (self.v_search, self.v_filter):
            v.trace_add("write", lambda *a: self.populate())
        w.protocol("WM_DELETE_WINDOW", self.ok)
        self.reload()
        fit_minsize(w)
        ent.focus_set()

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except Exception:
            return False

    def _open(self, d):
        os.makedirs(d, exist_ok=True)
        self.app.open_path(d)

    def reload(self):
        self.items = self.app.lora_items()
        self.populate()

    def _item(self, lid):
        return next((i for i in self.items if i["id"] == lid), None)

    def populate(self):
        if not self.alive():
            return
        m = self.app.model()
        self.lbl_model.config(text=t("lp_model", model=m["name"]))
        q = self.v_search.get().strip().lower()
        flt = self.v_filter.get()
        sel_ids = {s["id"] for s in self.sel}
        previous=self._picked()
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for it in self.items:
            comp = core.lora_compat(it["base"], core.model_family(m))
            if flt == "compatible" and comp == "no":
                continue
            if flt == "own" and not (it["origin"] == "own" and it["kind"] == "lora"):
                continue
            if flt == "external" and it["origin"] != "external":
                continue
            if flt == "cards" and it["kind"] != "card":
                continue
            learn = it.get("learn") or ""
            short = t("learn_short_" + learn) if learn in core.LEARN_KINDS else ""
            hay = " ".join(str(it.get(k, "")) for k in ("name", "tag", "trigger", "style", "id")).lower() + " " + \
                short.lower()
            if q and q not in hay:
                continue
            if it["kind"] == "card":
                kind, size, info = "📝 " + t("lp_card_kind", kind=short), "—", it.get("style", "")
            else:
                if it.get("type") == "preference":
                    kind = t("lp_own_pref")
                elif it["origin"] == "own" and short:
                    kind = core.learn_icon(learn) + " " + t("lp_own_kind", kind=short)
                elif it["origin"] == "network":
                    kind = t("lp_network")
                else:
                    kind = t("lp_own") if it["origin"] == "own" else t("lp_external")
                size = f"{it['size_mb']:.0f} MB" if it["size_mb"] >= 1 else f"{it['size_mb'] * 1024:.0f} KB"
                info = it.get("trigger") or it.get("tag") or ""
            base = core.BASE_LABELS.get(it["base"], "?") + (" ⚠" if comp == "no" else " ?" if comp == "maybe" else "")
            tags = ("sel",) if it["id"] in sel_ids else (("bad",) if comp == "no" else ())
            name = ("✔ " if it["id"] in sel_ids else "") + it["name"]
            self.tree.insert("", "end", iid=it["id"], values=(name, kind, base, size, info[:120]), tags=tags)
            shown += 1
        own = sum(1 for i in self.items if i["origin"] == "own")
        note = t("lp_note", own=own, ext=len(self.items) - own, shown=shown)
        hidden = sum(1 for i in self.items if core.lora_compat(i["base"], core.model_family(m)) == "no")
        if flt == "compatible" and hidden:
            note += "  " + t("lp_hidden", n=hidden)
        if not core.peft_installed(self.paths):
            note += "\n" + t("lp_note_peft", size=core.PEFT_SIZE)
        self.lbl_note.config(text=note)
        if previous and self.tree.exists(previous):
            self.tree.focus(previous)
            self.tree.selection_set(previous)
        self._on_select()
        self.render_selected()

    def _picked(self):
        selected=self.tree.selection()
        return selected[0] if selected else ""

    def _fit_sample(self):
        from PIL import Image, ImageTk
        w,h=self.preview.winfo_width(),self.preview.winfo_height()
        if w<10 or h<10:
            return
        if str(self.preview.cget("wraplength"))!=str(w-8):
            self.preview.configure(wraplength=w-8)
        side=min(512,w-8,h-72)
        if self._sample_image is not None and side>0 and side!=self._sample_side:
            self._sample_side=side
            self._thumb=ImageTk.PhotoImage(self._sample_image.resize((side,side),Image.Resampling.LANCZOS),master=self.w)
            self.preview.config(image=self._thumb)

    @staticmethod
    def sample_prompt(it,mode=0):
        info=" ".join(str(it.get(k) or "") for k in ("preview_hints","tag","trigger","gender","name")).lower()
        words=set(re.findall(r"[^\W_]+",info))
        kind=it.get("learn") or it.get("type")
        if kind not in core.LEARN_KINDS:
            if words.intersection(("anatomy","anatomi","body","pose")):
                kind="anatomy"
            elif words.intersection(("place","landscape","environment","mekan","mekân","çevre","scenery")):
                kind="place"
            elif words.intersection(("style","painting","watercolor","illustration","stil")):
                kind="style"
            elif words.intersection(("face","portrait","yüz","woman","man","female","male")):
                kind="face"
            else:
                kind="subject"
        terms=core.preview_terms(info,"place" if mode==3 else kind)
        def compose(text,negative=""):
            return (text+(", "+terms if terms else ""),negative)
        if mode==3 or (not mode and kind=="place"):
            return compose("wide establishing view of the environment, unoccupied scene, detailed surroundings from foreground to horizon, ambient daylight, no people",
                    "people, person, face, portrait, selfie, crowd")
        male=words.intersection(("male","man","men","erkek","mann","남성"))
        female=words.intersection(("woman","female","women","kadın","kadin","frau","여성"))
        who="an adult man" if mode==2 or (not mode and male and not female) else "an adult woman" if mode==1 or (female and not male) else "an adult person"
        if kind=="anatomy":
            return compose("full-length figure study of "+who+", head to toe in frame, hands and feet visible, simple fitted athletic clothing, neutral studio backdrop, even light",
                    "close-up, cropped body, headshot, portrait, out of frame")
        if not mode and kind=="style":
            return compose("a still life of fruit and a ceramic vase beside a sunlit window, rich colors, detailed textures","")
        if not mode and kind=="subject":
            return compose("wide view of the entire subject in its natural setting, centered composition, daylight","cropped subject")
        return compose("a detailed natural portrait of "+who+", soft daylight, neutral background","")

    def _fill_prompt(self,text):
        self.sample_text.delete("1.0","end")
        self.sample_text.insert("1.0",text)

    @staticmethod
    def training_prompt(it,default):
        data={}
        if it.get("origin")=="own":
            try:
                with open(os.path.splitext(it["path"])[0]+".json",encoding="utf-8-sig") as f:
                    raw=json.load(f)
                if isinstance(raw,dict):
                    data=raw
            except (OSError,ValueError):
                pass
        def value(k):
            v=data.get(k)
            return v.strip()[:3000] if isinstance(v,str) else ""
        prompt=next((value(k) for k in ("sample_prompt","preview_prompt","prompt") if value(k)),default)
        if it.get("learn") in ("place","style","subject"):
            return prompt
        hints=" ".join([value(k) for k in ("ethnicity","nationality","appearance","face_description","description","tags","preview_tags","prompt","sample_prompt")]+[str(it.get(k) or "") for k in ("name","tag","trigger","preview_hints")])
        hints=re.sub(r"[_-]+"," ",hints.lower())
        terms=[]
        for label,pattern in (("Korean","korean|koreli|한국인"),("Japanese","japanese|japon|일본인"),("Chinese","chinese|çinli|중국인"),("East Asian","east asian|doğu asyalı"),("Asian","asian|asyalı|asyali|아시아인")):
            if re.search(r"(?<![a-z])(?:"+pattern+r")(?![a-z])",hints):
                if label.lower() not in prompt.lower():
                    terms.append(label)
                break
        if not terms and not value("face_description"):
            return prompt
        if re.search(r"\b(female|woman|kadın|kadin|여성)\b",hints):
            terms.append("woman")
        elif re.search(r"\b(male|man|erkek|남성)\b",hints):
            terms.append("man")
        if terms and terms[0] not in ("man","woman"):
            prompt=re.sub(r"\b(?:caucasian|european|western european)\b","",prompt,flags=re.I)
        return ", ".join(x for x in (" ".join(terms),value("face_description"),prompt) if x)

    def _on_select(self, changed=False):
        if changed:
            self.modes[self._picked()]=self.mode.current()
        else:
            self.mode.current(self.modes.get(self._picked(),0))
        self._selection_version+=1
        self.auto_text=""
        self._fill_prompt("")
        self.redraw.configure(state="disabled")
        it=self._item(self._picked())
        self.b_del.state(["!disabled"] if (it and it["origin"]=="own") else ["disabled"])
        if self._preview_task:
            self.w.after_cancel(self._preview_task)
        self._preview_task=None
        self.preview.config(image="",text=it["name"] if it else "")
        self._thumb=self._sample_image=None
        self._sample_side=0
        if it:
            self._preview_task=self.w.after(150,self._preview)

    def _preview(self, manual=False):
        import hashlib
        if self._preview_task:
            self.w.after_cancel(self._preview_task)
        self._preview_task=None
        if not self.alive():
            return
        version=self._selection_version
        it=self._item(self._picked())
        app = getattr(self.app,"_app",self.app)
        m = self.app.model()
        if not it or it.get("kind")!="lora" or not m or not it.get("path"):
            return
        if app.image_remote() or m["key"] not in core.IMAGE_MODEL_BY_KEY:
            self.preview.config(text="Önizleme için yerel görsel modeli seçin.")
            return
        if core.lora_compat(it["base"],core.model_family(m))=="no":
            self.preview.config(text=t("lora_incompat_note"))
            return
        try:
            stat=os.stat(it["path"])
        except OSError:
            return
        mode=self.mode.current()
        default,avoid=self.sample_prompt(it,mode)
        folder=os.path.join(self.paths.cache,"lora_samples")
        def filename(token):
            return os.path.join(folder,hashlib.sha256(repr(token).encode()).hexdigest()+".png")
        identity=(m["key"],it["path"],stat.st_size,stat.st_mtime_ns)
        if it["id"] not in self.modes:
            saved_modes=[]
            for n in range(len(self.sample_modes)):
                try:
                    saved_modes.append((os.stat(filename(identity+("custom",n))).st_mtime_ns,n))
                except OSError:
                    pass
            if saved_modes:
                mode=max(saved_modes)[1]
                self.mode.current(mode)
                default,avoid=self.sample_prompt(it,mode)
            self.modes[it["id"]]=mode
        out=filename(identity+("custom",mode))
        old=filename(identity+(it.get("trigger"),default,avoid))
        label=it["name"]+"   ·   1.0   ·   512 × 512"
        if not self.auto_text:
            self.auto_text=self.training_prompt(it,default) if mode==0 else default
            self._fill_prompt(self.auto_text)
        self.redraw.configure(state="normal")
        if not manual:
            from PIL import Image
            for path in (out,old):
                try:
                    with Image.open(path) as im:
                        self._sample_image=im.convert("RGB")
                        saved=im.info.get("sample_prompt")
                        seed=im.info.get("sample_seed")
                        if mode==0 and self.auto_text!=default and (not saved or saved==default or (saved!=self.auto_text and self.auto_text.endswith(", "+saved) and im.info.get("custom_prompt")!="1")) and saved!=self.auto_text:
                            self._sample_image=None
                            continue
                    if saved:
                        self._fill_prompt(saved)
                    self._sample_side=0
                    self.preview.config(text="\n"+label+("   ·   Seed "+seed if seed else ""))
                    self._fit_sample()
                    return
                except OSError:
                    continue
        prompt=self.sample_text.get("1.0","end-1c").strip() or self.auto_text
        self.preview.config(text=label+"   ·   "+{"tr":"Örnek üret","de":"Vorschau erstellen","ko":"미리보기 생성"}.get(T.code,"Generate preview"))
        if app.running():
            self.preview.config(text=label+"   ·   "+t("busy"))
            if not manual:
                self._preview_task=self.w.after(900,self._preview)
            return
        if not manual and not (core.engine_status(self.paths) and core.peft_installed(self.paths)
                              and core.is_image_model_installed(self.paths.models,m)):
            return
        plan=app._plan(engine=True,model=m,peft=True,quiet=not manual)
        if plan is None or not self.alive() or version!=self._selection_version or self._picked()!=it["id"]:
            return
        params=dict(model=m["key"],plan=plan,detailer=False,show_prompt=False,
                    text=prompt,_custom_prompt=prompt!=self.auto_text,
                    extra=avoid if m.get("neg") else "",llm_host="local",use_llm=False,aspect="1:1",orient="landscape",
                    creativity=5,creativity_auto=False,res="normal",quality="balanced",size=(512,512),
                    steps_manual=0,sampler="auto",hires="off",seed_random=True,seed=0,count=1,
                    auto_neg=False,save_base=False,face_panel=False,cards=[],outdir=os.path.dirname(out),
                    lora_specs=[(it["id"],it["path"],1.0,it)],_sample=out)
        lid=it["id"]
        self.preview.config(text=label+"   ·   512 × 512 …")
        self.redraw.configure(state="disabled")
        def finish():
            if self.alive() and self._selection_version==version and self._picked()==lid and self.app.model()["key"]==m["key"]:
                self.redraw.configure(state="normal")
                if params.get("_sample_saved"):
                    self._preview()
                else:
                    self.preview.config(text=label+"   ·   Yeniden denemek için tıklayın")
        def render():
            try:
                app.job_generate(params)
            finally:
                app.post(finish)
        app.start_job("preview",render)

    def toggle(self):
        lid = self._picked()
        if not lid:
            return
        if any(s["id"] == lid for s in self.sel):
            self.sel = [s for s in self.sel if s["id"] != lid]
        else:
            if len(self.sel) >= self.MAX_SEL:
                messagebox.showinfo(APP_NAME, t("lp_max", n=self.MAX_SEL), parent=self.w)
                return
            it = self._item(lid)
            self.sel.append({"id": lid, "w": 1.0 if (it and it["kind"] == "card") else 0.8})
        self.populate()
        if self.tree.exists(lid):
            self.tree.focus(lid)
            self.tree.selection_set(lid)

    def render_selected(self):
        for ch in self.sel_fr.winfo_children():
            ch.destroy()
        self.weight_vars = {}
        if not self.sel:
            tk.Label(self.sel_fr, text=t("lora_none"), bg=BG, fg="#A5A9AE", font=self.f.n9).pack(anchor="w", padx=8,
                                                                                               pady=4)
            return
        for s in self.sel:
            it = self._item(s["id"])
            row = tk.Frame(self.sel_fr, bg=BG)
            row.pack(fill="x", padx=8, pady=1)
            name = it["name"] if it else "⚠ " + s["id"].split(":", 1)[-1]
            tk.Label(row, text=name, bg=BG, fg=TXT, font=self.f.b9, width=28, anchor="w").pack(side="left")
            if it and it["kind"] == "lora":
                v = tk.DoubleVar(value=float(s.get("w", 0.8)))
                self.weight_vars[s["id"]] = v
                tk.Scale(row, from_=0.0, to=1.5, resolution=0.05, orient="horizontal", variable=v, length=260,
                         bg=BG, fg=TXT, troughcolor=FRM, highlightthickness=0, font=self.f.n9,
                         activebackground=BLUE, command=lambda _v, k=s["id"], var=v: self._set_w(k, var.get())
                         ).pack(side="left", padx=6)
            elif it:
                tk.Label(row, text=t("lp_card_note"), bg=BG, fg="#A5A9AE", font=self.f.n9).pack(side="left", padx=6)
            ttk.Button(row, text="✖", width=3, command=lambda k=s["id"]: self._remove(k)).pack(side="right")

    def _set_w(self, lid, w):
        for s in self.sel:
            if s["id"] == lid:
                s["w"] = round(float(w), 2)

    def _remove(self, lid):
        self.sel = [s for s in self.sel if s["id"] != lid]
        self.populate()

    def clear(self):
        self.sel = []
        self.populate()

    def on_delete(self):
        it = self._item(self._picked())
        if not it or it["origin"] not in ("own", "external") or self.app.running():
            return
        kind = t("lp_kind_card") if it["kind"] == "card" else t("lp_kind_lora")
        if not messagebox.askyesno(APP_NAME, t("lp_delete_q", name=it["name"], kind=kind,
                                               file=os.path.basename(it["path"])), parent=self.w):
            return
        try:
            if it["kind"] == "lora" and getattr(self.app.engine, "pipe", None) is not None:
                self.app.engine.unload()
        except Exception:
            pass
        try:
            d, _moved = core.trash_own_item(self.paths, it)
            self.app.log(t("log_trashed", name=it["name"], kind=kind, path=d))
        except Exception as e:
            self.app.log(friendly_error(e))
            messagebox.showerror(APP_NAME, friendly_error(e), parent=self.w)
            return
        self.sel = [s for s in self.sel if s["id"] != it["id"]]
        self.reload()

    def ok(self):
        valid = {i["id"] for i in self.items}
        self.app.st["loras"] = [s for s in self.sel if s["id"] in valid][:self.MAX_SEL]
        self.app.save()
        self.app.update_lora_label()
        self.app.lora_win = None
        try:
            self.kc_filter._on_destroy()
        except Exception:
            pass
        self.w.destroy()


PHONE_KEYS = ("sec1", "use_llm", "sec3", "lbl_aspect", "lbl_orient", "lbl_res", "lbl_count", "orient_landscape",
              "orient_portrait", "res_low", "res_normal", "res_high", "q_fast", "q_balanced", "q_detailed", "q_ultra",
              "sec4", "lbl_image_model", "adv_quality", "adv_creativity", "adv_creat_low", "adv_creat_high", "sec5",
              "sec5_hint", "sec5_na", "btn_start", "btn_stop", "btn_upscale", "ph_tab_gen", "ph_tab_edit",
              "ph_tab_video", "ph_tab_up", "ph_tab_res", "ph_pick", "ph_last", "ph_pro_only", "ph_get_pro",
              "ph_offline", "ph_busy", "ph_save", "ph_share", "ph_to_edit", "ph_to_video", "ph_to_up",
              "ph_change_key", "ph_reload", "ph_no_results", "ph_img_up", "ph_video_up", "ph_last_video",
              "ph_pick_video", "ph_too_big", "ph_err", "ph_done", "ph_stopped", "ph_queued", "ph_conn_lost", "ph_lora",
              "ph_lora_none", "ph_need_image", "ph_need_text", "ph_up_scale", "ph_up_kind", "ph_not_installed",
              "ph_creat_cfg", "ph_sending", "ph_downloading", "ph_none_installed", "ph_tab_train", "ph_tr_set",
              "ph_tr_new", "ph_tr_name", "ph_tr_learn", "ph_tr_add", "ph_tr_uploading", "ph_tr_uploaded",
              "ph_tr_upfail", "ph_tr_base", "ph_tr_minutes", "ph_tr_consent", "ph_tr_start", "ph_tr_stop",
              "ph_tr_idle", "ph_tr_running", "ph_tr_done", "ph_tr_stopped_saved", "ph_tr_failed", "ph_tr_sample",
              "ph_tr_count", "ph_tr_sec_data", "ph_tr_sec_train", "ph_tr_sec_state", "ph_tr_slow",
              "ph_tr_need_dl", "ph_tr_started", "use_detailer")
PHONE_MAX_UPLOAD_MB = 70
PRO_OPS = {"edit": ("edit", "remote_params", "remote_job"), "expand": ("edit", "remote_expand_params", "remote_expand_job"),
           "refine": ("refine", "remote_params", "remote_job"), "video": ("video", "remote_params", "remote_job"),
           "faces": ("refine", "remote_detect_params", "remote_detect_job"),
           "vupscale": ("vup", "remote_vup_params", "remote_vup_job")}


class _ApiSink:
    def __init__(self, job):
        self.job = job
        self.out = []

    def progress(self, pct, text):
        if pct is not None:
            self.job.progress = max(0.0, min(99.0, float(pct)))
        self.job.text = str(text or "")[:200]

    def add(self, path, kind="image"):
        if path and (path, kind) not in self.out:
            self.out.append((path, kind))

    def result(self, data):
        self.job.result = data


class ApiBackend:

    def __init__(self, app):
        self.app = app
        self.default_model = None
        self.outdir = os.path.join(app.v_outdir.get(), "network")
        self.uploads = bool(app.st.get("api", {}).get("uploads", True))
        self.sha_cache = os.path.join(app.paths.cache, "lora_sha1.json")
        self._ds_lock = threading.Lock()

    def version(self):
        return APP_VERSION

    def _pro_mod(self, kind):
        if kind in ("refine", "faces"):
            return ails_refine
        return EDITOR if kind in ("edit", "expand") else (VIDEO_MOD if kind in ("video", "vupscale") else None)

    def phone_loras(self):
        fams = {m["key"]: core.model_family(m) for m in self.models()}
        out = []
        for it, sha, _size in self._lora_list():
            out.append({"sha1": sha, "name": it["name"], "trigger": core.lora_trigger_text(it),
                        "compat": {k: core.lora_compat(it.get("base") or "unknown", f) for k, f in fams.items()}})
        return out

    def phone_info(self, server, light=False):
        app = self.app
        info = {"version": APP_VERSION, "busy": app.job is not None}
        if light:
            return info
        st = app.st
        llm_ok = bool(st.get("llm")) and (st.get("llm_host") != "local" or core.ollama_installed(app.paths))
        strings = {k: t(k) for k in PHONE_KEYS}
        feats = {"train": True, "refine": True, "refine_faces": True, "faces": True, "expand": EDITOR is not None,
                 "upscale": bool(core.is_upscaler_installed(app.paths.models) or core.engine_status(app.paths)),
                 "edit": EDITOR is not None,
                 "video": VIDEO_MOD is not None, "vupscale": VIDEO_MOD is not None}
        info.update(app=APP_NAME, pro=bool(PRO_MODULES), lang=T.code, models=self.models(),
                    default_model=self.current_model(), aspects=list(core.ASPECTS), llm={"ok": llm_ok},
                    features=feats, max_upload_mb=PHONE_MAX_UPLOAD_MB, loras=self.phone_loras())
        strings.update({k: ails_refine.tr(k) for k in ails_refine.PHONE_KEYS})
        info["refine"] = ails_refine.remote_info(app)
        if EDITOR is not None:
            strings.update({k: EDITOR.tr(k) for k in EDITOR.PHONE_KEYS})
            info["edit"] = EDITOR.remote_info(app)
            for e in info["edit"]["engines"]:
                e["expand"] = bool(EDITOR.can_expand(EDITOR.engine_model(e["key"]))) if e["key"] in EDITOR.ENGINES \
                    else bool(EDITOR.can_expand(core.IMAGE_MODEL_BY_KEY.get(e["key"]) or {}))
        if VIDEO_MOD is not None:
            strings.update({k: VIDEO_MOD.tr(k) for k in VIDEO_MOD.PHONE_KEYS})
            info["video"] = VIDEO_MOD.remote_info(app)
            info["vupscale"] = VIDEO_MOD.remote_vup_info(app)
        info["strings"] = strings
        return info

    def models(self):
        out = []
        for m in list(core.IMAGE_MODEL_BY_KEY.values()):
            try:
                if core.is_image_model_installed(self.app.paths.models, m):
                    out.append(core.public_model_info(m))
            except Exception:
                continue
        return out

    def current_model(self):
        keys = [m["key"] for m in self.models()]
        for k in (self.default_model, self.app.st.get("model")):
            if k in keys:
                return k
        return keys[0] if keys else ""

    def set_default_model(self, name):
        m = self._resolve_model(name)
        if m:
            self.default_model = m["key"]

    def info(self, server):
        hw = self.app.hw
        return {"app": APP_NAME, "version": APP_VERSION, "engine": bool(core.engine_status(self.app.paths)),
                "gpu": getattr(hw, "gpu_name", "") or "", "vram_gb": round(hw.vram_gb, 1) if core.gpu_ready(hw) else 0.0, "backend":core.engine_label(hw),
                "ram_gb": round(hw.ram_total_gb, 1), "busy": self.app.job is not None,
                "queue": len(server.queue), "uploads": self.uploads, "models": self.models(),
                "default_model": self.current_model(), "pro": bool(PRO_MODULES),
                "ops": sorted(k for k in PRO_OPS if self._pro_mod(k) is not None) + ["caption", "llm", "upscale"],
                "refine_faces": True}

    def _lora_list(self):
        out = []
        for it in core.scan_loras(self.app.paths):
            if it.get("kind") != "lora" or not it.get("path"):
                continue
            try:
                sha = core.file_sha1_cached(it["path"], self.sha_cache)
                size = os.path.getsize(it["path"])
            except OSError:
                continue
            out.append((it, sha, size))
        return out

    def loras(self):
        return [{"sha1": sha, "name": it["name"], "base": it.get("base") or "unknown", "size": size,
                 "trigger": core.lora_trigger_text(it), "learn": it.get("learn") or "",
                 "origin": it.get("origin")} for it, sha, size in self._lora_list()]

    def lora_path(self, sha1):
        for it, sha, _s in self._lora_list():
            if sha == (sha1 or "").lower():
                return it["path"]
        return None

    def phone_datasets(self):
        app = self.app
        sets = [{"slug": d["slug"], "name": d["name"], "count": d["count"],
                 "learn": (core.load_dataset(app.paths, d["slug"]) or {}).get("learn", "style")}
                for d in core.list_datasets(app.paths)]
        bases = []
        for k in core.TRAIN_BASES:
            ok, why = core.train_ready(app.hw, k)
            bases.append({"key": k, "name": core.IMAGE_MODEL_BY_KEY[k]["name"], "ready": bool(ok),
                          "slow": why == "swap",
                          "installed": bool(core.is_train_base_installed(app.paths.models, k))})
        v2 = app.st.get("v2") or {}
        return {"datasets": sets, "learn": [[k, t("learn_" + k)] for k in core.LEARN_KINDS], "bases": bases,
                "base": v2.get("base_model") if v2.get("base_model") in core.TRAIN_BASES else "sd15",
                "minutes": int(v2.get("minutes") or 60), "busy": app.job is not None,
                "max_upload_mb": PHONE_MAX_UPLOAD_MB}

    def phone_dataset_add(self, tmp, slug, name, learn, fname):
        app = self.app
        ext = os.path.splitext(fname or "")[1].lower()
        try:
            if app.job is not None and app.train_state.get("on"):
                raise core.ApiError(409, t("ph_tr_busy"))
            if ext not in core.IMAGE_EXTS + core.VIDEO_EXTS:
                raise core.ApiError(400, t("ph_tr_badfile", name=fname or "?"))
            with self._ds_lock:
                if not slug or core.load_dataset(app.paths, slug) is None:
                    nm = (name or "").strip()
                    if not nm:
                        raise core.ApiError(400, t("ph_tr_noname"))
                    slug = next((d["slug"] for d in core.list_datasets(app.paths) if d["name"] == nm), None) or \
                        core.create_dataset(app.paths, nm[:60], learn=core.norm_learn(learn))
                path = tmp + ext
                os.replace(tmp, path)
                tmp = path
                v2 = app.st.get("v2") or {}
                min_side = int(v2.get("min_side", 256) or 0)
                if ext in core.VIDEO_EXTS:
                    if not core.cv2_installed(app.paths):
                        raise core.ApiError(400, t("ph_tr_novideo"))
                    st = core.extract_video_frames(app.paths, slug, path, max_frames=int(v2.get("video_frames", 120)),
                                                   min_side=min_side)
                    added = int(st.get("added", 0))
                else:
                    st = core.import_images(app.paths, slug, [path], copy=True, min_side=min_side)
                    added = st["added"]
                data = core.load_dataset(app.paths, slug) or {"items": []}
        finally:
            for f in (tmp,):
                try:
                    if os.path.exists(f):
                        os.remove(f)
                except OSError:
                    pass
        if app.style_win is not None:
            app.post(lambda: app.style_win.refresh_datasets() if app.style_win is not None and
                     app.style_win.alive() else None)
        return {"slug": slug, "added": added, "count": len(data["items"])}

    def phone_train(self, body):
        app = self.app
        slug = str(body.get("slug") or "")
        if core.load_dataset(app.paths, slug) is None:
            raise core.ApiError(404, t("ph_tr_noset"))
        if app.job is not None:
            raise core.ApiError(409, t("ph_tr_busy"))
        base = str(body.get("base") or "")
        if base not in core.TRAIN_BASES:
            raise core.ApiError(400, "unknown base model")
        try:
            minutes = max(5, min(100000, int(body.get("minutes") or 60)))
        except (TypeError, ValueError):
            minutes = 60
        remote = {"consent": bool(body.get("consent"))}

        def go():
            app.open_style_window()
            w = app.style_win
            w.v_ds.set(slug)
            w.on_dataset_change()
            w.v_mode.set("deep")
            w.v_base.set(base)
            w.v_duration.set("minutes")
            w.v_minutes.set(str(minutes))
            w.collect()
            data = core.load_dataset(app.paths, slug)
            if not data or not data["items"]:
                remote["error"] = t("ph_tr_empty")
                return False
            return bool(w._start(data, slug, remote=remote))

        def safe():
            try:
                return go()
            except Exception as e:
                app._write_file_log(traceback.format_exc())
                remote["error"] = friendly_error(e)
                return False

        if not app.call_ui(safe):
            raise core.ApiError(400, remote.get("error") or t("ph_tr_busy"))
        return {"ok": True}

    def phone_train_state(self):
        st = dict(self.app.train_state)
        sample = st.get("sample")
        st["has_sample"] = bool(sample and os.path.exists(sample))
        st.pop("sample", None)
        if st.get("on"):
            st["elapsed"] = float(st.get("elapsed") or 0.0)
        st["busy"] = self.app.job is not None
        return st

    def phone_train_sample(self):
        p = self.app.train_state.get("sample")
        return p if p and os.path.exists(p) else None

    def phone_train_stop(self):
        app = self.app
        if app.job is not None and app.train_state.get("on") and not app.abort.is_set():
            app.abort.set()
            app.status("v2_status_stopping")
        return {"ok": True}

    def allow_upload(self):
        return self.uploads

    def upload_tmp_path(self):
        os.makedirs(self.app.paths.tmp, exist_ok=True)
        return os.path.join(self.app.paths.tmp, "upload_%d_%d.part" % (os.getpid(), threading.get_ident()))

    def store_upload(self, tmp, name, sha1):
        try:
            meta, shapes = core.read_safetensors_header(tmp)
        except Exception:
            os.remove(tmp)
            raise core.ApiError(400, "not a valid .safetensors file")
        if core.classify_safetensors(meta, shapes)[0] in core.CUSTOM_FAMILIES + ("unsupported",):
            os.remove(tmp)
            raise core.ApiError(400, "this is a full model, not a LoRA")
        existing = self.lora_path(sha1)
        if existing:
            os.remove(tmp)
            return {"sha1": sha1, "name": os.path.splitext(os.path.basename(existing))[0], "existed": True}
        d = os.path.join(core.addons_dir(self.app.paths), core.NETWORK_LORA_SUBDIR)
        os.makedirs(d, exist_ok=True)
        dest, k = os.path.join(d, name + ".safetensors"), 2
        while os.path.exists(dest):
            dest, k = os.path.join(d, "%s_%d.safetensors" % (name, k)), k + 1
        shutil.move(tmp, dest)
        core.file_sha1_cached(dest, self.sha_cache)
        self.app.log(t("api_log_lora_in", name=os.path.basename(dest)))
        return {"sha1": sha1, "name": os.path.splitext(os.path.basename(dest))[0], "existed": False}

    def _resolve_model(self, name):
        name = str(name or "").strip()
        ms = [m for m in core.IMAGE_MODEL_BY_KEY.values()]
        low = name.lower()
        for m in ms:
            if m["key"] == name or m["name"].lower() == low:
                return m
        for m in ms:
            if low and (low in m["name"].lower() or low in m["key"].lower()):
                return m
        return None

    def prepare(self, body, source="", kind="ails"):
        app = self.app
        if not core.engine_status(app.paths):
            raise core.ApiError(503, "the image engine is not installed on the server")
        prompt = str(body.get("prompt") or body.get("text") or "").strip()
        if not prompt:
            raise core.ApiError(400, "prompt is empty")
        want = body.get("model") or self.current_model()
        m = self._resolve_model(want)
        if m is None or not core.is_image_model_installed(app.paths.models, m):
            raise core.ApiError(400, f"model not installed on this server: {want}")
        if m.get("custom") and not m.get("diffusers_dir") and not core.custom_config_dir(app.paths.models, m["family"]):
            raise core.ApiError(400, "this model's settings pack is not installed on the server")
        try:
            seed = int(body.get("seed", -1))
        except (TypeError, ValueError):
            seed = -1
        count = max(1, min(core.API_MAX_COUNT, int(body.get("count") or 1)))
        steps = body.get("steps")
        try:
            steps = max(1, min(150, int(steps))) if steps not in (None, "", 0) else 0
        except (TypeError, ValueError):
            steps = 0
        size = None
        if body.get("width") and body.get("height"):
            size = (int(body["width"]), int(body["height"]))
        creat = body.get("creativity")
        p = {
            "text": prompt, "extra": str(body.get("negative") or ""), "model": m["key"],
            "llm": "", "llm_host": "local", "use_llm": False, "show_prompt": False,
            "aspect": str(body.get("aspect") or "1:1"), "orient": str(body.get("orient") or "landscape"),
            "res": str(body.get("res") or "normal"), "quality": str(body.get("quality") or "balanced"),
            "creativity": int(creat) if isinstance(creat, (int, float)) else 5, "creativity_auto": False,
            "seed_random": seed < 0, "seed": max(0, seed), "count": count, "outdir": self.outdir, "plan": {},
            "steps_manual": steps, "sampler": str(body.get("sampler") or "auto"),
            "hires": str(body.get("hires") or ("auto" if kind == "ails" else "off")),
            "detailer": bool(body.get("detailer", False)), "auto_neg": bool(body.get("auto_neg", True)),
            "save_base": False, "cards": [], "raw_prompt": bool(body.get("raw_prompt", False)),
            "size": size, "cfg": body.get("cfg"), "_source": source, "_kind": kind,
        }
        if body.get("phone"):
            st = app.st
            host = st.get("llm_host") or "local"
            if host == "manual":
                host = getattr(app, "_prev_host", "local")
            p["use_llm"] = bool(body.get("use_llm")) and bool(st.get("llm"))
            p["llm"], p["llm_host"] = st.get("llm") or "", host
            p["translator"] = core.area_translator(app, "gen") if bool(body.get("use_llm")) else ""
            p["hires"] = str(st.get("hires") or "auto")
            p["detailer"] = bool(body["detailer"]) if "detailer" in body else bool(st.get("detailer", False))
        if p["aspect"] == "auto":
            p["aspect"] = "1:1"
        if p["orient"] == "auto":
            p["orient"] = "landscape"
        if p["sampler"] not in core.SAMPLER_NAMES and p["sampler"] != "auto":
            p["sampler"] = "auto"
        specs, skipped = [], []
        req = body.get("loras") or []
        if req:
            listed = self._lora_list()
            for r in req[:12]:
                sha = str(r.get("sha1") or "").lower()
                nm = str(r.get("name") or "").lower()
                hit = next((x for x in listed if sha and x[1] == sha), None) or \
                    next((x for x in listed if nm and x[0]["name"].lower() == nm), None) or \
                    next((x for x in listed if nm and
                          os.path.splitext(os.path.basename(x[0]["path"]))[0].lower() == nm), None)
                if hit is None:
                    skipped.append((r.get("name") or sha[:8], "missing"))
                    continue
                it = hit[0]
                if core.lora_compat(it["base"], core.model_family(m)) == "no":
                    skipped.append((it["name"], "incompatible"))
                    continue
                try:
                    w = max(-2.0, min(2.0, float(r.get("weight", 0.8))))
                except (TypeError, ValueError):
                    w = 0.8
                specs.append((it["id"], it["path"], w, it))
        p["lora_specs"], p["lora_skipped"] = specs, skipped
        return p

    def prepare_op(self, body, source=""):
        kind = str(body.get("_kind") or "").strip()
        if kind in PRO_OPS:
            if self._pro_mod(kind) is None:
                raise core.ApiError(403, "this part is in AI Local Image Studio PRO")
            if not core.engine_status(self.app.paths):
                raise core.ApiError(503, "the image engine is not installed on the server")
            p = {"_kind": kind, "_source": source, "_input_path": None}
            p.update({k: v for k, v in body.items() if not k.startswith("_")})
            if kind == "vupscale":
                if not body.get("use_last"):
                    p["_input_path"] = self._save_input_video(body)
            else:
                p["_input_path"] = self._save_input(body)
            return p
        if kind not in ("llm", "caption", "upscale"):
            raise core.ApiError(400, "this server does not support the job kind: " + (kind or "?"))
        app = self.app
        p = {"_kind": kind, "_source": source}
        if kind == "llm":
            want = body.get("model") or self.current_model()
            m = self._resolve_model(want)
            if m is None:
                raise core.ApiError(400, f"model not known on this server: {want}")
            llm = str(body.get("llm") or "").strip()
            if not llm:
                raise core.ApiError(400, "no LLM model given")
            p.update(model=m["key"], llm=llm, text=str(body.get("text") or ""),
                     extra=str(body.get("extra") or ""),
                     auto_fields=[x for x in (body.get("auto_fields") or []) if x in
                                  ("aspect", "orientation", "creativity")])
            if not p["text"].strip():
                raise core.ApiError(400, "prompt text is empty")
            return p
        if kind == "upscale":
            if not core.is_upscaler_installed(app.paths.models) and not core.engine_status(app.paths):
                raise core.ApiError(503, "the image engine is not installed on the server")
            p["_input_path"] = self._save_input(body)
            p["meta"] = body.get("meta") if isinstance(body.get("meta"), dict) else {}
            return p
        if not core.engine_status(app.paths):
            raise core.ApiError(503, "the image engine is not installed on the server")
        p["_input_path"] = self._save_input(body)
        return p

    def _save_input(self, body):
        import base64
        b64 = body.get("_input_png")
        if not b64:
            raise core.ApiError(400, "no input image sent")
        try:
            raw = base64.b64decode(b64)
        except Exception:
            raise core.ApiError(400, "invalid input image")
        os.makedirs(self.app.paths.tmp, exist_ok=True)
        path = os.path.join(self.app.paths.tmp, "apiin_%d_%d.png" % (os.getpid(), int(time.time() * 1000) % 100000))
        with open(path, "wb") as f:
            f.write(raw)
        return path

    def _save_input_video(self, body):
        import base64
        b64 = body.get("_input_video")
        if not b64:
            raise core.ApiError(400, "no input video sent")
        try:
            raw = base64.b64decode(b64)
        except Exception:
            raise core.ApiError(400, "invalid input video")
        ext = os.path.splitext(str(body.get("name") or ""))[1].lower()
        ext = ext if ext in (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi") else ".mp4"
        os.makedirs(self.app.paths.tmp, exist_ok=True)
        path = os.path.join(self.app.paths.tmp, "apivid_%d_%d%s" % (os.getpid(), int(time.time() * 1000) % 100000, ext))
        with open(path, "wb") as f:
            f.write(raw)
        return path

    def run(self, job):
        if job.kind in PRO_OPS:
            return self._run_pro_op(job)
        if job.kind == "llm":
            return self._run_llm(job)
        if job.kind == "caption":
            return self._run_caption(job)
        if job.kind == "upscale":
            return self._run_upscale(job)
        return self._run_generate(job)

    def _wait_idle(self, job):
        while self.app.running():
            if job.abort.is_set():
                raise core.AbortedError("user")
            job.text = "busy"
            time.sleep(1.0)
        job.text = ""

    def _run_llm(self, job):
        app = self.app
        p = job.params
        m = core.IMAGE_MODEL_BY_KEY.get(p["model"])
        if m is None:
            raise core.ApiError(400, "unknown model")
        self._wait_idle(job)
        job.log(t("api_log_llm_in", host=job.source))
        c = app.ensure_llm_for_server(p["llm"], job)
        if c is None:
            raise core.ApiError(503, "the LLM model is not installed on the server: " + p["llm"])
        res, notes, cleaned = core.llm_make_prompt(c, p["llm"], m, p["text"], p["extra"], set(p["auto_fields"]),
                                                   park_cb=lambda: app.post(app.engine.park))
        if cleaned:
            job.log(t("log_llm_cleaned", n=cleaned[0], m=cleaned[1]))
        for kind, info in notes:
            job.log(t("log_llm_" + kind, **info))
        job.result = res
        job.progress = 100.0

    def _run_caption(self, job):
        app = self.app
        self._wait_idle(job)
        job.log(t("api_log_caption_in", host=job.source))
        cap = app.server_captioner()
        if cap is None:
            raise core.ApiError(503, "the image description model is not installed on the server")
        from PIL import Image
        with Image.open(job.params["_input_path"]) as im:
            im = im.convert("RGB")
            text = cap.caption(im)
        try:
            os.remove(job.params["_input_path"])
        except OSError:
            pass
        job.result = {"caption": text or ""}
        job.progress = 100.0

    def _run_upscale(self, job):
        app = self.app
        from PIL import Image
        from PIL.PngImagePlugin import PngInfo
        self._wait_idle(job)
        job.log(t("api_log_upscale_in", host=job.source))
        if not core.is_upscaler_installed(app.paths.models):
            u = core.UPSCALER
            dest = core.upscaler_path(app.paths.models)
            job.text = t("status_download")
            job.log(t("log_download_start", name=u["name"], size=u["size"], path=dest))

            def dl(a, b):
                if b:
                    job.progress = min(99.0, a * 100.0 / b)
            core.download_file(u["url"], dest, dl, job.abort, need_gb=u["size_gb"])
            core.copy_license_files(os.path.dirname(dest), core.UPSCALE_LICENSE)
            job.log(t("log_download_done", name=u["name"]))
        hw = app.hw
        device = hw.device if (core.gpu_ready(hw) and hw.vram_gb >= 1.5) else "cpu"
        tile = 256 if hw.vram_gb >= 3 else 160
        with Image.open(job.params["_input_path"]) as im:
            im = im.convert("RGB")
            im.load()

        def cb(a, b):
            if job.abort.is_set():
                return
            job.progress = min(99.0, a * 100.0 / max(1, b))
            job.text = f"{a}/{b}"
        try:
            core.free_gpu_memory()
            try:
                net = core.load_upscaler(core.upscaler_path(app.paths.models), device)
                out = core.upscale_2x(im, net, device, tile=tile, progress_cb=cb, abort_event=job.abort)
            except Exception as e:
                if device == "cpu" or not core.is_oom_error(e):
                    raise
                core.unload_upscaler()
                job.log(t("log_oom", profile=t("prof_cpu")))
                device = "cpu"
                net = core.load_upscaler(core.upscaler_path(app.paths.models), "cpu")
                out = core.upscale_2x(im, net, "cpu", tile=tile, progress_cb=cb, abort_event=job.abort)
        finally:
            core.unload_upscaler()
            core.free_gpu_memory()
            try:
                os.remove(job.params["_input_path"])
            except OSError:
                pass
        meta = dict(job.params.get("meta") or {})
        meta.update(width=out.width, height=out.height, upscaled="Real-ESRGAN x2plus")
        info = PngInfo()
        info.add_text("ails", json.dumps(meta, ensure_ascii=False))
        import io
        buf = io.BytesIO()
        out.save(buf, format="PNG", pnginfo=info)
        job.images.append((buf.getvalue(), meta))
        job.text = ""
        job.progress = 100.0

    def _run_generate(self, job):
        app = self.app
        p = dict(job.params)
        p["_collect"] = []
        done, box = threading.Event(), {}
        sent = 0
        while True:
            if job.abort.is_set():
                raise core.AbortedError("user")
            if app.call_ui(app._start_api_job, job, p, done, box):
                break
            job.text = "busy"
            time.sleep(1.0)
        while not done.wait(0.3):
            sent = self._collect(job, p, sent)
            if job.abort.is_set() and app._api_job is job:
                app.abort.set()
        sent = self._collect(job, p, sent)
        err = box.get("err")
        if err is not None and not job.images:
            if isinstance(err, core.AbortedError):
                raise err
            raise core.ApiError(500, "generation failed on the server (see the server's log)"
                                if isinstance(err, JobFail) else friendly_error(err))

    def _run_pro_op(self, job):
        app = self.app
        sink = _ApiSink(job)
        done, box = threading.Event(), {}
        try:
            while True:
                if job.abort.is_set():
                    raise core.AbortedError("user")
                r = app.call_ui(app._start_api_op, job, self._pro_mod(job.kind), sink, done, box)
                if r == "err":
                    raise core.ApiError(400, box.get("perr") or "bad request")
                if r:
                    break
                job.text = "busy"
                time.sleep(1.0)
            if job.text == "busy":
                job.text = ""
            sent = 0
            while not done.wait(0.3):
                sent = self._collect_out(job, sink, sent)
                if job.abort.is_set() and app._api_job is job:
                    app.abort.set()
            self._collect_out(job, sink, sent)
        finally:
            ip = job.params.get("_input_path")
            if ip:
                try:
                    os.remove(ip)
                except OSError:
                    pass
        err = box.get("err")
        if err is not None and not (job.images or job.files):
            if isinstance(err, core.AbortedError):
                raise err
            raise core.ApiError(500, "the job failed on the PC (see the PC's log)"
                                if isinstance(err, JobFail) else friendly_error(err))

    def _collect_out(self, job, sink, sent):
        while sent < len(sink.out):
            path, kind = sink.out[sent]
            if kind == "image":
                try:
                    with open(path, "rb") as f:
                        job.images.append((f.read(), {"path": os.path.basename(path)}))
                except OSError as exc:
                    raise core.ApiError(500,"Image output could not be read") from exc
            else:
                job.add_file(path, kind=kind)
            sent += 1
        return sent

    def _collect(self, job, p, sent):
        coll = p["_collect"]
        while sent < len(coll):
            path, meta = coll[sent]
            try:
                with open(path, "rb") as f:
                    job.images.append((f.read(), meta))
            except OSError as exc:
                raise core.ApiError(500,"Image output could not be read") from exc
            sent += 1
        return sent

    def abort(self, job):
        if self.app._api_job is job:
            self.app.abort.set()


class ToolPage(tk.Frame):
    def __init__(self, app, scroll=True):
        self.shell = tk.Frame(app.r, bg=BG)
        bar = tk.Frame(self.shell, bg=FRM)
        bar.pack(fill="x")
        back = GraphiteStudio.titles.get(T.code, GraphiteStudio.titles["en"])[17]
        tk.Button(bar, text="‹  " + back, command=lambda: self.leave(), bg=BTN, fg=TXT,
                  font=app.f.b10, relief="flat", cursor="hand2").pack(side="left", padx=12, pady=7)
        self.heading = tk.Label(bar, bg=FRM, fg=BLUE, font=app.f.b12)
        self.heading.pack(side="left", padx=10)
        parent = scroll_surface(self.shell) if scroll else self.shell
        super().__init__(parent, bg=BG)
        self.pack(fill="both", expand=True)
        self.leave = self.destroy
        self.shell.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.focus_set()

    def title(self, text):
        self.heading.configure(text=text)

    def protocol(self, name, callback):
        if name == "WM_DELETE_WINDOW":
            self.leave = callback

    def lift(self):
        self.shell.lift()

    def destroy(self):
        shell = self.shell
        super().destroy()
        shell.place_forget()
        shell.master.after_idle(lambda: shell.winfo_exists() and shell.destroy())


class GalleryGrid(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=CANVAS_BG, height=180)
        self.pack_propagate(False)
        self.app = app
        app.gallery_views.append(self)
        self.cv = cv = tk.Canvas(self, bg=CANVAS_BG, highlightthickness=0, width=1, height=1,
                                 cursor="hand2", yscrollincrement=1)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=cv.yview)
        self.sb.pack(side="right", fill="y")
        cv.pack(fill="both", expand=True)
        cv.configure(yscrollcommand=self.scrolled)
        self.job = None
        self.cache = {}
        self.refs = {}
        self.layout = None
        self.visible_rows = None
        self.origin = None
        cv.bind("<Button-1>", self.click)
        cv.bind("<Configure>", self.refresh)
        cv.bind("<Map>", self.refresh)
        cv.bind("<MouseWheel>", self.wheel)
        cv.bind("<Button-4>", lambda e: cv.yview_scroll(-100, "units"))
        cv.bind("<Button-5>", lambda e: cv.yview_scroll(100, "units"))

    def wheel(self, e):
        self.cv.yview_scroll(-int(e.delta * 0.9), "units")
        return "break"

    def scrolled(self, first, last):
        self.sb.set(first, last)
        top = self.cv.canvasy(0)
        if self.origin == top:
            return
        self.origin = top
        if self.layout is not None:
            _, h, _, row = self.layout
            if self.visible_rows == (max(0, int(top)//row), int(top+h-1)//row):
                return
        self.schedule_draw()

    def refresh(self, event=None):
        self.layout = None
        self.schedule_draw()

    def schedule_draw(self):
        if self.job is None and self.cv.winfo_ismapped():
            self.job = self.after_idle(self.draw)

    def draw(self):
        from PIL import Image, ImageTk
        self.job = None
        cv, app = self.cv, self.app
        w, h = cv.winfo_width(), cv.winfo_height()
        if min(w,h) < 24 or not cv.winfo_ismapped():
            return
        count = len(app.gallery)
        cols = max(1, w // 215)
        row = min(216, max(112, h))
        layout = (w, h, count, row)
        if layout != self.layout:
            self.layout = layout
            cv.config(scrollregion=(0,0,w,((count+cols-1)//cols)*row))
            cv.delete("all")
            self.refs.clear()
        self.origin = cv.canvasy(0)
        first = max(0, int(self.origin)//row)
        last = int(self.origin+h-1)//row
        self.visible_rows = (first, last)
        positions = range(first*cols, min(count,(last+1)*cols))
        for pos in tuple(self.refs):
            if pos not in positions:
                cv.delete(f"tile{count-1-pos}")
                del self.refs[pos]
        for pos in positions:
            if pos in self.refs:
                continue
            idx = count-1-pos
            it = app.gallery[idx]
            x, y = pos%cols*w//cols, pos//cols*row
            right = (pos%cols+1)*w//cols
            mid = (x+right)//2
            tag = f"tile{idx}"
            cv.create_rectangle(x+5,y+5,right-5,y+row-5,fill=CARD_BG,width=2,
                                outline=BLUE if idx==app.sel_index else DEV_BORDER,tags=tag)
            key = (it["path"], max(1,min(288,w//cols-20)), row-42)
            if key not in self.cache:
                try:
                    with Image.open(it["path"]) as im:
                        app.read_gallery_meta(it, im)
                        im.thumbnail(key[1:])
                        self.cache[key] = ImageTk.PhotoImage(im)
                except (OSError,ValueError,Image.DecompressionBombError):
                    self.cache[key] = None
                while len(self.cache)>max(64, len(positions)+cols):
                    del self.cache[next(iter(self.cache))]
            photo = self.cache.pop(key)
            self.cache[key] = self.refs[pos] = photo
            if photo:
                cv.create_image(mid,y+(row-24)//2,image=photo,tags=tag)
            cv.create_text(mid,y+row-18,text=app._caption_text(it["path"],it["meta"]),
                           font=app.f.b9,fill=TXT,tags=tag)

    def click(self, event):
        for tag in self.cv.gettags("current"):
            if tag.startswith("tile"):
                self.app.select(int(tag[4:]))
                break





class StudioPanel(tk.Canvas):
    def __init__(self, parent, color, radius=14, pad=12, **kw):
        super().__init__(parent, bg=parent.cget("bg"), bd=0, highlightthickness=0, width=1, height=1, **kw)
        self.inner = tk.Frame(self,bg=color)
        self.inner.place(x=pad,y=pad,relwidth=1,relheight=1,width=-2*pad,height=-2*pad)
        def shape(e):
            w,h=e.width-1,e.height-1
            r=min(radius,w//2,h//2)
            self.delete("edge")
            self.create_polygon(r,0,w-r,0,w,0,w,r,w,h-r,w,h,w-r,h,r,h,0,h,0,h-r,0,r,0,0,
                                smooth=True,splinesteps=18,fill=color,outline=DEV_BORDER,tags="edge")
        self.bind("<Configure>",shape)


class GraphiteStudio:
    titles = {
        "tr": ("Görsel üret","Görsel modeli","İstem","Negatif istem","En boy oranı","Çözünürlük","Kalite","İnce ayarlar","Önizleme","Son görseller","Tüm araçlar","Modeller","Ağ","Görsel oluştur","Dosyayı göster","Lisanslar","Görsel seçin veya bir istem yazın","Geri","Bağlantı"),
        "en": ("Generate","Image model","Prompt","Negative prompt","Aspect ratio","Resolution","Quality","Advanced","Preview","Recent images","All tools","Models","Network","Generate image","Show file","Licenses","Choose an image or enter a prompt","Back","Connection"),
        "de": ("Erstellen","Bildmodell","Prompt","Negativprompt","Seitenverhältnis","Auflösung","Qualität","Erweitert","Vorschau","Letzte Bilder","Alle Werkzeuge","Modelle","Netzwerk","Bild erstellen","Datei anzeigen","Lizenzen","Bild wählen oder Prompt eingeben","Zurück","Verbindung"),
        "ko": ("이미지 생성","이미지 모델","프롬프트","네거티브 프롬프트","화면 비율","해상도","품질","고급 설정","미리보기","최근 이미지","모든 도구","모델","네트워크","이미지 생성","파일 보기","라이선스","이미지를 선택하거나 프롬프트를 입력하세요","뒤로","연결")
    }

    def __init__(self, app):
        self.a=app
        self.f=app.f
        self.root=app.r
        self.lang=T.code
        self.l=self.titles.get(T.code,self.titles["en"])
        self.page=tk.Frame(app.r,bg=BG)
        self.page.pack(fill="both",expand=True)
        self.page.lift()
        self.page.columnconfigure(0,weight=1)
        self.page.rowconfigure(2,weight=1)
        self.last=None
        self.photos=[]
        self.narrow=None
        self.right=False
        self.pending=None
        self.buttons=[]
        self.translated=[]
        self.header=tk.Frame(self.page,bg=BG)
        self.header.grid(row=0,column=0,sticky="ew",padx=15,pady=(6,3))
        self.header.columnconfigure(0,weight=1)
        title=tk.Frame(self.header,bg=BG)
        title.grid(row=0,column=0,sticky="w")
        self.label(title,"◈",self.f.b18,BLUE).pack(side="left",padx=(0,8))
        self.label(title,APP_NAME,self.f.b12).pack(side="left")
        self.label(title,(APP_EDITION.strip() or "FREE")+"  "+APP_VERSION,self.f.b9,BLUE).pack(side="left",padx=10)
        tools=tk.Frame(self.header,bg=BG)
        tools.grid(row=0,column=1,sticky="e")
        self.action(tools,self.l[15],app.show_licenses).pack(side="right")
        self.options_button=self.action(tools,"",self.details)
        self.options_button.pack(side="right",padx=6)
        self.back=self.action(app.option_bar,"",self.home)
        self.back.pack(side="left",padx=8,pady=6)
        self.sections=[]
        for i in range(3):
            btn=self.action(app.option_bar,"",lambda n=i:self.details(n))
            btn.pack(side="left",fill="x",expand=True,padx=3,pady=6)
            self.sections.append(btn)
        self.option_labels()
        app.quick_net=self.action(tools,"◎  "+self.l[12],app.open_network_window)
        app.quick_net.pack(side="right")
        self.license_row=tk.Frame(self.page,bg=BG)
        self.license_row.grid(row=1,column=0,sticky="ew",padx=12)
        app.hdr_lbl=tk.Label(self.license_row,bg=BG,bd=0)
        self.body=tk.Frame(self.page,bg=BG)
        self.body.grid(row=2,column=0,sticky="nsew",padx=12)
        self.body.columnconfigure(0,weight=1)
        self.body.rowconfigure(1,weight=1)
        self.nav=tk.Frame(self.body,bg=BG)
        self.nav.grid(row=0,column=0,sticky="ew",pady=(2,7))
        self.nav_buttons=[]
        self.tab("◫  "+self.l[0],lambda:self.choose(False))
        self.tab("▣  "+self.l[8],lambda:self.choose(True))
        app.pro_btns=[]
        for mod in PRO_MODULES:
            self.tab(mod.feature_text().strip(),lambda m=mod:m.open_window(app))
            app.pro_btns.append((mod,self.nav_buttons[-1]))
        app.btn_edit=next((b for m,b in app.pro_btns if m is EDITOR),None)
        self.tab(t("btn_style"),app.open_style_window)
        app.btn_style=self.nav_buttons[-1]
        self.tab("▤  "+self.l[11],app.b_models.invoke)
        self.content=tk.Frame(self.body,bg=BG)
        self.content.grid(row=1,column=0,sticky="nsew")
        self.content.columnconfigure(1,weight=1)
        self.content.rowconfigure(0,weight=1)
        self.controls=StudioPanel(self.content,FRM,pad=10)
        self.view=StudioPanel(self.content,FRM,pad=11)
        self.settings(self.controls.inner)
        self.gallery(self.view.inner)
        bottom=tk.Frame(self.page,bg=BG)
        bottom.grid(row=3,column=0,sticky="ew",padx=16,pady=7)
        self.meters=[]
        for name in ("RAM","VRAM"):
            lbl=self.label(bottom,name,self.f.n9,LBL)
            lbl.pack(side="left",padx=(0,5))
            meter=ttk.Progressbar(bottom,length=70,maximum=100)
            meter.pack(side="left",padx=(0,12))
            self.meters.append((lbl,meter))
        tk.Label(bottom,textvariable=app.v_status,anchor="e",bg=BG,fg=GREEN,font=self.f.b9).pack(side="right",fill="x",expand=True)
        self.content.bind("<Configure>",self.resize)
        self.root.after_idle(self.update)
        self.root.after(900,self.memory)
        app.v_model.trace_add("write",lambda *_:self.root.after_idle(self.refresh_model))
        self.refresh_model()

    def label(self,parent,text,font=None,fg=None):
        widget=tk.Label(parent,text=text,font=font or self.f.b10,bg=parent.cget("bg"),fg=fg or TXT,anchor="w",bd=0)

        self.track(widget,text)
        return widget

    def track(self,widget,text):
        for i,label in enumerate(self.l):
            if text and text.endswith(label):
                self.translated.append((widget,text[:-len(label)],i))
                break

    def action(self,parent,text,cmd):
        b=tk.Button(parent,text=text,command=cmd,relief="flat",bd=0,cursor="hand2",
                    font=self.f.b9,fg=TXT,bg=parent.cget("bg"),activebackground="#314E47",
                    activeforeground=BLUE,padx=8,pady=6,highlightthickness=1,highlightbackground=parent.cget("bg"))
        self.track(b,text)
        b.bind("<Enter>",lambda e:b.configure(bg="#37403F"))
        b.bind("<Leave>",lambda e:b.configure(bg=parent.cget("bg")))
        return b

    def tab(self,text,command):
        self.nav_buttons.append(self.action(self.nav,text,command))

    def arrange(self,width):
        narrow=width<970
        self.narrow=narrow
        if narrow:
            active,hidden=(self.view,self.controls) if self.right else (self.controls,self.view)
            hidden.place_forget()
            active.place(x=0,y=0,width=0,height=0,relwidth=1,relheight=1)
        else:
            sidebar=min(560,max(355,int(width*.32)))
            self.controls.place(x=0,y=0,relwidth=0,width=sidebar-10,height=0,relheight=1)
            self.view.place(x=sidebar,y=0,relwidth=1,width=-sidebar,height=0,relheight=1)

    def resize(self,e):
        width=e if isinstance(e,int) else e.width
        self.arrange(width)
        columns=max(2,min(len(self.nav_buttons),width//max(130,max(b.winfo_reqwidth() for b in self.nav_buttons))))
        if columns!=getattr(self,"columns",0):
            self.columns=columns
            for i,b in enumerate(self.nav_buttons):
                self.nav.columnconfigure(i,weight=int(i<columns),uniform="nav" if i<columns else "")
                b.grid(row=i//columns,column=i%columns,sticky="ew",padx=1)

    def choose(self,right):
        self.right=right
        self.arrange(self.content.winfo_width())
        for i,b in enumerate(self.nav_buttons[:2]):
            b.configure(fg=BLUE if i==int(right) else TXT)
        if not right:
            self.column.canvas.yview_moveto(0)
            self.prompt.focus_set()
        else:
            self.image.focus_set()
        self.schedule()

    def option_labels(self):
        labels={
            "tr":("Ayarlar","Üretim","Sistem ve kayıtlar","Seçili görsel"),
            "de":("Einstellungen","Erstellen","System und Protokoll","Auswahl"),
            "ko":("설정","생성","시스템 및 로그","선택한 이미지")
        }.get(T.code,("Settings","Generation","System and logs","Selected image"))
        self.options_button.config(text="⚙  "+labels[0])
        self.back.config(text="‹  "+self.l[17])
        for b,text in zip(self.sections,labels[1:]):
            b.config(text=text)

    def details(self,section=0):
        self.a.options.place(x=0,y=0,relwidth=1,relheight=1)
        self.a.options.lift()
        for i,(pane,btn) in enumerate(zip(self.a.option_pages,self.sections)):
            if i==section:
                pane.grid(row=1,column=0,sticky="nsew")
            else:
                pane.grid_remove()
            btn.config(fg=BLUE if i==section else TXT)
        self.sections[section].focus_set()

    def home(self):
        self.a.options.place_forget()
        self.refresh_model()
        self.schedule()
        self.choose(self.right)

    def field(self,parent,var,items,callback=None):
        k=KeyCombo(parent,var,items,width=12,on_change=callback)
        k.cb.pack(fill="x",pady=(5,7),ipady=3)
        self.a.combos.append(k)
        return k

    def peer(self,parent,original,height):
        w=tk.Text(parent)
        name=str(w)
        w.tk.call("destroy",name)
        original.tk.call(original._w,"peer","create",name,"-height",height,"-width",8,"-wrap","word",
                         "-background","#303236","-foreground",TXT,"-insertbackground",TXT,"-font",self.f.n10,
                         "-selectbackground","#28554D","-padx",10,"-pady",8,"-relief","flat",
                         "-highlightthickness",1,"-highlightbackground","#43464B","-highlightcolor",BLUE)
        w.pack(fill="x",pady=(4,8))
        return w

    def settings(self,parent):
        a=self.a
        primary=StudioPanel(parent,"#0D705B",radius=10,pad=4)
        primary.configure(height=49)
        primary.pack(side="bottom",fill="x",pady=(10,0))
        self.start=tk.Button(primary.inner,command=a.bs.invoke,text="✧  "+self.l[13],font=self.f.b12,
                             bg="#0D705B",fg="white",activebackground="#13856D",activeforeground="white",
                             relief="flat",bd=0,cursor="hand2")
        self.start.pack(fill="both",expand=True)
        actions=tk.Frame(parent,bg=FRM)
        actions.pack(side="bottom",fill="x",pady=(5,0))
        self.enqueue=self.action(actions,"",a.enqueue_generation)
        self.enqueue.pack(side="left",expand=True,fill="x")
        self.queue_btn=self.action(actions,"",a.show_queue)
        self.queue_btn.pack(side="right",expand=True,fill="x")
        self.bar=ttk.Progressbar(parent,maximum=100)
        self.bar.pack(side="bottom",fill="x",pady=(6,0))
        self.column=ScrollColumn(parent,FRM)
        self.column.outer.pack(fill="both",expand=True)
        box=self.column.inner
        self.label(box,self.l[1]).pack(fill="x",pady=(3,0))
        self.models=self.field(box,a.v_model,a._image_model_items)
        head=tk.Frame(box,bg=FRM)
        head.pack(fill="x",pady=(5,0))
        self.label(head,self.l[2]).pack(side="left")
        dark_check(head,a.v_use_llm,self.f,fg=BLUE).pack(side="right")
        self.label(head,"Ollama",self.f.n9,BLUE).pack(side="right")
        self.prompt=self.peer(box,a.txt_prompt,4)
        self.neg=self.peer(box,a.txt_extra,2)
        self.neg.pack_forget()
        self.neg_button=self.action(box,"＋  "+self.l[3],self.toggle_negative)
        self.neg_button.pack(fill="x")
        ttk.Separator(box).pack(fill="x",pady=9)
        self.label(box,self.l[4]).pack(fill="x")
        row=tk.Frame(box,bg=FRM)
        row.pack(fill="x",pady=(6,10))
        self.ratios=[]
        for n,(name,aspect,orient) in enumerate([("1:1","1:1","landscape"),("4:3","4:3","landscape"),("16:9","16:9","landscape"),("9:16","16:9","portrait")]):
            row.columnconfigure(n,weight=1,uniform="ratio")
            b=tk.Button(row,text=["□","▭","▬","▯"][n]+"\n"+name,command=lambda x=aspect,y=orient:self.ratio(x,y),
                        font=self.f.b10,relief="flat",bd=0,bg=BTN,fg=TXT,pady=6,activebackground="#28554D",activeforeground=BLUE)
            b.grid(row=0,column=n,sticky="ew",padx=3)
            self.ratios.append((b,aspect,orient))
        row=tk.Frame(box,bg=FRM)
        row.pack(fill="x")
        for n,(name,var,items) in enumerate(((self.l[5],a.v_res,a._res_items),(self.l[6],a.v_quality,a._quality_items))):
            cell=tk.Frame(row,bg=FRM)
            row.columnconfigure(n,weight=1,uniform="two")
            cell.grid(row=0,column=n,sticky="ew",padx=2)
            self.label(cell,name).pack(fill="x")
            self.field(cell,var,items)
        self.pixels=self.label(box,"",self.f.n9,LBL)
        self.pixels.pack(fill="x")
        a.size_controls(box).pack(fill="x",pady=3)
        self.local_labels=[]
        self.fields={}
        def named(widget,key):
            self.local_labels.append((widget,key))
            widget.configure(text=t(key).strip().rstrip(":"))
            return widget

        def row():
            r=tk.Frame(box,bg=FRM)
            r.pack(fill="x",pady=3)
            return r

        def group(key):
            bar=row()
            named(self.label(bar,"",self.f.b10,BLUE),key).pack(side="left")
            tk.Frame(bar,bg="#43464B",height=1).pack(side="left",fill="x",expand=True,padx=(10,0))

        def pair(*specs):
            line=row()
            for i,(key,var,items,fn) in enumerate(specs):
                line.columnconfigure(i,weight=1,uniform="fields")
                cell=tk.Frame(line,bg=FRM)
                cell.grid(row=0,column=i,sticky="ew",padx=(0,5) if not i else (5,0))
                named(self.label(cell,"",self.f.b9,LBL),key).pack(fill="x")
                self.fields[key]=self.field(cell,var,items,fn)

        tools=row()
        tools.columnconfigure((0,1),weight=1,uniform="tools")
        self.lora=self.action(tools,"＋  LoRA",a.b_lora.invoke)
        self.tuning=self.action(tools,"›  "+self.l[7],a.b_adv.invoke)
        for i,button in enumerate((self.lora,self.tuning)):
            button.configure(bg=BTN,highlightbackground="#45494D")
            button.bind("<Leave>",lambda e:e.widget.configure(bg=BTN))
            button.grid(row=0,column=i,sticky="ew",padx=2)
        line=row()
        self.count_label=self.label(line,t("lbl_count"),self.f.b9,LBL)
        self.count_label.pack(side="left")
        ttk.Combobox(line,textvariable=a.v_count,values=[str(i) for i in range(1,9)],state="readonly",width=4).pack(side="left",padx=(5,12))
        self.orientation=KeyCombo(line,a.v_orient,a._orient_items,width=8)
        self.aspect=KeyCombo(line,a.v_aspect,a._aspect_items,width=7)
        a.combos.extend((self.orientation,self.aspect))
        self.aspect.cb.pack(side="left",expand=True,fill="x",padx=(0,6))
        self.orientation.cb.pack(side="left",expand=True,fill="x")
        group("dev_lbl")
        self.hardware=self.label(box,"",self.f.n9,LBL)
        self.hardware.config(justify="left",wraplength=300)
        self.hardware.pack(fill="x",pady=(1,6))
        pair(("lbl_img_host",a.v_image_host,a._image_host_items,a.on_image_host_change),
             ("profile_lbl",a.v_profile,a._profile_items,None))
        self.profile=self.label(box,"",self.f.n9,WARN)
        self.profile.configure(justify="left",wraplength=300)
        self.profile.pack(fill="x",pady=(0,6))
        pair(("lbl_llm",a.v_llm,a._prompt_llm_items,None),
             ("lbl_translator",a.v_translator,a._translator_items,None))
        network=row()
        named(self.label(network,"",self.f.b9,LBL),"lbl_llm_server").pack(side="left")
        self.host=KeyCombo(network,a.v_llm_host,a._host_items,width=7,on_change=a.on_host_change)
        a.combos.append(self.host)
        self.host.cb.pack(side="left",expand=True,fill="x",padx=(8,3),ipady=3)
        self.scan=named(self.action(network,"",a.b_scan.invoke),"btn_scan")
        self.scan.pack(side="right")
        named(self.action(network,"",a.b_net.invoke),"btn_net_server").pack(side="right")
        self.network=self.label(box,"",self.f.n9,GREEN)
        self.network.configure(justify="left")
        self.network.pack(fill="x")
        self.show_prompt=named(dark_check(box,a.v_show_prompt,self.f,bg=FRM),"show_prompt")
        self.show_prompt.pack(fill="x")
        face=row()
        self.fix=named(dark_check(face,a.v_detailer,self.f,bg=FRM),"use_detailer")
        self.fix.pack(side="left")
        named(self.action(face,"",a.b_refine.invoke),"btn_refine_panel").pack(side="right")
        output=row()
        self.output_title=self.label(output,re.sub(r"^\s*\d+[.)]\s*", "", t("sec2")),self.f.b10,BLUE)
        self.output_title.pack(side="left")
        self.language=ttk.Combobox(output,textvariable=a.v_lang,values=list(LANGS.keys()),state="readonly",width=12)
        self.language.pack(side="right")
        self.language.bind("<<ComboboxSelected>>",lambda e:a.on_lang())
        folder=row()
        named(self.action(folder,"",a.b_open.invoke),"btn_open_folder").pack(side="right")
        named(self.action(folder,"",a.b_out.invoke),"btn_folder").pack(side="right")
        self.path=tk.Entry(folder,textvariable=a.v_outdir,state="readonly",readonlybackground=CANVAS_BG,
                           bd=0,highlightthickness=0,fg=LBL,font=self.f.n9,width=8)
        self.path.pack(side="left",fill="x",expand=True,ipady=6)
        self.shutdown=named(dark_check(box,a.v_shutdown,self.f,fg=WARN,bg=FRM),"chk_shutdown")
        self.shutdown.pack(fill="x",pady=(0,5))
        group("log_title")
        self.log=self.peer(box,a.txt_log,4)
        self.log.configure(state="disabled",font=self.f.mono,bg=CANVAS_BG,fg="#9CDCCB",highlightthickness=0)
        self.log.pack_configure(fill="both",expand=True,pady=(2,0))
        def size_labels(e):
            width=max(160,e.width-12)
            for label in (self.hardware,self.profile,self.network,self.show_prompt,self.shutdown):
                label.config(wraplength=width)
        box.bind("<Configure>",size_labels,add="+")

        for var in (a.v_aspect,a.v_orient,a.v_res,a.v_custom_size,a.v_custom_w,a.v_custom_h):
            var.trace_add("write",lambda *_:self.root.after_idle(self.refresh_model))

    def ratio(self,aspect,orient):
        self.a.v_custom_size.set(False)
        self.a.v_aspect.set(aspect)
        self.a.v_orient.set(orient)

    def toggle_negative(self):
        if self.neg.winfo_manager():
            self.neg.pack_forget()
        elif self.a.model().get("neg"):
            self.neg.pack(after=self.neg_button,fill="x",pady=4)

    def refresh_model(self):
        a=self.a
        m=a.model()
        self.models.refresh()
        if not m:
            return
        if not m.get("neg"):
            self.neg.pack_forget()
        self.neg_button.configure(state="normal" if m.get("neg") else "disabled",
                                  text="＋  "+self.l[3] if m.get("neg") else t("sec5_na",name=m["name"]),wraplength=285)
        x,y=a.v_aspect.get(),a.v_orient.get()
        for b,aspect,orient in self.ratios:
            on=x==aspect and (x=="1:1" or y==orient)
            b.configure(bg="#254C43" if on else BTN,fg=BLUE if on else TXT)
        w,h=core.compute_size(m["base_px"],x,y,a.v_res.get())
        self.pixels.config(text=self.a.size_text() if self.a.v_custom_size.get() else f"{w} × {h} px" if "auto" not in (x,y) else t("auto"))

    def gallery(self,parent):
        a=self.a
        head=tk.Frame(parent,bg=FRM)
        head.pack(fill="x")
        self.preview_title=self.label(head,self.l[8],self.f.b12)
        self.preview_title.pack(side="left")
        self.selection=self.action(head,"•••  "+self.sections[2]["text"],lambda:self.details(2))
        self.selection.pack(side="right")
        self.action(head,self.l[14],a.b_show.invoke).pack(side="right")
        try:
            import ails_comfy
            from types import SimpleNamespace
            ails_comfy.monitor(a).bar(parent,SimpleNamespace(FRM=FRM,BLUE=BLUE,TXT=TXT,BG=BG,VIDEO_MOD=VIDEO_MOD),True)
        except Exception:
            a._comfy_failure()
            tk.Label(parent, text=t("comfy_unavailable"), bg=FRM, fg=WARN, wraplength=400).pack(fill="x")
        if a.b_edit:
            self.action(head,EDITOR.gallery_text(),a.b_edit.invoke).pack(side="right")
        self.shortcuts=[]
        for original in (a.b_reuse,a.b_copy,a.b_up,a.b_refine_gal,*(b for m,b in a.pro_gal_btns if m is not EDITOR)):
            button=self.action(head,"",original.invoke)
            self.shortcuts.append((original,button))
        def fit_shortcuts(event=None):
            available=head.winfo_width()-sum(b.winfo_reqwidth() for b in head.pack_slaves() if b not in [x[1] for x in self.shortcuts])-20
            for original,b in self.shortcuts:
                text=original.cget("text")
                if text!=b["text"]:
                    b.config(text=text)
                if b.winfo_reqwidth()<=available:
                    if not b.winfo_manager():
                        b.pack(side="right")
                    available-=b.winfo_reqwidth()
                else:
                    b.pack_forget()
        head.bind("<Configure>",fit_shortcuts)
        self.fit_shortcuts=fit_shortcuts
        strip=tk.Frame(parent,bg=FRM)
        strip.pack(side="bottom",fill="x")
        self.gallery_title=self.label(strip,self.l[9])
        self.gallery_title.pack(fill="x",pady=5)
        self.strip=GalleryGrid(strip,a)
        self.strip.pack(fill="x")
        parent.bind("<Configure>",lambda e:self.strip.config(height=max(100,int(e.height*.38))),add="+")
        self.meta=self.label(parent,"",self.f.n9,LBL)
        self.meta.pack(side="bottom",fill="x",pady=5)
        self.image=tk.Canvas(parent,background=CANVAS_BG,width=1,height=1,highlightthickness=0)
        self.image.pack(fill="both",expand=True,pady=(5,0))
        self.image.bind("<Configure>",lambda _:self.schedule())

    def schedule(self):
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending=self.root.after(110,self.paint)

    def paint(self):
        self.pending=None
        if not self.image.winfo_ismapped():
            return
        from PIL import Image,ImageTk,ImageOps,ImageDraw
        a=self.a
        w,h=self.image.winfo_width(),self.image.winfo_height()
        if min(w,h)<4:
            return
        self.image.delete("all")
        self.photos=[]
        self.meta.config(text="")
        it=a.selected_item()
        if it:
            try:
                with Image.open(it["path"]) as im:
                    size=im.size
                    if im.width>w or im.height>h:
                        im.thumbnail((w,h),Image.Resampling.LANCZOS,reducing_gap=2.0)
                        display=im.convert("RGB")
                    else:
                        display=ImageOps.contain(im.convert("RGB"),(w,h),Image.Resampling.LANCZOS)
                self.photos.append(ImageTk.PhotoImage(display))
                self.image.create_image(w//2,h//2,image=self.photos[-1])
                self.meta.config(text=f"{size[0]} × {size[1]}   ·   Seed {it['meta'].get('seed','—')}   ·   {os.path.basename(it['path'])}")
            except (OSError,ValueError):
                self.image.create_text(w//2,h//2,text=os.path.basename(it["path"]),fill=LBL)
        else:
            self.image.create_text(w//2,h//2,text=self.l[16],font=self.f.b11,fill=LBL)

    def update(self):
        a=self.a
        if self.lang!=T.code:
            self.lang=T.code
            self.l=self.titles[T.code]
            self.option_labels()
            for widget,prefix,index in self.translated:
                widget.config(text=prefix+self.l[index])
            self.output_title.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec2")))
            a.queue_changed()
            self.count_label.config(text=t("lbl_count"))
            for widget,key in self.local_labels:
                widget.configure(text=t(key).strip().rstrip(":"))
            self.selection.config(text="•••  "+self.sections[2]["text"])
            self.last=None
            self.root.after_idle(self.fit_shortcuts)
            self.refresh_model()
            self.root.after_idle(lambda: self.resize(self.content.winfo_width()))
        stamp=(len(a.gallery),a.sel_index,id(a.selected_item()))
        if stamp!=self.last:
            self.last=stamp
            self.gallery_title.config(text=f"{self.l[9]}   ·   {len(a.gallery)}")
            self.schedule()
        self.lora.configure(text="＋  LoRA    "+str(len(a.st.get("loras",[]))))
        for source,target in ((a.lbl_hw,self.hardware),(a.lbl_prof_info,self.profile),(a.lbl_net,self.network)):
            text=source.cget("text")
            if text!=target.cget("text"):
                target.configure(text=text)
        for original,button in self.shortcuts:
            state="disabled" if original.instate(["disabled"]) else "normal"
            if button.cget("state")!=state:
                button.configure(state=state)
        self.scan.configure(state="disabled" if a.b_scan.instate(["disabled"]) else "normal")
        self.bar.configure(value=float(a.pg["value"]))
        caption=a.queue_words()[5] if a.queue_paused and a.waiting else "✧  "+self.l[13]
        self.start.configure(text=t("btn_stop") if a.running() else caption,bg=RED if a.running() else "#0D705B")
        self.root.after(400,self.update)

    def memory(self):
        hw=self.a.hw
        def sample():
            total=hw.ram_total_gb
            ram=core.ram_available_gb()
            gpu=None
            if core.gpu_ready(hw) and "torch" in sys.modules:
                try:
                    torch=sys.modules["torch"]
                    if hw.backend=="mps":
                        gpu=(torch.mps.driver_allocated_memory()/core.GB,torch.mps.recommended_max_memory()/core.GB)
                    elif hw.backend=="xpu":
                        gpu=(torch.xpu.memory_allocated(hw.gpu_index)/core.GB,hw.vram_gb)
                    else:
                        free,capacity=torch.cuda.mem_get_info(hw.gpu_index)
                        gpu=((capacity-free)/core.GB,capacity/core.GB)
                except Exception:
                    gpu=None
            self.a.post(self.display_memory, (total-ram,total) if total and ram is not None and ram>=0 else None,gpu)
        threading.Thread(target=sample,daemon=True).start()

    def display_memory(self,ram,gpu):
        for title,(label,meter),pair in zip(("RAM","MPS" if self.a.hw.backend=="mps" else "VRAM"),self.meters,(ram,gpu)):
            label.config(text=f"{title}  {pair[0]:.1f} / {pair[1]:.1f} GB" if pair else title+"  —")
            meter.config(value=100*pair[0]/pair[1] if pair and pair[1] else 0)
        self.root.after(3000,self.memory)




class ImageStudio:
    def __init__(self, root, paths):
        self.r = root
        self.paths = paths
        self.st = load_settings(paths)
        T.set(LANGS[self.st["lang"]])
        ensure_en_json()
        self.log_file = os.path.join(paths.logs, "ails.log")

        self.f = Fonts(root)
        self.f.apply_lang(T.code)
        appearance(root,paths)
        set_dark(root, self.f)
        self.r.title(f"{APP_NAME} v{APP_VERSION}{APP_EDITION}")
        fit_window(self.r, 1480, 1000, 1200, 820)
        self._set_icon()

        self.hw = core.detect_hardware()
        self.engine_info = core.engine_status(paths)
        core.apply_engine_info(self.hw,self.engine_info)
        self.clients = {}
        self.engine = core.ImageEngine()
        self.q = queue.Queue()
        self.abort = threading.Event()
        self.job = None
        self.llm_installed = {}
        self.llm_loc = None
        self.gallery = []
        self.sel_index = None
        self.gallery_views = []
        self.gallery_index = {}
        self.preview_ref = None
        self.adv_win = None
        self.style_win = None
        self.edit_win = None
        self.video_win = None
        self.aiup_win = None
        self.refine_win = None
        self.model_panel = None
        self.train_state = {"on": False}
        self.plan_missing = []
        _pro_ns = _ProNS(globals())
        ails_refine.attach(_pro_ns)
        for _m in PRO_MODULES + ([JUDGE] if JUDGE is not None else []):
            _m.attach(_pro_ns)
        _lic_models = list(core.IMAGE_MODELS) + [m for pm in PRO_MODULES for m in getattr(pm, "LICENSE_MODELS", ())]
        threading.Thread(target=core.ensure_license_copies, args=(paths.models, _lic_models), daemon=True).start()
        self.lora_win = None
        self.after_job = None
        self.waiting=[]
        self.active_request=None
        self.queue_paused=False
        self.request_number=0
        self.closing=False
        self.ratings = core.load_feedback(paths, with_scores=True)
        self.combos = []
        self._shutdown_active = False
        core.NET_RETRY_HOOK = lambda n, m, w: self.log(t("log_net_retry", n=n, m=m, s=w))
        self._prev_host = self.st["llm_host"]
        self._prev_image_host = self.st["image_host"]
        self.remote = None
        self.api_server = None
        self._srv_captioner = None
        self._api_job = None

        self._init_vars()
        self._build()
        self._restore_tuning(self._qmodel, initial=True)
        self.apply_lang()
        self.autofit()
        self.r.protocol("WM_DELETE_WINDOW", self.on_close)
        self.r.after(60, self._poll)
        self._load_existing_gallery()
        self.log(t("log_start", app=APP_NAME, ver=APP_VERSION + APP_EDITION))
        for _name, _err in PRO_ERRORS:
            self._write_file_log(f"{_name} could not be loaded:\n" + _err)
        self.log(t("log_data", path=paths.root))
        self.log(t("log_hw", txt=self._hw_text()))
        if IS_WIN and 0 <= self.hw.pagefile_gb < 4:
            self.log(t("log_pagefile_warn"))
        self.start_job("setup", self.job_setup)
        if self.st["api"].get("enabled"):
            self.r.after(800, self.start_api_server)
        if self.st["image_host"] != "local":
            self.r.after(2500, self._auto_connect_image_host)

    def _watch_monitor(self, e=None):
        if e is not None and e.widget is not self.r:
            return
        if getattr(self, "_mon_after", None):
            try:
                self.r.after_cancel(self._mon_after)
            except Exception:
                pass
        self._mon_after = self.r.after(500, self._monitor_check)

    def _monitor_check(self):
        self._mon_after = None
        area = work_area(self.r)
        if area != getattr(self, "_fit_area", None):
            self.autofit(place=False)

    def autofit(self, place=True):
        r = self.r
        area = work_area(r)
        self._fit_area = area
        x0, y0, aw, ah = area
        ah = max(240, ah - FRAME_H)
        aw = max(320, aw - FRAME_W)
        r.minsize(min(780,aw),min(ah,480))
        if place:
            w = min(max(int(r.winfo_width()), 1480 if aw >= 1480 else aw), aw)
            h = min(1000, ah)
            r.geometry(f"{w}x{h}+{x0 + max(0, (aw - w) // 2)}+{y0}")
            if IS_WIN and (aw < 1480 or ah < 900):
                try:
                    r.state("zoomed")
                except Exception:
                    pass
        else:
            cw, ch = int(r.winfo_width()), int(r.winfo_height())
            if cw > aw or ch > ah:
                r.geometry(f"{min(cw, aw)}x{min(ch, ah)}+{x0}+{y0}")
        if not getattr(self, "_mon_bound", False):
            r.bind("<Configure>", self._watch_monitor, add="+")
            self._mon_bound = True
        r.update_idletasks()

    def _init_vars(self):
        s = self.st
        self.v_lang = tk.StringVar(value=s["lang"])
        self.v_model = tk.StringVar(value=s["model"])
        self.v_image_host = tk.StringVar(value=s["image_host"])
        self.v_llm = tk.StringVar(value=s["llm"])
        self.v_llm_host = tk.StringVar(value=s["llm_host"])
        self.v_translator = tk.StringVar(value=s.get("translator", "") or "")
        self.v_profile = tk.StringVar(value=s["profile"])
        self.v_use_llm = tk.BooleanVar(value=s["use_llm"])
        self.v_show_prompt = tk.BooleanVar(value=s["show_prompt"])
        self.v_aspect = tk.StringVar(value=s["aspect"])
        self.v_orient = tk.StringVar(value=s["orient"])
        self.v_res = tk.StringVar(value=s["res"])
        self.v_custom_size=tk.BooleanVar(value=False)
        self.v_custom_w=tk.StringVar(value="1024")
        self.v_custom_h=tk.StringVar(value="1024")
        self.v_quality = tk.StringVar(value=s["quality"])
        self.v_creat = tk.IntVar(value=int(s["creativity"]))
        self.v_creat_auto = tk.BooleanVar(value=s["creativity_auto"])
        self.v_seed_random = tk.BooleanVar(value=s["seed_random"])
        self.v_seed = tk.StringVar(value=str(s["seed"]))
        self.v_count = tk.StringVar(value=str(s["count"]))
        self.v_outdir = tk.StringVar(value=s["output_dir"])
        self.v_steps_manual = tk.StringVar(value=str(s["steps_manual"]))
        self.v_sampler = tk.StringVar(value=s["sampler"])
        self.v_hires = tk.StringVar(value=s["hires"])
        self.v_detailer = tk.BooleanVar(value=bool(s["detailer"]))
        self.v_face_panel = tk.BooleanVar(value=bool(s["face_panel_auto"]))
        self._face_lora_sig = None
        self.v_auto_neg = tk.BooleanVar(value=bool(s["auto_neg"]))
        self.v_save_base = tk.BooleanVar(value=bool(s["save_base"]))
        self.v_pref_auto = tk.BooleanVar(value=bool(s["pref_auto"]))
        self.v_pref_weight = tk.DoubleVar(value=float(s["pref_weight"]))
        self.v_manage = tk.StringVar(value="engine" if not self.engine_info else "img:" + s["model"])
        self.v_shutdown = tk.BooleanVar(value=False)
        self.v_status = tk.StringVar(value="")
        for v in (self.v_model, self.v_profile, self.v_res):
            v.trace_add("write", lambda *a: self.update_profile_info())
        self.v_model.trace_add("write", lambda *a: self.update_lora_label())
        self._qmodel = self.v_model.get()
        self.v_model.trace_add("write", lambda *a: self._swap_quality())
        self.v_shutdown.trace_add("write", lambda *a: (not self.v_shutdown.get()) and self._cancel_shutdown())

    def _tuning_vars(self):
        return {"steps": (self.v_steps_manual,"0"), "sampler": (self.v_sampler,"auto"),
                "hires": (self.v_hires,"auto"), "auto_neg": (self.v_auto_neg,True),
                "detail": (self.v_detailer,False), "creativity": (self.v_creat,5),
                "auto_cfg": (self.v_creat_auto,True)}

    def _keep_tuning(self, key):
        if not hasattr(self, "txt_extra"):
            return
        entry = {k:v.get() for k,(v,_) in self._tuning_vars().items()}
        entry["steps"] = str(self._steps_manual())
        entry["negative"] = self.txt_extra.get("1.0","end-1c")
        self.st.setdefault("model_tuning", {})[key] = entry

    def _restore_tuning(self, key, initial=False):
        if not hasattr(self, "txt_extra"):
            return
        entry = self.st.get("model_tuning",{}).get(key,{})
        if not initial or entry:
            for k,(v,default) in self._tuning_vars().items():
                v.set(entry.get(k,default))
        self.txt_extra.configure(state="normal")
        self.txt_extra.delete("1.0","end")
        if self.model().get("neg"):
            self.txt_extra.insert("1.0",entry.get("negative",""))
        self._sync_step5()

    def _swap_quality(self):
        new = self.v_model.get()
        if new == self._qmodel:
            return
        qb = self.st.setdefault("quality_by_model", {})
        qb[self._qmodel] = self.v_quality.get()
        self._keep_tuning(self._qmodel)
        self._qmodel = new
        self.v_quality.set(qb.get(new, "auto"))
        self._restore_tuning(new)

    def _collect_settings(self):
        self._keep_tuning(self.v_model.get())
        self.st.setdefault("quality_by_model", {})[self.v_model.get()] = self.v_quality.get()
        self.st.update({
            "lang": self.v_lang.get(), "model": self.v_model.get(), "llm": self.v_llm.get(),
            "translator": self.v_translator.get(),
            "llm_host": self.v_llm_host.get() if self.v_llm_host.get() != "manual" else self._prev_host,
            "profile": self.v_profile.get(), "use_llm": self.v_use_llm.get(), "show_prompt": self.v_show_prompt.get(),
            "aspect": self.v_aspect.get(), "orient": self.v_orient.get(), "res": self.v_res.get(),
            "quality": self.v_quality.get(), "creativity": self.v_creat.get(), "creativity_auto": self.v_creat_auto.get(),
            "seed_random": self.v_seed_random.get(), "seed": self.v_seed.get(), "count": self.v_count.get(),
            "output_dir": self.v_outdir.get(), "steps_manual": self._steps_manual(), "sampler": self.v_sampler.get(),
            "hires": self.v_hires.get(), "detailer": self.v_detailer.get(), "face_panel_auto": self.v_face_panel.get(),
            "auto_neg": self.v_auto_neg.get(), "save_base": self.v_save_base.get(),
            "pref_auto": self.v_pref_auto.get(), "pref_weight": round(float(self.v_pref_weight.get()), 2),
            "image_host": self.v_image_host.get() if self.v_image_host.get() != "manual" else self._prev_image_host,
        })
        return self.st

    def _steps_manual(self):
        try:
            return max(0, min(core.MAX_STEPS, int(str(self.v_steps_manual.get()).strip() or 0)))
        except (TypeError, ValueError):
            return 0

    def save(self):
        save_settings(self.paths, self._collect_settings())

    def _set_icon(self):
        apply_window_icon(self.r)

    def _labelframe(self, parent, row, sticky="ew", pady=3, weight=None):
        lf = ttk.LabelFrame(parent)
        lf.grid(row=row, column=0, sticky=sticky, padx=12, pady=pady)
        if weight is not None:
            parent.grid_rowconfigure(row, weight=weight)
        return lf

    def _build(self):
        self.options = tk.Frame(self.r, bg=BG)
        self.options.columnconfigure(0, weight=1)
        self.options.rowconfigure(1, weight=1)
        self.option_bar = tk.Frame(self.options, bg=FRM)
        self.option_bar.grid(row=0,column=0,sticky="ew",padx=12,pady=8)
        self.option_pages = []
        surfaces = []
        for i in range(3):
            pane = tk.Frame(self.options,bg=BG)
            self.option_pages.append(pane)
            surface = scroll_surface(pane, min_width=350 if i==2 else 0)
            surface.columnconfigure(0,weight=1)
            surfaces.append(surface)
        generate, left, right = surfaces
        dev = tk.Frame(left, bg=DEV_BG, highlightthickness=1, highlightbackground=DEV_BORDER)
        dev.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))
        dev.grid_columnconfigure(2, weight=1)
        self.lbl_dev = tk.Label(dev, bg=DEV_BG, fg=BLUE, font=self.f.b9)
        self.lbl_dev.grid(row=0, column=0, sticky="nw", padx=(10, 6), pady=(5, 0))
        self.lbl_hw = tk.Label(dev, bg=DEV_BG, fg=TXT, font=self.f.b9, anchor="w", justify="left", wraplength=600)
        self.lbl_hw.grid(row=0, column=1, columnspan=2, sticky="w", pady=(5, 0))
        self.lbl_prof = tk.Label(dev, bg=DEV_BG, fg=BLUE, font=self.f.b9)
        self.lbl_prof.grid(row=1, column=0, sticky="w", padx=(10, 6), pady=5)
        kc = KeyCombo(dev, self.v_profile, self._profile_items, width=22)
        kc.cb.grid(row=1, column=1, sticky="w", pady=5)
        self.combos.append(kc)
        self.lbl_prof_info = tk.Label(dev, bg=DEV_BG, fg=WARN, font=self.f.b9, anchor="w", justify="left", wraplength=430)
        self.lbl_prof_info.grid(row=1, column=2, sticky="w", padx=(8, 8), pady=5)

        left = generate
        self.l1 = self._labelframe(left, 3, sticky="nsew", weight=2)
        opt = tk.Frame(self.l1, bg=BG)
        opt.pack(side="bottom", fill="x", padx=6, pady=(0, 3))
        self.chk_llm = dark_check(opt, self.v_use_llm, self.f, fg=GREEN)
        self.chk_llm.pack(side="left")
        self.chk_show = dark_check(opt, self.v_show_prompt, self.f, fg=WARN)
        self.chk_show.pack(side="left", padx=(12, 0))
        self.chk_detail = dark_check(opt, self.v_detailer, self.f, fg=BLUE)
        self.chk_detail.pack(side="left", padx=(12, 0))
        self.b_refine = ttk.Button(opt, command=self.open_refine)
        self.b_refine.pack(side="left", padx=(8, 0))
        lrow = tk.Frame(self.l1, bg=BG)
        lrow.pack(side="bottom", fill="x", padx=6, pady=(0, 2))
        self.b_lora = ttk.Button(lrow, command=self.open_lora_picker)
        self.b_lora.pack(side="left")
        self.lbl_loras = tk.Label(lrow, bg=BG, fg=BLUE, font=self.f.n9, anchor="w", justify="left", wraplength=560)
        self.lbl_loras.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.txt_prompt = tk.Text(self.l1, height=3, font=self.f.n10, bg=FRM, fg=TXT, insertbackground=TXT,
                                  wrap="word", relief="flat")
        self.txt_prompt.pack(fill="both", expand=True, padx=10, pady=(4, 2))

        self.l2 = self._labelframe(surfaces[1], 4)
        self.lbl_out = ttk.Label(self.l2, textvariable=self.v_outdir)
        self.lbl_out.configure(wraplength=440)
        self.lbl_out.pack(side="left", padx=10, pady=4)
        self.b_open = ttk.Button(self.l2, command=lambda: self.open_path(self.v_outdir.get()))
        self.b_open.pack(side="right", padx=(2, 10), pady=3)
        self.b_out = ttk.Button(self.l2, command=self.choose_outdir)
        self.b_out.pack(side="right", padx=4, pady=3)

        self.l3 = self._labelframe(left, 5)
        row3 = tk.Frame(self.l3, bg=BG)
        row3.pack(fill="x", padx=6, pady=4)
        self.lbl_aspect = tk.Label(row3, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_aspect.pack(side="left", padx=(4, 2))
        kc = KeyCombo(row3, self.v_aspect, self._aspect_items, width=9)
        kc.cb.pack(side="left")
        self.combos.append(kc)
        self.lbl_orient = tk.Label(row3, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_orient.pack(side="left", padx=(10, 2))
        kc = KeyCombo(row3, self.v_orient, self._orient_items, width=10)
        kc.cb.pack(side="left")
        self.combos.append(kc)
        self.lbl_res = tk.Label(row3, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_res.pack(side="left", padx=(10, 2))
        kc = KeyCombo(row3, self.v_res, self._res_items, width=9)
        kc.cb.pack(side="left")
        self.combos.append(kc)
        self.lbl_count = tk.Label(row3, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_count.pack(side="left", padx=(10, 2))
        self.cb_count = ttk.Combobox(row3, textvariable=self.v_count, values=[str(i) for i in range(1, 9)],
                                     state="readonly", width=3)
        self.cb_count.pack(side="left")
        self.b_adv = ttk.Button(row3, command=self.open_advanced)
        self.b_adv.pack(side="right", padx=4)

        self.l4 = self._labelframe(left, 6)
        row4 = tk.Frame(self.l4, bg=BG)
        row4.pack(fill="x", padx=6, pady=(4, 2))
        self.lbl_imodel = tk.Label(row4, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_imodel.pack(side="left", padx=(4, 2))
        self.kc_model = KeyCombo(row4, self.v_model, self._image_model_items, width=32)
        self.kc_model.cb.pack(side="left")
        self.combos.append(self.kc_model)
        self.lbl_quality = tk.Label(row4, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_quality.pack(side="left", padx=(12, 2))
        self.kc_quality = KeyCombo(row4, self.v_quality, self._quality_items, width=18)
        self.kc_quality.cb.pack(side="left")
        self.combos.append(self.kc_quality)
        self.v_model.trace_add("write", lambda *a: self.kc_quality.refresh())
        self.lbl_llm = tk.Label(row4, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_llm.pack(side="left", padx=(12, 2))
        self.kc_llm = KeyCombo(row4, self.v_llm, self._prompt_llm_items, width=22)
        self.kc_llm.cb.pack(side="left", fill="x", expand=True)
        self.combos.append(self.kc_llm)
        row4b = tk.Frame(self.l4, bg=BG)
        row4b.pack(fill="x", padx=6, pady=(2, 0))
        self.lbl_llm_server = tk.Label(row4b, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_llm_server.pack(side="left", padx=(4, 2))
        self.kc_host = KeyCombo(row4b, self.v_llm_host, self._host_items, width=24, on_change=self.on_host_change)
        self.kc_host.cb.pack(side="left")
        self.combos.append(self.kc_host)
        self.b_scan = ttk.Button(row4b, command=self.on_scan)
        self.b_scan.pack(side="left", padx=(8, 2))
        self.b_help = ttk.Button(row4b, text="❔", width=3, command=self.on_remote_help)
        self.b_help.pack(side="left", padx=2)
        self.lbl_translator = tk.Label(row4b, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_translator.pack(side="left", padx=(12, 2))
        self.kc_tr = KeyCombo(row4b, self.v_translator, self._translator_items, width=20)
        self.kc_tr.cb.pack(side="left", fill="x", expand=True)
        self.combos.append(self.kc_tr)
        self.lbl_llm_loc = tk.Label(self.l4, bg=BG, fg="#A5A9AE", font=self.f.n9, anchor="w", justify="left", wraplength=680)
        self.lbl_llm_loc.pack(fill="x", padx=10, pady=(1, 2))
        row4c = tk.Frame(self.l4, bg=BG)
        row4c.pack(fill="x", padx=6, pady=(0, 4))
        self.lbl_img_host = tk.Label(row4c, bg=BG, fg=TXT, font=self.f.n9)
        self.lbl_img_host.pack(side="left", padx=(4, 2))
        self.kc_img_host = KeyCombo(row4c, self.v_image_host, self._image_host_items, width=24,
                                    on_change=self.on_image_host_change)
        self.kc_img_host.cb.pack(side="left")
        self.combos.append(self.kc_img_host)
        self.b_net = ttk.Button(row4c, command=self.open_network_window)
        self.b_net.pack(side="left", padx=(8, 2))
        self.lbl_net = tk.Label(row4c, bg=BG, fg="#A5A9AE", font=self.f.n9, anchor="w")
        self.lbl_net.pack(side="left", padx=(6, 2), fill="x", expand=True)

        self.l5 = self._labelframe(left, 7, sticky="nsew", weight=1)
        self.lbl_hint5 = tk.Label(self.l5, bg=BG, fg="#A5A9AE", font=self.f.n9, anchor="w", justify="left", wraplength=680)
        self.lbl_hint5.pack(side="bottom", fill="x", padx=10, pady=(0, 3))
        self.txt_extra = tk.Text(self.l5, height=2, font=self.f.n10, bg=FRM, fg=TXT, insertbackground=TXT,
                                 wrap="word", relief="flat")
        self.txt_extra.pack(fill="both", expand=True, padx=10, pady=(4, 1))
        self.v_model.trace_add("write", lambda *a: self._sync_step5())

        left = surfaces[1]
        self.l6 = self._labelframe(left, 8)
        row6 = tk.Frame(self.l6, bg=BG)
        row6.pack(fill="x", padx=6, pady=4)
        self.b_ddir = ttk.Button(row6, command=self.on_data_dir)
        self.b_ddir.pack(side="right", padx=(4, 4))
        self.b_del = ttk.Button(row6, command=self.on_delete)
        self.b_dl = ttk.Button(row6, command=self.on_download)
        self.kc_manage = KeyCombo(row6, self.v_manage, self._manage_items, width=40)
        self.combos.append(self.kc_manage)
        self.b_models = ttk.Button(row6, command=self.open_models)
        self.b_models.pack(side="left", fill="x", expand=True, padx=(4, 4))

        self.l7 = self._labelframe(left, 9)
        self.cb_lang = ttk.Combobox(self.l7, textvariable=self.v_lang, values=list(LANGS.keys()), state="readonly", width=22)
        self.cb_lang.pack(side="left", padx=10, pady=4)
        self.cb_lang.bind("<<ComboboxSelected>>", lambda e: self.on_lang())
        left = generate
        stf = ttk.Frame(left)
        stf.grid(row=10, column=0, sticky="ew", padx=12, pady=3)
        self.pg = ttk.Progressbar(stf, length=100, mode="determinate", maximum=100)
        self.pg.pack(fill="x", pady=2)
        info = ttk.Frame(stf)
        info.pack(fill="x")
        self.lbl_pct = ttk.Label(info, font=self.f.b10)
        self.lbl_pct.pack(side="left")
        self.lbl_counter = ttk.Label(info, font=self.f.b10)
        self.lbl_counter.pack(side="right")
        ttk.Label(info, textvariable=self.v_status, foreground=BLUE, font=self.f.b10, anchor="center").pack(
            side="left", fill="x", expand=True)

        act = tk.Frame(left, bg=BG)
        act.grid(row=11, column=0, sticky="ew", padx=12, pady=4)
        self.bs = tk.Button(act, bg=ORANGE, fg="white", relief="flat", bd=0, font=self.f.b12, command=self.on_start, cursor="hand2",
                            activebackground="#16836C", activeforeground="white")
        self.bs.pack(side="left", fill="x", expand=True, ipadx=20, ipady=6)
        self.chk_shutdown = dark_check(act, self.v_shutdown, self.f, fg=WARN)
        self.chk_shutdown.configure(font=self.f.b10)
        self.chk_shutdown.pack(side="right", padx=10)

        self.log_fr = self._labelframe(surfaces[1], 12, sticky="nsew", pady=(3, 10), weight=3)
        left.grid_rowconfigure(3, minsize=140)
        left.grid_rowconfigure(7, minsize=80)
        surfaces[1].grid_rowconfigure(12, minsize=160)
        sb = ttk.Scrollbar(self.log_fr, orient="vertical")
        self.txt_log = tk.Text(self.log_fr, height=5, bg="#161719", fg="#8DE0BE", font=self.f.mono,
                               yscrollcommand=sb.set, relief="flat", wrap="word")
        sb.config(command=self.txt_log.yview)
        sb.pack(side="right", fill="y", pady=5)
        self.txt_log.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)

        self.gal_fr = ttk.LabelFrame(right)
        self.gal_fr.grid(row=0, column=0, sticky="nsew")
        self.gal_fr.grid_columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        self.gal_fr.grid_rowconfigure(0, weight=1,minsize=170)
        self.lbl_preview = tk.Label(self.gal_fr, bg=CANVAS_BG, fg=LBL, font=self.f.b11, width=1,height=1)
        self.lbl_preview.grid(row=0, column=0, sticky="nsew", padx=8, pady=(6, 4))
        self.lbl_preview.bind("<Configure>", lambda e: self._schedule_preview())
        self.lbl_preview.bind("<Map>", lambda e: self._schedule_preview())
        meta_row = tk.Frame(self.gal_fr, bg=BG)
        meta_row.grid(row=1, column=0, sticky="ew", padx=(10, 8))
        meta_row.grid_columnconfigure(0, weight=1)
        self.lbl_meta = tk.Label(meta_row, bg=BG, fg=LBL, font=self.f.n9, anchor="w", justify="left", wraplength=520)
        self.lbl_meta.grid(row=0, column=0, sticky="ew")
        rate = tk.Frame(meta_row, bg=BG)
        rate.grid(row=0, column=1, sticky="ne", padx=(6, 0))
        self.b_like = ttk.Button(rate, width=4, command=lambda: self.on_rate(1))
        self.b_dislike = ttk.Button(rate, width=4, command=lambda: self.on_rate(-1))
        self.b_like.pack(side="left", padx=(0, 3))
        self.b_dislike.pack(side="left")
        self.v_score = tk.StringVar(value="—")
        self.cb_score = ttk.Combobox(rate, textvariable=self.v_score, values=["—"] + [str(i) for i in range(1, 11)],
                                     state="readonly", width=3)
        self.cb_score.pack(side="left", padx=(6, 0))
        self.cb_score.bind("<<ComboboxSelected>>", lambda e: self.on_score(self.v_score.get()))
        meta_row.bind("<Configure>", lambda e: self.lbl_meta.config(
            wraplength=max(140, e.width - rate.winfo_reqwidth() - 12)))
        acts = tk.Frame(self.gal_fr, bg=BG)
        acts.grid(row=2, column=0, sticky="ew", padx=8, pady=4)
        self._acts = acts
        self._act_rows = [tk.Frame(acts, bg=BG) for _ in range(4)]
        self.b_show = ttk.Button(acts, command=self.on_show_file)
        self.b_up = ttk.Button(acts, command=self.on_upscale)
        self.b_copy = ttk.Button(acts, command=self.on_copy_prompt)
        self.b_reuse = ttk.Button(acts, command=self.on_reuse)
        self.b_refine_gal = ttk.Button(acts, command=self.open_refine)
        self._act_btns = (self.b_show, self.b_up, self.b_copy, self.b_reuse, self.b_refine_gal)
        self.pro_gal_btns = []
        for m in PRO_MODULES:
            b = ttk.Button(acts, command=lambda m=m: self.on_pro_selected(m))
            self.pro_gal_btns.append((m, b))
            self._act_btns += (b,)
        self.b_edit = next((b for m, b in self.pro_gal_btns if m is EDITOR), None)
        self._act_sig = None
        acts.bind("<Configure>", lambda e: self._layout_actions())
        self._layout_actions(force_width=640)

        self.studio=GraphiteStudio(self)
        self.queue_changed()

    def _profile_items(self):
        return [("auto", t("prof_auto"))] + [(p, t("prof_" + p)) for p in core.PROFILES]

    def _aspect_items(self):
        return [("auto", t("auto"))] + [(a, a) for a in core.ASPECTS]

    def _orient_items(self):
        return [("auto", t("auto")), ("landscape", t("orient_landscape")), ("portrait", t("orient_portrait"))]

    def _res_items(self):
        return [("auto", t("auto")), ("low", t("res_low")), ("normal", t("res_normal")), ("high", t("res_high"))]

    def _quality_items(self):
        m = self.model()
        return [("auto", t("auto"))] + [(q, t("q_" + q))
                                        for q in core.QUALITIES]

    def _sampler_items(self):
        return [("auto", t("sampler_auto"))] + [(k, core.SAMPLER_NAMES[k]) for k in core.SAMPLERS if k != "auto"]

    def _hires_items(self):
        return [("auto", t("auto")), ("on", t("hires_on")), ("off", t("hires_off"))]

    def _image_model_items(self):
        h = self.v_image_host.get()
        if h not in ("local", "manual"):
            if not self.image_remote():
                return [(self.v_model.get(), t("img_host_connecting"))]
            return [(k, f"🌐 {m['name']}  [{core.BASE_LABELS.get(m.get('family'), m.get('family') or '')}]")
                    for k, m in self.remote["models"].items()]
        out = []
        for m in core.IMAGE_MODELS:
            ok = core.is_image_model_installed(self.paths.models, m)
            out.append((m["key"], f"{'✔' if ok else '⬇'} {m['name']}" + ("" if ok else "  " + t("not_installed"))))
        try:
            found, skipped = core.refresh_custom_models(self.paths)
        except Exception:
            self._write_file_log(traceback.format_exc())
            found, skipped = [], []
        for m in found:
            tag = core.BASE_LABELS.get(m["family"], m["family"])
            if m["family"] == "flux3":
                tag += " Distilled" if m.get("distilled") else " Base"
            out.append((m["key"], f"📦 {m['name']}  [{tag}]"))
        self._note_custom_models(found, skipped)
        return out

    def _note_custom_models(self, found, skipped):
        if not hasattr(self, "txt_log"):
            self.r.after(800, lambda: self._note_custom_models(found, skipped))
            return
        seen = self.__dict__.setdefault("_custom_noted", set())
        for name, why in skipped:
            if ("skip", name) not in seen:
                seen.add(("skip", name))
                self.log(t("log_custom_skip", name=name, why=t("custom_why_" + why) if ("custom_why_" + why) in EN
                           else t("custom_why_unknown")))
        for m in found:
            if m.get("misplaced") and ("move", m["key"]) not in seen:
                seen.add(("move", m["key"]))
                self.log(t("log_custom_misplaced", name=os.path.basename(m["file"]),
                           folder=core.custom_models_dir(self.paths)))

    def _host_names(self):
        return self.llm_installed.get(self.v_llm_host.get(), [])

    def _llm_items(self):
        names = self._host_names()
        out = []
        for m in core.LLM_MODELS:
            ok = core.model_in_list(m["key"], names)
            out.append((m["key"], f"{'✔' if ok else '⬇'} {m['name']}" + ("" if ok else "  " + t("not_installed"))))
        return out

    def _prompt_llm_items(self):
        return self._llm_items()

    def _translator_items(self, same=False):
        names = self._host_names()
        out = []
        if same:
            cur = core.LLM_MODEL_BY_KEY.get(self.v_translator.get(), {}).get("name") or t("tr_off_short")
            out.append(("=", t("tr_same", name=cur)))
        out.append(("", t("tr_off")))
        for m in core.TRANSLATE_MODELS:
            ok = core.model_in_list(m["key"], names)
            out.append((m["key"], f"{'✔' if ok else '⬇'} {m['name']}" + ("" if ok else "  " + t("not_installed"))))
        return out

    def _area_llm_items(self):
        cur = core.LLM_MODEL_BY_KEY.get(self.v_llm.get(), {}).get("name") or self.v_llm.get()
        return [("", t("llm_same", name=cur))] + self._prompt_llm_items()

    def llm_for(self, area):
        k = (self.st.get("llm_area") or {}).get(area) or ""
        return k or self.v_llm.get()

    def translator_for(self, area):
        k = (self.st.get("tr_area") or {}).get(area, "=")
        return self.v_translator.get() if k == "=" else (k or "")

    def area_llm_row(self, parent, area, bg=None, fg=None, font=None, translator=True):
        bg = bg or BG
        fg = fg or TXT
        font = font or self.f.n9
        row = tk.Frame(parent, bg=bg)
        v_l = tk.StringVar(value=(self.st.get("llm_area") or {}).get(area, ""))
        v_t = tk.StringVar(value=(self.st.get("tr_area") or {}).get(area, "="))

        def put(key, var):
            self.st.setdefault(key, {})[area] = var.get()
            self.save()
        tk.Label(row, text=t("lbl_llm"), bg=bg, fg=fg, font=font).pack(side="left", padx=(0, 2))
        kl = KeyCombo(row, v_l, self._area_llm_items, width=24, on_change=lambda *a: put("llm_area", v_l))
        kl.cb.pack(side="left")
        row.combos = (kl,)
        row.vars = (v_l, v_t)
        if not translator:
            return row
        tk.Label(row, text=t("lbl_translator"), bg=bg, fg=fg, font=font).pack(side="left", padx=(12, 2))
        kt = KeyCombo(row, v_t, lambda: self._translator_items(same=True), width=24,
                      on_change=lambda *a: put("tr_area", v_t))
        kt.cb.pack(side="left")
        row.combos = (kl, kt)
        row.vars = (v_l, v_t)
        return row

    def translate_text(self, name, host, text, plan, area_log=True):
        if not name or not (text or "").strip():
            return None
        try:
            c = self._ensure_local_llm(name, plan) if host == "local" else self._ensure_remote_llm(host, name)
            if c is None:
                self.log(t("log_tr_fail", err=t("log_ollama_fail")))
                return None
            if getattr(c, "is_local", False):
                self.engine.park()
            en, src = core.translate_to_english(c, name, text, fallback=self.v_lang.get() or "en")
            if en and area_log:
                self.log(t("log_translated", name=core.LLM_MODEL_BY_KEY.get(name, {}).get("name", name), text=en))
            return en
        except core.AbortedError:
            raise
        except Exception as e:
            self._write_file_log(traceback.format_exc())
            self.log(t("log_tr_fail", err=friendly_error(e)))
            return None

    def _host_items(self):
        items = [("local", t("llm_local"))]
        items += [(h, "🌐 " + h) for h in self.st.get("known_hosts", [])]
        items.append(("manual", t("llm_manual")))
        return items

    def _fit_text(self, level):
        return t({"ok": "fit_ok", "slow": "fit_slow", "no": "fit_no"}[level])

    def _manage_items(self):
        root = self.paths.models
        kind = core.engine_kind(self.hw)
        dl, disk = core.ENGINE_SIZE[kind]
        info = core.engine_status(self.paths)
        mode = core.engine_label(self.hw) if info else kind.upper()
        out = [("engine", f"{'✔' if info else '⬇'} [{t('kind_engine')}] {t('engine_name')} — {mode} | "
                          f"{t('engine_size', dl=dl, disk=disk)} | BSD-3 / Apache-2.0 | {t('desc_engine')}")]
        for m in core.IMAGE_MODELS:
            inst = core.is_image_model_installed(root, m)
            size = f"{core.installed_size_gb(root, m):.1f} GB" if inst else f"~{m['size_gb']:.1f} GB"
            out.append(("img:" + m["key"], f"{'✔' if inst else '⬇'} [{t('kind_image')}] {m['name']} | {size} | "
                                           f"{m['license']} | {self._fit_text(core.fit_level(m, self.hw))} | {t(m['desc'])}"))
        names = self._host_names()
        for m in core.LLM_MODELS:
            inst = core.model_in_list(m["key"], names)
            fit = "ok" if (self.v_llm_host.get() != "local" or self.hw.vram_gb >= m["vram"]) else "slow"
            out.append(("llm:" + m["key"], f"{'✔' if inst else '⬇'} [{t('kind_llm')}] {m['name']} | {m['size']} | "
                                           f"{m['license']} | {self._fit_text(fit)} | {t(m['desc'])}"))
        for m in core.VLM_MODELS:
            inst = core.model_in_list(m["key"], names)
            fit = "ok" if (self.v_llm_host.get() != "local" or self.hw.vram_gb >= m["vram"]) else "slow"
            out.append(("llm:" + m["key"], f"{'✔' if inst else '⬇'} [{t('kind_vlm')}] {m['name']} | {m['size']} | "
                                           f"{m['license']} | {self._fit_text(fit)} | {t(m['desc'])}"))
        for m in core.TRANSLATE_MODELS:
            inst = core.model_in_list(m["key"], names)
            fit = "ok" if (self.v_llm_host.get() != "local" or self.hw.vram_gb >= m["vram"]) else "slow"
            out.append(("llm:" + m["key"], f"{'✔' if inst else '⬇'} [{t('kind_translate')}] {m['name']} | {m['size']} | "
                                           f"{m['license']} | {self._fit_text(fit)} | {t(m['desc'])}"))
        u = core.UPSCALER
        inst = core.is_upscaler_installed(root)
        out.append(("up:" + u["key"], f"{'✔' if inst else '⬇'} [{t('kind_upscale')}] {u['name']} | {u['size']} | "
                                      f"{u['license']} | {self._fit_text('ok')} | {t(u['desc'])}"))
        cp = core.CAPTIONER
        inst = core.is_captioner_installed(root)
        out.append(("cap:" + cp["key"], f"{'✔' if inst else '⬇'} [{t('kind_caption')}] {cp['name']} | {cp['size']} | "
                                       f"{cp['license']} | {self._fit_text('ok')} | {t(cp['desc'])}"))
        dt = core.DETAILER
        inst = core.is_detailer_installed(self.paths)
        out.append(("det:" + dt["key"], f"{'✔' if inst else '⬇'} [{t('kind_detailer')}] {t('detailer_name')} | {dt['size']} | "
                                        f"{dt['license']} | {self._fit_text('ok')} | {t(dt['desc'])}"))
        for m in PRO_MODULES:
            try:
                out += m.manage_items(self)
            except Exception:
                self._write_file_log(f"{m.__name__}.manage_items:\n" + traceback.format_exc())
        return out

    def _comfy_failure(self):
        _startup_log("ComfyUI", sys.exc_info(), self.paths)

    def open_comfy(self, video=False, path="", tr_folder=None):
        try:
            import ails_comfy
        except Exception:
            self._comfy_failure()
            messagebox.showwarning(APP_NAME, t("comfy_unavailable"), parent=self.r)
            return
        from types import SimpleNamespace
        if not video and not path:
            path = (self.selected_item() or {}).get("path","")
        ails_comfy.open_center(self, SimpleNamespace(**globals()), video, path, tr_folder)

    def open_models(self, tab=None):
        if self.model_panel is not None and self.model_panel.alive():
            if not isinstance(self.model_panel.w, ToolPage):
                self.model_panel.w.deiconify()
            self.model_panel.w.lift()
        else:
            self.model_panel = ModelPanel(self)
        if tab:
            self.model_panel.show_tab(tab)

    def refresh_lists(self):
        if self.model_panel is not None and self.model_panel.alive():
            self.model_panel.refresh()
        for kc in self.combos:
            kc.refresh()
        self.update_profile_info()
        self._update_llm_loc()
        self.lbl_hw.config(text=self._hw_text())

    def on_lang(self):
        T.set(LANGS.get(self.v_lang.get(), "en"))
        self.f.apply_lang(T.code)
        self.apply_lang()
        self.save()
        cfg = load_pointer()
        cfg["lang"] = self.v_lang.get()
        save_pointer(cfg)

    def apply_lang(self):
        self.btn_style.config(text=t("btn_style"))
        for m, b in self.pro_btns:
            b.config(text=m.feature_text())
        for m, b in self.pro_gal_btns:
            b.config(text=m.gallery_text())
        self.lbl_dev.config(text=t("dev_lbl"))
        self.lbl_prof.config(text=t("profile_lbl"))
        self.l1.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec1")))
        self.chk_llm.config(text=t("use_llm"))
        self.chk_show.config(text=t("show_prompt"))
        self.chk_detail.config(text=t("use_detailer"))
        self.b_refine.config(text=t("btn_refine_panel"))
        self.b_lora.config(text=t("btn_lora"))
        self.update_lora_label()
        self.l2.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec2")))
        self.b_out.config(text=t("btn_folder"))
        self.b_open.config(text=t("btn_open_folder"))
        self.l3.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec3")))
        self.lbl_aspect.config(text=t("lbl_aspect"))
        self.lbl_orient.config(text=t("lbl_orient"))
        self.lbl_res.config(text=t("lbl_res"))
        self.lbl_quality.config(text=t("adv_quality"))
        self.lbl_count.config(text=t("lbl_count"))
        self.b_adv.config(text=t("btn_advanced"))
        self.l4.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec4")))
        self.lbl_imodel.config(text=t("lbl_image_model"))
        self.lbl_llm.config(text=t("lbl_llm"))
        self.lbl_llm_server.config(text=t("lbl_llm_server"))
        self.lbl_translator.config(text=t("lbl_translator"))
        self.lbl_img_host.config(text=t("lbl_img_host"))
        self.b_net.config(text=t("btn_net_server"))
        self.quick_net.config(text={"tr":"◎  Ağ","en":"◎  Network","de":"◎  Netzwerk","ko":"◎  네트워크"}.get(T.code,"◎  Network"))
        self.update_net_label()
        self.b_scan.config(text=t("btn_scan"))
        self.l5.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec5")))
        self._sync_step5()
        self.l6.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec6")))
        self.b_dl.config(text=t("btn_download"))
        self.b_models.config(text=t("btn_models"))
        if self.model_panel is not None:
            self.model_panel.retext()
        self.b_del.config(text=t("btn_delete"))
        self.b_ddir.config(text=t("btn_data_dir"))
        self.l7.config(text=re.sub(r"^\s*\d+[.)]\s*", "", t("sec7")))
        self.chk_shutdown.config(text=t("chk_shutdown"))
        self.log_fr.config(text=t("log_title"))
        self.gal_fr.config(text=t("gallery_title"))
        self.b_show.config(text=t("btn_show_file"))
        self.b_up.config(text=t("btn_upscale"))
        self._update_rate_buttons()
        self.b_copy.config(text=t("btn_copy_prompt"))
        self.b_reuse.config(text=t("btn_reuse"))
        self.b_refine_gal.config(text=t("btn_refine_panel"))
        self._act_sig = None
        self.r.after(60, self._layout_actions)
        self._set_running_ui(self.running())
        if not self.v_status.get() or not self.running():
            self.v_status.set(t("status_ready"))
        self.set_progress(self.pg["value"])
        self.lbl_counter.config(text="")
        self.refresh_lists()
        if not self.gallery:
            self.lbl_preview.config(text=t("gallery_empty"), image="")
        else:
            self._show_meta()
        if self.adv_win is not None and self.adv_win.winfo_exists():
            self._adv_close()
            self.open_advanced()

    def _hw_text(self):
        parts = []
        if self.hw.gpu_name:
            parts.append(t("hw_gpu",name=self.hw.gpu_name,vram=self.hw.vram_gb) if self.hw.vram_gb and self.hw.vendor!="apple" else self.hw.gpu_name)
        else:
            parts.append("CPU")
        parts.append(t("hw_ram", ram=self.hw.ram_total_gb))
        if self.hw.pagefile_gb >= 0:
            parts.append(t("hw_page", pf=self.hw.pagefile_gb))
        parts.append(t("hw_disk", drive=core.drive_label(self.paths.root), free=max(0.0, core.disk_free_gb(self.paths.root))))
        info = core.engine_status(self.paths)
        parts.append(t("hw_engine_ok", mode=core.engine_label(self.hw)) if info else t("hw_engine_missing"))
        return "  |  ".join(parts)

    def _sync_step5(self):
        if not hasattr(self, "txt_extra"):
            return
        m = self.model()
        on = bool(m.get("neg"))
        self.txt_extra.config(state="normal" if on else "disabled", bg=FRM if on else BG, fg=TXT if on else "#666666")
        if on:
            self.lbl_hint5.config(text=t("sec5_hint"), fg="#A5A9AE")
        else:
            self.lbl_hint5.config(text=t("sec5_na", name=m.get("name", "")), fg=WARN)

    def model(self):
        if self.image_remote():
            ms = self.remote["models"]
            if self.v_model.get() in ms:
                return ms[self.v_model.get()]
            if ms:
                return next(iter(ms.values()))
        return core.IMAGE_MODEL_BY_KEY.get(self.v_model.get(), core.IMAGE_MODELS[1])

    def image_remote(self):
        h = self.v_image_host.get()
        return h not in ("local", "manual") and self.remote is not None and self.remote.get("host") == h

    def effective_profile(self, m=None):
        m = m or self.model()
        p = self.v_profile.get()
        if p == "auto":
            p = core.auto_profile(m, self.hw)
        if core.engine_status(self.paths) and not core.gpu_ready(self.hw):
            p = "cpu"
        return p

    def update_profile_info(self):
        if not hasattr(self, "lbl_prof_info"):
            return
        m = self.model()
        if self.image_remote():
            inf = self.remote["info"]
            gpu = (f"{inf['gpu']}, {inf.get('vram_gb') or 0} GB VRAM" if inf.get("gpu") and inf.get("vram_gb")
                   else "CPU")
            self.lbl_prof_info.config(text=t("img_remote_info", model=m["name"], host=self.remote["host"], gpu=gpu))
            return
        p = self.effective_profile(m)
        txt = t("model_profile_info", model=m["name"], profile=t("prof_" + p), desc=t("prof_desc_" + p))
        txt += "   " + self._fit_text(core.fit_level(m, self.hw))
        if self.v_res.get() == "high" and p in ("low", "cpu"):
            txt += "\n" + t("adv_warn_high")
        self.lbl_prof_info.config(text=txt)

    def _update_llm_loc(self):
        if not hasattr(self, "lbl_llm_loc"):
            return
        h = self.v_llm_host.get()
        if h not in ("local", "manual"):
            txt = t("llm_loc_remote", host=h)
        elif self.llm_loc:
            txt = t("llm_loc_local", path=self.llm_loc[0], free=max(0.0, core.disk_free_gb(self.llm_loc[0])))
        elif not core.ollama_installed(self.paths):
            txt = t("llm_loc_none")
        else:
            txt = ""
        self.lbl_llm_loc.config(text=txt)

    def post(self, fn, *a, **kw):
        self.q.put((fn, a, kw))

    def _poll(self):
        deadline = time.perf_counter() + 0.009
        try:
            while time.perf_counter() < deadline:
                fn, a, kw = self.q.get_nowait()
                try:
                    fn(*a, **kw)
                except Exception:
                    self._write_file_log(traceback.format_exc())
        except queue.Empty:
            pass
        self.r.after(60 if self.q.empty() else 5, self._poll)

    def call_ui(self, fn, *a):
        box, ev = {}, threading.Event()

        def run():
            try:
                box["v"] = fn(*a)
            finally:
                ev.set()

        self.post(run)
        while not ev.wait(0.2):
            if not self.r.winfo_exists():
                return None
        return box.get("v")

    def _write_file_log(self, txt):
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + txt + "\n")
        except Exception:
            pass

    def log(self, txt):
        self._write_file_log(txt)
        if threading.current_thread() is not threading.main_thread():
            self.post(self.log_ui, txt)
        else:
            self.log_ui(txt)

    def log_ui(self, txt):
        if not self.r.winfo_exists():
            return
        self.txt_log.insert(tk.END, time.strftime("[%H:%M:%S] ") + txt + "\n")
        self.txt_log.see(tk.END)
        if hasattr(self,"studio"):
            self.studio.log.see(tk.END)

    def status(self, key, **kw):
        self.post(self.v_status.set, t(key, **kw))

    def set_progress(self, pct, counter=None):
        if str(self.pg["mode"]) != "determinate":
            self.pg.stop()
            self.pg.config(mode="determinate")
        pct = max(0.0, min(100.0, float(pct)))
        if getattr(self,"active_request",None) and self.active_request[1].get("studio_image") and hasattr(self,"_comfy_monitor"):
            self._comfy_monitor.update(f"Studio · Görsel üretimi %{int(pct)}  {counter or ''}",pct)
        self.pg["value"] = pct
        self.lbl_pct.config(text=t("progress", p=int(pct)))
        if self.model_panel is not None and self.model_panel.alive():
            self.model_panel.set_progress(pct, counter)
        if counter is not None:
            self.lbl_counter.config(text=counter)

    def set_indeterminate(self, counter=""):
        if str(self.pg["mode"]) != "indeterminate":
            self.pg.config(mode="indeterminate")
            self.pg.start(12)
        self.lbl_pct.config(text="")
        self.lbl_counter.config(text=counter)
        if self.model_panel is not None and self.model_panel.alive():
            self.model_panel.set_progress(None, counter)

    def progress(self, pct, counter=None):
        job = getattr(self, "_api_job", None)
        if job is not None:
            job.progress, job.text = float(pct or 0.0), counter or ""
        self.post(self.set_progress, pct, counter)

    def bytes_progress(self, done, total):
        if total and total > 0:
            self.progress(done * 100.0 / total, f"{done / core.GB:.2f} / {total / core.GB:.2f} GB")
        else:
            self.post(self.set_indeterminate, t("status_install"))

    def client(self, host):
        key = core.LOCAL_HOST if host in ("local", "manual", None) else host
        c = self.clients.get(key)
        if c is None:
            c = core.OllamaClient(key)
            self.clients[key] = c
        return c

    def running(self):
        return self.job is not None

    def _set_running_ui(self, running):
        for b in (self.b_dl, self.b_del, self.b_up, self.b_scan, self.b_ddir):
            b.state(["disabled"] if running else ["!disabled"])
        if running:
            self.bs.config(text=t("btn_stop"), bg=RED, activebackground="#C54C57")
        else:
            self.bs.config(text=t("btn_start"), bg=ORANGE, activebackground="#16836C")
        if self.style_win is not None and self.style_win.alive():
            self.style_win.update_state()
        for w in self.pro_windows():
            w.update_state()
        if self.refine_win is not None and self.refine_win.alive():
            self.refine_win.update_state()

    def start_job(self, kind, target, *args):
        if self.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.r)
            return False
        self.abort.clear()
        self._studio_error=""
        self._set_running_ui(True)
        core.nectar_notify("working", project=kind, enabled=bool(self.st.get("nectar", True)))

        def wrapper():
            ok = False
            try:
                target(*args)
                ok = True
            except core.AbortedError as e:
                if e.reason == "ram":
                    self.status("status_stopped")
                elif e.reason == "cancel":
                    self.log(t("log_cancelled"))
                    self.status("status_ready")
                else:
                    self.log(t("log_stopped"))
                    self.status("status_stopped")
            except JobFail:
                self.status("status_error")
            except Exception as e:
                self._write_file_log(traceback.format_exc())
                self._studio_error=friendly_error(e)[:190]
                self.log(friendly_error(e))
                self.status("status_error")
                if isinstance(e, core.EngineBrokenError) or core.looks_like_engine_broken(e):
                    self.post(self._engine_broken_prompt)
            finally:
                self.post(self._job_finished, kind, ok, threading.current_thread())

        self.job = threading.Thread(target=wrapper, daemon=True)
        self.job.start()
        return True

    def _job_finished(self, kind, ok, thread=None):
        if thread is not None and self.job is not thread:
            return
        self.job = None
        self._gen_ticker_owner = None
        if kind == "analysis" and self.train_state.get("on"):
            self.train_state.update(on=False, ok=ok, ended=time.time())
        core.nectar_notify("done" if ok else "clear", project=kind, enabled=bool(self.st.get("nectar", True)))
        self._set_running_ui(False)
        if str(self.pg["mode"]) != "determinate":
            self.set_progress(100 if ok else 0, "")
        self.refresh_lists()
        nxt, self.after_job = self.after_job, None
        if self.active_request is not None:
            if self.active_request[1].get("studio_image") and hasattr(self,"_comfy_monitor"):
                self._comfy_monitor.scan()
                result="Görsel hazır" if ok else (self._studio_error or "Üretim durdu · Sistem kaydını kontrol edin.")
                request=self.active_request[1]
                if ok and request.get("archive_folder"):
                    result+=" · "+("Arşiv hatası · "+request["archive_error"] if request.get("archive_error") else str(request["archive_folder"].name)+" arşivlendi")
                self._comfy_monitor.finish(result,100 if ok else 0)
                status=getattr(getattr(self,"_comfy_page",None),"studio_status",None)
                if status is not None:
                    status.set(result)
            self.active_request=None
            if self.abort.is_set() and self.waiting:
                self.queue_paused=True
        self.queue_changed()
        if self.closing:
            return
        if nxt is not None and ok:
            def follow():
                try:
                    nxt()
                finally:
                    self.run_next()
            self.r.after(200,follow)
            return
        if self.waiting:
            self.run_next()
            return
        if self.queue_paused:
            self.queue_paused=False
            self.queue_changed()
        if kind in ("generate", "analysis", "video", "vtrain", "vup", "aiup") and ok and self.v_shutdown.get() and \
                nxt is None:
            self._trigger_shutdown()

    def _engine_broken_prompt(self):
        cfg = load_pointer()
        cfg["pending_runtime_reset"] = True
        save_pointer(cfg)
        if messagebox.askyesno(t("restart_title"), t("err_engine_broken") + "\n\n" + t("restart_q"), parent=self.r):
            self.restart_program()

    def job_setup(self):
        self.status("status_setup")
        info = self.engine_info
        if info:
            self.log(t("log_engine_ready", torch=info.get("torch", "?"), mode=core.engine_label(self.hw)))
        else:
            self.log(t("log_engine_missing"))
        if core.ollama_installed(self.paths):
            self.llm_loc = core.ollama_models_dir()
        host = self.v_llm_host.get()
        if host == "local":
            self._refresh_local_models()
            if self.v_use_llm.get() and not core.ollama_installed(self.paths) and \
                    not self.client("local").alive(timeout=1.0):
                self._scan(auto=True)
        else:
            self._check_remote(host)
        self.status("status_ready")

    def _refresh_local_models(self):
        c = self.client("local")
        if c.alive(timeout=1.0):
            self.llm_installed["local"] = c.installed_models()
        elif self.llm_loc:
            self.llm_installed["local"] = core.installed_models_fs(self.llm_loc[0])
        else:
            self.llm_installed["local"] = []
        self.llm_installed[core.LOCAL_HOST] = self.llm_installed["local"]

    def _check_remote(self, host):
        c = self.client(host)
        c.reset_backoff()
        if c.alive(timeout=3.0):
            names = c.installed_models()
            self.llm_installed[host] = names
            self.log(t("remote_ok", host=host, ver=c.version(), n=len(names)))
            return True
        self.log(t("remote_fail", host=host))
        return False

    def _scan(self, auto=False):
        self.status("status_scan")
        self.log(t("scan_start", n=10))
        found = core.discover_lan_ollama(known=self.st.get("known_hosts", []), limit=10, delay=0.3,
                                         abort_event=self.abort)
        hosts = [h for h, _v in found]
        if hosts:
            def add():
                for h in hosts:
                    if h not in self.st["known_hosts"]:
                        self.st["known_hosts"].append(h)
                self.save()
                self.refresh_lists()
            self.post(add)
            self.log(t("scan_found", hosts=", ".join(hosts)))
        elif not auto:
            self.log(t("scan_none"))
        self.status("status_ready")

    def on_scan(self):
        self.start_job("scan", self._scan, False)

    def on_remote_help(self):
        messagebox.showinfo(t("remote_help_title"), t("remote_help"), parent=self.r)

    def on_host_change(self):
        v = self.v_llm_host.get()
        if v == "manual":
            ip = simpledialog.askstring(t("ask_ip_title"), t("ask_ip"), parent=self.r)
            host = core.normalize_host(ip or "")
            if not host or host.startswith("127."):
                if ip:
                    messagebox.showwarning(t("ask_ip_title"), t("bad_ip"), parent=self.r)
                self.v_llm_host.set(self._prev_host)
                return
            if host not in self.st["known_hosts"]:
                self.st["known_hosts"].insert(0, host)
            self.v_llm_host.set(host)
            v = host
        self._prev_host = v
        self.save()
        self.refresh_lists()
        if not self.running():
            if v == "local":
                self.start_job("check", self._refresh_local_models)
            else:
                self.start_job("check", self._check_remote, v)

    def _image_host_items(self):
        items = [("local", t("img_host_local"))]
        items += [(h["host"], "🌐 " + h["host"]) for h in self.st.get("image_hosts", [])]
        items.append(("manual", t("img_host_add")))
        return items

    def _host_key(self, host):
        return next((h.get("key", "") for h in self.st.get("image_hosts", []) if h["host"] == host), "")

    def _ask_image_host(self):
        dlg = tk.Toplevel(self.r)
        dlg.title(t("img_host_add_title"))
        dlg.configure(bg=CARD_BG)
        dlg.transient(self.r)
        res = {}
        tk.Label(dlg, text=t("img_host_add_text"), bg=CARD_BG, fg=TXT, font=self.f.n10, justify="left",
                 wraplength=460, anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        frm = tk.Frame(dlg, bg=CARD_BG)
        frm.pack(fill="x", padx=14)
        v_addr, v_key = tk.StringVar(), tk.StringVar()
        tk.Label(frm, text=t("img_host_addr"), bg=CARD_BG, fg=LBL, font=self.f.n9).grid(row=0, column=0, sticky="w")
        e1 = ttk.Entry(frm, textvariable=v_addr, width=32)
        e1.grid(row=0, column=1, sticky="w", padx=6, pady=3)
        tk.Label(frm, text=t("img_host_key"), bg=CARD_BG, fg=LBL, font=self.f.n9).grid(row=1, column=0, sticky="w")
        ttk.Entry(frm, textvariable=v_key, width=32, show="•").grid(row=1, column=1, sticky="w", padx=6, pady=3)
        btns = tk.Frame(dlg, bg=CARD_BG)
        btns.pack(fill="x", padx=14, pady=12)

        def ok():
            host = core.normalize_server_host(v_addr.get())
            if not host:
                messagebox.showwarning(t("img_host_add_title"), t("bad_server_host"), parent=dlg)
                return
            res["v"] = (host, v_key.get().strip())
            dlg.destroy()
        tk.Button(btns, text="OK", bg=ORANGE, fg="white", font=self.f.b10, relief="flat", command=ok,
                  cursor="hand2").pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(btns, text=t("preview_cancel"), bg=BTN, fg=TXT, font=self.f.b10, relief="flat",
                  command=dlg.destroy, cursor="hand2").pack(side="left", padx=(8, 0), ipady=4, ipadx=12)
        dlg.bind("<Return>", lambda e: ok())
        dlg.grab_set()
        e1.focus_set()
        self.r.wait_window(dlg)
        return res.get("v")

    def on_image_host_change(self):
        v = self.v_image_host.get()
        if v == "manual":
            got = self._ask_image_host()
            if not got:
                self.v_image_host.set(self._prev_image_host)
                return
            host, key = got
            hosts = [h for h in self.st["image_hosts"] if h["host"] != host]
            self.st["image_hosts"] = [{"host": host, "key": key}] + hosts
            self.v_image_host.set(host)
            v = host
        self._prev_image_host = v
        self.remote = None
        if v == "local":
            core.refresh_custom_models(self.paths)
            if self.v_model.get() not in core.IMAGE_MODEL_BY_KEY:
                self.v_model.set("sdxl")
            self.log(t("img_log_local"))
        self.save()
        self.refresh_lists()
        self.update_lora_label()
        if v != "local":
            if self.running():
                self.log(t("img_log_connect_later"))
            else:
                self.start_job("check", self._connect_image_host, v)

    def _auto_connect_image_host(self):
        h = self.v_image_host.get()
        if h in ("local", "manual") or self.image_remote():
            return
        if self.running():
            self.r.after(3000, self._auto_connect_image_host)
            return
        self.start_job("check", self._connect_image_host, h)

    def _connect_image_host(self, host):
        self.status("status_scan")
        self.log(t("img_log_connecting", host=host))
        cl = core.ImageServerClient(host, self._host_key(host))
        try:
            info = cl.info()
            loras = cl.loras()
        except core.ApiError as e:
            self.log(t("img_log_key_wrong") if e.status == 401 else t("img_log_server_err", err=e.message))
            self.status("status_error")
            raise JobFail()
        except core.NetworkError:
            self.log(t("img_log_unreachable", host=host))
            self.status("status_error")
            raise JobFail()
        finally:
            cl.close()
        models = {}
        for d in info.get("models") or []:
            local = core.IMAGE_MODEL_BY_KEY.get(d.get("key"))
            m = dict(local) if (local and not local.get("custom")) else {}
            m.update(d)
            m["remote"] = True
            models[m["key"]] = m

        def apply():
            if self.v_image_host.get() != host:
                return
            self.remote = {"host": host, "key": self._host_key(host), "info": info, "models": models,
                           "loras": loras}
            if models and self.v_model.get() not in models:
                dm = info.get("default_model")
                self.v_model.set(dm if dm in models else next(iter(models)))
            self.refresh_lists()
            self.update_lora_label()
            self.update_net_label()
        self.post(apply)
        self.log(t("img_log_connected", host=host, gpu=info.get("gpu") or "CPU", n=len(models), l=len(loras)))
        if not models:
            self.log(t("img_log_no_models"))
        self.status("status_ready")

    def start_api_server(self):
        self.stop_api_server(quiet=True)
        api = self.st["api"]
        phone = bool(api.get("phone"))
        net = bool(api["lan"] or api.get("internet") or phone)
        if net and (not api["key"] or (phone and len(api["key"]) < 8)):
            api["key"] = core.new_api_key()
            self.save()
        try:
            self.api_server = core.ApiServer(ApiBackend(self), lan=api["lan"],
                                             internet=bool(api.get("internet")), port=api["port"],
                                             key=api["key"] if net else "", phone=phone and ails_phone is not None,
                                             static=ails_phone.static if ails_phone is not None else None).start()
        except (OSError, ValueError) as e:
            self.api_server = None
            self.log(t("api_log_port_busy", port=api["port"], err=str(e)[:120]))
            self.update_net_label()
            return False
        self.log(t("api_log_started", urls=", ".join(self.api_server.urls())))
        if api.get("internet"):
            self.log(t("api_log_internet"))
        elif api["lan"]:
            self.log(t("api_log_firewall"))
        if phone:
            self.start_phone_tunnel()
        self.update_net_label()
        return True

    def start_phone_tunnel(self):
        self.stop_phone_tunnel()
        api = self.st["api"]
        if self.api_server is None or not api.get("phone"):
            return False
        if ails_phone is None:
            self.log(t("net_phone_nomodule"))
            return False
        if not api.get("phone_relay"):
            self.log(t("api_log_tunnel_norelay"))
            return False
        if not core.is_cloudflared_installed(self.paths):
            self.log(t("api_log_tunnel_missing"))
            return False

        def log(key, **kw):
            self.log(t("api_log_" + key, **kw))
        self.phone_tunnel = core.PhoneTunnel(core.cloudflared_path(self.paths), api["port"], api["key"],
                                             api["phone_relay"], log=log).start()
        self.log(t("api_log_tunnel_start"))
        return True

    def stop_phone_tunnel(self):
        tun, self.phone_tunnel = getattr(self, "phone_tunnel", None), None
        if tun is not None:
            try:
                tun.stop()
            except Exception:
                pass

    def phone_state(self):
        api = self.st["api"]
        if not api.get("phone"):
            return "off", ""
        if not api.get("phone_relay"):
            return "no_relay", ""
        if self.api_server is None:
            return "server_off", ""
        tun = getattr(self, "phone_tunnel", None)
        if tun is None:
            if ails_phone is None:
                return "error", t("net_phone_nomodule")
            return ("missing" if not core.is_cloudflared_installed(self.paths) else "starting"), ""
        return tun.state, tun.url or tun.error

    def job_install_cloudflared(self):
        self.status("status_download")
        self.log(t("api_log_tunnel_dl"))
        try:
            dest = core.install_cloudflared(self.paths, self.bytes_progress, self.abort)
        except core.AbortedError:
            self.status("status_done")
            return
        except Exception as e:
            self.log(t("api_log_tunnel_dl_fail", err=str(e)[:200]))
            self._write_file_log(traceback.format_exc())
            self.status("status_done")
            return
        self.log(t("api_log_tunnel_dl_ok", mb=int(os.path.getsize(dest) / (1024 * 1024))))
        self.post(self.start_phone_tunnel)
        self.status("status_done")

    def stop_api_server(self, quiet=False):
        self.stop_phone_tunnel()
        srv, self.api_server = self.api_server, None
        if srv is not None:
            try:
                srv.stop()
            except Exception:
                pass
            if not quiet:
                self.log(t("api_log_stopped"))
        self.update_net_label()

    def update_net_label(self):
        if not hasattr(self, "lbl_net"):
            return
        parts = []
        if self.api_server is not None:
            parts.append(t("net_lbl_serving", url=self.api_server.urls()[0]))
        if self.image_remote():
            parts.append(t("net_lbl_remote", host=self.remote["host"]))
        self.lbl_net.config(text="  •  ".join(parts), fg=GREEN if parts else "#A5A9AE")

    def _start_api_job(self, job, p, done, box):
        if self.running():
            return False
        self._api_job = job
        m = core.IMAGE_MODEL_BY_KEY.get(p["model"], {"name": p["model"]})
        self.log(t("api_log_request", ip=p.get("_source") or "?", n=p["count"], model=m["name"],
                   kind={"a1111": "Automatic1111", "openai": "OpenAI"}.get(p.get("_kind"), "AILS")))
        if not self.start_job("generate", self._api_job_fn, p, done, box):
            self._api_job = None
            return False
        return True

    def _start_api_op(self, job, mod, sink, done, box):
        if self.running():
            return False
        kind, pfn, jfn = PRO_OPS[job.kind]
        try:
            p = getattr(mod, pfn)(self, job.params, job.params.get("_input_path"))
        except core.ApiError as e:
            box["perr"] = e.message
            return "err"
        except Exception as e:
            self._write_file_log(traceback.format_exc())
            box["perr"] = friendly_error(e)
            return "err"
        self._api_job = job
        self.log(t("api_log_op", ip=job.params.get("_source") or "?", kind=job.kind))
        fn = getattr(mod, jfn)

        def run():
            try:
                fn(self, p, sink)
            except BaseException as e:
                box["err"] = e
                raise
            finally:
                self._api_job = None
                done.set()
        if not self.start_job(kind, run):
            self._api_job = None
            return False
        return True

    def _api_job_fn(self, p, done, box):
        try:
            self.job_generate(p)
        except BaseException as e:
            box["err"] = e
            raise
        finally:
            self._api_job = None
            done.set()

    def tool_page(self, scroll=True):
        return ToolPage(self, scroll)

    def open_network_window(self):
        api = self.st["api"]
        dlg = self.tool_page()
        dlg.title(t("net_title"))
        dlg.configure(bg=CARD_BG)
        if not isinstance(dlg, ToolPage):
            dlg.transient(self.r)
        f = self.f
        v_on = tk.BooleanVar(value=self.api_server is not None)
        v_mode = tk.IntVar(value=2 if api.get("internet") else (1 if api["lan"] else 0))
        v_port = tk.StringVar(value=str(api["port"]))
        v_up = tk.BooleanVar(value=api["uploads"])
        v_nectar = tk.BooleanVar(value=bool(self.st.get("nectar", True)))
        v_key = tk.StringVar(value=api["key"])
        tk.Label(dlg, text=t("net_intro"), bg=CARD_BG, fg=TXT, font=f.n10, justify="left", wraplength=620,
                 anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        ttk.Checkbutton(dlg, text=t("net_enable"), variable=v_on).pack(anchor="w", padx=14, pady=2)
        rf = tk.Frame(dlg, bg=CARD_BG)
        rf.pack(fill="x", padx=30)
        ttk.Radiobutton(rf, text=t("net_only_me"), variable=v_mode, value=0).pack(anchor="w")
        ttk.Radiobutton(rf, text=t("net_lan"), variable=v_mode, value=1).pack(anchor="w")
        ttk.Radiobutton(rf, text=t("net_internet"), variable=v_mode, value=2).pack(anchor="w")
        lbl_mode = tk.Label(dlg, bg=CARD_BG, fg="#e0a030", font=f.n9, justify="left", wraplength=620, anchor="w")
        lbl_mode.pack(fill="x", padx=30, pady=(0, 2))

        def on_mode(*_):
            lbl_mode.config(text=t("net_internet_note") if v_mode.get() == 2 else "")
        v_mode.trace_add("write", on_mode)
        on_mode()
        g = tk.Frame(dlg, bg=CARD_BG)
        g.pack(fill="x", padx=30, pady=4)
        tk.Label(g, text=t("net_port"), bg=CARD_BG, fg=LBL, font=f.n9).grid(row=0, column=0, sticky="w")
        ttk.Entry(g, textvariable=v_port, width=8).grid(row=0, column=1, sticky="w", padx=6, pady=2)
        tk.Label(g, text=t("net_key"), bg=CARD_BG, fg=LBL, font=f.n9).grid(row=1, column=0, sticky="w")
        ttk.Entry(g, textvariable=v_key, width=30, state="readonly").grid(row=1, column=1, sticky="w", padx=6, pady=2)

        def new_key():
            v_key.set(core.new_api_key())

        def copy_key():
            self.r.clipboard_clear()
            self.r.clipboard_append(v_key.get())
        ttk.Button(g, text=t("net_key_new"), command=new_key).grid(row=1, column=2, padx=2)
        ttk.Button(g, text=t("net_key_copy"), command=copy_key).grid(row=1, column=3, padx=2)
        ttk.Checkbutton(dlg, text=t("net_uploads"), variable=v_up).pack(anchor="w", padx=30, pady=2)
        v_phone = tk.BooleanVar(value=bool(api.get("phone")))
        ttk.Checkbutton(dlg, text=t("net_phone"), variable=v_phone).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(dlg, text=t("net_phone_note"), bg=CARD_BG, fg="#AFB3B8", font=f.n9, justify="left", wraplength=620,
                 anchor="w").pack(fill="x", padx=30, pady=(0, 2))
        v_relay = tk.StringVar(value=api.get("phone_relay") or "")
        rl = tk.Frame(dlg, bg=CARD_BG)
        rl.pack(fill="x", padx=30, pady=(2, 2))
        tk.Label(rl, text=t("net_phone_relay"), bg=CARD_BG, fg=LBL, font=f.n9).pack(side="left")
        ttk.Entry(rl, textvariable=v_relay, width=40).pack(side="left", padx=6)
        lbl_test = tk.Label(dlg, bg=CARD_BG, fg="#AFB3B8", font=f.n9, justify="left", wraplength=620, anchor="w")

        def show_setup():
            messagebox.showinfo(t("net_phone_setup"), t("net_phone_setup_text"), parent=dlg)

        def save_worker():
            path = filedialog.asksaveasfilename(parent=dlg, title=t("net_phone_save_worker"),
                                                initialfile="ails_phone_worker.js", defaultextension=".js",
                                                filetypes=[("JavaScript", "*.js")])
            if not path or ails_phone is None:
                return
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(ails_phone.WORKER_JS)
            lbl_test.config(text=t("net_phone_saved", path=path), fg=GREEN)

        def test_relay():
            relay = core.normalize_relay(v_relay.get())
            if not relay:
                lbl_test.config(text=t("net_phone_bad_relay"), fg="#e0a030")
                return
            lbl_test.config(text=t("net_phone_testing"), fg="#AFB3B8")

            def run():
                try:
                    ok = core.relay_check(relay)
                    err = ""
                except Exception as e:
                    ok, err = False, f"{type(e).__name__}: {str(e)[:120]}"
                self.post(lambda: dlg.winfo_exists() and lbl_test.config(
                    text=t("net_phone_test_ok") if ok else t("net_phone_test_fail", err=err or "?"),
                    fg=GREEN if ok else "#e0a030"))
            threading.Thread(target=run, daemon=True).start()
        rb = tk.Frame(dlg, bg=CARD_BG)
        rb.pack(fill="x", padx=30, pady=(2, 0))
        ttk.Button(rb, text=t("net_phone_setup"), command=show_setup).pack(side="left")
        ttk.Button(rb, text=t("net_phone_save_worker"), command=save_worker).pack(side="left", padx=6)
        ttk.Button(rb, text=t("net_phone_test"), command=test_relay).pack(side="left")
        lbl_test.pack(fill="x", padx=30, pady=(2, 0))
        pf = tk.Frame(dlg, bg=CARD_BG)
        pf.pack(fill="x", padx=30, pady=(2, 2))
        lbl_qr = tk.Label(pf, bg=CARD_BG)
        lbl_qr.pack(side="left", anchor="n")
        pr = tk.Frame(pf, bg=CARD_BG)
        pr.pack(side="left", fill="x", expand=True, padx=(10, 0))
        lbl_phone = tk.Label(pr, bg=CARD_BG, fg=LBL, font=f.n9, justify="left", wraplength=440, anchor="w")
        lbl_phone.pack(fill="x", anchor="w")
        qr_box = {"key": None, "img": None, "data": None}

        def copy_link():
            self.r.clipboard_clear()
            self.r.clipboard_append(core.phone_link(api["key"], api["phone_relay"]))
        btn_link = ttk.Button(pr, text=t("net_phone_copy"), command=copy_link)

        def show_phone():
            if not dlg.winfo_exists():
                return
            state, detail = self.phone_state()
            live = state in ("up", "ready", "starting", "relay_error", "down")
            lbl_phone.config(text=t("net_phone_" + state, detail=detail), fg=GREEN if state == "ready" else
                             ("#e0a030" if state in ("starting", "up", "down", "relay_error") else LBL))
            if live and api.get("key") and api.get("phone_relay"):
                btn_link.pack(anchor="w", pady=(4, 0))
                want = api["key"] + api["phone_relay"]
                if qr_box["key"] != want:
                    qr_box["key"] = want
                    qr_box["img"] = None
                    qr_box["data"] = None
                    link = core.phone_link(api["key"], api["phone_relay"])

                    def make_qr(w=want, link=link):
                        data = core.qr_png_b64(self.paths, link, self._write_file_log)
                        if qr_box["key"] == w:
                            qr_box["data"] = data
                    threading.Thread(target=make_qr, daemon=True).start()
                if qr_box.get("data") and qr_box["img"] is None:
                    try:
                        qr_box["img"] = tk.PhotoImage(data=qr_box["data"])
                    except Exception:
                        qr_box["data"] = None
                lbl_qr.config(image=qr_box["img"] or "")
            else:
                btn_link.pack_forget()
                lbl_qr.config(image="")
            dlg.after(2000, show_phone)
        ttk.Checkbutton(dlg, text=t("net_nectar"), variable=v_nectar).pack(anchor="w", padx=14, pady=2)
        lbl_state = tk.Label(dlg, bg=CARD_BG, fg=GREEN, font=f.b9, justify="left", wraplength=620, anchor="w")
        lbl_state.pack(fill="x", padx=14, pady=(8, 2))
        tk.Label(dlg, text=t("net_compat"), bg=CARD_BG, fg="#AFB3B8", font=f.n9, justify="left", wraplength=620,
                 anchor="w").pack(fill="x", padx=14, pady=(2, 4))

        def show_state():
            if self.api_server is not None:
                lbl_state.config(text=t("net_state_on", urls="\n".join(self.api_server.urls())), fg=GREEN)
            else:
                lbl_state.config(text=t("net_state_off"), fg="#AFB3B8")
        show_state()
        show_phone()
        btns = tk.Frame(dlg, bg=CARD_BG)
        btns.pack(fill="x", padx=14, pady=12)

        def apply():
            try:
                port = int(v_port.get())
                if not 1024 <= port <= 65535:
                    raise ValueError
            except ValueError:
                messagebox.showwarning(t("net_title"), t("net_bad_port"), parent=dlg)
                return
            mode = int(v_mode.get())
            lan, internet = mode >= 1, mode == 2
            if (lan or internet) and not v_key.get():
                v_key.set(core.new_api_key())
            if internet and not v_key.get():
                messagebox.showwarning(t("net_title"), t("net_need_key"), parent=dlg)
                return
            phone = bool(v_phone.get())
            relay = core.normalize_relay(v_relay.get())
            if v_relay.get().strip() and not relay:
                messagebox.showwarning(t("net_title"), t("net_phone_bad_relay"), parent=dlg)
                return
            if phone and not relay:
                messagebox.showwarning(t("net_title"), t("net_phone_need_relay"), parent=dlg)
                return
            v_relay.set(relay)
            if phone and len(v_key.get()) < 8:
                v_key.set(core.new_api_key())
            need_dl = phone and not core.is_cloudflared_installed(self.paths)
            if need_dl and not messagebox.askyesno(t("net_title"), t("net_phone_dl_ask"), parent=dlg):
                phone = need_dl = False
                v_phone.set(False)
            api.update(enabled=bool(v_on.get()) or phone, lan=lan, internet=internet, port=port,
                       uploads=bool(v_up.get()), key=v_key.get(), phone=phone, phone_relay=relay)
            v_on.set(api["enabled"])
            self.st["nectar"] = bool(v_nectar.get())
            self.save()
            if api["enabled"]:
                if not self.start_api_server():
                    messagebox.showwarning(t("net_title"), t("net_start_fail"), parent=dlg)
                elif need_dl:
                    self.start_job("tool", self.job_install_cloudflared)
            else:
                self.stop_api_server()
            show_state()
        tk.Button(btns, text=t("net_apply"), bg=ORANGE, fg="white", font=f.b10, relief="flat", command=apply,
                  cursor="hand2").pack(side="left", fill="x", expand=True, ipady=4)
        tk.Button(btns, text=t("net_close"), bg=BTN, fg=TXT, font=f.b10, relief="flat", command=dlg.destroy,
                  cursor="hand2").pack(side="left", padx=(8, 0), ipady=4, ipadx=12)
        self.net_win = dlg
        return dlg

    def lora_items(self):
        items = core.scan_loras(self.paths)
        if self.image_remote():
            local = {(i["name"].lower(), round(i["size_mb"], 3)) for i in items if i["kind"] == "lora"}
            for x in self.remote.get("loras") or []:
                key = (x["name"].lower(), round(x["size"] / core.MB, 3))
                if key in local:
                    continue
                items.append({"id": "net:" + x["sha1"], "kind": "lora", "origin": "network", "name": x["name"],
                              "path": None, "base": x.get("base") or "unknown", "size_mb": x["size"] / core.MB,
                              "trigger": x.get("trigger", ""), "tag": "", "type": "lora", "learn": x.get("learn", ""),
                              "created": "", "sample": "", "sha1": x["sha1"]})
        return items

    def job_generate_remote(self, p):
        import base64
        import io
        from PIL import Image
        host, key = p["remote"]["host"], p["remote"]["key"]
        m = p["model_info"]
        cl = core.ImageServerClient(host, key)
        try:
            specs = list(p.get("lora_specs") or [])
            for name, why in p.get("lora_skipped") or []:
                self.log(t("log_lora_skip_" + why, name=name))
            pos, neg, aspect, orient, creat = self._prepare_prompt(p, m)
            pos, neg = self._merge_prompt_extras(m, p, specs, pos, neg)
            if p["show_prompt"]:
                r = self.call_ui(self._preview_dialog, pos, neg, m)
                if not r or not r.get("ok"):
                    raise core.AbortedError("cancel")
                pos, neg = r["pos"], r["neg"]
            remote_shas = {x["sha1"] for x in (p.get("remote_loras") or [])}
            loras = []
            cache = os.path.join(self.paths.cache, "lora_sha1.json")
            for _lid, path, w, it in specs:
                if it.get("origin") == "network":
                    loras.append({"sha1": it["sha1"], "weight": w, "name": it["name"]})
                    continue
                sha = core.file_sha1_cached(path, cache)
                if sha not in remote_shas:
                    self.status("status_upload")
                    self.log(t("img_log_upload", name=it["name"], mb=os.path.getsize(path) / core.MB, host=host))
                    cl.upload_lora(path, sha, it["name"], self.bytes_progress, self.abort)
                    remote_shas.add(sha)
                    entry = {"sha1": sha, "name": it["name"], "base": it.get("base") or "unknown",
                             "size": os.path.getsize(path), "trigger": "", "learn": it.get("learn") or "",
                             "origin": "external"}

                    def remember(e=entry):
                        if self.remote is not None and self.remote.get("host") == host:
                            self.remote.setdefault("loras", []).append(e)
                    self.post(remember)
                loras.append({"sha1": sha, "weight": w, "name": it["name"]})
            body = {"prompt": pos, "negative": neg, "raw_prompt": True, "model": m["key"], "aspect": aspect,
                    "orient": orient, "res": p["res"], "quality": p["quality"], "creativity": creat,
                    "seed": -1 if p["seed_random"] else p["seed"], "count": p["count"], "steps": p["steps_manual"],
                    "sampler": p["sampler"], "hires": p["hires"], "detailer": p["detailer"], "auto_neg": False,
                    "loras": loras}
            self.status("status_gen")
            self.log(t("img_log_remote_start", host=host, model=m["name"], n=p["count"]))
            jid = cl.submit(body)
            got, last = 0, {}
            os.makedirs(p["outdir"], exist_ok=True)
            while True:
                if self.abort.is_set():
                    cl.cancel(jid)
                    raise core.AbortedError("user")
                last = cl.job(jid, since=got)
                for im in last.get("images") or []:
                    img = Image.open(io.BytesIO(base64.b64decode(im["png"])))
                    img.load()
                    meta = dict(im.get("meta") or {}, server=host)
                    out = self._save_image(img, p["outdir"], m, meta.get("seed", 0), meta)
                    self.log(t("img_log_remote_saved", path=out))
                    self.post(self.add_to_gallery, out, meta, True)
                    got += 1
                if last.get("state") == "running":
                    self.progress(last.get("progress") or 0.0, last.get("text") or "")
                elif last.get("state") == "queued":
                    self.post(self.set_indeterminate, t("img_remote_queued"))
                if last.get("state") in ("done", "error", "stopped"):
                    break
                time.sleep(1.0)
            if last.get("state") == "error":
                self.log(t("img_log_server_err", err=last.get("error") or "?"))
                raise JobFail()
            if last.get("state") == "stopped" and not got:
                raise core.AbortedError("user")
        except core.ApiError as e:
            self.log(t("img_log_key_wrong") if e.status == 401 else t("img_log_server_err", err=e.message))
            raise JobFail()
        except core.NetworkError:
            self.log(t("img_log_unreachable", host=host))
            raise JobFail()
        finally:
            cl.close()
        self.progress(100)
        self.status("status_done")

    def _plan(self, engine=False, model=None, upscaler=False, llm=None, detailer=False, peft=False, captioner=False,
              cv2=False, train_base=None, extra=None, quiet=False, translator=None):
        items, plan = [], {}
        self.plan_missing = []
        if engine and not core.engine_status(self.paths):
            dl, disk = core.ENGINE_SIZE[core.engine_kind(self.hw)]
            items.append((t("engine_name"), t("engine_size", dl=dl, disk=disk), self.paths.runtime))
            plan["engine"] = True
        if model and model.get("custom"):
            if not self.st.get("custom_license_ok"):
                if quiet:
                    self.plan_missing = [t("custom_license_q")]
                    return None
                if not messagebox.askyesno(APP_NAME, t("custom_license_q"), parent=self.r):
                    return None
                self.st["custom_license_ok"] = True
                self.save()
            if not model.get("diffusers_dir") and not core.custom_config_dir(self.paths.models, model["family"]):
                base = core.IMAGE_MODEL_BY_KEY[model["family"]]
                items.append((t("custom_cfg_name", base=base["name"]), core.CONFIG_PACK_SIZE,
                              os.path.join(self.paths.models, "configs", model["family"])))
                plan["model_config"] = True
        elif model and not core.is_image_model_installed(self.paths.models, model):
            items.append((f"{model['name']} — {model['license']}", f"~{model['size_gb']:.1f} GB",
                          os.path.dirname(core.image_model_dir(self.paths.models, model))))
            plan["model"] = True
        if train_base and core.TRAIN_SPECS[train_base].get("base_repo") and \
                not core.is_train_base_installed(self.paths.models, train_base):
            sp = core.TRAIN_SPECS[train_base]
            items.append((t("train_base_item", name=sp["base_name"], lic=sp["license"]), f"~{sp['base_gb']:.1f} GB",
                          core.train_base_dir(self.paths.models, train_base)))
            plan["train_base"] = True
        if upscaler and not core.is_upscaler_installed(self.paths.models):
            items.append((core.UPSCALER["name"], core.UPSCALER["size"], os.path.join(self.paths.models, "upscale")))
            plan["upscaler"] = True
        if peft and not core.peft_installed(self.paths) and not plan.get("engine"):
            items.append((t("peft_name"), core.PEFT_SIZE, self.paths.runtime))
            plan["peft"] = True
        if captioner and not core.is_captioner_installed(self.paths.models):
            items.append((core.CAPTIONER["name"] + " — MIT", core.CAPTIONER["size"], core.captioner_dir(self.paths.models)))
            plan["captioner"] = True
        if cv2 and not core.cv2_installed(self.paths) and not (detailer and not core.is_detailer_installed(self.paths)):
            items.append(("OpenCV (opencv-python-headless) — Apache-2.0", core.CV2_SIZE, self.paths.runtime))
            plan["cv2"] = True
        if detailer and not core.is_detailer_installed(self.paths):
            items.append((t("detailer_name") + " (OpenCV + YuNet + MediaPipe Palm)", core.DETAILER["size"],
                          core.detector_dir(self.paths.models)))
            plan["detailer"] = True
        if llm and self.v_llm_host.get() == "local":
            lm = core.LLM_MODEL_BY_KEY.get(llm, {"name": llm, "size": "?", "size_gb": 3.0})
            c = self.client("local")
            alive = c.alive(timeout=0.8, force=True)
            if not alive and not core.ollama_installed(self.paths):
                if IS_WIN:
                    items.append((t("ollama_name"), t("ollama_size"), self.paths.ollama_dir))
                    items.append((lm["name"], lm["size"], self.paths.ollama_models))
                    plan["ollama_install"] = True
                    plan["llm_pull"] = llm
            else:
                mdir, src = core.ollama_models_dir()
                self.llm_loc = (mdir, src)
                names = c.installed_models() if alive else core.installed_models_fs(mdir)
                self.llm_installed["local"] = names
                if not core.model_in_list(llm, names):
                    if src == "default" and not core.same_drive(mdir, self.paths.root) and not quiet and \
                            not self.st.get("ollama_offer_done"):
                        self.st["ollama_offer_done"] = True
                        self.save()
                        if messagebox.askyesno(APP_NAME, t("ollama_c_offer", path=mdir,
                                                           free=max(0.0, core.disk_free_gb(mdir)),
                                                           target=self.paths.ollama_models), parent=self.r):
                            plan["ollama_redirect"] = True
                            mdir = self.paths.ollama_models
                    items.append((lm["name"], lm["size"], mdir))
                    plan["llm_pull"] = llm
        if translator and self.v_llm_host.get() == "local":
            tm = core.LLM_MODEL_BY_KEY.get(translator, {"name": translator, "size": "?", "size_gb": 3.0})
            mdir = (self.llm_loc or core.ollama_models_dir())[0]
            names = self.llm_installed.get("local") or core.installed_models_fs(mdir)
            if not core.model_in_list(translator, names):
                items.append((f"{tm['name']} — {tm.get('license', '')}", tm["size"], mdir))
                plan["tr_pull"] = translator
        for name, size, dest, key in (extra or ()):
            items.append((name, size, dest))
            plan[key] = True
        if items and quiet:
            self.plan_missing = [name for name, _s, _d in items]
            return None
        if items and not self._confirm_downloads(items):
            return None
        return plan

    def _confirm_downloads(self, items):
        lines = [t("confirm_head"), ""]
        drives = {}
        for name, size, dest in items:
            lines.append(t("confirm_item", name=name, size=size, path=dest))
            drives[core.drive_label(dest)] = max(0.0, core.disk_free_gb(dest))
        lines += ["", t("confirm_free", drives=",  ".join(f"{d} {f:.1f} GB" for d, f in drives.items()))]
        if any("OpenRAIL" in name for name, _s, _d in items):
            lines += ["", t("confirm_rail")]
        lines += ["", t("confirm_q")]
        return messagebox.askyesno(t("confirm_title"), "\n".join(lines), parent=self.r)

    def _install_engine(self):
        self.status("status_install")
        self.log(t("log_engine_install", path=self.paths.runtime))
        info = core.install_engine(self.paths, self.hw, self.log, t, self.bytes_progress, self.abort)
        self.engine_info = info
        core.apply_engine_info(self.hw,info)
        self.log(t("log_engine_done", torch=info.get("torch", "?"), mode=core.engine_label(self.hw)))
        if self.hw.vendor == "nvidia" and not self.hw.cuda_usable:
            self.log(t("log_cuda_fail"))
        self.post(self.refresh_lists)

    def _download_image_model(self, m):
        self.status("status_download")
        self.log(t("log_download_start", name=m["name"], size=f"~{m['size_gb']:.1f} GB",
                   path=core.image_model_dir(self.paths.models, m)))
        core.download_image_model(self.paths.models, m, self.bytes_progress, self.abort)
        self.log(t("log_download_done", name=m["name"]))
        self.progress(100)
        self.post(self.refresh_lists)

    def _ensure_upscaler(self):
        if core.is_upscaler_installed(self.paths.models):
            return
        u = core.UPSCALER
        dest = core.upscaler_path(self.paths.models)
        self.status("status_download")
        self.log(t("log_download_start", name=u["name"], size=u["size"], path=dest))
        core.download_file(u["url"], dest, self.bytes_progress, self.abort, need_gb=u["size_gb"])
        core.copy_license_files(os.path.dirname(dest), core.UPSCALE_LICENSE)
        self.log(t("log_download_done", name=u["name"]))

    def _ensure_peft(self, plan):
        if not core.peft_installed(self.paths):
            if not plan.get("peft") and not plan.get("engine"):
                return False
            if not core.peft_installed(self.paths):
                self.status("status_install")
                core.install_peft(self.paths, self.log, t, self.bytes_progress, self.abort)
                self.log(t("log_peft_done"))
        if not core.peft_ready_in_process():
            self.log(t("log_peft_restart"))
            self.post(self._peft_restart_prompt)
            return False
        return True

    def _peft_restart_prompt(self):
        if messagebox.askyesno(t("restart_title"), t("peft_restart_q"), parent=self.r):
            self.restart_program()

    def _ensure_captioner(self):
        if core.is_captioner_installed(self.paths.models):
            return
        c = core.CAPTIONER
        self.status("status_download")
        self.log(t("log_download_start", name=c["name"], size=c["size"], path=core.captioner_dir(self.paths.models)))
        core.download_captioner(self.paths.models, self.bytes_progress, self.abort)
        self.log(t("log_download_done", name=c["name"]))
        self.post(self.refresh_lists)

    def ensure_llm_for_server(self, name, job=None):
        c = self.client("local")
        if not c.alive(timeout=1.5, force=True):
            if not core.ollama_installed(self.paths) or not core.start_local_ollama(self.paths, c):
                return None
        if not core.model_in_list(name, c.installed_models()):
            return None
        return c

    def server_captioner(self):
        if not core.is_captioner_installed(self.paths.models):
            return None
        cap = getattr(self, "_srv_captioner", None)
        if cap is None:
            device = self.hw.device if self.hw.cuda_usable else "cpu"
            cap = core.Captioner(core.captioner_dir(self.paths.models), device)
            self._srv_captioner = cap
        return cap

    def captioner_ok(self, parent=None):
        if not core.engine_status(self.paths):
            return True
        if os.path.isdir(os.path.join(self.paths.site_packages(), "transformers", "models", "florence2")):
            return True
        messagebox.showinfo(APP_NAME, t("cap_unsupported"), parent=parent or self.r)
        return False

    def free_vram_for_training(self):
        self.engine.unload()
        core.unload_upscaler()
        try:
            lc = self.client("local")
            if lc.alive(timeout=0.5):
                lc.unload_all()
        except Exception:
            pass
        core.free_gpu_memory()

    def open_lora_picker(self):
        if self.lora_win is not None and self.lora_win.alive():
            self.lora_win.w.lift()
            return
        self.lora_win = LoraPickerWindow(self)

    def _lora_plan(self, m):
        items = {i["id"]: i for i in self.lora_items()}
        specs, cards, skipped = [], [], []
        for sel in self.st.get("loras", []):
            it = items.get(sel["id"])
            if not it:
                skipped.append((sel["id"].split(":", 1)[-1], "missing"))
                continue
            if it["kind"] == "card":
                cards.append(it)
                continue
            if core.lora_compat(it["base"], core.model_family(m)) == "no":
                skipped.append((it["name"], "incompatible"))
                continue
            specs.append((it["id"], it["path"], float(sel.get("w", 0.8)), it))
        if self.v_pref_auto.get() and core.model_family(m) == "sd15":
            pref = os.path.join(core.own_lora_dir(self.paths), core.PREF_LORA_NAME + ".safetensors")
            if os.path.exists(pref) and not any(sp[1] == pref for sp in specs):
                it = items.get("own:" + core.PREF_LORA_NAME + ".safetensors") or \
                    {"name": "AILS tercih", "origin": "own", "trigger": "", "kind": "lora"}
                specs.append(("own:" + core.PREF_LORA_NAME + ".safetensors", pref,
                              float(self.v_pref_weight.get()), it))
        return specs, cards, skipped

    def sync_face_fix(self, sel, items):
        ids = tuple(sorted(x["id"] for x in sel))
        if self._face_lora_sig is None:
            self._face_lora_sig = ids
            return
        if ids == self._face_lora_sig:
            return
        added = set(ids).difference(self._face_lora_sig)
        self._face_lora_sig = ids
        if any(core.is_face_lora(items.get(key)) for key in added):
            self.v_detailer.set(True)

    def open_refine(self, path=None):
        if path is None:
            it = self.selected_item() or (self.gallery[0] if self.gallery else None)
            if not it:
                messagebox.showinfo(APP_NAME, t("no_image"), parent=self.r)
                return None
            path = it["path"]
        if not os.path.exists(path):
            messagebox.showinfo(APP_NAME, t("no_image"), parent=self.r)
            return None
        return ails_refine.open_window(self, path)

    def update_lora_label(self):
        if not hasattr(self, "lbl_loras"):
            return
        sel = self.st.get("loras", [])
        if hasattr(self, "v_detailer"):
            self.sync_face_fix(sel, {i["id"]: i for i in self.lora_items()} if sel else {})
        if not sel:
            self.lbl_loras.config(text=t("lora_none"), fg="#A5A9AE")
            return
        items = {i["id"]: i for i in self.lora_items()}
        m = self.model()
        parts, bad = [], False
        for x in sel:
            it = items.get(x["id"])
            if not it:
                parts.append("⚠ " + x["id"].split(":", 1)[-1])
                bad = True
                continue
            if it["kind"] == "card":
                parts.append("📝 " + it["name"])
                continue
            comp = core.lora_compat(it["base"], core.model_family(m))
            mark = "⚠ " if comp == "no" else (core.learn_icon(it["learn"]) + " " if it.get("learn") else "")
            bad = bad or comp == "no"
            parts.append(f"{mark}{it['name']} ({x['w']:.2f})")
        self.lbl_loras.config(text="🧩 " + ", ".join(parts) + ("   " + t("lora_incompat_note") if bad else ""),
                              fg=WARN if bad else BLUE)

    def on_rate(self, r):
        it = self.selected_item()
        if not it:
            messagebox.showinfo(APP_NAME, t("no_image"), parent=self.r)
            return
        key = os.path.abspath(it["path"])
        cur = self.ratings.get(key, {}).get("rating", 0)
        new = 0 if cur == r else r
        rec = core.add_feedback(self.paths, it["path"], it.get("meta") or {}, new)
        if new:
            self.ratings[key] = rec
        else:
            self.ratings.pop(key, None)
        self.log(t("log_rated_up" if new > 0 else "log_rated_down" if new < 0 else "log_rated_clear"))
        self._update_rate_buttons()
        self._refresh_caption(it)
        if self.style_win is not None and self.style_win.alive():
            self.style_win.update_state()

    def on_score(self, val):
        it = self.selected_item()
        if not it:
            self._update_rate_buttons()
            return
        key = os.path.abspath(it["path"])
        if val in ("—", ""):
            rec = core.add_feedback(self.paths, it["path"], it.get("meta") or {}, 0)
            self.ratings.pop(key, None)
            self.log(t("log_rated_clear"))
        else:
            s_ = max(1, min(10, int(val)))
            rec = core.add_feedback(self.paths, it["path"], it.get("meta") or {}, 0, score=s_)
            self.ratings[key] = rec
            self.log(t("log_scored", s=s_))
        self._update_rate_buttons()
        self._refresh_caption(it)
        if self.style_win is not None and self.style_win.alive():
            self.style_win.update_state()

    def _rating_of(self, it):
        return self.ratings.get(os.path.abspath(it["path"]), {}).get("rating", 0) if it else 0

    def _update_rate_buttons(self):
        if not hasattr(self, "b_like"):
            return
        it = self.selected_item()
        r = self._rating_of(it)
        self.b_like.config(text="👍✓" if r > 0 else "👍")
        self.b_dislike.config(text="👎✓" if r < 0 else "👎")
        if hasattr(self, "v_score"):
            sc = self.ratings.get(os.path.abspath(it["path"]), {}).get("score") if it else None
            self.v_score.set(str(sc) if sc else "—")

    def _caption_text(self, path, meta):
        if meta and meta.get("stage") == "sample":
            base = t("gal_sample", steps=meta.get("steps", ""))
        elif meta:
            base = f"{meta.get('width', '')}×{meta.get('height', '')}"
        else:
            base = os.path.basename(path)[:18]
        rec = self.ratings.get(os.path.abspath(path), {})
        if rec.get("score"):
            return base + f" ★{rec['score']}"
        r = rec.get("rating", 0)
        return base + (" 👍" if r > 0 else " 👎" if r < 0 else "")

    def _refresh_caption(self, it):
        for view in self.gallery_views:
            view.refresh()

    def _ensure_detailer(self):
        if core.is_detailer_installed(self.paths):
            return
        self.status("status_download")
        self.log(t("log_det_install", path=core.detector_dir(self.paths.models)))
        core.install_detector(self.paths, self.log, t, self.bytes_progress, self.abort)
        self.log(t("log_download_done", name=t("detailer_name")))
        self.post(self.refresh_lists)

    def _ensure_local_llm(self, name, plan):
        c = self.client("local")
        if not c.alive(timeout=1.0, force=True):
            if not core.ollama_installed(self.paths):
                if IS_WIN and plan.get("ollama_install"):
                    self.status("status_download")
                    self.log(t("log_ollama_install", path=self.paths.ollama_dir))
                    ok = core.install_ollama_windows(self.paths, self.log, self.bytes_progress, self.abort)
                    self.log(t("log_ollama_env_set", path=self.paths.ollama_models))
                    if not ok:
                        self.log(t("log_ollama_fail"))
                        return None
                else:
                    self.log(t("log_ollama_fail") if IS_WIN else t("log_ollama_manual"))
                    return None
            else:
                if plan.get("ollama_redirect"):
                    os.makedirs(self.paths.ollama_models, exist_ok=True)
                    core.set_user_env_var("OLLAMA_MODELS", self.paths.ollama_models)
                    self.log(t("log_ollama_env_set", path=self.paths.ollama_models))
                self.log(t("log_ollama_start"))
                if not core.start_local_ollama(self.paths, c):
                    self.log(t("log_ollama_fail"))
                    return None
        elif plan.get("ollama_redirect"):
            os.makedirs(self.paths.ollama_models, exist_ok=True)
            core.set_user_env_var("OLLAMA_MODELS", self.paths.ollama_models)
            self.log(t("log_ollama_env_set", path=self.paths.ollama_models))
            self.log(t("log_ollama_restart"))
            if not core.restart_local_ollama(self.paths, c):
                self.log(t("log_ollama_fail"))
                return None
        self.llm_loc = core.ollama_models_dir()
        names = c.installed_models()
        self.llm_installed["local"] = names
        if not core.model_in_list(name, names):
            if name not in (plan.get("llm_pull"), plan.get("tr_pull")):
                return None
            lm = core.LLM_MODEL_BY_KEY.get(name, {"size_gb": 3.0})
            core.check_space(self.llm_loc[0], lm["size_gb"] + 1.0)
            self.status("status_download")
            self.log(t("log_llm_pull", name=name))
            c.pull(name, self.bytes_progress, self.abort)
            self.llm_installed["local"] = c.installed_models()
            self.log(t("log_download_done", name=name))
        return c

    def _ensure_remote_llm(self, host, name):
        c = self.client(host)
        if not c.alive(timeout=3.0):
            self.log(t("remote_fail", host=host))
            lc = self.client("local")
            if lc.alive(timeout=0.8) and core.model_in_list(name, lc.installed_models()):
                self.log(t("remote_fallback"))
                return lc
            return None
        names = c.installed_models()
        self.llm_installed[host] = names
        if not core.model_in_list(name, names):
            lm = core.LLM_MODEL_BY_KEY.get(name, {"name": name, "size": "?"})
            ok = self.call_ui(lambda: messagebox.askyesno(APP_NAME, t("confirm_remote_pull", name=lm["name"], host=host,
                                                                     size=lm["size"]), parent=self.r))
            if not ok:
                return None
            self.status("status_download")
            self.log(t("log_llm_pull", name=name))
            c.pull(name, self.bytes_progress, self.abort)
            self.llm_installed[host] = c.installed_models()
            self.log(t("log_download_done", name=name))
        return c

    def on_download(self):
        item = self.v_manage.get()
        if not item:
            return
        pm = pro_module_for(item)
        if pm is not None:
            pm.on_download(self, item)
            return
        if item == "engine":
            if core.engine_status(self.paths):
                if not messagebox.askyesno(APP_NAME, t("engine_reinstall_q"), parent=self.r):
                    return
                if "torch" in sys.modules:
                    self._schedule_runtime_reset()
                    return
                core.remove_engine_marker(self.paths)
                plan = {"engine": True}
            else:
                plan = self._plan(engine=True)
        elif item.startswith("img:"):
            m = core.IMAGE_MODEL_BY_KEY[item[4:]]
            if core.is_image_model_installed(self.paths.models, m):
                messagebox.showinfo(APP_NAME, t("already_installed", name=m["name"]), parent=self.r)
                return
            plan = self._plan(model=m)
        elif item.startswith("up:"):
            if core.is_upscaler_installed(self.paths.models):
                messagebox.showinfo(APP_NAME, t("already_installed", name=core.UPSCALER["name"]), parent=self.r)
                return
            plan = self._plan(upscaler=True)
        elif item.startswith("cap:"):
            if core.is_captioner_installed(self.paths.models):
                messagebox.showinfo(APP_NAME, t("already_installed", name=core.CAPTIONER["name"]), parent=self.r)
                return
            if not self.captioner_ok():
                return
            plan = self._plan(engine=True, captioner=True)
        elif item.startswith("det:"):
            if core.is_detailer_installed(self.paths):
                messagebox.showinfo(APP_NAME, t("already_installed", name=t("detailer_name")), parent=self.r)
                return
            plan = self._plan(engine=True, detailer=True)
        else:
            name = item[4:]
            if self.v_llm_host.get() == "local":
                plan = self._plan(llm=name)
                if plan is not None and not plan and core.model_in_list(name, self.llm_installed.get("local", [])):
                    messagebox.showinfo(APP_NAME, t("already_installed", name=name), parent=self.r)
                    return
            else:
                plan = {}
        if plan is None:
            return
        self.start_job("download", self.job_download, item, plan)

    def job_download(self, item, plan):
        pm = pro_module_for(item)
        if pm is not None:
            pm.job_download(self, item, plan)
            return
        if item == "engine":
            self._install_engine()
        elif item.startswith("img:"):
            self._download_image_model(core.IMAGE_MODEL_BY_KEY[item[4:]])
        elif item.startswith("up:"):
            self._ensure_upscaler()
        elif item.startswith("det:"):
            if not core.engine_status(self.paths):
                if not plan.get("engine"):
                    raise JobFail()
                self._install_engine()
            self._ensure_detailer()
        elif item.startswith("cap:"):
            if not core.engine_status(self.paths):
                if not plan.get("engine"):
                    raise JobFail()
                self._install_engine()
            if plan.get("captioner"):
                self._ensure_captioner()
        else:
            name, host = item[4:], self.v_llm_host.get()
            if host == "local":
                c = self._ensure_local_llm(name, plan)
            else:
                c = self._ensure_remote_llm(host, name)
            if c is None:
                raise JobFail()
        self.status("status_done")

    def on_delete(self):
        item = self.v_manage.get()
        if not item or self.running():
            return
        pm = pro_module_for(item)
        if pm is not None:
            pm.on_delete(self, item)
            return
        if item == "engine":
            if not core.engine_status(self.paths) and not os.path.isdir(self.paths.venv):
                return
            if messagebox.askyesno(APP_NAME, t("confirm_delete_engine"), parent=self.r):
                self._schedule_runtime_reset()
            return
        if item.startswith("llm:"):
            name, host = item[4:], self.v_llm_host.get()
            if host == "local":
                if not messagebox.askyesno(APP_NAME, t("confirm_delete", name=name), parent=self.r):
                    return
            elif not messagebox.askyesno(APP_NAME, t("confirm_remote_delete", name=name, host=host), parent=self.r):
                return
            self.start_job("delete", self.job_delete_llm, host, name)
            return
        if item.startswith("img:"):
            m = core.IMAGE_MODEL_BY_KEY[item[4:]]
            name, path = m["name"], core.image_model_dir(self.paths.models, m)
        elif item.startswith("det:"):
            name, path = t("detailer_name"), core.detector_dir(self.paths.models)
        elif item.startswith("cap:"):
            name, path = core.CAPTIONER["name"], core.captioner_dir(self.paths.models)
        else:
            name, path = core.UPSCALER["name"], core.upscaler_path(self.paths.models)
        if not os.path.exists(path):
            return
        if not messagebox.askyesno(APP_NAME, t("confirm_delete", name=name), parent=self.r):
            return
        try:
            if item.startswith("img:") and self.engine.key == item[4:]:
                self.engine.unload()
            if item.startswith("up:"):
                core.unload_upscaler()
            if item.startswith("det:"):
                core.remove_detector(self.paths)
            core.delete_path(path)
            self.log(t("log_deleted", name=name))
        except Exception as e:
            self.log(friendly_error(e))
        self.refresh_lists()

    def job_delete_llm(self, host, name):
        c = self.client(host)
        if host == "local" and not c.alive(timeout=1.0, force=True):
            if not core.start_local_ollama(self.paths, c):
                self.log(t("log_ollama_fail"))
                raise JobFail()
        c.delete(name)
        self.llm_installed[host] = c.installed_models()
        self.log(t("log_deleted", name=name))

    def _schedule_runtime_reset(self):
        cfg = load_pointer()
        cfg["pending_runtime_reset"] = True
        save_pointer(cfg)
        if messagebox.askyesno(t("restart_title"), t("restart_q"), parent=self.r):
            self.restart_program()

    def on_start(self):
        if self.running():
            if not self.abort.is_set():
                self.abort.set()
                self.status("v2_status_stopping")
            return
        if self.queue_paused and self.waiting:
            self.queue_paused=False
            self.run_next()
            return
        self.enqueue_generation()

    def queue_words(self):
        return {
            "tr":("Sıraya ekle","Üretim sırası","Bekleyen","Kaldır","Duraklat","Devam et","Çalışıyor","Bekleyen üretimler silinsin ve uygulama kapatılsın mı?"),
            "de":("Einreihen","Warteschlange","Wartend","Entfernen","Pause","Fortsetzen","Aktiv","Warteschlange verwerfen und schließen?"),
            "ko":("추가","생성 대기열","대기","제거","일시 중지","계속","진행 중","대기열을 지우고 종료할까요?")
        }.get(T.code,("Enqueue","Queue","Waiting","Remove","Pause","Resume","Running","Discard queued requests and exit?"))

    def queue_changed(self):
        words=self.queue_words()
        self.studio.enqueue.config(text="＋ "+words[0])
        self.studio.queue_btn.config(text=words[1]+"  "+str(len(self.waiting))+("  Ⅱ" if self.queue_paused else ""))
        if getattr(self,"queue_page",None) and self.queue_page.winfo_exists():
            tree=self.queue_tree
            chosen=tree.selection()
            tree.delete(*tree.get_children())
            for request in ([self.active_request] if self.active_request else [])+self.waiting:
                number,p=request
                state=words[6] if request is self.active_request else words[2]
                tree.insert("","end",iid=str(number),values=(number,state,p["model"],p["count"]," ".join(p["text"].split())))
            if chosen and tree.exists(chosen[0]):
                tree.selection_set(chosen[0])
            self.pause_btn.config(text=words[5 if self.queue_paused else 4])

    def show_queue(self):
        if getattr(self,"queue_page",None) and self.queue_page.winfo_exists():
            self.queue_page.lift()
            return
        words=self.queue_words()
        w=self.queue_page=self.tool_page(False)
        w.title(words[1])
        buttons=tk.Frame(w,bg=BG)
        buttons.pack(side="bottom",fill="x",padx=14,pady=12)
        def pause():
            self.queue_paused=not self.queue_paused
            self.queue_changed()
            self.run_next()
        self.pause_btn=ttk.Button(buttons,command=pause)
        self.pause_btn.pack(side="left")
        def remove():
            selected=tree.selection()
            self.waiting[:]=[q for q in self.waiting if str(q[0]) not in selected]
            if not self.waiting:
                self.queue_paused=False
            self.queue_changed()
        delete=ttk.Button(buttons,text=words[3],command=remove,state="disabled")
        delete.pack(side="right")
        body=tk.Frame(w,bg=BG)
        body.pack(fill="both",expand=True,padx=14,pady=10)
        tree=self.queue_tree=ttk.Treeview(body,columns=("id","state","model","count","prompt"),show="headings",selectmode="browse")
        for col,title,width in zip(tree["columns"],("#",words[1],self.studio.l[1],t("lbl_count"),self.studio.l[2]),(55,140,160,72,270)):
            tree.heading(col,text=title)
            tree.column(col,width=width,stretch=col=="prompt")
        tree.bind("<<TreeviewSelect>>",lambda e:delete.configure(state="normal" if any(str(q[0]) in tree.selection() for q in self.waiting) else "disabled"))
        sb=ttk.Scrollbar(body,orient="vertical",command=tree.yview)
        sb.pack(side="right",fill="y")
        tree.configure(yscrollcommand=sb.set)
        tree.pack(fill="both",expand=True)
        self.queue_changed()

    def run_next(self):
        if self.running() or self.queue_paused or not self.waiting or self.closing:
            return
        self.active_request=self.waiting.pop(0)
        number,p=self.active_request
        if p.get("studio_image") and hasattr(self,"_comfy_monitor"):
            self._comfy_monitor.begin()
            self._comfy_monitor.update("Görsel · Onaylandı · Studio üretiyor")
        self.set_progress(0,"")
        self.log(f"{self.queue_words()[1]}  #{number}  ·  {p['model']}  × {p['count']}")
        target=self.job_generate_remote if p.get("remote") else self.job_generate
        if not self.start_job("generate",target,p):
            self.waiting.insert(0,self.active_request)
            self.active_request=None
            self.queue_paused=True
        self.queue_changed()



    def enqueue_generation(self, studio=None):
        import copy
        text = studio["text"] if studio else self.txt_prompt.get("1.0", "end").strip()
        if not text:
            messagebox.showinfo(APP_NAME, t("no_prompt"), parent=self.r)
            return
        m = core.IMAGE_MODEL_BY_KEY[studio["model"]] if studio else self.model()
        compare=bool(studio and studio.get("compare"))
        want_fix = (studio.get("face1024",False) if studio and studio.get("character") else self.v_detailer.get()) and not compare
        specs, cards, skipped = (studio["specs"], [], []) if studio else self._lora_plan(m)
        remote = not studio and self.v_image_host.get() not in ("local", "manual")
        try:
            exact=core.explicit_size(*studio["size"]) if studio else self.manual_dimensions()
            if exact and remote:
                raise ValueError("Özel boyut için Bu bilgisayar seçin.")
        except ValueError as exc:
            messagebox.showwarning(APP_NAME,str(exc),parent=self.r)
            return False
        if remote and not self.image_remote():
            messagebox.showinfo(APP_NAME, t("img_host_not_connected"), parent=self.r)
            self._auto_connect_image_host()
            return
        trn = None if compare else self.translator_for("gen")
        if remote:
            plan = self._plan(llm=self.v_llm.get() if self.v_use_llm.get() and not compare else None, translator=trn)
        else:
            plan = self._plan(engine=True, model=m, llm=self.v_llm.get() if self.v_use_llm.get() and not compare else None,
                              detailer=want_fix, peft=bool(specs), translator=trn)
        if plan is None:
            return
        self.save()
        try:
            seed = int(self.v_seed.get())
        except ValueError:
            seed = 12345
        params = {
            "text": text, "extra": self.txt_extra.get("1.0", "end").strip() if m.get("neg") else "", "model": m["key"],
            "llm": self.v_llm.get(), "llm_host": self.v_llm_host.get(), "use_llm": self.v_use_llm.get(),
            "translator": trn,
            "show_prompt": self.v_show_prompt.get(), "aspect": self.v_aspect.get(), "orient": self.v_orient.get(),
            "res": self.v_res.get(), "quality": self.v_quality.get(), "creativity": self.v_creat.get(),
            "creativity_auto": self.v_creat_auto.get(), "seed_random": self.v_seed_random.get(), "seed": seed,
            "count": int(self.v_count.get() or 1), "outdir": self.v_outdir.get(), "plan": plan,
            "steps_manual": self._steps_manual(), "sampler": self.v_sampler.get(), "hires": self.v_hires.get(),
            "detailer": want_fix, "face_panel": self.v_face_panel.get() and not remote,
            "auto_neg": self.v_auto_neg.get(), "save_base": self.v_save_base.get(),
            "lora_specs": specs, "cards": cards, "lora_skipped": skipped,
        }
        if remote:
            params.update(remote={"host": self.remote["host"], "key": self.remote["key"]}, model_info=m,
                          remote_loras=list(self.remote.get("loras") or []))
        if studio:
            output=os.path.join(params["outdir"],"ComfyUI")
            os.makedirs(output,exist_ok=True)
            params.update(studio_image=True,outdir=output,size=studio["size"],count=1,extra="",quality="balanced",steps_manual=0,
                          sampler="auto",hires="off",creativity_auto=True,face_panel=False)
        params["run_profile"]=self.effective_profile(m)
        if exact:
            params.update(size=exact,hires="off",local_exact=exact)
        if studio and studio.get("character"):
            import ails_comfy
            params.update(face1024=studio.get("face1024",False),repair_weights=studio.get("repair_weights",{}),portrait_weights=studio.get("portrait_weights",{}),portrait_flags=studio.get("portrait_flags",[]),character=studio["character"],count=len(studio["character"][1]),character_panel=studio["panel"],
                          profile_plan=studio.get("profile_plan",[]),archive_folder=ails_comfy.reference_group(self.paths,studio.get("archive_name","")),shot_names=studio.get("angles",[]))
        if compare:
            params.update(lora_pair=True,use_llm=False,show_prompt=False,raw_prompt=True,save_base=False)
        self.request_number+=1
        self.waiting.append((self.request_number,copy.deepcopy(params)))
        self._cancel_shutdown()
        self.queue_changed()
        self.run_next()
        return True

    def server_op(self, kind, params, image_png=None, on_log=True, remote=None):
        r = remote if remote is not None else self.remote
        cl = core.ImageServerClient(r["host"], r["key"])
        try:
            return cl.run_op(kind, params, input_png=image_png,
                             on_progress=lambda pct, txt="": self.progress(pct, txt),
                             on_log=(self.log if on_log else None), abort_event=self.abort)
        finally:
            cl.close()

    def _prepare_prompt(self, p, m):
        auto_fields = set()
        if p["aspect"] == "auto":
            auto_fields.add("aspect")
        if p["orient"] == "auto":
            auto_fields.add("orientation")
        if p["creativity_auto"] and m["cfg"]:
            auto_fields.add("creativity")
        src_text = p["text"]
        host = p["llm_host"] if p["llm_host"] != "manual" else getattr(self, "_prev_host", "local")
        if p.get("translator"):
            self.status("status_llm")
            en = self.translate_text(p["translator"], host, p["text"], p["plan"])
            if en:
                p = dict(p, text=en)
        raw_res = {"positive": p["text"], "negative": p["extra"] if m["neg"] else ""}
        res = raw_res
        if p["use_llm"]:
            self.status("status_llm")
            try:
                if p.get("remote"):
                    out = self.server_op("llm", {"model": m["key"], "llm": p["llm"], "text": p["text"],
                                                 "extra": p["extra"], "auto_fields": sorted(auto_fields)},remote=p["remote"])
                    r = out.get("result") or {}
                    if r.get("positive"):
                        res = r
                        self.log(t("log_llm_prompt", p=res["positive"]))
                        if m["neg"] and res.get("negative"):
                            self.log(t("log_llm_neg", n=res["negative"]))
                        chosen = [f"{k}={res[k]}" for k in ("aspect", "orientation", "creativity") if k in res]
                        if chosen:
                            self.log(t("log_llm_settings", s=", ".join(chosen)))
                    else:
                        self.log(t("log_ollama_fail"))
                        res = raw_res
                else:
                    if p["llm_host"] == "local":
                        c = self._ensure_local_llm(p["llm"], p["plan"])
                    else:
                        c = self._ensure_remote_llm(p["llm_host"], p["llm"])
                    if c is not None:
                        res, notes, cleaned = core.llm_make_prompt(
                            c, p["llm"], m, p["text"], p["extra"], auto_fields,
                            park_cb=self.engine.park, status_cb=lambda: self.status("status_llm"),
                            source_text=src_text)
                        if cleaned:
                            self.log(t("log_llm_cleaned", n=cleaned[0], m=cleaned[1]))
                        for kind, info in notes:
                            self.log(t("log_llm_" + kind, **info))
                        self.log(t("log_llm_prompt", p=res["positive"]))
                        if m["neg"] and res["negative"]:
                            self.log(t("log_llm_neg", n=res["negative"]))
                        chosen = [f"{k}={res[k]}" for k in ("aspect", "orientation", "creativity") if k in res]
                        if chosen:
                            self.log(t("log_llm_settings", s=", ".join(chosen)))
                    else:
                        self.log(t("log_ollama_fail"))
            except core.AbortedError:
                raise
            except Exception as e:
                self._write_file_log(traceback.format_exc())
                self.log(t("log_llm_fail", err=friendly_error(e)))
                res = raw_res
        lc = self.client("local")
        if lc.alive(timeout=0.5):
            names = lc.unload_all()
            if names:
                self.log(t("log_llm_unloaded", names=", ".join(names)))
        aspect = p["aspect"] if p["aspect"] != "auto" else res.get("aspect", "1:1")
        orient = p["orient"] if p["orient"] != "auto" else res.get("orientation", "landscape")
        creat = p["creativity"] if not p["creativity_auto"] else res.get("creativity", 5)
        return res["positive"], res["negative"], aspect, orient, creat

    def _preview_dialog(self, pos, neg, m):
        dlg = tk.Toplevel(self.r)
        dlg.title(t("preview_title"))
        dlg.configure(bg=CARD_BG)
        dlg.geometry("720x460")
        dlg.transient(self.r)
        dlg.grab_set()
        result = {"ok": False}
        tk.Label(dlg, text=t("preview_pos"), bg=CARD_BG, fg=BLUE, font=self.f.b10, anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        tp = tk.Text(dlg, height=8, font=self.f.n10, bg=FRM, fg=TXT, insertbackground=TXT, wrap="word")
        tp.insert("1.0", pos)
        tp.pack(fill="both", expand=True, padx=12)
        tn = None
        if m["neg"]:
            tk.Label(dlg, text=t("preview_neg"), bg=CARD_BG, fg=BLUE, font=self.f.b10, anchor="w").pack(fill="x", padx=12, pady=(8, 2))
            tn = tk.Text(dlg, height=4, font=self.f.n10, bg=FRM, fg=TXT, insertbackground=TXT, wrap="word")
            tn.insert("1.0", neg)
            tn.pack(fill="both", expand=True, padx=12)
        else:
            tk.Label(dlg, text=t("preview_neg_na"), bg=CARD_BG, fg="#A5A9AE", font=self.f.n9, anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        btns = tk.Frame(dlg, bg=CARD_BG)
        btns.pack(fill="x", padx=12, pady=10)

        def ok():
            result.update(ok=True, pos=tp.get("1.0", "end").strip(), neg=tn.get("1.0", "end").strip() if tn else "")
            dlg.destroy()

        tk.Button(btns, text=t("preview_ok"), bg=ORANGE, fg="white", font=self.f.b11, relief="flat", command=ok,
                  cursor="hand2").pack(side="left", fill="x", expand=True, ipady=5)
        tk.Button(btns, text=t("preview_cancel"), bg=RED, fg="white", font=self.f.b11, relief="flat",
                  command=dlg.destroy, cursor="hand2").pack(side="left", padx=(8, 0), ipady=5, ipadx=12)
        dlg.protocol("WM_DELETE_WINDOW", dlg.destroy)
        self.r.wait_window(dlg)
        return result

    def _character_result(self,panel,path,index,meta):
        try:
            self.r.nametowidget(panel).receive(path,index,meta)
        except (KeyError,tk.TclError,AttributeError):
            return

    def job_generate(self, p):
        m = core.IMAGE_MODEL_BY_KEY[p["model"]]
        plan = p["plan"]
        if not core.engine_status(self.paths):
            if not plan.get("engine"):
                raise JobFail()
            self._install_engine()
        if m.get("custom"):
            if not core.is_image_model_installed(self.paths.models, m):
                self.log(t("log_custom_missing", path=m["file"]))
                raise JobFail()
            if not m.get("diffusers_dir") and not core.custom_config_dir(self.paths.models, m["family"]):
                if not plan.get("model_config"):
                    raise JobFail()
                self.status("status_download")
                self.log(t("log_custom_cfg", base=core.IMAGE_MODEL_BY_KEY[m["family"]]["name"]))
                core.download_model_config(self.paths.models, m["family"], self.bytes_progress, self.abort)
        elif not core.is_image_model_installed(self.paths.models, m):
            if not plan.get("model"):
                raise JobFail()
            self._download_image_model(m)
        if p["detailer"] and plan.get("detailer") and not core.is_detailer_installed(self.paths):
            try:
                self._ensure_detailer()
            except (core.AbortedError, core.DiskFullError):
                raise
            except Exception as e:
                self._write_file_log(traceback.format_exc())
                self.log(t("log_det_unavailable", err=friendly_error(e)))

        specs = list(p.get("lora_specs") or [])
        for name, why in p.get("lora_skipped") or []:
            self.log(t("log_lora_skip_" + why, name=name))
        if specs and not self._ensure_peft(plan):
            self.log(t("log_lora_off"))
            specs = []
        pos, neg, aspect, orient, creat = self._prepare_prompt(p, m)
        if not p.get("raw_prompt"):
            pos, neg = self._merge_prompt_extras(m, p, specs, pos, neg)
        if p["show_prompt"]:
            r = self.call_ui(self._preview_dialog, pos, neg, m)
            if not r or not r.get("ok"):
                raise core.AbortedError("cancel")
            pos, neg = r["pos"], r["neg"]

        res = p["res"] if p["res"] != "auto" else "normal"
        quality = p["quality"] if p["quality"] != "auto" else "balanced"
        w, h = core.compute_size(m["base_px"], aspect, orient, res)
        if p.get("size"):
            w, h = core.explicit_size(*p["local_exact"]) if isinstance(p.get("local_exact"),tuple) else core.snap_size(m, *p["size"])
        steps = core.resolve_steps(m, quality, p["steps_manual"])
        cfg = core.creativity_to_cfg(creat, m) if m["cfg"] else m["fixed_cfg"]
        if p.get("cfg") is not None and m["cfg"]:
            cfg = max(1.0, min(20.0, float(p["cfg"])))
        profile = p.get("run_profile") or self.effective_profile(m)
        path = core.image_model_dir(self.paths.models, m)
        os.makedirs(p["outdir"], exist_ok=True)
        base_seed = random.randint(0, 2 ** 31 - 2) if p["seed_random"] else p["seed"]
        n = p["count"]
        do_hires = core.hires_enabled(p["hires"], m, quality, profile)
        do_fix = bool(p["detailer"]) and core.is_detailer_installed(self.paths)
        if p["detailer"] and not do_fix:
            self.log(t("log_det_skip"))
        sampler_txt = core.SAMPLER_NAMES.get("dpmpp_2m_karras" if p["sampler"] == "auto" else p["sampler"], "") \
            if m.get("samplers") else t("sampler_model")
        self.log(t("log_profile", profile=t("prof_" + profile), desc=t("prof_desc_" + profile)))
        self.log(t("log_quality", q=t("q_" + quality), steps=steps, sampler=sampler_txt,
                   hires=t("on") if do_hires else t("off"), fix=t("on") if do_fix else t("off")))
        if m.get("turbo") and steps > m["turbo"] * 2:
            self.log(t("log_turbo_steps", n=m["turbo"]))

        weights = [("base", 1.0)] + ([("hires", 0.7)] if do_hires else []) + ([("fix", 0.7)] if do_fix else [])
        total_w = sum(x for _k, x in weights)
        offsets, acc = {}, 0.0
        for key, wt in weights:
            offsets[key] = (acc / total_w, wt / total_w)
            acc += wt

        live = {"on": False, "pct": 0.0, "i": 0, "s": 0, "S": 0, "t0": 0.0, "last": 0.0, "durs": [], "warned": False}

        def mmss(sec):
            sec = int(max(0, sec))
            return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"

        def live_text():
            txt = t("counter", i=live["i"] + 1, n=n, s=live["s"], S=live["S"])
            now = time.time()
            txt += "  •  " + t("gen_elapsed", t=mmss(now - live["t0"]))
            if live["durs"]:
                ds = live["durs"][1:] or live["durs"]
                per = sum(ds[-5:]) / len(ds[-5:])
                left = per * max(0, live["S"] - live["s"]) - (now - live["last"])
                txt += "  •  " + t("gen_eta", per=per, left=mmss(left))
            elif live["s"] == 0:
                txt += "  •  " + t("gen_first_step")
            return txt

        def live_start(i, S, pct):
            now = time.time()
            live.update(on=True, i=i, s=0, S=S, pct=pct, t0=now, last=now, durs=[])
            self.progress(pct, live_text())

        def ticker():
            while getattr(self, "_gen_ticker_owner", None) is me:
                time.sleep(1.0)
                if getattr(self, "_gen_ticker_owner", None) is me and live["on"] and not self.abort.is_set():
                    self.progress(live["pct"], live_text())
        me = threading.current_thread()
        self._gen_ticker_owner = me
        threading.Thread(target=ticker, daemon=True).start()

        def make_cb(i, phase, k=0, K=1):
            off, wid = offsets[phase]

            def cb(s, S):
                frac = off + wid * ((k + s / float(max(1, S))) / max(1, K))
                now = time.time()
                if s < live["s"] or S != live["S"] or not live["on"]:
                    live.update(on=True, i=i, s=0, S=S, t0=now if not live["on"] else live["t0"], last=now, durs=[])
                if s > live["s"]:
                    live["durs"].append((now - live["last"]) / (s - live["s"]))
                    live["last"] = now
                live.update(s=s, pct=(i + frac) * 100.0 / n)
                if len(live["durs"]) >= 2 and not live["warned"] and phase == "base":
                    per = live["durs"][-1]
                    if per >= 15:
                        live["warned"] = True
                        self.log(t("log_gen_slow", per=per, mins=per * S / 60.0))
                self.progress(live["pct"], live_text())
            return cb

        reference=None
        character=isinstance(p.get("character"),tuple) and p.get("studio_image")
        compare=character and p.get("lora_pair")
        released_bridge=False
        original_specs=specs
        if compare and not specs:
            self.log("Karşılaştırma için LoRA yüklenemedi.")
            raise JobFail()
        if character:
            from PIL import Image as RefImage, ImageOps
            reference_path,angles=p["character"]
            plan=p.get("profile_plan",[])
            if reference_path and not plan:
                with RefImage.open(reference_path) as src:
                    reference=ImageOps.exif_transpose(src).convert("RGB")
                    reference.thumbnail((1024,1024),RefImage.Resampling.LANCZOS)
            original_prompt=pos
        for i in range(n):
            if character:
                keep="Preserve the identity and facial features of the reference person. Keep hair and clothing unless the prompt specifies changes. " if reference is not None else ""
                if plan:
                    import ails_comfy
                    references=[]
                    for filename in plan[i]:
                        with RefImage.open(filename) as src:
                            frame=ImageOps.exif_transpose(src).convert("RGB")
                            bound=704 if len(plan[i])>1 else 1024
                            frame.thumbnail((bound,bound),RefImage.Resampling.LANCZOS)
                            references.append(frame)
                    reference=references if len(references)>1 else references[0]
                    keep=ails_comfy.profile_prompt()
                pos=keep+(angles[i]+". " if angles[i] else "")+original_prompt
            specs=[] if compare and not i else original_specs
            if character and i<len(p.get("portrait_flags",[])) and p["portrait_flags"][i]:
                specs=[(key,file,p["portrait_weights"].get(info.get("name"),power),info) for key,file,power,info in specs]
            if character:
                specs=[sp for sp in specs if sp[2]!=0]
            seed = base_seed if compare else (base_seed + i) % (2 ** 31 - 1)
            reloads = 0
            while True:
                wd = core.RamWatchdog(self.abort, self.hw.ram_total_gb)
                try:
                    with wd:
                        if self.engine.key != m["key"] or self.engine.profile != profile:
                            self.status("status_loading")
                            self.post(self.set_indeterminate, "")
                            self.log(t("log_loading", name=m["name"]))
                            t0 = time.time()
                            self.engine.load(m, path, profile, self.hw)
                            if self.engine.ram_tight:
                                self.log(t("log_ram_tight"))
                            self.log(t("log_loaded", sec=time.time() - t0))
                        else:
                            self.engine.unpark()
                        active_specs = []
                        if specs or self.engine._loras:
                            applied, lerrs = self.engine.set_loras([(sp[0], sp[1], sp[2]) for sp in specs])
                            failed = {key for key, _ in lerrs}
                            applied = [(key, weight) for key, weight in applied if key not in failed]
                            active = {key for key, _ in applied}
                            active_specs = [sp for sp in specs if sp[0] in active]
                            if i == 0 or compare:
                                names = {sp[0]: sp[3].get("name", sp[0]) for sp in specs}
                                if applied:
                                    self.log(t("log_lora_applied", names=", ".join(f"{names[k]} ({w:.2f})"
                                                                               for k, w in applied)))
                                    rep = {r["key"]: r for r in getattr(self.engine, "lora_report", None) or []}
                                    for k, w0 in applied:
                                        r = rep.get(k)
                                        if not r:
                                            continue
                                        if r["strength"] is None:
                                            self.log(t("log_lora_bound", name=names.get(k, k), m=r["layers"],
                                                       n=r["total"] or "?", w=w0))
                                        else:
                                            self.log(t("log_lora_check", name=names.get(k, k), m=r["layers"],
                                                       n=r["total"] or "?", w=w0, e=100.0 * r["strength"]))
                                            if 0.0 < r["strength"] < 5e-4:
                                                self.log(t("log_lora_weak", name=names.get(k, k),
                                                           e=100.0 * r["strength"]))
                                for k, err in lerrs:
                                    self.log(t("log_lora_fail", name=names.get(k, k), err=err))
                            lora_used = [{"name": next((sp[3].get("name") for sp in specs if sp[0] == k), k),
                                          "w": round(w, 2)} for k, w in applied]
                        else:
                            lora_used = []
                        self.status("status_gen")
                        self.log(t("log_gen_start", i=i + 1, n=n, w=w, h=h, steps=steps, seed=seed))
                        if compare and len(lora_used)!=len(specs):
                            self.log("Karşılaştırma durdu · Seçilen LoRA’ların tümü uygulanamadı.")
                            raise JobFail()
                        if p.get("_sample") and not lora_used:
                            raise JobFail()
                        live_start(i, steps, i * 100.0 / n)
                        t0 = time.time()
                        img = self.engine.generate(m, pos, neg, w, h, steps, cfg, seed, make_cb(i, "base"),
                                                   self.abort, sampler=p["sampler"],reference=reference)
                    break
                except core.AbortedError:
                    if wd.triggered:
                        self.engine.unload()
                        self.log(t("log_ram_guard", free=wd.free_at_trigger))
                        raise core.AbortedError("ram")
                    raise
                except core.MemoryGuardError as e:
                    need, avail = e.args[0]
                    if p.get("studio_image") and not released_bridge:
                        import ails_comfy
                        released_bridge=True
                        if ails_comfy.release_idle_bridge(self.abort):
                            self.log("ComfyUI önbelleği boşaltıldı. Model yükleniyor.")
                            continue
                    self._studio_error=t("err_ram", need=need, avail=avail)
                    self.log(self._studio_error)
                    raise JobFail()
                except core.EngineBrokenError:
                    raise
                except core.EngineNotLoaded:
                    if reloads:
                        raise
                    reloads += 1
                    self.engine.unload()
                except Exception as e:
                    if not core.is_oom_error(e):
                        raise
                    self.engine.unload()
                    nxt = core.lower_profile(profile)
                    if nxt is None:
                        self.log(t("log_oom_final"))
                        raise JobFail()
                    profile = nxt
                    self.log(t("log_oom", profile=t("prof_" + profile)))
                    do_hires = do_hires and core.hires_enabled(p["hires"], m, quality, profile)

            if p.get("_sample"):
                if img.size != (512,512):
                    raise JobFail()
                from PIL.PngImagePlugin import PngInfo
                info=PngInfo()
                info.add_text("sample_prompt",p["text"])
                info.add_text("custom_prompt","1" if p.get("_custom_prompt") else "0")
                info.add_text("sample_seed",str(seed))
                img.save(p["_sample"]+".part",format="PNG",pnginfo=info)
                os.replace(p["_sample"]+".part",p["_sample"])
                p["_sample_saved"]=True
                live["on"]=False
                self._gen_ticker_owner=None
                self.status("status_done")
                return
            stage = {"img": img, "hires": None, "fix": None, "loras": lora_used,
                     "cards": [c.get("name", "") for c in p.get("cards") or []]}
            meta = self._gen_meta(m, p, pos, neg, seed, steps, cfg, w, h, aspect, orient, profile, quality, stage)
            fix_current=do_fix and not (character and i<len(p.get("shot_names",[])) and p["shot_names"][i].endswith("_Arka"))
            if p["save_base"] and (do_hires or fix_current):
                bpath = self._save_image(img, p["outdir"], m, seed, dict(meta, stage="base"), suffix="_base")
                self.post(self.add_to_gallery, bpath, dict(meta, stage="base"), False)
            try:
                if do_hires or fix_current:
                    self._run_passes(dict(p, lora_specs=active_specs), m, stage, pos, neg, steps, cfg, seed, do_hires, fix_current, make_cb, i)
            except core.AbortedError:
                meta = self._gen_meta(m, p, pos, neg, seed, steps, cfg, w, h, aspect, orient, profile, quality, stage)
                out_path = self._save_image(stage["img"], p["outdir"], m, seed, meta)
                self.log(t("log_saved_partial", path=out_path))
                self.post(self.add_to_gallery, out_path, meta, True)
                raise
            meta = self._gen_meta(m, p, pos, neg, seed, steps, cfg, w, h, aspect, orient, profile, quality, stage)
            suffix=("_B_LoRA" if i else "_A_base") if compare else ""
            if character and not compare and i<len(p.get("shot_names",[])):
                suffix="_"+core.safe_folder_name(p["shot_names"][i],"Sahne")
            out_path = self._save_image(stage["img"], p["outdir"], m, seed, meta,suffix=suffix)
            self.log(t("log_saved", path=out_path, sec=time.time() - t0))
            self.post(self.add_to_gallery, out_path, meta, True)
            if p.get("_collect") is not None:
                p["_collect"].append((out_path, meta))
            p["_last_path"] = out_path
            if character:
                meta["shot"]=p["shot_names"][i] if i<len(p.get("shot_names",[])) else "Sahne"
                meta["face_weights"]={k:p["portrait_weights"][k] for k in p.get("repair_weights",{}) if k in p.get("portrait_weights",{})}
                meta["repair_weights"]=p.get("repair_weights",{})
                if plan:
                    meta["profile_views"]=[os.path.basename(f) for f in plan[i]]
                self.post(self._character_result,p["character_panel"],out_path,i,meta)
                if p.get("archive_folder"):
                    import ails_comfy
                    try:
                        label=p["shot_names"][i] if i<len(p["shot_names"]) else "Sahne"
                        ails_comfy.archive_shot(self.paths,p["archive_folder"],out_path,meta,i,label,reference_path)
                    except (ValueError,OSError) as err:
                        self.log("Referans arşivi kaydedilemedi · "+str(err))
                        p["archive_error"]=str(err)
                if reference is None and i+1<n and not compare:
                    reference=stage["img"].convert("RGB")
                    reference.thumbnail((1024,1024),RefImage.Resampling.LANCZOS)
            live["on"] = False
        live["on"] = False
        self._gen_ticker_owner = None
        self.progress(100)
        self.status("status_done")
        if p.get("face_panel") and p.get("_last_path"):
            self.post(self.open_refine, p["_last_path"])

    def _merge_prompt_extras(self, m, p, specs, pos, neg):
        lead = [core.lora_trigger_text(sp[3]) for sp in specs] + [c.get("style", "") for c in p.get("cards") or []]
        if p.get("_sample"):
            lead=[x for x in lead if x and not re.search(r"(?<!\w)"+re.escape(x)+r"(?!\w)",pos,re.I)]
        lead = [x for x in lead if x]
        if lead:
            pos = core.merge_prompt_lists(", ".join(lead), pos)
        if m["neg"]:
            avoid = ", ".join(c.get("avoid", "") for c in p.get("cards") or [] if c.get("avoid"))
            if avoid:
                neg = core.merge_prompt_lists(neg, avoid)
        if m["neg"] and p["auto_neg"] and core.model_family(m) in ("sd15", "sdxl"):
            neg = core.merge_prompt_lists(neg, core.ANATOMY_NEGATIVE)
        return pos, neg

    def _gen_meta(self, m, p, pos, neg, seed, steps, cfg, w, h, aspect, orient, profile, quality, stage):
        img = stage["img"]
        meta = {"app": f"{APP_NAME} {APP_VERSION}", "model": m["name"], "model_key": m["key"], "prompt": pos,
                "negative": neg if m["neg"] else "", "user_text": p["text"], "extra": p["extra"], "seed": seed,
                "steps": steps, "cfg": cfg, "width": img.width, "height": img.height, "base_size": f"{w}x{h}",
                "aspect": aspect, "orient": orient, "profile": profile, "quality": quality,
                "sampler": core.SAMPLER_NAMES.get(self.engine.sampler, "") if m.get("samplers") else ""}
        if stage.get("hires"):
            meta["hires"] = "%dx%d" % tuple(stage["hires"])
            meta["hires_strength"] = m.get("hires_strength")
        if stage.get("fix") is not None:
            meta["fix"] = dict(stage["fix"])
        if stage.get("loras"):
            meta["loras"] = list(stage["loras"])
        if stage.get("cards"):
            meta["cards"] = list(stage["cards"])
        return meta

    def _run_passes(self, p, m, stage, pos, neg, steps, cfg, seed, do_hires, do_fix, make_cb, i):
        face1024=p.get("face1024") and isinstance(p.get("character"),tuple) and core.model_family(m)=="flux2_klein_4b"
        if not face1024 and not self.engine.supports_refine(m):
            self.log(t("log_pass_unsupported", name=m["name"]))
            return
        wd = core.RamWatchdog(self.abort, self.hw.ram_total_gb)
        try:
            with wd:
                if do_hires:
                    size = core.hires_size(stage["img"].width, stage["img"].height, m)
                    if size:
                        st = m.get("hires_strength", 0.45)
                        self.status("status_hires")
                        self.log(t("log_hires", w=size[0], h=size[1], s=st, steps=core.refine_steps(m, steps, st)))
                        try:
                            out, size = core.run_hires(self.engine, m, stage["img"], pos, neg, steps, cfg, seed,
                                                       make_cb(i, "hires"), self.abort)
                            stage["img"], stage["hires"] = out, size
                        except (core.AbortedError, core.EngineBrokenError, core.EngineNotLoaded, core.MemoryGuardError):
                            raise
                        except Exception as e:
                            if not do_fix or core.is_oom_error(e) or self.abort.is_set():
                                raise
                            self._write_file_log(traceback.format_exc())
                            self.log(t("log_pass_fail", err=friendly_error(e)))
                if do_fix:
                    self.status("status_fix_detect")
                    if face1024:
                        import ails_comfy
                        out,info=ails_comfy.face_pass(core,self.engine,m,stage["img"],self.paths.models,p.get("lora_specs",[]),p.get("repair_weights",{}),seed,make_cb(i,"fix",0,1),self.abort)
                    else:
                        out, info = core.quick_face_refine(self.engine, m, stage["img"], self.paths.models,
                                                           p.get("lora_specs") or [], step_cb=make_cb(i, "fix", 0, 1),
                                                           abort_event=self.abort)
                    if info["reason"] == "none":
                        self.log(t("log_fix_none"))
                    elif info["reason"] == "big":
                        self.log(t("log_fix_big", px=info["px"]))
                    else:
                        self.log(t("log_fix_done", id=info["id"]))
                    stage["img"], stage["fix"] = out, info if face1024 else {"face": info["face"]}
        except core.AbortedError:
            if wd.triggered:
                self.engine.unload()
                self.log(t("log_ram_guard", free=wd.free_at_trigger))
                raise core.AbortedError("ram")
            raise
        except core.EngineBrokenError:
            raise
        except Exception as e:
            self._write_file_log(traceback.format_exc())
            if core.is_oom_error(e):
                core.free_gpu_memory()
                self.log(t("log_pass_oom"))
            else:
                self.log(t("log_pass_fail", err=friendly_error(e)))

    def _save_image(self, img, outdir, m, seed, meta, suffix=""):
        from PIL.PngImagePlugin import PngInfo
        info = PngInfo()
        a1111 = f"{meta['prompt']}\n"
        if meta.get("negative"):
            a1111 += f"Negative prompt: {meta['negative']}\n"
        a1111 += f"Steps: {meta['steps']}, "
        if meta.get("sampler"):
            a1111 += f"Sampler: {meta['sampler']}, "
        a1111 += f"CFG scale: {meta['cfg']}, Seed: {seed}, Size: {meta['width']}x{meta['height']}, Model: {m['name']}"
        if meta.get("hires"):
            a1111 += f", Hires resize: {meta['hires']}, Denoising strength: {meta.get('hires_strength')}"
        if meta.get("fix"):
            a1111 += f", Face fix: {meta['fix'].get('face', 0)}"
        if meta.get("loras"):
            a1111 += ", LoRA: " + ", ".join(f"{x['name']}:{x['w']}" for x in meta["loras"])
        info.add_text("parameters", a1111)
        info.add_text("ails", json.dumps(meta, ensure_ascii=False))
        tag = core.safe_folder_name(m["name"], "model")[:40] if m.get("custom") else m["key"]
        name = time.strftime("%Y%m%d_%H%M%S") + f"_{tag}_{seed}{suffix}.png"
        path = os.path.join(outdir, name)
        core.check_space(outdir, 0.05)
        img.save(path, pnginfo=info)
        return path

    def on_upscale(self):
        it = self.selected_item()
        if not it:
            messagebox.showinfo(APP_NAME, t("no_image"), parent=self.r)
            return
        plan = {} if self.image_remote() else self._plan(engine=True, upscaler=True)
        if plan is None:
            return
        self.start_job("upscale", self.job_upscale, it["path"], dict(it.get("meta") or {}), plan)

    def job_upscale(self, src, meta, plan):
        from PIL import Image
        from PIL.PngImagePlugin import PngInfo
        if self.image_remote():
            return self._job_upscale_remote(src, meta)
        if not core.engine_status(self.paths):
            if not plan.get("engine"):
                raise JobFail()
            self._install_engine()
        self._ensure_upscaler()
        self.status("status_upscale")
        self.engine.park()
        core.free_gpu_memory()
        device = self.hw.device if (core.gpu_ready(self.hw) and self.hw.vram_gb >= 1.5) else "cpu"
        tile = 256 if self.hw.vram_gb >= 3 else 160
        img = Image.open(src)
        img.load()
        t0 = time.time()

        def cb(a, b):
            self.progress(a * 100.0 / b, f"{a}/{b}")

        try:
            try:
                net = core.load_upscaler(core.upscaler_path(self.paths.models), device)
                out = core.upscale_2x(img, net, device, tile=tile, progress_cb=cb, abort_event=self.abort)
            except core.EngineBrokenError:
                raise
            except Exception as e:
                if device == "cpu" or not core.is_oom_error(e):
                    raise
                core.unload_upscaler()
                self.log(t("log_oom", profile=t("prof_cpu")))
                device = "cpu"
                net = core.load_upscaler(core.upscaler_path(self.paths.models), device)
                out = core.upscale_2x(img, net, device, tile=tile, progress_cb=cb, abort_event=self.abort)
        finally:
            core.unload_upscaler()
        meta.update(width=out.width, height=out.height, upscaled="Real-ESRGAN x2plus")
        info = PngInfo()
        info.add_text("ails", json.dumps(meta, ensure_ascii=False))
        base, _ext = os.path.splitext(src)
        dst = base + "_2x.png"
        core.check_space(dst, 0.1)
        out.save(dst, pnginfo=info)
        self.log(t("log_upscale_done", path=dst, sec=time.time() - t0))
        self.post(self.add_to_gallery, dst, meta, True)
        self.progress(100)
        self.status("status_done")

    def _job_upscale_remote(self, src, meta):
        from PIL.PngImagePlugin import PngInfo
        self.status("status_upscale")
        t0 = time.time()
        with open(src, "rb") as f:
            png_in = f.read()
        out = self.server_op("upscale", {"meta": dict(meta or {})}, image_png=png_in)
        if not out.get("images"):
            raise JobFail()
        png_out, rmeta = out["images"][0]
        meta = dict(meta or {})
        meta.update(rmeta or {})
        info = PngInfo()
        info.add_text("ails", json.dumps(meta, ensure_ascii=False))
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(png_out))
        img.load()
        base, _ext = os.path.splitext(src)
        dst = base + "_2x.png"
        core.check_space(dst, 0.1)
        img.save(dst, pnginfo=info)
        self.log(t("log_upscale_done", path=dst, sec=time.time() - t0))
        self.post(self.add_to_gallery, dst, meta, True)
        self.progress(100)
        self.status("status_done")

    def _load_existing_gallery(self):
        d = self.v_outdir.get()
        files = []
        for folder in (("", "edits", "upscaled", "refined", "network") if d else ()):
            try:
                with os.scandir(os.path.join(d,folder)) as entries:
                    for entry in entries:
                        if entry.name.lower().endswith((".png",".jpg",".jpeg",".webp")) and entry.is_file():
                            files.append((entry.stat().st_mtime_ns, entry.path))
            except OSError:
                continue
        self.gallery.clear()
        self.gallery_index.clear()
        self.sel_index = None
        for view in self.gallery_views:
            view.cache.clear()
            view.cv.yview_moveto(0)
            view.refresh()
        for _, path in sorted(files):
            self.gallery_index[os.path.normcase(os.path.abspath(path))] = len(self.gallery)
            self.gallery.append({"path":path,"meta":None})
        if self.gallery:
            self.select(len(self.gallery)-1)
        else:
            self.preview_ref = None
            self.lbl_preview.config(image="", text=t("gallery_empty"))
            self._show_meta()
            self._update_rate_buttons()
        if getattr(self,"studio",None):
            self.studio.schedule()

    @staticmethod
    def read_gallery_meta(it, im):
        if it["meta"] is None:
            try:
                meta = json.loads(im.info.get("ails","{}"))
                it["meta"] = meta if isinstance(meta,dict) else {}
            except (ValueError,TypeError):
                it["meta"] = {}

    def add_to_gallery(self, path, meta, select=True):
        key = os.path.normcase(os.path.abspath(path))
        idx = self.gallery_index.setdefault(key,len(self.gallery))
        item = {"path":path,"meta":meta or {}}
        if idx == len(self.gallery):
            self.gallery.append(item)
        else:
            self.gallery[idx] = item
            for view in self.gallery_views:
                view.cache.clear()
        for view in self.gallery_views:
            if select:
                view.cv.yview_moveto(0)
            view.refresh()
        if select:
            self.select(idx)

    def _layout_actions(self, force_width=None):
        acts = getattr(self, "_acts", None)
        if acts is None:
            return
        avail = force_width or acts.winfo_width()
        if avail <= 1:
            return
        rows, x = [[]], 0
        for b in self._act_btns:
            w = b.winfo_reqwidth() + 6
            if rows[-1] and x + w > avail:
                rows.append([])
                x = 0
            rows[-1].append(b)
            x += w
        sig = tuple(tuple(str(b) for b in r) for r in rows)
        if sig == self._act_sig:
            return
        self._act_sig = sig
        for b in self._act_btns:
            b.pack_forget()
        for fr in self._act_rows:
            fr.pack_forget()
        while len(self._act_rows) < len(rows):
            self._act_rows.append(tk.Frame(acts, bg=BG))
        for i, r in enumerate(rows):
            fr = self._act_rows[i]
            fr.pack(side="top", fill="x", pady=(0 if i == 0 else 3, 0))
            for b in r:
                b.pack(in_=fr, side="left", padx=3)

    def selected_item(self):
        if self.sel_index is None or not (0 <= self.sel_index < len(self.gallery)):
            return None
        return self.gallery[self.sel_index]

    def select(self, idx):
        if not 0 <= idx < len(self.gallery):
            return
        it = self.gallery[idx]
        if it["meta"] is None:
            from PIL import Image
            try:
                with Image.open(it["path"]) as im:
                    self.read_gallery_meta(it, im)
            except (OSError,ValueError,Image.DecompressionBombError):
                it["meta"] = {}
        self._refresh_caption(it)
        self.sel_index = idx
        if self.lbl_preview.winfo_ismapped():
            self._schedule_preview()
        self._show_meta()
        self._update_rate_buttons()

    def _schedule_preview(self):
        if getattr(self, "_prev_job", None):
            self.r.after_cancel(self._prev_job)
        self._prev_job = self.r.after(150, self._render_preview)

    def _render_preview(self):
        self._prev_job = None
        if not self.lbl_preview.winfo_ismapped():
            return
        it = self.selected_item()
        if not it:
            return
        try:
            from PIL import Image, ImageTk
            w = max(100, self.lbl_preview.winfo_width() - 8)
            h = max(100, self.lbl_preview.winfo_height() - 8)
            with Image.open(it["path"]) as im:
                im.thumbnail((w, h))
                self.preview_ref = ImageTk.PhotoImage(im.copy())
            self.lbl_preview.config(image=self.preview_ref, text="")
        except Exception:
            self.lbl_preview.config(image="", text=os.path.basename(it["path"]))

    def _show_meta(self):
        it = self.selected_item()
        if not it:
            self.lbl_meta.config(text="")
            return
        m = it.get("meta") or {}
        if m:
            extra = ""
            if m.get("sampler"):
                extra += f" · {m['sampler']}"
            if m.get("hires"):
                extra += " · hires"
            if m.get("fix"):
                extra += " · " + t("meta_fix", f=m["fix"].get("face", 0), h=m["fix"].get("hand", 0))
            if m.get("stage") == "base":
                extra += " · " + t("meta_base")
            if m.get("loras"):
                extra += " · 🧩 " + ", ".join(f"{x.get('name')} {x.get('w')}" for x in m["loras"])
            if m.get("cards"):
                extra += " · 🎨 " + ", ".join(m["cards"])
            r = self._rating_of(it)
            if r:
                extra += " · " + (t("meta_liked") if r > 0 else t("meta_disliked"))
            txt = (f"{m.get('model', '')} | {m.get('width', '')}×{m.get('height', '')} | seed {m.get('seed', '')} | "
                   f"{m.get('steps', '')} steps{extra}\n{(m.get('prompt') or '')[:300]}")
        else:
            txt = os.path.basename(it["path"])
        self.lbl_meta.config(text=txt)

    def on_show_file(self):
        it = self.selected_item()
        if not it:
            return
        p = it["path"]
        try:
            if IS_WIN:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
            else:
                self.open_path(os.path.dirname(p))
        except Exception:
            self.open_path(os.path.dirname(p))

    def on_copy_prompt(self):
        it = self.selected_item()
        if not it:
            return
        self.r.clipboard_clear()
        self.r.clipboard_append((it.get("meta") or {}).get("prompt", ""))
        self.log(t("prompt_copied"))

    def on_pro_selected(self, m):
        it = self.selected_item()
        if not it:
            messagebox.showinfo(APP_NAME, t("no_image"), parent=self.r)
            return
        m.open_window(self, it["path"])

    def on_edit_selected(self):
        if EDITOR:
            self.on_pro_selected(EDITOR)

    def pro_windows(self):
        out = []
        for m in PRO_MODULES:
            try:
                w = m.current_window(self)
                if w is not None and w.alive():
                    out.append(w)
            except Exception:
                pass
        return out

    def on_reuse(self):
        it = self.selected_item()
        if not it or not it.get("meta"):
            return
        m = it["meta"]
        if m.get("model_key") in core.IMAGE_MODEL_BY_KEY:
            self.v_model.set(m["model_key"])
        self.txt_prompt.delete("1.0", "end")
        self.txt_prompt.insert("1.0", m.get("user_text") or m.get("prompt", ""))
        self.txt_extra.config(state="normal")
        self.txt_extra.delete("1.0", "end")
        self.txt_extra.insert("1.0", m.get("extra", ""))
        self._sync_step5()
        if m.get("aspect") in core.ASPECTS:
            self.v_aspect.set(m["aspect"])
        if m.get("orient") in ("landscape", "portrait"):
            self.v_orient.set(m["orient"])
        if "seed" in m:
            self.v_seed_random.set(False)
            self.v_seed.set(str(m["seed"]))

    def manual_dimensions(self):
        if self.v_custom_size.get():
            return core.explicit_size(self.v_custom_w.get(),self.v_custom_h.get())

    def size_text(self):
        try:
            w,h=self.manual_dimensions()
            return f"{w} × {h} px" + (" · Yüksek bellek kullanımı" if w*h>2400000 else "")
        except ValueError as exc:
            return str(exc)

    def size_controls(self,parent):
        bar=ttk.Frame(parent)
        def put(w,h):
            self.v_custom_w.set(w)
            self.v_custom_h.set(h)
            self.v_custom_size.set(True)
        ttk.Checkbutton(bar,text="Özel",variable=self.v_custom_size).pack(side="left")
        for var in (self.v_custom_w,self.v_custom_h):
            if var is self.v_custom_h:
                ttk.Label(bar,text=" × ").pack(side="left")
            entry=ttk.Entry(bar,textvariable=var,width=6)
            entry.pack(side="left")
            entry.bind("<KeyRelease>",lambda e:self.v_custom_size.set(True) if e.char else None)
            entry.bind("<<Paste>>",lambda e:self.v_custom_size.set(True))
        ttk.Button(bar,text="⇄",width=3,command=lambda:put(self.v_custom_h.get(),self.v_custom_w.get())).pack(side="left",padx=3)
        ttk.Button(bar,text="2K",width=4,command=lambda:put("2048","2048")).pack(side="left")
        return bar

    def open_advanced(self):
        if self.adv_win is not None and self.adv_win.winfo_exists():
            self.adv_win.lift()
            return
        w = self.tool_page(False)
        self.adv_win = w
        w.title(t("adv_title"))
        w.configure(bg=BG)
        if not isinstance(w, ToolPage):
            w.transient(self.r)
            tk.Label(w, text=t("adv_title"), bg=BG, fg=BLUE, font=self.f.b12).pack(pady=(10, 6))
        scroll = scroll_surface(w)
        cols = tk.Frame(scroll, bg=BG)
        cols.pack(fill="both", expand=True, padx=12)
        cols.grid_columnconfigure(0, weight=1)
        cols.grid_columnconfigure(1, weight=1)
        lf1 = ttk.LabelFrame(cols, text=t("adv_grp_image"))
        lf1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lf2 = ttk.LabelFrame(cols, text=t("adv_grp_quality"))
        lf2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        from types import SimpleNamespace
        center = ttk.LabelFrame(cols, text="ComfyUI · Modül merkezi")
        center.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        cols.grid_rowconfigure(1, weight=1)
        try:
            import ails_comfy
            ails_comfy.open_center(self, SimpleNamespace(**globals()), path=(self.selected_item() or {}).get("path",""), parent=center)
        except Exception:
            self._comfy_failure()
            for child in center.winfo_children():
                child.destroy()
            ttk.Label(center, text=t("comfy_unavailable"), wraplength=440).pack(padx=8, pady=6)
        b1 = tk.Frame(lf1, bg=BG)
        b1.pack(fill="both", expand=True, padx=10, pady=6)
        b1.grid_columnconfigure(1, weight=1)
        b2 = tk.Frame(lf2, bg=BG)
        b2.pack(fill="both", expand=True, padx=10, pady=6)
        b2.grid_columnconfigure(1, weight=1)
        WRAP = 360

        def row_label(parent, r, key):
            tk.Label(parent, text=t(key), bg=BG, fg=TXT, font=self.f.b9, anchor="w").grid(
                row=r, column=0, sticky="nw", pady=4, padx=(0, 8))

        def note(parent, r, fg="#A5A9AE"):
            lbl = tk.Label(parent, bg=BG, fg=fg, font=self.f.n9, anchor="w", justify="left", wraplength=WRAP)
            lbl.grid(row=r, column=1, sticky="w")
            return lbl

        row_label(b1, 0, "lbl_aspect")
        KeyCombo(b1, self.v_aspect, self._aspect_items, width=14).cb.grid(row=0, column=1, sticky="w")
        row_label(b1, 1, "lbl_orient")
        KeyCombo(b1, self.v_orient, self._orient_items, width=14).cb.grid(row=1, column=1, sticky="w")
        row_label(b1, 2, "lbl_res")
        KeyCombo(b1, self.v_res, self._res_items, width=14).cb.grid(row=2, column=1, sticky="w")
        row_label(b1, 3, "adv_size")
        lbl_size = tk.Label(b1, bg=BG, fg=GREEN, font=self.f.b10, anchor="w", justify="left", wraplength=WRAP)
        lbl_size.grid(row=3, column=1, sticky="w")
        self.size_controls(b1).grid(row=9,column=0,columnspan=2,sticky="w",pady=4)

        row_label(b1, 4, "adv_creativity")
        cf = tk.Frame(b1, bg=BG)
        cf.grid(row=4, column=1, sticky="ew")
        tk.Label(cf, text=t("adv_creat_low"), bg=BG, fg="#A5A9AE", font=self.f.n9).pack(side="left")
        scale = tk.Scale(cf, from_=1, to=10, orient="horizontal", variable=self.v_creat, bg=BG, fg=TXT,
                         troughcolor=FRM, highlightthickness=0, length=140, font=self.f.n9, activebackground=BLUE)
        scale.pack(side="left", padx=6)
        tk.Label(cf, text=t("adv_creat_high"), bg=BG, fg="#A5A9AE", font=self.f.n9).pack(side="left")
        chk_ca = dark_check(b1, self.v_creat_auto, self.f, fg=GREEN)
        chk_ca.config(text=t("auto"))
        chk_ca.grid(row=5, column=1, sticky="w")
        lbl_cna = note(b1, 6, WARN)

        row_label(b1, 7, "adv_seed")
        sf = tk.Frame(b1, bg=BG)
        sf.grid(row=7, column=1, sticky="w")
        ent = tk.Entry(sf, textvariable=self.v_seed, bg=FRM, fg=TXT, insertbackground=TXT, width=14, font=self.f.n10)
        ent.pack(side="left")
        chk_sr = dark_check(sf, self.v_seed_random, self.f, fg=GREEN)
        chk_sr.config(text=t("adv_seed_random"))
        chk_sr.pack(side="left", padx=8)
        row_label(b1, 8, "lbl_count")
        ttk.Combobox(b1, textvariable=self.v_count, values=[str(i) for i in range(1, 9)], state="readonly",
                     width=4).grid(row=8, column=1, sticky="w")

        row_label(b2, 0, "adv_quality")
        kq = KeyCombo(b2, self.v_quality, self._quality_items, width=26)
        kq.cb.grid(row=0, column=1, sticky="w")
        row_label(b2, 1, "adv_steps_manual")
        stf = tk.Frame(b2, bg=BG)
        stf.grid(row=1, column=1, sticky="w")
        vcmd = (w.register(lambda v: v == "" or (v.isdigit() and int(v) <= core.MAX_STEPS)), "%P")
        spin = tk.Spinbox(stf, from_=0, to=core.MAX_STEPS, textvariable=self.v_steps_manual, width=5,
                          validate="key", validatecommand=vcmd, bg=FRM, fg=TXT, insertbackground=TXT,
                          buttonbackground=BTN, font=self.f.n10, relief="flat")
        spin.pack(side="left")
        tk.Label(stf, text=t("adv_steps_zero"), bg=BG, fg="#A5A9AE", font=self.f.n9).pack(side="left", padx=6)
        lbl_steps = note(b2, 2)

        row_label(b2, 3, "adv_sampler")
        ks = KeyCombo(b2, self.v_sampler, self._sampler_items, width=26)
        ks.cb.grid(row=3, column=1, sticky="w")
        lbl_sampler = note(b2, 4)

        row_label(b2, 5, "adv_hires")
        kh = KeyCombo(b2, self.v_hires, self._hires_items, width=26)
        kh.cb.grid(row=5, column=1, sticky="w")
        lbl_hires = note(b2, 6)

        row_label(b2, 7, "adv_fix")
        ff = tk.Frame(b2, bg=BG)
        ff.grid(row=7, column=1, sticky="w")
        chk_fix = dark_check(ff, self.v_detailer, self.f, fg=BLUE)
        chk_fix.config(text=t("adv_fix_on"))
        chk_fix.pack(side="left")
        chk_panel = dark_check(ff, self.v_face_panel, self.f, fg=TXT)
        chk_panel.config(text=t("adv_face_panel"))
        chk_panel.pack(side="left", padx=(10, 0))
        lbl_fix = note(b2, 8)

        chk_neg = dark_check(b2, self.v_auto_neg, self.f, fg=GREEN)
        chk_neg.config(text=t("adv_auto_neg"))
        chk_neg.grid(row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))
        chk_base = dark_check(b2, self.v_save_base, self.f, fg=TXT)
        chk_base.config(text=t("adv_save_base"))
        chk_base.grid(row=10, column=0, columnspan=2, sticky="w")

        row_label(b2, 11, "adv_pref")
        pf = tk.Frame(b2, bg=BG)
        pf.grid(row=11, column=1, sticky="w", pady=(6, 0))
        chk_pref = dark_check(pf, self.v_pref_auto, self.f, fg=GREEN)
        chk_pref.config(text=t("adv_pref_auto"))
        chk_pref.pack(side="left")
        tk.Scale(pf, from_=0.0, to=1.0, resolution=0.05, orient="horizontal", variable=self.v_pref_weight, length=150,
                 bg=BG, fg=TXT, troughcolor=FRM, highlightthickness=0, font=self.f.n9,
                 activebackground=BLUE).pack(side="left", padx=6)
        lbl_pref = note(b2, 12)

        lbl_warn = tk.Label(w, bg=BG, fg=WARN, font=self.f.b9, anchor="w", justify="left", wraplength=760)
        lbl_warn.pack(fill="x", padx=16, pady=(6, 0))

        def update(*_a):
            if not w.winfo_exists():
                return
            m = self.model()
            a = self.v_aspect.get() if self.v_aspect.get() != "auto" else "1:1"
            o = self.v_orient.get() if self.v_orient.get() != "auto" else "landscape"
            r = self.v_res.get() if self.v_res.get() != "auto" else "normal"
            ww, hh = core.compute_size(m["base_px"], a, o, r)
            auto_note = f"  ({t('auto')})" if "auto" in (self.v_aspect.get(), self.v_orient.get()) else ""
            lbl_size.config(text=self.size_text() if self.v_custom_size.get() else f"{ww} × {hh} px — {m['name']}{auto_note}")
            if m["cfg"]:
                scale.config(state="disabled" if self.v_creat_auto.get() else "normal")
                chk_ca.config(state="normal")
                lbl_cna.config(text=f"CFG ≈ {core.creativity_to_cfg(self.v_creat.get(), m)}")
            else:
                scale.config(state="disabled")
                chk_ca.config(state="disabled")
                lbl_cna.config(text=t("adv_creat_na"))
            ent.config(state="disabled" if self.v_seed_random.get() else "normal")
            kq.refresh()
            prof = self.effective_profile(m)
            q = self.v_quality.get() if self.v_quality.get() != "auto" else "balanced"
            manual = self._steps_manual()
            steps = core.resolve_steps(m, q, manual)
            txt = t("adv_steps_manual_info", n=steps) if manual else t("adv_steps_preset_info", n=steps)
            if m.get("turbo"):
                txt += "\n" + t("adv_steps_turbo", n=m["turbo"])
            lbl_steps.config(text=txt)
            if m.get("samplers"):
                ks.cb.config(state="readonly")
                lbl_sampler.config(text=t("adv_sampler_info"))
            else:
                ks.cb.config(state="disabled")
                lbl_sampler.config(text=t("adv_sampler_na"))
            on = core.hires_enabled(self.v_hires.get(), m, q, prof)
            hs = core.hires_size(ww, hh, m) if on else None
            if hs:
                lbl_hires.config(text=t("adv_hires_info", w=hs[0], h=hs[1], s=m.get("hires_strength", 0.45)), fg=GREEN)
            else:
                lbl_hires.config(text=t("adv_hires_off_info"), fg="#A5A9AE")
            fix_on = self.v_detailer.get()
            if not fix_on:
                lbl_fix.config(text=t("adv_fix_off_info"), fg="#A5A9AE")
            elif core.is_detailer_installed(self.paths):
                lbl_fix.config(text=t("adv_fix_ready"), fg=GREEN)
            else:
                lbl_fix.config(text=t("adv_fix_missing", size=core.DETAILER["size"]), fg=WARN)
            chk_neg.config(state="normal" if m["neg"] and core.model_family(m) in ("sd15", "sdxl") else "disabled")
            pref = os.path.join(core.own_lora_dir(self.paths), core.PREF_LORA_NAME + ".json")
            if core.model_family(m) != "sd15":
                lbl_pref.config(text=t("adv_pref_sd15_only"), fg="#A5A9AE")
            elif os.path.exists(pref):
                try:
                    with open(pref, encoding="utf-8") as fh:
                        pi = json.load(fh)
                except Exception:
                    pi = {}
                lbl_pref.config(text=t("adv_pref_info", steps=pi.get("steps", 0), judged=pi.get("judged", 0),
                                       date=pi.get("updated", "")), fg=GREEN)
            else:
                lbl_pref.config(text=t("adv_pref_none"), fg="#A5A9AE")
            warn = []
            if r == "high" and prof in ("low", "cpu"):
                warn.append(t("adv_warn_high"))
            if hs and prof in ("low", "cpu"):
                warn.append(t("adv_warn_hires_slow"))
            lbl_warn.config(text="\n".join(warn))

        traces = []
        for v in (self.v_custom_size,self.v_custom_w,self.v_custom_h,self.v_aspect, self.v_orient, self.v_res, self.v_creat, self.v_creat_auto, self.v_seed_random,
                  self.v_model, self.v_quality, self.v_steps_manual, self.v_sampler, self.v_hires, self.v_detailer,
                  self.v_face_panel, self.v_profile):
            traces.append((v, v.trace_add("write", update)))

        def reset():
            for v, val in ((self.v_custom_size,False),(self.v_aspect, "auto"), (self.v_orient, "auto"), (self.v_res, "auto"),
                           (self.v_quality, "auto"), (self.v_creat, 5), (self.v_creat_auto, True),
                           (self.v_seed_random, True), (self.v_count, "1"), (self.v_steps_manual, "0"),
                           (self.v_sampler, "auto"), (self.v_hires, "auto"), (self.v_detailer, False),
                           (self.v_face_panel, False), (self.v_auto_neg, True),
                           (self.v_save_base, False), (self.v_pref_auto, True), (self.v_pref_weight, 0.6)):
                v.set(val)

        def close():
            for v, tid in traces:
                try:
                    v.trace_remove("write", tid)
                except Exception:
                    pass
            if not str(self.v_steps_manual.get()).strip():
                self.v_steps_manual.set("0")
            self.adv_win = None
            self.save()
            w.destroy()

        self._adv_close = close
        btns = tk.Frame(w, bg=BG)
        btns.pack(fill="x", padx=16, pady=12)
        ttk.Button(btns, text=t("adv_reset"), command=reset).pack(side="left")
        ttk.Button(btns, text=t("adv_close"), command=close).pack(side="right")
        w.protocol("WM_DELETE_WINDOW", close)
        update()
        w.update_idletasks()
        fit_window(w, cols.winfo_reqwidth()+54,cols.winfo_reqheight()+122,400,300)

    def open_style_window(self):
        if self.style_win is not None and self.style_win.alive():
            self.style_win.w.lift()
            return
        self.style_win = StyleStudioWindow(self)

    def on_data_dir(self):
        if self.running():
            messagebox.showinfo(APP_NAME, t("busy"), parent=self.r)
            return
        cur = self.paths.root
        if not messagebox.askyesno(t("data_dir_title"), t("data_dir_info", path=cur,
                                                          free=max(0.0, core.disk_free_gb(cur))), parent=self.r):
            return
        d = filedialog.askdirectory(parent=self.r, title=t("data_dir_title"))
        if not d:
            return
        new = os.path.abspath(d)
        if os.path.dirname(new) == new or (IS_WIN and len(new) <= 3):
            new = os.path.join(new, core.DEFAULT_ROOT_NAME)
        nc, cc = os.path.normcase(new), os.path.normcase(cur)
        if nc == cc:
            messagebox.showinfo(t("data_dir_title"), t("data_dir_same"), parent=self.r)
            return
        if nc.startswith(cc + os.sep):
            messagebox.showwarning(t("data_dir_title"), t("data_dir_inside"), parent=self.r)
            return
        if not core.is_writable_dir(new):
            messagebox.showwarning(t("data_dir_title"), t("loc_not_writable"), parent=self.r)
            return
        size = core.data_move_size(cur) / core.GB
        free = core.disk_free_gb(new)
        if not core.same_drive(new, cur) and 0 <= free < size + 1.0:
            messagebox.showwarning(t("data_dir_title"), t("err_disk_full", drive=core.drive_label(new),
                                                          need=size + 1.0, free=free), parent=self.r)
            return
        if not messagebox.askyesno(t("data_dir_title"), t("data_dir_move_q", size=size, path=new), parent=self.r):
            return
        cfg = load_pointer()
        cfg["pending_move"] = {"from": cur, "to": new}
        save_pointer(cfg)
        self.restart_program()

    def restart_program(self):
        self.save()
        py = None
        lp = load_pointer().get("launcher_python")
        for cand in (lp, core.base_python(), sys.executable):
            if cand and os.path.exists(cand) and _outside(cand, self.paths.root):
                py = cand
                break
        py = py or core.base_python() or sys.executable
        env = core.sub_env(drop_ours=True)
        try:
            subprocess.Popen([py, SCRIPT_PATH, "--wait-pid", str(os.getpid())], cwd=APP_DIR, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             **core.no_window_kwargs())
        except Exception as e:
            self.log(friendly_error(e))
            return
        self.on_close()

    def choose_outdir(self):
        d = filedialog.askdirectory(initialdir=self.v_outdir.get(), parent=self.r)
        if d:
            self.v_outdir.set(d)
            self.save()
            self._load_existing_gallery()

    def open_path(self, p):
        try:
            os.makedirs(p, exist_ok=True)
            if IS_WIN:
                os.startfile(p)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", p])
            else:
                subprocess.Popen(["xdg-open", p])
        except Exception:
            pass

    def show_licenses(self):
        w = self.tool_page()
        w.title(t("licenses_title"))
        w.configure(bg=BG)
        if not isinstance(w, ToolPage):
            w.geometry("860x640")
        top = tk.Frame(w, bg=BG)
        top.pack(fill="x", padx=10, pady=(10, 0))
        ttk.Button(top, text=t("lic_open_folder"), command=lambda: open_folder(LICENSES_DIR)).pack(side="left")
        ack = load_pointer().get("license_ack") or {}
        if ack.get("date"):
            tk.Label(top, text=t("lic_accepted_on", date=ack["date"]), bg=BG, fg=GREEN, font=self.f.n9).pack(
                side="left", padx=10)
        box = tk.Frame(w, bg=BG)
        box.pack(fill="both", expand=True, padx=10, pady=10)
        sb = ttk.Scrollbar(box, orient="vertical")
        txt = tk.Text(box, bg="#161719", fg=TXT, font=self.f.n9, wrap="word", relief="flat", yscrollcommand=sb.set,
                      padx=8, pady=6)
        sb.config(command=txt.yview)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        lines = [t("licenses_title"), "", t("lic_intro"), "", "— Models —"]
        for m in core.IMAGE_MODELS:
            lines.append(f"• {m['name']}  ({m['repo']}) — {m['license']}")
        for m in core.LLM_MODELS + core.VLM_MODELS:
            lines.append(f"• {m['name']}  (Ollama: {m['key']}) — {m['license']}")
        for k, sp in core.TRAIN_SPECS.items():
            if sp.get("base_repo"):
                lines.append(f"• {sp['base_name']}  ({sp['base_repo']}, training) — {sp['license']}")
        lines.append(f"• {core.CAPTIONER['name']}  ({core.CAPTIONER['repo']}) — {core.CAPTIONER['license']}")
        lines.append(f"• {core.UPSCALER['name']} (xinntao/Real-ESRGAN) — {core.UPSCALER['license']}")
        lines.append("• YuNet face detector (opencv/opencv_zoo) — MIT")
        lines.append("• MediaPipe palm detector (opencv/opencv_zoo, Google) — Apache-2.0")
        lines.append("• lbpcascade_animeface (nagadomi) — MIT")
        for pm in PRO_MODULES:
            for name, lic in getattr(pm, "LICENSES", ()):
                lines.append(f"• {name} — {lic}")
        lines += ["", t("lic_rail"), "", "— Software —",
                  "• Python — PSF License", "• Tcl/Tk — Tcl/Tk License (BSD-style)", "• PyTorch — BSD-3-Clause",
                  "• Hugging Face diffusers / transformers / accelerate / huggingface_hub / safetensors / tokenizers / "
                  "peft — Apache-2.0", "• sentencepiece — Apache-2.0", "• protobuf — BSD-3-Clause", "• Ollama — MIT",
                  "• Pillow — MIT-CMU (HPND)", "• NumPy — BSD-3-Clause", "• psutil — BSD-3-Clause",
                  "• requests — Apache-2.0", "• OpenCV (opencv-python-headless) — Apache-2.0 (bundled FFmpeg: LGPL-2.1)",
                  "• NVIDIA CUDA runtime (via PyTorch wheels) — NVIDIA CUDA EULA (redistributable components)", "",
                  t("lic_addons"), "", "— " + t("lic_dlg_title") + " —", ""]
        txt.insert("1.0", "\n".join(lines) + "\n")
        _fill_license_text(txt, (UI_FONT, 9))
        txt.config(state="disabled")

    def _trigger_shutdown(self):
        self._shutdown_active = True
        try:
            if IS_WIN:
                subprocess.Popen(["shutdown", "/s", "/t", "60"], **core.no_window_kwargs())
            else:
                subprocess.Popen(["shutdown", "-h", "+1"])
        except Exception:
            return
        dlg = tk.Toplevel(self.r)
        dlg.title(t("shutdown_title"))
        dlg.geometry("460x200")
        dlg.configure(bg=CARD_BG)
        dlg.attributes("-topmost", True)
        dlg.resizable(False, False)
        tk.Label(dlg, text=t("shutdown_msg"), bg=CARD_BG, fg=WARN, font=self.f.b10, justify="center",
                 pady=16, wraplength=430).pack(fill="x", padx=12)

        def abort():
            self.v_shutdown.set(False)
            self._cancel_shutdown()
            if dlg.winfo_exists():
                dlg.destroy()

        tk.Button(dlg, text=t("shutdown_cancel"), bg="#c62828", fg="white", font=self.f.b11, relief="flat",
                  cursor="hand2", command=abort).pack(fill="x", padx=24, pady=8, ipady=8)

        def poll():
            if not dlg.winfo_exists():
                return
            if not self.v_shutdown.get() or not self._shutdown_active:
                abort()
                return
            dlg.after(400, poll)

        dlg.protocol("WM_DELETE_WINDOW", abort)
        dlg.after(400, poll)

    def _cancel_shutdown(self):
        if not self._shutdown_active:
            return
        self._shutdown_active = False
        try:
            if IS_WIN:
                subprocess.Popen(["shutdown", "/a"], **core.no_window_kwargs())
            else:
                subprocess.Popen(["shutdown", "-c"])
        except Exception:
            pass

    def on_close(self):
        if self.waiting and not messagebox.askyesno(APP_NAME,self.queue_words()[7],parent=self.r):
            return
        self.closing=True
        self.waiting.clear()
        self.abort.set()
        for w in self.pro_windows():
            try:
                w.collect()
            except Exception:
                pass
        self.save()
        self.stop_api_server(quiet=True)
        self._cancel_shutdown()
        try:
            self.engine.unload()
        except Exception:
            pass
        for c in list(self.clients.values()):
            c.close()
        try:
            self.r.destroy()
        except Exception:
            pass
        os._exit(0)


def _install_gui_guard(root, paths=None):
    def handler(exc, val, tb):
        try:
            txt = "".join(traceback.format_exception(exc, val, tb))
        except Exception:
            txt = str(val)
        try:
            if paths is not None:
                os.makedirs(paths.logs, exist_ok=True)
                with open(os.path.join(paths.logs, "gui_errors.log"), "a", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + txt + "\n\n")
        except Exception:
            pass
        try:
            messagebox.showerror(APP_NAME, friendly_error(val), parent=root)
        except Exception:
            pass
    try:
        root.report_callback_exception = handler
    except Exception:
        pass


def gui_main():
    ensure_std_streams()
    cfg = load_pointer()
    if not cfg.get("data_root"):
        return launcher_main()
    paths = core.DataPaths(cfg["data_root"])
    try:
        paths.ensure_dirs()
    except OSError as exc:
        _box("error", APP_NAME, str(exc))
        return 1
    core.apply_env(paths)
    T.set(LANGS.get(cfg.get("lang") or "English", "en"))
    if not ensure_license_ack(cfg):
        return 0
    root = tk.Tk()
    _install_gui_guard(root, paths)
    try:
        ImageStudio(root, paths)
    except Exception:
        _startup_error(*sys.exc_info(), paths=paths)
        try:
            root.destroy()
        except tk.TclError:
            pass
        return 1
    threading.Thread(target=ensure_start_menu_shortcut, args=(paths,), daemon=True).start()
    root.mainloop()
    return 0


APP_USER_MODEL_ID = "GTEtemcan.AILocalImageStudio"
_LNK_CS = r"""
using System; using System.Runtime.InteropServices; using System.Text;
[ComImport, Guid("00021401-0000-0000-C000-000000000046")] class AilsShellLink {}
[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
interface IAilsShellLinkW {
  void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int c, IntPtr fd, uint fl);
  void GetIDList(out IntPtr p); void SetIDList(IntPtr p);
  void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder n, int c);
  void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string n);
  void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder d, int c);
  void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string d);
  void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder a, int c);
  void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string a);
  void GetHotkey(out short h); void SetHotkey(short h); void GetShowCmd(out int s); void SetShowCmd(int s);
  void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder p, int c, out int i);
  void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string p, int i);
  void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string p, uint r);
  void Resolve(IntPtr h, uint f); void SetPath([MarshalAs(UnmanagedType.LPWStr)] string f);
}
[StructLayout(LayoutKind.Sequential, Pack = 4)] struct AilsPropKey { public Guid fmtid; public uint pid; }
[StructLayout(LayoutKind.Explicit)] struct AilsPropVar { [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p; [FieldOffset(16)] public IntPtr p2; }
[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
interface IAilsPropertyStore {
  void GetCount(out uint c); void GetAt(uint i, out AilsPropKey k); void GetValue(ref AilsPropKey k, out AilsPropVar v);
  void SetValue(ref AilsPropKey k, ref AilsPropVar v); void Commit();
}
[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("0000010b-0000-0000-C000-000000000046")]
interface IAilsPersistFile {
  void GetClassID(out Guid g); [PreserveSig] int IsDirty();
  void Load([MarshalAs(UnmanagedType.LPWStr)] string f, uint m);
  void Save([MarshalAs(UnmanagedType.LPWStr)] string f, bool r);
  void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string f);
  void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string f);
}
public static class AilsLnk {
  public static void Make(string lnk, string target, string args, string wd, string icon, string id, string desc) {
    var l = (IAilsShellLinkW)new AilsShellLink();
    l.SetPath(target); l.SetArguments(args); l.SetWorkingDirectory(wd); l.SetIconLocation(icon, 0); l.SetDescription(desc);
    var ps = (IAilsPropertyStore)l;
    var k = new AilsPropKey { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid = 5 };
    var v = new AilsPropVar { vt = 31, p = Marshal.StringToCoTaskMemUni(id) };
    ps.SetValue(ref k, ref v); ps.Commit();
    ((IAilsPersistFile)l).Save(lnk, true);
    Marshal.FreeCoTaskMem(v.p);
  }
}
"""


def _launch_target():
    seen = []
    for d in (APP_DIR, os.getcwd(), os.path.dirname(os.path.abspath(sys.argv[0] or "."))):
        if d and d not in seen:
            seen.append(d)
            exe = os.path.join(d, "AI_Local_Image_Studio.exe")
            if os.path.isfile(exe):
                return exe, "", d
    if getattr(sys, "frozen", False):
        return sys.executable, "", os.path.dirname(sys.executable)
    if os.path.isfile(SCRIPT_PATH) and SCRIPT_PATH.endswith(".py"):
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        return (pyw if os.path.isfile(pyw) else py), '"' + SCRIPT_PATH + '"', os.path.dirname(SCRIPT_PATH)
    return None


def ensure_start_menu_shortcut(paths):
    if not IS_WIN:
        return
    try:
        tgt, ico = _launch_target(), _icon_file()
        appdata = os.environ.get("APPDATA")
        if not tgt or not ico or not appdata:
            return
        target, args, wd = tgt
        lnk = os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", APP_NAME + ".lnk")
        mark_path = os.path.join(paths.root, "shortcut.json")
        mark = {"lnk": lnk, "target": target, "args": args, "icon": ico, "id": APP_USER_MODEL_ID, "v": 1}
        try:
            with open(mark_path, encoding="utf-8") as f:
                if json.load(f) == mark and os.path.exists(lnk):
                    return
        except Exception:
            pass

        def q(x):
            return "'" + str(x).replace("'", "''") + "'"
        ps = ("$ErrorActionPreference='Stop'\n"
              "Add-Type -TypeDefinition @'\n" + _LNK_CS.strip() + "\n'@\n"
              "[AilsLnk]::Make(" + ",".join(q(x) for x in (lnk, target, args, wd, ico, APP_USER_MODEL_ID, APP_NAME))
              + ")\n")
        import tempfile
        fd, script = tempfile.mkstemp(suffix=".ps1")
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
            f.write(ps)
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        finally:
            try:
                os.remove(script)
            except Exception:
                pass
        if r.returncode == 0 and os.path.exists(lnk):
            with open(mark_path, "w", encoding="utf-8") as f:
                json.dump(mark, f)
            try:
                import ctypes
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
            except Exception:
                pass
        else:
            core.setup_log(paths, "start menu shortcut: " + (r.stderr or b"").decode("utf-8", "replace")[-400:])
    except Exception as e:
        core.setup_log(paths, f"start menu shortcut: {type(e).__name__}: {e}")


def _set_app_user_model_id():
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass


def main():
    ensure_std_streams()
    _set_app_user_model_id()
    if "--ails-child" in sys.argv:
        sys.exit(gui_main() or 0)
    cfg = load_pointer()
    if cfg.get("data_root") and not cfg.get("setup_first_run") and not cfg.get("pending_move") and not cfg.get("pending_runtime_reset") and \
            core.running_in_venv(core.DataPaths(cfg["data_root"])):
        sys.exit(gui_main() or 0)
    sys.exit(launcher_main() or 0)




import os, json, zlib, base64
import webbrowser as _wb, threading as _th
try:
    import urllib.request as _ulr
except Exception:
    _ulr = None

_PRO_BUY_URL = "https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143"
_GH_REPO = "etemcankvrc/AI-Local-Image-Studio"
_GH_FALLBACK = "https://github.com/etemcankvrc/AI-Local-Image-Studio/releases"
_FREE_CUR_VER = APP_VERSION

_FREE_I18N = {
    "English": {"bar": "FREE EDITION - PRO adds the Editor, AI Upscale, Image-to-Video & the judge (one-time purchase)",
                "btn": "Get PRO - one-time",
                "upd_t": "New free version available",
                "upd_m": "A new free version ({n}) is on GitHub.\nYour version: v{c}\n\nOpen the download page?"},
    "Turkce": {"bar": "UCRETSIZ SURUM - Duzenleyici, AI Buyutme, Gorselden Video ve hakem PRO'da (tek seferlik satin alma)",
               "btn": "PRO al - tek seferlik",
               "upd_t": "Yeni ucretsiz surum var",
               "upd_m": "Yeni ucretsiz surum ({n}) GitHub'da.\nSizin surumunuz: v{c}\n\nIndirme sayfasini acayim mi?"},
    "Deutsch": {"bar": "FREE - PRO bringt Editor, KI-Upscale, Bild-zu-Video & Schiedsrichter (einmaliger Kauf)",
                "btn": "PRO kaufen - einmalig",
                "upd_t": "Neue kostenlose Version",
                "upd_m": "Neue kostenlose Version ({n}) auf GitHub.\nIhre Version: v{c}\n\nDownload-Seite oeffnen?"},
    "Korean": {"bar": "FREE - Editor / AI Upscale / Image-to-Video / Judge : PRO (one-time)",
               "btn": "Get PRO - one-time",
               "upd_t": "New free version",
               "upd_m": "New free version ({n}) on GitHub.\nCurrent: v{c}\n\nOpen download page?"},
}
_LANG_ALIAS = {"Turkce": ("Turkce", "Turkish"), "Korean": ("Korean",)}

def _free_d(self):
    try:
        lg = self.v_lang.get()
    except Exception:
        lg = "English"
    if lg not in _FREE_I18N:
        if "rk" in lg:
            lg = "Turkce"
        elif lg not in ("Deutsch", "English"):
            lg = "English"
    return _FREE_I18N.get(lg, _FREE_I18N["English"])

def _free_vtuple(s):
    import re as _re
    m = _re.search(r"v?(\d+)\.(\d+)\.(\d+)", str(s))
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

def _free_update_check(self):
    if _ulr is None:
        return
    def _w():
        try:
            req = _ulr.Request("https://api.github.com/repos/" + _GH_REPO + "/releases",
                               headers={"Accept": "application/vnd.github.v3+json", "User-Agent": "AILS"})
            with _ulr.urlopen(req, timeout=5) as r:
                rel = json.loads(r.read().decode("utf-8"))
            if not isinstance(rel, list) or not rel:
                return
            data = rel[0]
            url = data.get("html_url") or _GH_FALLBACK
            cands = [data.get("tag_name", ""), data.get("name", "")] + [a.get("name", "") for a in data.get("assets", [])]
            remote = (0, 0, 0)
            for c in cands:
                remote = max(remote, _free_vtuple(c))
            if remote > _free_vtuple(_FREE_CUR_VER):
                vlabel = "v" + ".".join(map(str, remote))
                def _ask():
                    if not self.r.winfo_exists():
                        return
                    d = _free_d(self)
                    if messagebox.askyesno(d["upd_t"], d["upd_m"].format(n=vlabel, c=_FREE_CUR_VER), parent=self.r):
                        _wb.open(url)
                self.r.after(1200, _ask)
        except Exception:
            pass
    _th.Thread(target=_w, daemon=True).start()

_ails_orig_build_free = ImageStudio._build
def _ails_free_build(self):
    _ails_orig_build_free(self)
    try:
        self.r.title(APP_NAME + " v" + APP_VERSION + " (FREE)")
    except Exception:
        pass
    try:
        d = _free_d(self)
        hdr = self.hdr_lbl.master
        bar = tk.Frame(hdr, bg="#1b141a", highlightthickness=1, highlightbackground="#39796c")
        bar.pack(side="left", padx=(12, 0))
        tk.Label(bar, text=d["bar"], bg="#1b141a", fg="#ffb74d", font=("Segoe UI", 9, "bold"),
                 padx=8, pady=3).pack(side="left")
        tk.Button(bar, text=d["btn"], bg="#39796c", fg="white", relief="flat", cursor="hand2",
                  font=("Segoe UI", 9, "bold"), command=lambda: _wb.open(_PRO_BUY_URL)).pack(side="left", padx=6, pady=2)
    except Exception:
        pass
    try:
        _free_update_check(self)
    except Exception:
        pass
ImageStudio._build = _ails_free_build

if __name__ == "__main__":
    main()
