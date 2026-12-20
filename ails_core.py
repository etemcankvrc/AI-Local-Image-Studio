# -*- coding: utf-8 -*-
import os
import sys
import platform
import json
import re
import gc
import glob
import time
import math
import shutil
import socket
import threading
import subprocess
import importlib
import importlib.util
import ipaddress
import hashlib
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", message=".*Already found a `peft_config` attribute.*")

os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("DIFFUSERS_VERBOSITY", "error")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


import logging as _logging


class _HfNoiseFilter(_logging.Filter):
    _PAT = re.compile(r"unauthenticated requests|set a HF_TOKEN|HF_TOKEN to enable", re.I)

    def filter(self, record):
        try:
            return not self._PAT.search(record.getMessage())
        except Exception:
            return True


HF_NOISE_FILTER = _HfNoiseFilter()
for _name in ("huggingface_hub.utils._http", "huggingface_hub.file_download", "huggingface_hub"):
    _logging.getLogger(_name).addFilter(HF_NOISE_FILTER)

class _SafeStream:
    def __init__(self, fp):
        self._fp = fp

    def write(self, s):
        try:
            if self._fp is not None:
                return self._fp.write(s)
        except Exception:
            pass
        try:
            return len(s)
        except Exception:
            return 0

    def flush(self):
        try:
            if self._fp is not None:
                self._fp.flush()
        except Exception:
            pass

    def isatty(self):
        return False

    def fileno(self):
        if self._fp is not None and hasattr(self._fp, "fileno"):
            return self._fp.fileno()
        raise OSError("no fileno")

    def __getattr__(self, n):
        try:
            return getattr(self._fp, n)
        except Exception:
            return lambda *a, **k: None


def harden_std_streams():
    for name in ("stdout", "stderr"):
        fp = getattr(sys, name, None)
        if isinstance(fp, _SafeStream):
            continue
        broken = fp is None
        if not broken:
            try:
                fp.write(""); fp.flush()
            except Exception:
                broken = True
        if broken:
            try:
                fp = open(os.devnull, "w", encoding="utf-8")
            except Exception:
                fp = None
        setattr(sys, name, _SafeStream(fp))


harden_std_streams()

IS_WIN = os.name == "nt"
GB = 1024 ** 3
MB = 1024 ** 2


def no_window_kwargs():
    if not IS_WIN:
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    return {"startupinfo": si, "creationflags": subprocess.CREATE_NO_WINDOW}


class AbortedError(Exception):
    def __init__(self, reason="user"):
        super().__init__(reason)
        self.reason = reason


class MemoryGuardError(Exception):
    pass


class NeedRestartError(Exception):
    pass


class DiskFullError(Exception):
    def __init__(self, drive, need_gb, free_gb):
        super().__init__(f"not enough space on {drive}: need {need_gb:.1f} GB, free {free_gb:.1f} GB")
        self.drive, self.need_gb, self.free_gb = drive, float(need_gb), float(free_gb)


class NetworkError(Exception):
    pass


class EngineBrokenError(Exception):
    pass


class EngineNotLoaded(RuntimeError):
    pass


ENGINE_BROKEN_HINTS = ("winerror 127", "winerror 126", "dll load failed", "c10_cuda.dll", "c10.dll",
                       "can only be initialized once", "error loading", "procedure could not be found",
                       "specified module could not be found")


def looks_like_engine_broken(exc):
    msg = str(exc).lower()
    return any(h in msg for h in ENGINE_BROKEN_HINTS)


def import_torch():
    try:
        import torch
        return torch
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as e:
        raise EngineBrokenError(f"{type(e).__name__}: {str(e)[:300]}") from e


DEFAULT_ROOT_NAME = "AI Local Image Studio"


STUDIO_DATA_DIRS = (
    "runtime", "outputs", "cache/huggingface", "cache/torch", "cache/uv", "cache/wan_text",
    "tmp", "logs", "ollama", "ollama_models", "addons/models", "loras", "datasets", "feedback",
    "models/image", "models/video/local", "models/edit", "models/upscale", "models/detect",
    "models/configs", "models/caption", "models/judge", "models/train", "models/_tools",
    "ComfyUI-Bridge/input/Studio-References", "ComfyUI-Bridge/output", "ComfyUI-Bridge/temp",
    "ComfyUI-Bridge/Studio-Templates/Studio-Flux2", "ComfyUI-Bridge/Studio-Templates/Comfy-Org-d10ad275",
    "ComfyUI-Bridge/models/checkpoints", "ComfyUI-Bridge/models/diffusion_models",
    "ComfyUI-Bridge/models/text_encoders", "ComfyUI-Bridge/models/vae", "ComfyUI-Bridge/models/loras",
    "ComfyUI-Bridge/models/controlnet", "ComfyUI-Bridge/models/clip_vision", "ComfyUI-Bridge/models/ipadapter",
    "ComfyUI-Bridge/models/animatediff_models", "ComfyUI-Bridge/models/animatediff_motion_lora",
    "ComfyUI-Bridge/models/upscale_models", "ComfyUI-Bridge/models/embeddings"
)


class DataPaths:
    def __init__(self, root):
        j = os.path.join
        self.root = os.path.abspath(root)
        self.runtime = j(self.root, "runtime")
        self.venv = j(self.runtime, "venv")
        if IS_WIN:
            self.venv_python = j(self.venv, "Scripts", "python.exe")
            self.venv_pythonw = j(self.venv, "Scripts", "pythonw.exe")
        else:
            self.venv_python = j(self.venv, "bin", "python")
            self.venv_pythonw = self.venv_python
        self.engine_marker = j(self.runtime, "engine.json")
        self.models = j(self.root, "models")
        self.outputs = j(self.root, "outputs")
        self.cache = j(self.root, "cache")
        self.hf_home = j(self.cache, "huggingface")
        self.torch_home = j(self.cache, "torch")
        self.tmp = j(self.root, "tmp")
        self.logs = j(self.root, "logs")
        self.settings = j(self.root, "settings.json")
        self.ollama_dir = j(self.root, "ollama")
        self.ollama_models = j(self.root, "ollama_models")

    def ensure_dirs(self):
        for name in STUDIO_DATA_DIRS:
            os.makedirs(os.path.join(self.root, *name.split("/")), exist_ok=True)

    def env(self):
        return {"HF_HOME": self.hf_home, "TORCH_HOME": self.torch_home,
                "TMP": self.tmp, "TEMP": self.tmp, "TMPDIR": self.tmp,
                "HF_HUB_DISABLE_XET": "1", "HF_HUB_DOWNLOAD_TIMEOUT": "60", "HF_HUB_ETAG_TIMEOUT": "30",
                "PIP_NO_CACHE_DIR": "1", "PYTHONNOUSERSITE": "1", "AILS_DATA_ROOT": self.root}

    def site_packages(self):
        if IS_WIN:
            return os.path.join(self.venv, "Lib", "site-packages")
        cands = sorted(glob.glob(os.path.join(self.venv, "lib", "python*", "site-packages")))
        return cands[-1] if cands else os.path.join(self.venv, "lib", "site-packages")


def apply_env(paths):
    paths.ensure_dirs()
    os.environ.update(paths.env())
    import tempfile
    tempfile.tempdir = paths.tmp


def sub_env(paths=None, drop_ours=False):
    env = os.environ.copy()
    if paths is not None:
        env.update(paths.env())
    if drop_ours:
        for k in ("PYTHONNOUSERSITE", "PIP_NO_CACHE_DIR", "AILS_DATA_ROOT"):
            env.pop(k, None)
    return env


def _existing_parent(path):
    p = os.path.abspath(path)
    while not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def disk_free_gb(path):
    try:
        return shutil.disk_usage(_existing_parent(path)).free / GB
    except Exception:
        return -1.0


def drive_label(path):
    d = os.path.splitdrive(os.path.abspath(path))[0]
    return d if d else "/"


def same_drive(a, b):
    return os.path.normcase(drive_label(a)) == os.path.normcase(drive_label(b))


def check_space(path, need_gb):
    free = disk_free_gb(path)
    if 0 <= free < need_gb:
        raise DiskFullError(drive_label(path), need_gb, free)
    return free


def is_writable_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".ails_write_test")
        with open(probe, "w") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except Exception:
        return False


def list_drives():
    out = []
    if IS_WIN:
        try:
            import ctypes
            mask = ctypes.windll.kernel32.GetLogicalDrives()
            for i in range(26):
                if not mask & (1 << i):
                    continue
                d = f"{chr(65 + i)}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(d)) not in (2, 3):
                    continue
                try:
                    u = shutil.disk_usage(d)
                except Exception:
                    continue
                out.append((d, u.free / GB, u.total / GB))
        except Exception:
            pass
    else:
        seen = set()
        for d in (os.path.expanduser("~"), "/"):
            try:
                st = os.stat(d)
                if st.st_dev in seen:
                    continue
                seen.add(st.st_dev)
                u = shutil.disk_usage(d)
                out.append((d, u.free / GB, u.total / GB))
            except Exception:
                pass
    return out


def suggest_root(drives=None):
    if not IS_WIN:
        return os.path.join(os.path.expanduser("~"), DEFAULT_ROOT_NAME)
    drives = drives if drives is not None else list_drives()
    if not drives:
        return os.path.join(os.path.expanduser("~"), DEFAULT_ROOT_NAME)
    best = max(drives, key=lambda d: d[1])
    return os.path.join(best[0], DEFAULT_ROOT_NAME)


def folder_size_bytes(path, skip=()):
    total = 0
    if os.path.isfile(path):
        try:
            return os.path.getsize(path)
        except OSError:
            return 0
    for root, dirs, files in os.walk(path):
        if skip and os.path.normpath(root) == os.path.normpath(path):
            dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def clean_dir(path):
    if not os.path.isdir(path):
        return
    for name in os.listdir(path):
        p = os.path.join(path, name)
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p, ignore_errors=True)
            else:
                os.remove(p)
        except OSError:
            pass


class Hardware:
    def __init__(self):
        self.vendor = "none"
        self.gpu_name = ""
        self.gpu_index = 0
        self.vram_gb = 0.0
        self.compute_cap = 0.0
        self.driver = ""
        self.driver_major = 0
        self.ram_total_gb = 0.0
        self.pagefile_gb = -1.0
        self.cuda_usable = False
        self.backend = "cpu"

    @property
    def device(self):
        if self.cuda_usable:
            return f"cuda:{self.gpu_index}"
        return f"xpu:{self.gpu_index}" if self.backend == "xpu" else self.backend


def gpu_ready(hw):
    return hw.cuda_usable or hw.backend in ("mps", "xpu")


def engine_label(hw):
    return {"mps": "Apple MPS", "xpu": "Intel XPU", "rocm": "AMD ROCm"}.get(
        hw.backend, "CUDA" if hw.cuda_usable else "CPU")


def apply_engine_info(hw, info):
    info = info or {}
    kind = info.get("backend") or ("cuda" if info.get("cuda_ok") else "cpu")
    hw.backend = "cpu"
    hw.cuda_usable = False
    if kind != engine_kind(hw) or kind == "cpu":
        return
    hw.backend = kind
    hw.cuda_usable = kind in ("cuda", "rocm")
    if kind != "cuda":
        hw.gpu_index = int(info.get("gpu_index", 0))
        hw.gpu_name = info.get("gpu") or hw.gpu_name
        hw.vram_gb = float(info.get("gpu_gb") or hw.vram_gb)


def _query_nvidia_smi():
    exe = shutil.which("nvidia-smi")
    if not exe and IS_WIN:
        cand = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
        exe = cand if os.path.exists(cand) else None
    if not exe:
        return []
    for fields in (["name", "memory.total", "compute_cap", "driver_version"],
                   ["name", "memory.total", "driver_version"], ["name", "memory.total"]):
        try:
            out = subprocess.run([exe, "--query-gpu=" + ",".join(fields), "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15, **no_window_kwargs())
            if out.returncode != 0:
                continue
            gpus = []
            for idx, line in enumerate(out.stdout.strip().splitlines()):
                parts = [p.strip() for p in line.split(",")]
                if len(parts) < len(fields):
                    continue
                d = dict(zip(fields, parts))
                try:
                    mem_mb = float(d["memory.total"])
                except ValueError:
                    continue
                try:
                    cc = float(d.get("compute_cap", "0") or 0)
                except ValueError:
                    cc = 0.0
                gpus.append({"index": idx, "name": d["name"], "vram_gb": mem_mb / 1024.0, "cc": cc,
                             "driver": d.get("driver_version", "")})
            if gpus:
                return gpus
        except Exception:
            continue
    return []


def ram_total_gb():
    try:
        import psutil
        return psutil.virtual_memory().total / GB
    except Exception:
        pass
    if sys.platform == "darwin":
        try:
            return int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], timeout=3)) / GB
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0.0
    if IS_WIN:
        try:
            import ctypes

            class MEMSTAT(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMSTAT()
            st.dwLength = ctypes.sizeof(MEMSTAT)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return st.ullTotalPhys / GB
        except Exception:
            return 0.0
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) * 1024 / GB
    except Exception:
        pass
    return 0.0


def ram_available_gb():
    try:
        import psutil
        return psutil.virtual_memory().available / GB
    except Exception:
        return ram_total_gb() * 0.5


def pagefile_gb():
    try:
        import psutil
        return psutil.swap_memory().total / GB
    except Exception:
        return -1.0


def pagefile_free_gb():
    try:
        import psutil
        sw = psutil.swap_memory()
        return sw.free / GB if sw.total > 0 else 0.0
    except Exception:
        return -1.0


def ram_reserve_gb(total_gb):
    return 1.0


def ram_can_load(need_gb, total_gb=None):
    avail = ram_available_gb()
    pf = pagefile_free_gb()
    usable = avail + max(0.0, pf) - ram_reserve_gb(total_gb or 0)
    return need_gb <= usable, max(0.0, usable), need_gb > avail


def _other_graphics(hw):
    if sys.platform == "darwin":
        if platform.machine().lower() in ("arm64", "aarch64"):
            hw.vendor, hw.gpu_name = "apple", "Apple Silicon"
            hw.vram_gb = hw.ram_total_gb * 0.6
        return
    names = []
    if IS_WIN:
        try:
            import winreg
            prefix = "\\registry\\machine\\"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\VIDEO") as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    try:
                        path = winreg.EnumValue(key, i)[1]
                        if not isinstance(path, str) or not path.lower().startswith(prefix):
                            continue
                        subkey = path[len(prefix):]
                        if not subkey or "\0" in subkey:
                            continue
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey) as dev:
                            names.append(str(winreg.QueryValueEx(dev, "DriverDesc")[0]))
                    except OSError:
                        continue
        except OSError:
            pass
    elif sys.platform.startswith("linux"):
        from pathlib import Path
        for card in Path("/sys/class/drm").glob("card[0-9]*/device/vendor"):
            try:
                names.append({"0x1002": "AMD Radeon", "0x8086": "Intel Graphics"}.get(card.read_text().strip(), ""))
            except OSError:
                continue
    for vendor, pattern in (("intel", "intel.*arc"), ("amd", "amd|radeon"), ("intel", "intel")):
        for name in names:
            if re.search(pattern, name, re.I):
                hw.vendor, hw.gpu_name = vendor, name
                return


def detect_hardware():
    hw = Hardware()
    gpus = _query_nvidia_smi()
    if gpus:
        best = max(gpus, key=lambda g: g["vram_gb"])
        hw.vendor = "nvidia"
        hw.gpu_name = best["name"]
        hw.gpu_index = best["index"]
        hw.vram_gb = best["vram_gb"]
        hw.compute_cap = best["cc"]
        hw.driver = best.get("driver", "")
        try:
            hw.driver_major = int(hw.driver.split(".")[0])
        except (ValueError, IndexError):
            hw.driver_major = 0
    hw.ram_total_gb = ram_total_gb()
    if not gpus:
        _other_graphics(hw)
    hw.pagefile_gb = pagefile_gb()
    return hw


PROFILES = ["full", "normal", "balanced", "low", "cpu"]
PROFILE_ICON = {"full": "🟢", "normal": "🔵", "balanced": "🟡", "low": "🟠", "cpu": "⚪"}


def auto_profile(model, hw):
    if not gpu_ready(hw) and hw.vendor != "nvidia":
        return "cpu"
    v = hw.vram_gb
    if hw.backend=="mps" and v<model["vram_full"]:
        return "cpu"
    if v >= model["vram_full"]:
        return "full"
    if v >= model["vram_offload"]:
        return "normal"
    if v >= model["vram_offload"] * 0.8:
        return "balanced"
    if v >= 1.9:
        return "low"
    return "cpu"


def lower_profile(profile):
    i = PROFILES.index(profile)
    return PROFILES[i + 1] if i + 1 < len(PROFILES) else None


def model_ram_need_gb(model, profile, disk_gb=None):
    size = disk_gb if disk_gb else model["size_gb"]
    factor = 2.0 if (profile == "cpu" and model["dtype"] == "fp16") else 1.0
    return size * factor + 1.5


def fit_level(model, hw):
    if model_ram_need_gb(model, "normal") > hw.ram_total_gb + max(0.0, hw.pagefile_gb) - ram_reserve_gb(hw.ram_total_gb):
        return "no"
    prof = auto_profile(model, hw)
    if prof in ("full", "normal"):
        return "ok"
    if prof in ("balanced", "low"):
        return "slow"
    return "slow" if model["size_gb"] <= 3 else "no"


class RamWatchdog:

    def __init__(self, abort_event, total_gb, on_trigger=None, interval=1.0, confirm=3):
        self.abort_event = abort_event
        self.limit_gb = max(1.0, min(2.0, total_gb * 0.05))
        self.confirm = max(1, int(confirm))
        self.on_trigger = on_trigger
        self.interval = interval
        self.triggered = False
        self.free_at_trigger = 0.0
        self._stop = threading.Event()
        self._t = None

    def __enter__(self):
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()

    def _critical(self):
        free = ram_available_gb()
        if free >= self.limit_gb:
            return False, free
        pf = pagefile_free_gb()
        if pf > 2.0:
            return False, free
        return True, free

    def _run(self):
        low = 0
        while not self._stop.wait(self.interval):
            crit, free = self._critical()
            low = low + 1 if crit else 0
            if low >= self.confirm:
                self.triggered = True
                self.free_at_trigger = free
                self.abort_event.set()
                if self.on_trigger:
                    try:
                        self.on_trigger(free)
                    except Exception:
                        pass
                return


def is_oom_error(exc):
    torch = sys.modules.get("torch")
    if torch is not None:
        try:
            if isinstance(exc, torch.cuda.OutOfMemoryError):
                return True
        except Exception:
            pass
    msg = str(exc).lower()
    return ("out of memory" in msg) or ("cublas_status_alloc_failed" in msg)


def free_gpu_memory():
    gc.collect()
    torch = sys.modules.get("torch")
    if torch is None:
        return
    try:
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            release_pinned_cache()
        elif getattr(torch, "xpu", None) and torch.xpu.is_available():
            torch.xpu.empty_cache()
        elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except Exception:
        pass


ASPECTS = {"1:1": (1, 1), "4:3": (4, 3), "3:2": (3, 2), "16:9": (16, 9), "21:9": (21, 9)}
RES_SCALE = {"low": 0.75, "normal": 1.0, "high": 1.25}


def compute_size(base_px, aspect, orientation, res):
    a, b = ASPECTS.get(aspect, (1, 1))
    if orientation == "portrait":
        a, b = b, a
    side = base_px * RES_SCALE.get(res, 1.0)
    area = side * side
    w = math.sqrt(area * a / b)
    h = area / w
    w = max(256, int(round(w / 64.0)) * 64)
    h = max(256, int(round(h / 64.0)) * 64)
    return w, h


def creativity_to_cfg(creativity, model=None):
    c = min(10, max(1, int(creativity)))
    mid, step = (model or {}).get("cfg_map") or (7.0, 0.9)
    return round(max(1.0, float(mid) + (5 - c) * float(step)), 1)


IMAGE_MODELS = [
    {
        "key": "sd15", "name": "Stable Diffusion 1.5",
        "repo": "stable-diffusion-v1-5/stable-diffusion-v1-5", "variant": "fp16",
        "size_gb": 2.1, "license": "CreativeML OpenRAIL-M", "dtype": "fp16",
        "base_px": 512, "steps": {"fast": 20, "balanced": 30, "detailed": 40, "ultra": 50},
        "cfg": True, "neg": True, "fixed_cfg": None,
        "vram_full": 3.5, "vram_offload": 2.2, "prompt_style": "tags",
        "samplers": True, "img2img": "StableDiffusionImg2ImgPipeline", "min_refine": 12,
        "detail_strength": {"face": 0.4, "hand": 0.45}, "hires_strength": 0.45, "hires_max_mp": 1.05,
        "ignore": ["safety_checker/*", "feature_extractor/*"], "desc": "desc_sd15",
        "load_kwargs": {"safety_checker": None, "requires_safety_checker": False, "feature_extractor": None},
    },
    {
        "key": "sdxl", "name": "Stable Diffusion XL 1.0",
        "repo": "stabilityai/stable-diffusion-xl-base-1.0", "variant": "fp16",
        "size_gb": 6.9, "license": "CreativeML OpenRAIL++-M", "dtype": "fp16",
        "base_px": 1024, "steps": {"fast": 25, "balanced": 35, "detailed": 45, "ultra": 60},
        "cfg": True, "neg": True, "fixed_cfg": None,
        "vram_full": 9.0, "vram_offload": 6.0, "prompt_style": "tags",
        "samplers": True, "img2img": "StableDiffusionXLImg2ImgPipeline", "min_refine": 12,
        "detail_strength": {"face": 0.4, "hand": 0.45}, "hires_strength": 0.4, "hires_max_mp": 2.4,
        "ignore": ["vae_1_0/*", "vae_decoder/*", "vae_encoder/*", "text_encoder/*.onnx*", "unet/*.onnx*"],
        "desc": "desc_sdxl", "load_kwargs": {},
    },
    {
        "key": "zimage_turbo", "name": "Z-Image-Turbo",
        "repo": "Tongyi-MAI/Z-Image-Turbo", "variant": None,
        "size_gb": 20.5, "license": "Apache-2.0", "dtype": "bf16",
        "base_px": 1024, "steps": {"fast": 8, "balanced": 9, "detailed": 12, "ultra": 16},
        "cfg": False, "neg": False, "fixed_cfg": 0.0,
        "vram_full": 17.0, "vram_offload": 13.0, "prompt_style": "natural",
        "samplers": False, "turbo": 9, "img2img": "ZImageImg2ImgPipeline", "min_refine": 4,
        "detail_strength": {"face": 0.35, "hand": 0.4}, "hires_strength": 0.35, "hires_max_mp": 2.4,
        "ignore": [], "desc": "desc_zimage", "load_kwargs": {},
    },
    {
        "key": "flux2_klein_4b", "name": "FLUX.2 [klein] 4B",
        "repo": "black-forest-labs/FLUX.2-klein-4B", "variant": None,
        "size_gb": 16.0, "license": "Apache-2.0", "dtype": "bf16",
        "base_px": 1024, "steps": {"fast": 4, "balanced": 4, "detailed": 6, "ultra": 8},
        "cfg": False, "neg": False, "fixed_cfg": 1.0,
        "vram_full": 14.0, "vram_offload": 9.0, "prompt_style": "natural",
        "samplers": False, "turbo": 4, "img2img": "Flux2KleinInpaintPipeline", "min_refine": 3,
        "detail_strength": {"face": 0.35, "hand": 0.4}, "hires_strength": 0.35, "hires_max_mp": 2.4,
        "ignore": [], "desc": "desc_klein", "load_kwargs": {},
    },
    {
        "key": "flux1_schnell", "name": "FLUX.1 [schnell]",
        "repo": "black-forest-labs/FLUX.1-schnell", "variant": None,
        "size_gb": 33.7, "license": "Apache-2.0", "dtype": "bf16",
        "base_px": 1024, "steps": {"fast": 2, "balanced": 4, "detailed": 4, "ultra": 6},
        "cfg": False, "neg": False, "fixed_cfg": 0.0,
        "vram_full": 36.0, "vram_offload": 31.0, "prompt_style": "natural",
        "samplers": False, "turbo": 4, "img2img": "FluxImg2ImgPipeline", "min_refine": 4,
        "detail_strength": {"face": 0.35, "hand": 0.4}, "hires_strength": 0.35, "hires_max_mp": 2.4,
        "ignore": ["*.jpeg"], "desc": "desc_flux1_schnell", "load_kwargs": {},
        "mirrors": ["unsloth/FLUX.1-schnell"],
        "call_kwargs": {"max_sequence_length": 256},
    },
]
IMAGE_MODEL_BY_KEY = {m["key"]: m for m in IMAGE_MODELS}


def explicit_size(width,height):
    try:
        dims=int(width),int(height)
    except (ValueError,TypeError):
        dims=(0,0)
    if any(n<256 or n>2560 or n%16 for n in dims):
        raise ValueError("256–2560 px, 16 katı girin.")
    if dims[0]*dims[1]>2048*2048:
        raise ValueError("En fazla 4.194.304 piksel. Örnek 1440 × 2560.")
    return dims

def model_family(model):
    return model.get("family") or model["key"]

LLM_MODELS = [
    {"key": "qwen3:4b", "name": "Qwen3 4B", "size": "~2.5 GB", "size_gb": 2.5, "license": "Apache-2.0", "vram": 3.5, "desc": "desc_qwen3_4b"},
    {"key": "qwen3:1.7b", "name": "Qwen3 1.7B", "size": "~1.4 GB", "size_gb": 1.4, "license": "Apache-2.0", "vram": 2.0, "desc": "desc_qwen3_17b"},
    {"key": "qwen3:8b", "name": "Qwen3 8B", "size": "~5.2 GB", "size_gb": 5.2, "license": "Apache-2.0", "vram": 6.0, "desc": "desc_qwen3_8b"},
    {"key": "qwen2.5:7b", "name": "Qwen2.5 7B", "size": "~4.7 GB", "size_gb": 4.7, "license": "Apache-2.0", "vram": 5.5, "desc": "desc_qwen25_7b"},
    {"key": "qwen3:14b", "name": "Qwen3 14B", "size": "~9.3 GB", "size_gb": 9.3, "license": "Apache-2.0", "vram": 11.0, "desc": "desc_qwen3_14b"},
]
VLM_MODELS = [
    {"key": "qwen3-vl:2b", "name": "Qwen3-VL 2B", "size": "~1.9 GB", "size_gb": 1.9, "license": "Apache-2.0", "vram": 3.0, "desc": "desc_vlm_qwen3vl_2b"},
    {"key": "qwen3-vl:4b", "name": "Qwen3-VL 4B", "size": "~3.3 GB", "size_gb": 3.3, "license": "Apache-2.0", "vram": 5.0, "desc": "desc_vlm_qwen3vl_4b"},
    {"key": "qwen3-vl:8b", "name": "Qwen3-VL 8B", "size": "~6.1 GB", "size_gb": 6.1, "license": "Apache-2.0", "vram": 8.0, "desc": "desc_vlm_qwen3vl_8b"},
    {"key": "qwen3-vl:30b", "name": "Qwen3-VL 30B-A3B", "size": "~19 GB", "size_gb": 19.0, "license": "Apache-2.0", "vram": 20.0, "desc": "desc_vlm_qwen3vl_30b"},
    {"key": "qwen2.5vl:7b", "name": "Qwen2.5-VL 7B", "size": "~6.0 GB", "size_gb": 6.0, "license": "Apache-2.0", "vram": 8.0, "desc": "desc_vlm_qwen25vl_7b"},
    {"key": "gemma3:4b", "name": "Gemma 3 4B", "size": "~3.3 GB", "size_gb": 3.3, "license": "Gemma Terms", "vram": 5.0, "desc": "desc_vlm_gemma3_4b"},
    {"key": "gemma3:12b", "name": "Gemma 3 12B", "size": "~8.1 GB", "size_gb": 8.1, "license": "Gemma Terms", "vram": 10.0, "desc": "desc_vlm_gemma3_12b"},
]
VLM_BY_KEY = {m["key"]: m for m in VLM_MODELS}
TRANSLATE_MODELS = [
    {"key": "translategemma:4b", "name": "TranslateGemma 4B", "size": "~3.3 GB", "size_gb": 3.3, "license": "Gemma Terms", "vram": 5.0, "desc": "desc_tg_4b"},
    {"key": "translategemma:12b", "name": "TranslateGemma 12B", "size": "~8.1 GB", "size_gb": 8.1, "license": "Gemma Terms", "vram": 10.0, "desc": "desc_tg_12b"},
    {"key": "translategemma:27b", "name": "TranslateGemma 27B", "size": "~17 GB", "size_gb": 17.0, "license": "Gemma Terms", "vram": 19.0, "desc": "desc_tg_27b"},
]
TRANSLATE_BY_KEY = {m["key"]: m for m in TRANSLATE_MODELS}
VISION_NAME_HINTS = ("-vl", "vl:", "vision", "llava", "gemma3", "minicpm-v", "moondream", "bakllava", "mistral-small3")
LLM_MODEL_BY_KEY = {m["key"]: m for m in LLM_MODELS + VLM_MODELS + TRANSLATE_MODELS}


def looks_like_vlm(name):
    low = (name or "").lower()
    return low in VLM_BY_KEY or any(h in low for h in VISION_NAME_HINTS)
DEFAULT_LLM = "qwen3:4b"

UPSCALER = {
    "key": "realesrgan_x2", "name": "Real-ESRGAN x2plus",
    "url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth",
    "file": "RealESRGAN_x2plus.pth", "size": "~64 MB", "size_gb": 0.07, "license": "BSD-3-Clause", "desc": "desc_esrgan",
}


QUALITIES = ("fast", "balanced", "detailed", "ultra")
SAMPLERS = ("auto", "dpmpp_2m_karras", "euler_a", "euler", "unipc", "default")
SAMPLER_NAMES = {"dpmpp_2m_karras": "DPM++ 2M Karras", "euler_a": "Euler a", "euler": "Euler",
                 "unipc": "UniPC", "default": "PNDM / Euler (model)"}
MAX_STEPS = 150


def resolve_steps(model, quality, manual=0):
    try:
        manual = int(manual or 0)
    except (TypeError, ValueError):
        manual = 0
    if manual > 0:
        return max(1, min(MAX_STEPS, manual))
    q = quality if quality in model["steps"] else "balanced"
    return int(model["steps"][q])


def refine_steps(model, steps, strength):
    need = int(math.ceil(model.get("min_refine", 8) / max(0.05, float(strength))))
    return max(1, min(MAX_STEPS, max(int(steps), need)))


def hires_enabled(mode, model, quality, profile):
    if mode == "off" or not model.get("img2img"):
        return False
    if mode == "on":
        return True
    if profile == "cpu":
        return False
    if model_family(model) == "sd15":
        return quality in ("balanced", "detailed", "ultra")
    if model_family(model) == "sdxl":
        return quality == "ultra" and profile in ("full", "normal")
    return False


def hires_size(w, h, model, scale=1.5):
    s = float(scale)
    max_px = float(model.get("hires_max_mp", 1.0)) * 1_000_000
    if w * h * s * s > max_px:
        s = math.sqrt(max_px / float(w * h))
    if s < 1.15:
        return None
    return max(64, int(round(w * s / 16.0)) * 16), max(64, int(round(h * s / 16.0)) * 16)


def recommended_model(hw):
    order = ["zimage_turbo", "flux2_klein_4b", "sdxl", "sd15"]
    for key in order:
        if fit_level(IMAGE_MODEL_BY_KEY[key], hw) == "ok":
            return IMAGE_MODEL_BY_KEY[key]
    if hw.vendor == "nvidia" and fit_level(IMAGE_MODEL_BY_KEY["sdxl"], hw) == "slow":
        return IMAGE_MODEL_BY_KEY["sdxl"]
    return IMAGE_MODEL_BY_KEY["sd15"]


MARKER = ".ails_complete.json"


def image_model_dir(models_root, model):
    if model.get("custom"):
        return model["file"]
    return os.path.join(models_root, model.get("dir", "image"), model["key"])


def upscaler_path(models_root):
    return os.path.join(models_root, "upscale", UPSCALER["file"])


DIFFUSERS_INDEX = ("model_index.json", "modular_model_index.json")


def is_image_model_installed(models_root, model):
    if model.get("custom"):
        if model.get("diffusers_dir"):
            return os.path.isdir(model["file"]) and any(
                os.path.isfile(os.path.join(model["file"], x)) for x in DIFFUSERS_INDEX)
        return os.path.isfile(model["file"])
    return os.path.exists(os.path.join(image_model_dir(models_root, model), MARKER))


def is_upscaler_installed(models_root):
    p = upscaler_path(models_root)
    return os.path.exists(p) and os.path.getsize(p) > 10 * MB


def installed_size_gb(models_root, model):
    d = image_model_dir(models_root, model)
    try:
        with open(os.path.join(d, MARKER), encoding="utf-8") as f:
            return float(json.load(f).get("size_gb", 0)) or model["size_gb"]
    except Exception:
        return model["size_gb"]


def allow_patterns(model):
    weights = "*/*.fp16.safetensors" if model.get("variant") == "fp16" else "*/*.safetensors"
    return ["model_index.json", "*/*.json", "*/*.txt", "*/*.model", "*/*.jinja", "*/*.tiktoken", weights]


def ignore_patterns(model):
    return ["*.ckpt", "*.bin", "*.pt", "*.pth", "*.onnx", "*.onnx_data", "*.msgpack", "*.h5"] + list(model.get("ignore", []))


def model_repos(model):
    return [r for r in [model.get("repo")] + list(model.get("mirrors") or []) if r]


def is_hf_access_error(e):
    seen = 0
    while e is not None and seen < 6:
        name = type(e).__name__.lower()
        text = str(e).lower()
        if any(k in name for k in ("gatedrepo", "repositorynotfound", "revisionnotfound")):
            return True
        code = getattr(getattr(e, "response", None), "status_code", None)
        if code in (401, 403, 404):
            return True
        if any(k in text for k in ("401 client error", "403 client error", "gated repo", "access to model",
                                   "is restricted", "unauthorized", "awaiting a review")):
            return True
        e = e.__cause__ or e.__context__
        seen += 1
    return False


def hf_try_repos(repos, fn):
    last = None
    for i, r in enumerate(repos):
        try:
            return fn(r), r
        except Exception as e:
            last = e
            if i == len(repos) - 1 or not is_hf_access_error(e):
                raise
    raise last


def expected_download_bytes(model):
    try:
        from huggingface_hub import snapshot_download
        infos, _r = hf_try_repos(model_repos(model), lambda r: snapshot_download(
            r, allow_patterns=allow_patterns(model), ignore_patterns=ignore_patterns(model), dry_run=True))
        return sum((i.file_size or 0) for i in infos)
    except Exception:
        return None


NET_RETRY_WAITS = (5, 15, 30, 60, 60, 60)
NET_RETRY_HOOK = None


def is_network_error(e):
    seen = 0
    while e is not None and seen < 6:
        name = type(e).__name__.lower()
        if isinstance(e, (ConnectionError, TimeoutError, NetworkError)) or any(k in name for k in (
                "connecterror", "connectionerror", "timeout", "remoteprotocol", "chunkedencoding", "incompleteread",
                "protocolerror", "localentrynotfound", "networkerror", "readerror", "connectionreset",
                "offlinemodeisenabled")):
            return True
        if isinstance(e, OSError) and getattr(e, "errno", None) in (101, 104, 110, 111, 113, 10051, 10053, 10054,
                                                                     10060, 10061, 10065, 11001, 11004):
            return True
        e = e.__cause__ or e.__context__
        seen += 1
    return False


def hf_snapshot_retry(abort_event=None, **kw):
    from huggingface_hub import snapshot_download
    for attempt in range(len(NET_RETRY_WAITS) + 1):
        try:
            return snapshot_download(**kw)
        except Exception as e:
            if attempt >= len(NET_RETRY_WAITS) or not is_network_error(e):
                raise
            wait = NET_RETRY_WAITS[attempt]
            if NET_RETRY_HOOK is not None:
                try:
                    NET_RETRY_HOOK(attempt + 1, len(NET_RETRY_WAITS), wait)
                except Exception:
                    pass
            for _ in range(wait * 2):
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                time.sleep(0.5)


LICENSES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "LICENSES")
LICENSE_FILES = {"CreativeML OpenRAIL-M": ["CreativeML-OpenRAIL-M.txt"],
                 "CreativeML OpenRAIL++-M": ["CreativeML-OpenRAIL++-M.txt"],
                 "Apache-2.0": ["Apache-2.0.txt"]}


def copy_license_files(dest, model):
    if model.get("custom") or not os.path.isdir(dest):
        return []
    names = model.get("license_files") or LICENSE_FILES.get(model.get("license"), [])
    out = []
    for n in names:
        src = os.path.join(LICENSES_DIR, n)
        dst = os.path.join(dest, "LICENSE_" + n)
        try:
            if os.path.exists(src) and not os.path.exists(dst):
                shutil.copy2(src, dst)
            out.append(dst)
        except OSError:
            pass
    return out


CAPTIONER_LICENSE = {"license_files": ["MIT_Florence-2.txt"]}
DETECTOR_LICENSE = {"license_files": ["MIT_YuNet.txt", "Apache-2.0.txt", "MIT_lbpcascade_animeface.txt"]}
UPSCALE_LICENSE = {"license_files": ["BSD-3-Clause_Real-ESRGAN.txt"]}


def ensure_license_copies(models_root, models):
    for m in models:
        try:
            if is_image_model_installed(models_root, m):
                copy_license_files(image_model_dir(models_root, m), m)
        except Exception:
            pass
    for d, lic in ((os.path.join(models_root, "caption", "florence2_base_ft"), CAPTIONER_LICENSE),
                   (os.path.join(models_root, "detect"), DETECTOR_LICENSE),
                   (os.path.join(models_root, "upscale"), UPSCALE_LICENSE)):
        try:
            if os.path.isdir(d) and any(not x.startswith(("LICENSE", ".")) for x in os.listdir(d)):
                copy_license_files(d, lic)
        except Exception:
            pass


def download_image_model(models_root, model, progress_cb, abort_event):
    dest = image_model_dir(models_root, model)
    total = expected_download_bytes(model) or int(model["size_gb"] * GB)
    already = folder_size_bytes(dest) if os.path.isdir(dest) else 0
    check_space(models_root, max(0, total - already) / GB + 1.0)
    os.makedirs(dest, exist_ok=True)
    result = {"err": None, "repo": model.get("repo")}

    def _run():
        try:
            _x, result["repo"] = hf_try_repos(model_repos(model), lambda r: hf_snapshot_retry(
                abort_event, repo_id=r, local_dir=dest, allow_patterns=allow_patterns(model),
                ignore_patterns=ignore_patterns(model), max_workers=2))
        except Exception as e:
            result["err"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    while t.is_alive():
        t.join(1.0)
        if progress_cb:
            progress_cb(folder_size_bytes(dest), total)
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
    if result["err"] is not None:
        err = result["err"]
        if isinstance(err, OSError) and getattr(err, "errno", None) == 28:
            raise DiskFullError(drive_label(models_root), total / GB, disk_free_gb(models_root))
        raise err
    if not os.path.exists(os.path.join(dest, "model_index.json")):
        raise RuntimeError("model_index.json missing — download incomplete")
    size_gb = folder_size_bytes(dest) / GB
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
        json.dump({"repo": result["repo"], "size_gb": round(size_gb, 2), "date": time.strftime("%Y-%m-%d %H:%M")}, f)
    copy_license_files(dest, model)
    return dest


def download_file(url, dest_path, progress_cb, abort_event, timeout=60, need_gb=None, sha256=None, attempts=5):
    import hashlib
    import requests
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    tmp = dest_path + ".part"
    resumable = sha256 is None
    if not resumable:
        try:
            os.remove(tmp)
        except OSError:
            pass
    last_err = None
    for attempt in range(attempts):
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
        pos = os.path.getsize(tmp) if resumable and os.path.exists(tmp) else 0
        headers = {"User-Agent": APP_UA}
        if pos:
            headers["Range"] = "bytes=%d-" % pos
        hasher = hashlib.sha256() if sha256 else None
        try:
            with requests.get(url, stream=True, timeout=(15, timeout), headers=headers) as r:
                if pos and r.status_code == 200:
                    pos = 0
                r.raise_for_status()
                clen = int(r.headers.get("content-length") or 0)
                total = pos + clen if clen else 0
                check_space(dest_path, (need_gb if need_gb else total / GB) + 0.5)
                done = pos
                last = 0.0
                with open(tmp, "ab" if pos else "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 512):
                        if abort_event is not None and abort_event.is_set():
                            raise AbortedError("user")
                        if chunk:
                            f.write(chunk)
                            if hasher is not None:
                                hasher.update(chunk)
                            done += len(chunk)
                            if progress_cb and time.time() - last > 0.5:
                                last = time.time()
                                progress_cb(done, total)
            if hasher is not None and hasher.hexdigest().lower() != sha256.lower():
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise NetworkError("downloaded file is corrupted (checksum mismatch): " + os.path.basename(dest_path))
            os.replace(tmp, dest_path)
            return dest_path
        except (AbortedError, NetworkError, DiskFullError):
            raise
        except OSError as e:
            if getattr(e, "errno", None) == 28:
                raise DiskFullError(drive_label(dest_path), (need_gb or 1.0), disk_free_gb(dest_path)) from e
            last_err = e
        except Exception as e:
            last_err = e
        if abort_event is not None and abort_event.wait(min(10, 2 * (attempt + 1))):
            raise AbortedError("user")
    raise NetworkError("download failed after %d attempts: %s" % (attempts, str(last_err)[:200]))


def delete_path(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path):
        os.remove(path)


BASIC_MODULES = {"websocket": "websocket-client", "PIL": "pillow", "psutil": "psutil", "requests": "requests", "numpy": "numpy",
                 "huggingface_hub": "huggingface_hub"}
ENGINE_PIP = ["diffusers>=0.37", "transformers", "accelerate", "safetensors", "sentencepiece", "protobuf", "peft"]
REQUIRED_PIPELINES = ["ZImagePipeline", "Flux2KleinPipeline", "StableDiffusionXLPipeline"]
ENGINE_NEED_GB = {"cuda": 9.0, "cpu": 3.0}
ENGINE_SIZE = {"cuda": ("~3 GB", "~6 GB"), "cpu": ("~0.5 GB", "~2 GB")}
ENGINE_NEED_GB.update(rocm=16.0, xpu=10.0, mps=3.0)
ENGINE_SIZE.update(rocm=("~5 GB", "~11 GB"), xpu=("~3 GB", "~7 GB"), mps=ENGINE_SIZE["cpu"])


def engine_kind(hw):
    if sys.platform == "darwin":
        return "mps" if hw.vendor == "apple" else "cpu"
    return {"nvidia": "cuda", "amd": "rocm", "intel": "xpu"}.get(hw.vendor, "cpu")


def running_in_venv(paths):
    try:
        return os.path.normcase(os.path.realpath(sys.prefix)) == os.path.normcase(os.path.realpath(paths.venv))
    except Exception:
        return False


def base_python():
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
        for cand in (os.path.join(base, "python", "python.exe"), os.path.join(base, "runtime", "python.exe")):
            if os.path.exists(cand):
                return cand
        return None
    if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
        be = getattr(sys, "_base_executable", None)
        if be and os.path.exists(be) and \
                os.path.normcase(os.path.dirname(os.path.abspath(be))) != os.path.normcase(os.path.dirname(os.path.abspath(sys.executable))):
            return be
        try:
            with open(os.path.join(sys.prefix, "pyvenv.cfg"), encoding="utf-8") as f:
                for line in f:
                    k, _, v = line.partition("=")
                    if k.strip() == "home":
                        exe = os.path.join(v.strip(), "python.exe" if IS_WIN else "python3")
                        if os.path.exists(exe):
                            return exe
        except Exception:
            pass
    return sys.executable


def venv_ok(paths):
    if not os.path.exists(paths.venv_python):
        return False
    try:
        r = subprocess.run([paths.venv_python, "-c", "import sys, pip; print(sys.version_info[0])"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, env=sub_env(paths), **no_window_kwargs())
        return r.returncode == 0
    except Exception:
        return False


def create_venv(paths, log_cb=None, python_exe=None):
    py = python_exe or base_python()
    if not py:
        raise RuntimeError("Python runtime not found")
    shutil.rmtree(paths.venv, ignore_errors=True)
    os.makedirs(paths.runtime, exist_ok=True)
    setup_log(paths, "venv: %s -m venv %s" % (py, paths.venv))
    r = subprocess.run([py, "-m", "venv", paths.venv], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900,
                       env=sub_env(paths), **no_window_kwargs())
    if r.returncode != 0 or not os.path.exists(paths.venv_python):
        detail = (r.stderr or r.stdout or "").strip()[-600:]
        setup_log(paths, "venv failed (code %s):\n%s" % (r.returncode, (r.stderr or "") + (r.stdout or "")))
        if "ensurepip" in detail.lower() or "venv" in detail.lower():
            raise RuntimeError("NO_VENV: " + detail)
        raise RuntimeError(detail or "venv creation failed")
    if not venv_ok(paths):
        r2 = subprocess.run([paths.venv_python, "-m", "ensurepip", "--upgrade"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=600, env=sub_env(paths), **no_window_kwargs())
        if not venv_ok(paths):
            setup_log(paths, "ensurepip failed:\n" + (r2.stderr or "") + (r2.stdout or ""))
            raise RuntimeError("NO_VENV: pip is missing in the new environment")
    if log_cb:
        log_cb("venv: " + paths.venv)
    return True


def missing_basic(paths):
    if not os.path.exists(paths.venv_python):
        return list(BASIC_MODULES.values())
    code = ("import importlib.util as u, json; "
            "print(json.dumps([m for m in %r if u.find_spec(m) is None]))" % (list(BASIC_MODULES),))
    try:
        r = subprocess.run([paths.venv_python, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                           env=sub_env(paths), **no_window_kwargs())
        mods = json.loads(r.stdout.strip().splitlines()[-1])
        return [BASIC_MODULES[m] for m in mods]
    except Exception:
        return list(BASIC_MODULES.values())


_SETUP_LOG_LOCK = threading.Lock()


def setup_log_path(paths):
    return os.path.join(paths.logs, "setup.log")


def setup_log(paths, text):
    try:
        os.makedirs(paths.logs, exist_ok=True)
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with _SETUP_LOG_LOCK, open(setup_log_path(paths), "a", encoding="utf-8", errors="replace") as f:
            for line in (str(text).splitlines() or [""]):
                f.write(f"[{stamp}] {line}\n")
    except Exception:
        pass


SUPPORTED_PY = ((3, 10), (3, 15))
PORTABLE_PY = "3.12"


def python_report():
    import platform
    import struct
    exe = sys.executable or ""
    return "\n".join([
        "Python %s (%d-bit) %s" % (platform.python_version(), struct.calcsize("P") * 8, platform.machine()),
        "executable: " + exe,
        "base_prefix: " + str(getattr(sys, "base_prefix", "")),
        "OS: " + platform.platform(),
        "store/managed python: %s" % is_store_python()])


def is_store_python():
    exe = (sys.executable or "").lower().replace("/", "\\")
    return "\\windowsapps\\" in exe or "pythonsoftwarefoundation" in exe


def system_python_problem():
    import struct
    if struct.calcsize("P") * 8 != 64:
        return "32bit"
    v = tuple(sys.version_info[:2])
    if v < SUPPORTED_PY[0]:
        return "old"
    if v > SUPPORTED_PY[1]:
        return "new"
    return None


UV_WHEELS = {
    "amd64": {"version": "0.13.9", "size": 15662317,
              "url": "https://files.pythonhosted.org/packages/dd/ef/ceeabf3631117f7354787d9fb1ffe943899e59ed4b887a696ed"
                     "547e47e76/uv-0.13.9-py3-none-win_amd64.whl",
              "sha256": "6a44b2ed8111d2f60d2b92627c5dccda3f7ed7570b18ce115e569cd68c28246b"},
    "arm64": {"version": "0.13.9", "size": 15841844,
              "url": "https://files.pythonhosted.org/packages/da/d1/d97a5db1f27e077e4d6329223f6b3f719c02c97e4092043f13e"
                     "628558d05/uv-0.13.9-py3-none-win_arm64.whl",
              "sha256": "eeb92051c2123b9730c46b04cc843cfa4bc7d7b0aec56df431a2215ef4cb0273"},
}
UV_LICENSE = "MIT / Apache-2.0"
PORTABLE_SIZE_MB = 45
PORTABLE_LICENSE = "PSF-2.0"


def portable_root(paths):
    return os.path.join(paths.runtime, "python")


def uv_exe_path(paths):
    return os.path.join(paths.runtime, "tools", "uv.exe" if IS_WIN else "uv")


def _ver_key(path):
    return [int(x) for x in re.findall(r"\d+", os.path.basename(os.path.dirname(path)) if IS_WIN else
                                       os.path.basename(os.path.dirname(os.path.dirname(path))))]


def portable_python_exe(paths):
    root = portable_root(paths)
    if IS_WIN:
        found = glob.glob(os.path.join(root, "cpython-%s*" % PORTABLE_PY, "python.exe"))
    else:
        found = glob.glob(os.path.join(root, "cpython-%s*" % PORTABLE_PY, "bin", "python3"))
    found = [p for p in found if os.path.isfile(p) and "freethreaded" not in p.lower()]
    return sorted(found, key=_ver_key)[-1] if found else None


_PY_CHECK = "import sys, venv, ensurepip, ssl, sqlite3, tkinter; print('AILS_PY ' + sys.version.split()[0])"


def check_python(exe, paths=None, timeout=180):
    try:
        r = subprocess.run([exe, "-c", _PY_CHECK], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=sub_env(paths), **no_window_kwargs())
    except Exception as e:
        return False, str(e)[:300]
    for line in (r.stdout or "").splitlines():
        if line.startswith("AILS_PY "):
            return True, line[8:].strip()
    return False, ((r.stderr or "") + (r.stdout or "")).strip()[-400:]


def fetch_url(url, dest_path, sha256=None, progress_cb=None, abort_event=None, timeout=60, expected_size=0):
    import hashlib
    import urllib.error
    import urllib.request
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    tmp = dest_path + ".part"
    hasher = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": APP_UA})
    done = 0
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
            total = int(r.headers.get("Content-Length") or expected_size or 0)
            check_space(dest_path, total / GB + 0.2)
            last = 0.0
            while True:
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                hasher.update(chunk)
                done += len(chunk)
                if progress_cb and time.time() - last > 0.3:
                    last = time.time()
                    progress_cb(done, total)
    except (urllib.error.URLError, socket.timeout, ConnectionError, TimeoutError) as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise NetworkError(str(e)[:300]) from e
    except OSError as e:
        try:
            os.remove(tmp)
        except OSError:
            pass
        if getattr(e, "errno", None) == 28:
            raise DiskFullError(drive_label(dest_path), (expected_size or done) / GB + 0.2,
                                disk_free_gb(dest_path)) from e
        raise
    if sha256 and hasher.hexdigest().lower() != sha256.lower():
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise NetworkError("downloaded file is corrupted (checksum mismatch): " + os.path.basename(dest_path))
    os.replace(tmp, dest_path)
    return dest_path


def _uv_arch():
    import platform
    return "arm64" if (platform.machine() or "").lower() in ("arm64", "aarch64") else "amd64"


def install_uv(paths, progress_cb=None, abort_event=None, log_cb=None):
    import zipfile
    exe = uv_exe_path(paths)
    if os.path.exists(exe):
        return exe
    w = UV_WHEELS[_uv_arch()]
    whl = os.path.join(paths.tmp, os.path.basename(w["url"]))
    if log_cb:
        log_cb("   uv %s (%s) — %.0f MB" % (w["version"], UV_LICENSE, w["size"] / MB))
    setup_log(paths, "uv: " + w["url"])
    fetch_url(w["url"], whl, w["sha256"], progress_cb, abort_event, expected_size=w["size"])
    try:
        with zipfile.ZipFile(whl) as z:
            want = "/scripts/uv.exe" if IS_WIN else "/scripts/uv"
            member = next((n for n in z.namelist() if n.lower().endswith(want)), None)
            if not member:
                raise RuntimeError("uv.exe not found in the package")
            os.makedirs(os.path.dirname(exe), exist_ok=True)
            with z.open(member) as src, open(exe + ".part", "wb") as dst:
                shutil.copyfileobj(src, dst)
        os.replace(exe + ".part", exe)
        if not IS_WIN:
            os.chmod(exe, 0o755)
    finally:
        try:
            os.remove(whl)
        except OSError:
            pass
    return exe


def uv_env(paths):
    env = sub_env(paths)
    for k in list(env):
        if k.startswith("UV_"):
            env.pop(k)
    root = portable_root(paths)
    env.update({"UV_PYTHON_INSTALL_DIR": root, "UV_PYTHON_BIN_DIR": os.path.join(root, "bin"),
                "UV_PYTHON_INSTALL_BIN": "0", "UV_PYTHON_INSTALL_REGISTRY": "0",
                "UV_CACHE_DIR": os.path.join(paths.cache, "uv"), "UV_NO_CONFIG": "1", "UV_NO_PROGRESS": "1",
                "UV_NATIVE_TLS": "1", "UV_PYTHON_PREFERENCE": "only-managed"})
    return env


def _run_uv(paths, uv, args, log_cb, abort_event=None, timeout=1800):
    proc = subprocess.Popen([uv] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", env=uv_env(paths), **no_window_kwargs())
    lines = []
    start = time.time()
    killer = threading.Timer(timeout, proc.kill)
    killer.daemon = True
    killer.start()
    try:
        for raw in proc.stdout:
            line = raw.rstrip()
            if line:
                lines.append(line)
                if log_cb and len(lines) <= 40:
                    log_cb("   uv › " + line[:170])
            if abort_event is not None and abort_event.is_set():
                proc.kill()
                raise AbortedError("user")
        proc.wait()
    finally:
        killer.cancel()
        if proc.poll() is None:
            proc.kill()
    out = "\n".join(lines)
    setup_log(paths, "uv %s → code %s (%.0f s)\n%s" % (" ".join(args), proc.returncode, time.time() - start, out[-6000:]))
    return proc.returncode, out


def install_portable_python(paths, log_cb=None, progress_cb=None, abort_event=None):
    log = log_cb or (lambda s: None)
    check_space(paths.root, 0.4)
    exe = portable_python_exe(paths)
    if exe and check_python(exe, paths)[0]:
        return exe
    uv = install_uv(paths, progress_cb, abort_event, log)
    if progress_cb:
        progress_cb(-1, 0)
    args = ["python", "install", PORTABLE_PY, "--install-dir", portable_root(paths)]
    code, out = _run_uv(paths, uv, args, log, abort_event)
    if code != 0 and "unexpected argument" in out.lower():
        code, out = _run_uv(paths, uv, ["python", "install", PORTABLE_PY], log, abort_event)
    if code != 0:
        low = out.lower()
        if any(h in low for h in ("dns", "connect", "timed out", "network", "tcp", "unreachable", "failed to fetch",
                                  "failed to download")):
            raise NetworkError("uv: " + pip_error_summary(out, 3, 300))
        raise InstallError("Python %s could not be installed." % PORTABLE_PY, pip_error_summary(out), None, "error")
    exe = portable_python_exe(paths)
    if not exe:
        raise InstallError("Python %s could not be installed." % PORTABLE_PY, "python.exe not found in " +
                           portable_root(paths), None, "error")
    ok, info = check_python(exe, paths)
    setup_log(paths, "portable python: %s → %s %s" % (exe, ok, info))
    if not ok:
        raise InstallError("Python %s is incomplete." % PORTABLE_PY, info, None, "error")
    return exe


def create_venv_uv(paths, python_exe, log_cb=None):
    uv = uv_exe_path(paths)
    if not os.path.exists(uv):
        raise RuntimeError("uv not available")
    shutil.rmtree(paths.venv, ignore_errors=True)
    code, out = _run_uv(paths, uv, ["venv", paths.venv, "--python", python_exe, "--seed"], log_cb)
    if code != 0 or not venv_ok(paths):
        raise RuntimeError("NO_VENV: " + pip_error_summary(out, 4, 400))
    return True


def fix_venv_home(new_root, old_root):
    cfg = os.path.join(new_root, "runtime", "venv", "pyvenv.cfg")
    try:
        with open(cfg, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return False
    old_abs, new_abs = os.path.abspath(old_root), os.path.abspath(new_root)
    old_n = os.path.normcase(old_abs)
    changed = False
    out = []
    for line in lines:
        k, sep, v = line.partition("=")
        key, val = k.strip(), v.strip()
        if sep and val:
            new_val = val
            if key == "command":
                new_val = val.replace(old_abs, new_abs)
            elif os.path.normcase(os.path.abspath(val)).startswith(old_n + os.sep):
                new_val = os.path.join(new_abs, os.path.relpath(os.path.abspath(val), old_abs))
            if new_val != val:
                line = "%s = %s" % (key, new_val)
                changed = True
        out.append(line)
    if changed:
        with open(cfg, "w", encoding="utf-8") as f:
            f.write("\n".join(out) + "\n")
    return changed


def install_basics(paths, pkgs, log_cb, progress_cb=None):
    st, out = run_pip(paths, ["--upgrade", "pip"], lambda s: None)
    setup_log(paths, "pip upgrade: " + st)
    args = ["--prefer-binary"] + list(pkgs)
    status, out = run_pip(paths, args, log_cb, None, progress_cb)
    if status in ("error",) and pip_hint(out) in ("access", None):
        setup_log(paths, "pip failed once, retrying:\n" + out[-4000:])
        time.sleep(3.0)
        status, out = run_pip(paths, args, log_cb, None, progress_cb)
    if status != "ok":
        setup_log(paths, "pip install %s → %s\n%s" % (" ".join(pkgs), status, out[-20000:]))
    raise_for_pip(status, paths, 1.0, out)
    return True


_NOSPACE_HINTS = ("errno 28", "no space left", "winerror 112", "not enough space")
_NETWORK_HINTS = ("retrying (retry(", "connection broken", "could not fetch url", "max retries exceeded",
                  "read timed out", "connecttimeout", "readtimeout", "connectionerror", "incompleteread",
                  "connection reset", "connection aborted", "name resolution", "getaddrinfo failed",
                  "temporary failure", "network is unreachable", "proxyerror", "ssl: ", "sslerror")
_NOMATCH_HINTS = ("no matching distribution", "could not find a version")


def classify_pip_output(text):
    low = (text or "").lower()
    if any(h in low for h in _NOSPACE_HINTS):
        return "nospace"
    if any(h in low for h in _NETWORK_HINTS):
        return "network"
    if any(h in low for h in _NOMATCH_HINTS):
        return "nomatch"
    return "error"


_DL_RE = re.compile(r"^\s*Downloading\s+(\S+)\s+\(([\d.]+)\s*(kB|MB|GB)\)", re.I)
_UNIT = {"kb": 1024, "mb": MB, "gb": GB}


QR_CODE = ("import sys, io, base64, segno\n"
           "b = io.BytesIO()\n"
           "segno.make(sys.argv[1], error='m').save(b, kind='png', scale=4, border=2, dark='#000000', light='#ffffff')\n"
           "sys.stdout.write(base64.b64encode(b.getvalue()).decode('ascii'))\n")


def qr_png_b64(paths, text, log=None):
    try:
        import io
        import base64
        import segno
        buf = io.BytesIO()
        segno.make(text, error="m").save(buf, kind="png", scale=4, border=2, dark="#000000", light="#ffffff")
        return base64.b64encode(buf.getvalue()).decode("ascii")
    except ImportError:
        pass
    py = getattr(paths, "venv_python", "")
    if not py or not os.path.exists(py):
        return None
    for attempt in range(2):
        try:
            r = subprocess.run([py, "-c", QR_CODE, text], capture_output=True, text=True, timeout=90,
                               env=sub_env(paths), **no_window_kwargs())
        except Exception as e:
            if log:
                log("qr: " + str(e)[:200])
            return None
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
        if attempt == 0 and "segno" in (r.stderr or ""):
            try:
                run_pip(paths, ["--prefer-binary", "segno"], lambda x: None)
                continue
            except Exception as e:
                if log:
                    log("qr: " + str(e)[:200])
                return None
        if log:
            log("qr: " + (r.stderr or "")[-300:])
        return None
    return None


def run_pip(paths, args, log_cb, abort_event=None, progress_cb=None):
    os.makedirs(paths.tmp, exist_ok=True)
    cmd = [paths.venv_python, "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check",
           "--no-input", "--progress-bar", "off"] + list(args)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                            errors="replace", env=sub_env(paths), **no_window_kwargs())
    lines = []
    state = {"total": 0, "base": 0, "active": False}
    stop = threading.Event()

    def monitor():
        while not stop.wait(1.0):
            if state["active"] and progress_cb and state["total"]:
                done = max(0, folder_size_bytes(paths.tmp) - state["base"])
                progress_cb(min(done, state["total"]), state["total"])

    mt = threading.Thread(target=monitor, daemon=True)
    mt.start()
    last_logged = ""
    retry_logged = False
    try:
        for raw in proc.stdout:
            line = raw.rstrip()
            lines.append(line)
            if len(lines) > 600:
                del lines[:100]
            if abort_event is not None and abort_event.is_set():
                proc.kill()
                raise AbortedError("user")
            m = _DL_RE.match(line)
            if m:
                size = float(m.group(2)) * _UNIT[m.group(3).lower()]
                if size >= 20 * MB:
                    state.update(total=int(size), base=folder_size_bytes(paths.tmp), active=True)
            if line.startswith("Installing collected packages"):
                state["active"] = False
                if progress_cb:
                    progress_cb(-1, 0)
            show = line.strip()
            if not show:
                continue
            if show.startswith("WARNING: Retrying"):
                if not retry_logged:
                    retry_logged = True
                    log_cb("   pip › " + show[:150])
                continue
            if show.startswith(("Collecting", "Downloading", "Installing", "Successfully", "ERROR")):
                if show != last_logged and "metadata" not in show:
                    log_cb("   pip › " + show[:170])
                    last_logged = show
        proc.wait()
    finally:
        stop.set()
        if proc.poll() is None:
            proc.kill()
    out = "\n".join(lines)
    if proc.returncode == 0:
        return "ok", out
    return classify_pip_output(out), out


class InstallError(RuntimeError):

    def __init__(self, message, detail="", hint=None, status="error"):
        super().__init__(message)
        self.detail = detail
        self.hint = hint
        self.status = status


def pip_error_summary(out, max_lines=8, max_chars=900):
    lines = [ln.rstrip() for ln in (out or "").splitlines() if ln.strip()]
    keep = [ln.strip() for ln in lines if re.match(r"\s*(ERROR|error|HINT|hint|note)\b", ln) or
            re.search(r"(Error|Exception|WinError|Errno|denied|not found|No matching)", ln)]
    if not keep:
        keep = [ln.strip() for ln in lines[-max_lines:]]
    seen, outl = set(), []
    for ln in keep[-(max_lines * 3):]:
        if ln not in seen:
            seen.add(ln)
            outl.append(ln[:240])
    text = "\n".join(outl[-max_lines:])
    return text[-max_chars:]


def pip_hint(out):
    low = (out or "").lower()
    if "long path" in low or "longpath" in low or "path too long" in low or "filename too long" in low:
        return "longpath"
    if any(k in low for k in ("winerror 5", "winerror 32", "access is denied", "permission denied",
                              "being used by another process", "erişim engellendi")):
        return "access"
    if any(k in low for k in ("microsoft visual c++", "unknown compiler", "failed building wheel",
                              "metadata-generation-failed", "subprocess-exited-with-error", "error: command",
                              "could not build wheels")):
        return "build"
    if any(h in low for h in _NOMATCH_HINTS) or "requires-python" in low:
        return "nomatch"
    if "certificate verify failed" in low or "sslcertverificationerror" in low:
        return "ssl"
    return None


def raise_for_pip(status, paths, need_gb, out=None):
    if status == "ok":
        return
    if status == "nospace":
        raise DiskFullError(drive_label(paths.root), need_gb, disk_free_gb(paths.root))
    if status == "network" and pip_hint(out) != "ssl":
        raise NetworkError("pip download failed")
    detail, hint = pip_error_summary(out), pip_hint(out)
    if status == "nomatch":
        raise InstallError("No compatible package was found for this computer.", detail, hint or "nomatch", status)
    raise InstallError("Installation failed (details in the log).", detail, hint, status)


def torch_index_urls(hw):
    kind=engine_kind(hw)
    if sys.platform=="darwin":
        return ["https://pypi.org/simple"]
    if kind=="xpu":
        return ["https://download.pytorch.org/whl/xpu","https://download.pytorch.org/whl/cpu"]
    if kind=="rocm" and sys.platform.startswith("linux"):
        return ["https://download.pytorch.org/whl/rocm7.2","https://download.pytorch.org/whl/cpu"]
    if hw.vendor != "nvidia":
        return ["https://download.pytorch.org/whl/cpu"]
    cc, drv = hw.compute_cap or 0.0, hw.driver_major or 0
    names = []
    if cc >= 12.0:
        if drv >= 580 or drv == 0:
            names.append("cu130")
        names += ["cu128", "cu129"]
    elif cc >= 7.0 or cc == 0:
        if drv >= 580:
            names.append("cu130")
        names += ["cu126", "cu128"]
    else:
        names += ["cu126", "cu118"]
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(f"https://download.pytorch.org/whl/{n}")
    return out


_VERIFY_CODE = r'''
import json
import sys
r = {"python_minor":list(sys.version_info[:2])}
try:
    import torch
    r["torch"] = torch.__version__
    r["cuda_build"] = torch.version.cuda
    r["backend"] = "cpu"
    r["hip_build"] = getattr(torch.version,"hip",None)
    r["cuda_ok"] = bool(torch.cuda.is_available())
    if r["cuda_ok"]:
        try:
            r["gpu"] = torch.cuda.get_device_name(0)
            r["gpu_gb"] = torch.cuda.get_device_properties(0).total_memory / 2**30
            r["backend"] = "rocm" if r["hip_build"] else "cuda"
        except Exception:
            pass
    try:
        if not r["cuda_ok"] and getattr(torch,"xpu",None) and torch.xpu.is_available():
            torch.ones(1,device="xpu").cpu()
            props=torch.xpu.get_device_properties(0)
            r.update(backend="xpu",gpu=props.name,gpu_gb=props.total_memory/2**30)
        elif not r["cuda_ok"] and getattr(torch.backends,"mps",None) and torch.backends.mps.is_available():
            torch.ones(1,device="mps").cpu()
            r.update(backend="mps",gpu="Apple Silicon")
    except Exception:
        pass
except BaseException as e:
    r["err"] = (type(e).__name__ + ": " + str(e))[:500]
else:
    try:
        import diffusers
        r["diffusers"] = diffusers.__version__
        r["pipes"] = all(hasattr(diffusers, p) for p in PIPES)
    except BaseException as e:
        r["derr"] = (type(e).__name__ + ": " + str(e))[:500]
print("AILS_VERIFY " + json.dumps(r))
'''.replace("PIPES", repr(REQUIRED_PIPELINES))


def verify_engine(paths, timeout=900):
    if not os.path.exists(paths.venv_python):
        return {"err": "venv missing"}
    try:
        r = subprocess.run([paths.venv_python, "-c", _VERIFY_CODE], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=sub_env(paths), **no_window_kwargs())
    except subprocess.TimeoutExpired:
        return {"err": "verification timed out"}
    except Exception as e:
        return {"err": str(e)}
    for line in (r.stdout or "").splitlines()[::-1]:
        if line.startswith("AILS_VERIFY "):
            try:
                return json.loads(line[len("AILS_VERIFY "):])
            except Exception:
                break
    return {"err": ((r.stderr or "") + (r.stdout or "")).strip()[-500:] or "verification failed"}


def engine_status(paths):
    try:
        with open(paths.engine_marker, encoding="utf-8") as f:
            info = json.load(f)
    except Exception:
        return None
    sp = paths.site_packages()
    if not (os.path.exists(os.path.join(sp, "torch", "__init__.py")) and os.path.isdir(os.path.join(sp, "diffusers"))):
        return None
    return info


def remove_engine_marker(paths):
    try:
        os.remove(paths.engine_marker)
    except OSError:
        pass


def remove_torch(paths):
    sp = paths.site_packages()
    if not os.path.isdir(sp):
        return
    for name in os.listdir(sp):
        low = name.lower()
        if low in ("torch", "torchgen", "functorch") or re.match(r"torch-.*\.dist-info$", low):
            shutil.rmtree(os.path.join(sp, name), ignore_errors=True)


def install_engine(paths, hw, log_cb, msg, progress_cb=None, abort_event=None):
    kind = engine_kind(hw)
    need = ENGINE_NEED_GB[kind]
    check_space(paths.root, need)
    if not venv_ok(paths):
        raise EngineBrokenError("program environment is damaged")
    remove_engine_marker(paths)
    try:
        v = verify_engine(paths)
        torch_good = bool(v.get("torch")) and (kind in ("cpu","mps") or v.get("backend")==kind or
                      kind=="cuda" and bool(v.get("cuda_build")) or kind=="rocm" and bool(v.get("hip_build")))
        if not torch_good and kind=="rocm" and IS_WIN and v.get("python_minor")==[3,12] and platform.machine().lower() in ("amd64","x86_64"):
            base="https://repo.radeon.com/rocm/windows/rocm-rel-7.2.1/"
            sdk=[base+"rocm_sdk_"+n+"-7.2.1-py3-none-win_amd64.whl" for n in ("core","devel","libraries_custom")]
            sdk.append(base+"rocm-7.2.1.tar.gz")
            log_cb(msg("log_torch_index",idx="AMD ROCm 7.2.1"))
            status,detail=run_pip(paths,sdk,log_cb,abort_event,progress_cb)
            if status=="ok":
                status,detail=run_pip(paths,[base+"torch-2.9.1%2Brocm7.2.1-cp312-cp312-win_amd64.whl"],log_cb,abort_event,progress_cb)
            if status=="ok":
                v=verify_engine(paths)
                torch_good=bool(v.get("torch") and v.get("hip_build"))
            else:
                log_cb("AMD ROCm → CPU · "+str(status))
        if not torch_good and kind=="rocm" and IS_WIN and v.get("torch") and not v.get("hip_build"):
            torch_good=True
        used_index = None
        if not torch_good:
            if v.get("torch") or os.path.isdir(os.path.join(paths.site_packages(), "torch")):
                remove_torch(paths)
            status, _out = "nomatch", ""
            for idx in torch_index_urls(hw):
                log_cb(msg("log_torch_index", idx=idx.rsplit("/", 1)[-1]))
                status, _out = run_pip(paths, ["torch", "--index-url", idx], log_cb, abort_event, progress_cb)
                if status == "ok":
                    used_index = idx
                    break
                if status != "nomatch":
                    break
            raise_for_pip(status, paths, need, _out)
            v = verify_engine(paths)
            if not v.get("torch"):
                raise EngineBrokenError(v.get("err", "torch import failed"))

        log_cb(msg("log_engine_libs"))
        status, _out = run_pip(paths, ["--upgrade"] + ENGINE_PIP, log_cb, abort_event, progress_cb)
        raise_for_pip(status, paths, 2.0, _out)
        v = verify_engine(paths)
        if not v.get("torch"):
            raise EngineBrokenError(v.get("err", "torch import failed"))
        if kind == "cuda" and not v.get("cuda_build"):
            remove_torch(paths)
            status, _out = "nomatch", ""
            for idx in ([used_index] if used_index else torch_index_urls(hw)):
                status, _out = run_pip(paths, ["torch", "--index-url", idx], log_cb, abort_event, progress_cb)
                if status != "nomatch":
                    break
            raise_for_pip(status, paths, need, _out)
            v = verify_engine(paths)
        if not v.get("pipes"):
            status, _out = run_pip(paths, ["--upgrade", "diffusers", "transformers", "accelerate"],
                                   log_cb, abort_event, progress_cb)
            raise_for_pip(status, paths, 1.0, _out)
            v = verify_engine(paths)
            if not v.get("pipes"):
                raise RuntimeError("diffusers: " + str(v.get("derr", "required pipelines missing")))
        info = {"torch": v.get("torch"), "cuda_build": v.get("cuda_build"), "cuda_ok": bool(v.get("cuda_ok")),
                "gpu": v.get("gpu", ""), "diffusers": v.get("diffusers"),
                "backend":v.get("backend","cpu"), "gpu_gb":v.get("gpu_gb",0),
                "python": "%d.%d" % sys.version_info[:2], "date": time.strftime("%Y-%m-%d %H:%M")}
        with open(paths.engine_marker, "w", encoding="utf-8") as f:
            json.dump(info, f, indent=1)
        return info
    finally:
        clean_dir(paths.tmp)


MOVE_SKIP = ("tmp", "cache", "ollama", "ollama_models")


def data_move_size(old_root):
    if not os.path.isdir(old_root):
        return 0
    return sum(folder_size_bytes(os.path.join(old_root, n)) for n in os.listdir(old_root) if n not in MOVE_SKIP)


def _copy_file_chunked(src, dst, progress, chunk=8 * MB):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        while True:
            b = fi.read(chunk)
            if not b:
                break
            fo.write(b)
            progress(len(b))
    shutil.copystat(src, dst)


def move_data_root(old_root, new_root, progress_cb=None, log_cb=None):
    old_root, new_root = os.path.abspath(old_root), os.path.abspath(new_root)
    if os.path.normcase(old_root) == os.path.normcase(new_root):
        return new_root
    if os.path.normcase(new_root).startswith(os.path.normcase(old_root) + os.sep):
        raise RuntimeError("new folder is inside the old one")
    if not is_writable_dir(new_root):
        raise RuntimeError("new folder is not writable")
    items = [n for n in os.listdir(old_root) if n not in MOVE_SKIP] if os.path.isdir(old_root) else []
    clash = [n for n in items if os.path.exists(os.path.join(new_root, n))]
    if clash:
        raise RuntimeError("target already contains: " + ", ".join(clash))
    total = sum(folder_size_bytes(os.path.join(old_root, n)) for n in items)
    same_dev = False
    try:
        same_dev = os.stat(old_root).st_dev == os.stat(new_root).st_dev
    except OSError:
        pass
    if same_dev:
        for n in items:
            os.replace(os.path.join(old_root, n), os.path.join(new_root, n))
        if progress_cb:
            progress_cb(total, total)
    else:
        check_space(new_root, total / GB + 1.0)
        done = [0]

        def prog(n):
            done[0] += n
            if progress_cb:
                progress_cb(done[0], total)

        copied = []
        try:
            for n in items:
                src = os.path.join(old_root, n)
                dst = os.path.join(new_root, n)
                copied.append(dst)
                if os.path.isdir(src):
                    for r, _dirs, files in os.walk(src):
                        for f in files:
                            s = os.path.join(r, f)
                            _copy_file_chunked(s, os.path.join(dst, os.path.relpath(s, src)), prog)
                        for d in _dirs:
                            os.makedirs(os.path.join(dst, os.path.relpath(os.path.join(r, d), src)), exist_ok=True)
                else:
                    _copy_file_chunked(src, dst, prog)
        except BaseException:
            for p in copied:
                delete_path(p)
            raise
        for n in items:
            delete_path(os.path.join(old_root, n))
    for n in ("tmp", "cache"):
        delete_path(os.path.join(old_root, n))
    try:
        if not os.listdir(old_root):
            os.rmdir(old_root)
    except OSError:
        pass
    try:
        fix_venv_home(new_root, old_root)
    except Exception:
        pass
    return new_root


def legacy_user_site_torch():
    try:
        import site
        us = site.getusersitepackages()
    except Exception:
        return None
    torch_dir = os.path.join(us, "torch")
    if not os.path.isdir(torch_dir):
        return None
    py = base_python() or sys.executable
    try:
        r = subprocess.run([py, "-c", "import torch"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                           env=sub_env(drop_ours=True), **no_window_kwargs())
        if r.returncode == 0:
            return None
    except Exception:
        return None
    dirs = [torch_dir] + [p for p in glob.glob(os.path.join(us, "torch-*.dist-info"))] + \
           [os.path.join(us, n) for n in ("torchgen", "functorch") if os.path.isdir(os.path.join(us, n))]
    if IS_WIN:
        pip_cache = os.path.join(os.environ.get("LOCALAPPDATA", ""), "pip", "cache")
    else:
        pip_cache = os.path.join(os.path.expanduser("~"), ".cache", "pip")
    size = sum(folder_size_bytes(d) for d in dirs)
    cache_size = folder_size_bytes(pip_cache) if os.path.isdir(pip_cache) else 0
    return {"dirs": dirs, "pip_cache": pip_cache if cache_size else None, "size_gb": (size + cache_size) / GB,
            "drive": drive_label(us)}


def legacy_cleanup(info):
    before = sum(folder_size_bytes(d) for d in info["dirs"])
    for d in info["dirs"]:
        delete_path(d)
    if info.get("pip_cache"):
        before += folder_size_bytes(info["pip_cache"])
        clean_dir(info["pip_cache"])
    return before / GB


OLLAMA_PORT = 11434
LOCAL_HOST = f"127.0.0.1:{OLLAMA_PORT}"
OLLAMA_WIN_SETUP = "https://ollama.com/download/OllamaSetup.exe"
_PRIVATE_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def is_private_lan_ip(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if a.version != 4 or not any(a in n for n in _PRIVATE_NETS):
        return False
    last = int(str(a).rsplit(".", 1)[1])
    return last not in (0, 255)


def normalize_host(text):
    s = re.sub(r"^https?://", "", (text or "").strip(), flags=re.I).strip("/ ")
    if not s:
        return None
    host, _, port = s.partition(":")
    port = port or str(OLLAMA_PORT)
    if not port.isdigit() or not (0 < int(port) < 65536):
        return None
    if host in ("localhost", "127.0.0.1"):
        return f"127.0.0.1:{int(port)}"
    if not is_private_lan_ip(host):
        return None
    return f"{host}:{int(port)}"


def model_in_list(name, names):
    return name in names or (":" not in name and f"{name}:latest" in names)


class OllamaClient:

    def __init__(self, host=LOCAL_HOST):
        self.host = host
        self.base = "http://" + host
        self.is_local = host.split(":")[0] in ("127.0.0.1", "localhost")
        self._session = None
        self._lock = threading.Lock()
        self.fails = 0
        self.next_try = 0.0

    def _sess(self):
        with self._lock:
            if self._session is None:
                import requests
                from requests.adapters import HTTPAdapter
                s = requests.Session()
                s.trust_env = False
                s.mount("http://", HTTPAdapter(pool_connections=1, pool_maxsize=4, max_retries=0))
                self._session = s
            return self._session

    def close(self):
        with self._lock:
            if self._session is not None:
                try:
                    self._session.close()
                except Exception:
                    pass
                self._session = None

    def reset_backoff(self):
        self.fails, self.next_try = 0, 0.0

    def in_backoff(self):
        return time.time() < self.next_try

    def _call(self, method, path, timeout, force=False, **kw):
        if not force and self.in_backoff():
            raise NetworkError(f"{self.host} unreachable (waiting before retry)")
        import requests
        try:
            r = self._sess().request(method, self.base + path, timeout=timeout, **kw)
        except requests.exceptions.RequestException as e:
            self.fails += 1
            self.next_try = time.time() + min(60.0, 2.0 ** min(self.fails, 6))
            raise NetworkError(f"{self.host}: {type(e).__name__}") from e
        self.fails, self.next_try = 0, 0.0
        return r

    def alive(self, timeout=2.5, force=False):
        try:
            return self._call("GET", "/api/version", timeout, force=force).status_code == 200
        except NetworkError:
            return False

    def version(self):
        try:
            return self._call("GET", "/api/version", 5).json().get("version", "?")
        except Exception:
            return "?"

    def installed_models(self):
        try:
            r = self._call("GET", "/api/tags", 10)
            return [m.get("name", "") for m in r.json().get("models", [])]
        except Exception:
            return []

    def pull(self, name, progress_cb, abort_event):
        r = self._call("POST", "/api/pull", (10, 600), json={"model": name, "stream": True}, stream=True)
        with r:
            r.raise_for_status()
            for raw in r.iter_lines():
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                if not raw:
                    continue
                try:
                    d = json.loads(raw)
                except Exception:
                    continue
                if d.get("error"):
                    err = str(d["error"])
                    if "no space" in err.lower() or "not enough space" in err.lower():
                        raise DiskFullError("Ollama", 0.0, 0.0)
                    raise RuntimeError(err)
                if progress_cb and d.get("total"):
                    progress_cb(d.get("completed", 0), d["total"])
        return True

    def delete(self, name):
        self._call("DELETE", "/api/delete", 30, json={"model": name})

    def chat_json(self, model, system, user, schema, timeout=(10, 900), temperature=0.4, max_tokens=None):
        options = {"temperature": temperature, "num_ctx": 4096}
        if max_tokens:
            options["num_predict"] = int(max_tokens)
        payload = {
            "model": model, "stream": False, "format": schema, "think": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "options": options,
        }
        if self.is_local:
            payload["keep_alive"] = 0
        r = self._call("POST", "/api/chat", timeout, json=payload)
        if r.status_code == 400 and "think" in r.text.lower():
            payload.pop("think", None)
            r = self._call("POST", "/api/chat", timeout, json=payload)
        if r.status_code == 400 and "format" in r.text.lower():
            payload["format"] = "json"
            r = self._call("POST", "/api/chat", timeout, json=payload)
        r.raise_for_status()
        return parse_json_loose(r.json().get("message", {}).get("content", ""))

    def chat_text(self, model, user, timeout=(10, 600), temperature=0.1, max_tokens=None):
        options = {"temperature": temperature, "num_ctx": 4096}
        if max_tokens:
            options["num_predict"] = int(max_tokens)
        payload = {"model": model, "stream": False, "messages": [{"role": "user", "content": user}],
                   "options": options}
        if self.is_local:
            payload["keep_alive"] = 0
        r = self._call("POST", "/api/chat", timeout, json=payload)
        r.raise_for_status()
        return str(r.json().get("message", {}).get("content", "") or "")

    def loaded_models(self):
        try:
            return [m.get("name", "") for m in self._call("GET", "/api/ps", 5).json().get("models", [])]
        except Exception:
            return []

    def unload_all(self, wait_sec=15):
        if not self.is_local:
            return []
        names = self.loaded_models()
        for name in names:
            try:
                self._call("POST", "/api/generate", 15, json={"model": name, "keep_alive": 0})
            except Exception:
                pass
        t0 = time.time()
        while time.time() - t0 < wait_sec and self.loaded_models():
            time.sleep(0.5)
        return names


def _localappdata():
    return os.environ.get("LOCALAPPDATA", "")


def ollama_app_exe(paths=None):
    if not IS_WIN:
        return None
    cands = [os.path.join(_localappdata(), "Programs", "Ollama", "ollama app.exe")]
    if paths is not None:
        cands.append(os.path.join(paths.ollama_dir, "ollama app.exe"))
    cli = shutil.which("ollama")
    if cli:
        cands.append(os.path.join(os.path.dirname(cli), "ollama app.exe"))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def ollama_cli_exe(paths=None):
    cands = [shutil.which("ollama")]
    if IS_WIN:
        cands.append(os.path.join(_localappdata(), "Programs", "Ollama", "ollama.exe"))
        if paths is not None:
            cands.append(os.path.join(paths.ollama_dir, "ollama.exe"))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def ollama_installed(paths=None):
    return bool(ollama_app_exe(paths) or ollama_cli_exe(paths))


def read_ollama_app_settings():
    if not IS_WIN:
        return {}
    db = os.path.join(_localappdata(), "Ollama", "db.sqlite")
    if not os.path.exists(db):
        return {}
    import sqlite3
    from pathlib import Path
    uri = Path(db).as_uri()
    for suffix in ("?mode=ro", "?immutable=1"):
        try:
            con = sqlite3.connect(uri + suffix, uri=True, timeout=2)
            try:
                try:
                    row = con.execute("SELECT models, expose FROM settings WHERE id = 1").fetchone()
                    return {"models": (row[0] or "") if row else "", "expose": bool(row[1]) if row else False}
                except sqlite3.OperationalError:
                    row = con.execute("SELECT models FROM settings WHERE id = 1").fetchone()
                    return {"models": (row[0] or "") if row else "", "expose": False}
            finally:
                con.close()
        except Exception:
            continue
    return {}


def user_env_var(name):
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                val, _typ = winreg.QueryValueEx(k, name)
                if val:
                    return os.path.expandvars(str(val))
        except Exception:
            pass
    return os.environ.get(name, "")


def set_user_env_var(name, value):
    os.environ[name] = value
    if not IS_WIN:
        return False
    try:
        import winreg
        import ctypes
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
        res = ctypes.c_ulong()
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, ctypes.c_wchar_p("Environment"),
                                                 0x0002, 5000, ctypes.byref(res))
        return True
    except Exception:
        return False


def ollama_models_dir():
    s = read_ollama_app_settings()
    if s.get("models") and os.path.isdir(s["models"]):
        return s["models"], "app"
    env = user_env_var("OLLAMA_MODELS")
    if env:
        return env, "env"
    return os.path.join(os.path.expanduser("~"), ".ollama", "models"), "default"


def installed_models_fs(models_dir):
    lib = os.path.join(models_dir, "manifests", "registry.ollama.ai", "library")
    out = []
    if os.path.isdir(lib):
        for model in os.listdir(lib):
            mdir = os.path.join(lib, model)
            if os.path.isdir(mdir):
                for tag in os.listdir(mdir):
                    if os.path.isfile(os.path.join(mdir, tag)):
                        out.append(f"{model}:{tag}")
    return out


def start_local_ollama(paths=None, client=None, wait_sec=45):
    client = client or OllamaClient(LOCAL_HOST)
    if client.alive(timeout=1.5, force=True):
        return True
    env = os.environ.copy()
    app = ollama_app_exe(paths)
    try:
        if app:
            subprocess.Popen([app, "hidden"], env=env, cwd=os.path.dirname(app), **no_window_kwargs())
        else:
            cli = ollama_cli_exe(paths)
            if not cli:
                return False
            s = read_ollama_app_settings()
            if s.get("models") and os.path.isdir(s["models"]):
                env["OLLAMA_MODELS"] = s["models"]
            subprocess.Popen([cli, "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             **no_window_kwargs())
    except Exception:
        return False
    t0 = time.time()
    while time.time() - t0 < wait_sec:
        if client.alive(timeout=1.5, force=True):
            client.reset_backoff()
            return True
        time.sleep(1.0)
    return False


def stop_local_ollama():
    if not IS_WIN:
        return
    for im in ("ollama app.exe", "ollama.exe"):
        try:
            subprocess.run(["taskkill", "/f", "/im", im], capture_output=True, timeout=15, **no_window_kwargs())
        except Exception:
            pass
    time.sleep(2.0)


def restart_local_ollama(paths=None, client=None):
    stop_local_ollama()
    return start_local_ollama(paths, client)


def install_ollama_windows(paths, log_cb, progress_cb, abort_event):
    check_space(paths.root, 5.0)
    setup = os.path.join(paths.tmp, "OllamaSetup.exe")
    download_file(OLLAMA_WIN_SETUP, setup, progress_cb, abort_event, timeout=60, need_gb=4.0)
    os.makedirs(paths.ollama_models, exist_ok=True)
    set_user_env_var("OLLAMA_MODELS", paths.ollama_models)
    if progress_cb:
        progress_cb(-1, 0)
    proc = subprocess.Popen([setup, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DIR=" + paths.ollama_dir])
    while proc.poll() is None:
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
        time.sleep(1.0)
    try:
        os.remove(setup)
    except OSError:
        pass
    return start_local_ollama(paths, wait_sec=90)


_MAC_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}[-:]){5}[0-9a-fA-F]{2}\b")
_IP_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")


def local_ipv4s():
    ips = set()
    try:
        ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return ips


def _arp_table_text():
    try:
        if IS_WIN:
            out = subprocess.run(["arp", "-a"], capture_output=True, timeout=5, **no_window_kwargs()).stdout
            return out.decode("ascii", "ignore")
        if os.path.exists("/proc/net/arp"):
            with open("/proc/net/arp") as f:
                return f.read()
        out = subprocess.run(["arp", "-an"], capture_output=True, timeout=5).stdout
        return out.decode("ascii", "ignore")
    except Exception:
        return ""


def parse_arp_neighbors(text, own=(), limit=10):
    ips = []
    for line in (text or "").splitlines():
        mi, mm = _IP_RE.search(line), _MAC_RE.search(line)
        if not mi or not mm:
            continue
        mac = mm.group(0).lower().replace(":", "-")
        if mac in ("ff-ff-ff-ff-ff-ff", "00-00-00-00-00-00") or mac.startswith(("01-00-5e", "33-33")):
            continue
        ip = mi.group(1)
        if is_private_lan_ip(ip) and ip not in own and ip not in ips:
            ips.append(ip)
    return ips[:limit]


def arp_neighbors(limit=10):
    return parse_arp_neighbors(_arp_table_text(), own=local_ipv4s(), limit=limit)


def probe_ollama(host, connect_timeout=0.4, http_timeout=2.0):
    ip, _, port = host.partition(":")
    try:
        with socket.create_connection((ip, int(port or OLLAMA_PORT)), timeout=connect_timeout):
            pass
    except OSError:
        return None
    try:
        import requests
        with requests.Session() as s:
            s.trust_env = False
            r = s.get(f"http://{host}/api/version", timeout=http_timeout)
            if r.status_code == 200:
                return r.json().get("version", "?")
    except Exception:
        pass
    return None


def discover_lan_ollama(known=(), limit=10, delay=0.3, abort_event=None, probe=probe_ollama, neighbors=None):
    cands = []
    for h in known:
        h = normalize_host(h)
        if h and not h.startswith("127.") and h not in cands:
            cands.append(h)
    for ip in (neighbors if neighbors is not None else arp_neighbors(limit)):
        h = f"{ip}:{OLLAMA_PORT}"
        if h not in cands:
            cands.append(h)
    cands = cands[:limit + len(known)]
    found = []
    for i, host in enumerate(cands):
        if abort_event is not None and abort_event.is_set():
            break
        if i:
            time.sleep(delay)
        ver = probe(host)
        if ver:
            found.append((host, ver))
    return found


API_PORT = 7860
API_MAX_BODY = 32 * MB
API_MAX_UPLOAD = 2 * GB
API_MAX_COUNT = 8
API_KEEP_DONE = 60 * 30
NETWORK_LORA_SUBDIR = "network"


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def new_api_key():
    import secrets
    return secrets.token_urlsafe(18)


def lan_ipv4_addresses():
    import socket
    out = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if is_private_lan_ip(ip) and ip not in out:
                out.append(ip)
    except Exception:
        pass
    if not out:
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("192.168.0.1", 9))
            ip = s.getsockname()[0]
            if is_private_lan_ip(ip):
                out.append(ip)
        except Exception:
            pass
        finally:
            if s is not None:
                s.close()
    return out


def normalize_image_host(text):
    s = re.sub(r"^https?://", "", (text or "").strip(), flags=re.I).strip("/ ")
    if not s:
        return None
    host, _, port = s.partition(":")
    port = port or str(API_PORT)
    if not port.isdigit() or not (0 < int(port) < 65536):
        return None
    if host in ("localhost", "127.0.0.1"):
        return f"127.0.0.1:{int(port)}"
    if not is_private_lan_ip(host):
        return None
    return f"{host}:{int(port)}"


_HOSTNAME_RE = re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$")


def normalize_server_host(text):
    s = re.sub(r"^https?://", "", (text or "").strip(), flags=re.I).strip("/ ")
    if not s:
        return None
    if s.startswith("[") and "]" in s:
        host, _, port = s[1:].partition("]")
        port = port.lstrip(":") or str(API_PORT)
    else:
        host, _, port = s.partition(":")
        port = port or str(API_PORT)
    if not port.isdigit() or not (0 < int(port) < 65536) or not host:
        return None
    if host in ("localhost", "127.0.0.1"):
        return f"127.0.0.1:{int(port)}"
    if is_valid_ip(host) or _HOSTNAME_RE.match(host):
        return f"{host}:{int(port)}"
    return None


def is_valid_ip(host):
    try:
        socket.inet_aton(host)
        return host.count(".") == 3
    except OSError:
        pass
    try:
        socket.inet_pton(socket.AF_INET6, host)
        return True
    except (OSError, AttributeError):
        return False


_SHA1_CACHE = {}
_SHA1_LOCK = threading.Lock()


def file_sha1_cached(path, cache_file=None):
    st = os.stat(path)
    sig = [st.st_size, int(st.st_mtime)]
    key = os.path.normcase(os.path.abspath(path))
    with _SHA1_LOCK:
        if not _SHA1_CACHE and cache_file and os.path.exists(cache_file):
            try:
                with open(cache_file, encoding="utf-8") as f:
                    _SHA1_CACHE.update(json.load(f))
            except Exception:
                pass
        hit = _SHA1_CACHE.get(key)
        if hit and hit[0] == sig:
            return hit[1]
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(4 * MB), b""):
            h.update(chunk)
    digest = h.hexdigest()
    with _SHA1_LOCK:
        _SHA1_CACHE[key] = [sig, digest]
        if cache_file:
            try:
                tmp = cache_file + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(_SHA1_CACHE, f)
                os.replace(tmp, cache_file)
            except Exception:
                pass
    return digest


_A1111_LORA = re.compile(r"<lora:([^:>]+)(?::([-0-9.]+))?(?::[^>]*)?>", re.I)


def parse_a1111_loras(prompt):
    found = [(m.group(1).strip(), float(m.group(2)) if m.group(2) else 1.0) for m in _A1111_LORA.finditer(prompt or "")]
    clean = re.sub(r"\s{2,}", " ", _A1111_LORA.sub("", prompt or ""))
    clean = re.sub(r"\s+,", ",", clean)
    clean = re.sub(r",\s*,+", ",", clean).strip(" ,")
    return clean, found


def snap_size(model, w, h):
    w, h = int(w or model["base_px"]), int(h or model["base_px"])
    w, h = max(256, min(2048, w)), max(256, min(2048, h))
    area = w * h
    cap = 2.4e6
    if area > cap:
        k = (cap / area) ** 0.5
        w, h = int(w * k), int(h * k)
    return max(256, w // 16 * 16), max(256, h // 16 * 16)


def public_model_info(m):
    keep = ("key", "name", "family", "base_px", "neg", "cfg", "fixed_cfg", "cfg_map", "samplers", "turbo", "steps",
            "license", "desc", "custom", "size_gb", "vram", "vram_min")
    d = {k: m.get(k) for k in keep if k in m}
    d["family"] = model_family(m)
    for k, v in m.items():
        if k not in d and isinstance(v, (int, float, str, bool, type(None))) and k not in (
                "file", "models_root", "repo", "variant", "misplaced"):
            d[k] = v
    return d


class ApiJob:
    def __init__(self, params, source):
        import uuid
        self.id = uuid.uuid4().hex[:12]
        self.params = params
        self.source = source
        self.kind = str(params.get("_kind") or "generate") if isinstance(params, dict) else "generate"
        self.state = "queued"
        self.progress = 0.0
        self.text = ""
        self.images = []
        self.logs = []
        self.files = []
        self.result = {}
        self.error = None
        self.created = time.time()
        self.finished = None
        self.abort = threading.Event()
        self.done = threading.Event()

    def log(self, line):
        self.logs.append(str(line))

    def add_file(self, path, kind="file", name=None):
        try:
            n = os.path.getsize(path)
        except OSError:
            n = 0
        self.files.append((path, {"name": name or os.path.basename(path), "kind": kind, "bytes": n}))

    def public(self, since=0, log_since=0, file_since=0, binary=False):
        import base64
        since, log_since, file_since = max(0, since), max(0, log_since), max(0, file_since)
        count = len(self.images)
        return {"id": self.id, "kind": self.kind, "state": self.state, "progress": round(self.progress, 1),
                "text": self.text, "error": self.error, "count": count, "result": self.result,
                "images": [{"index": i} if binary else {"index": i, "png": base64.b64encode(b).decode("ascii"), "meta": m}
                           for i, (b, m) in enumerate(self.images[since:count], since)],
                "logs": [{"index": i, "line": ln} for i, ln in enumerate(self.logs[log_since:], log_since)],
                "files": [{"index": i, "name": meta["name"], "kind": meta["kind"], "bytes": meta["bytes"]}
                          for i, (_p, meta) in enumerate(self.files[file_since:], file_since)]}


RELAY_RX = re.compile(r"^https://[a-z0-9.-]+\.[a-z]{2,}$")
PHONE_REFRESH_S = 600

PHONE_TUNNEL_TIMEOUT = 22
CLOUDFLARED_BASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
TUNNEL_RX = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")


def phone_ids(key):
    k = (key or "").strip()
    return (hashlib.sha256(("ails-phone-id:" + k).encode("utf-8")).hexdigest()[:40],
            hashlib.sha256(("ails-phone-w:" + k).encode("utf-8")).hexdigest())


def normalize_relay(url):
    u = (url or "").strip().lower().rstrip("/")
    if u and "://" not in u:
        u = "https://" + u
    if u.endswith("/ails"):
        u = u[:-5]
    return u if RELAY_RX.match(u) else ""


def phone_link(key, relay):
    from urllib.parse import quote
    return relay.rstrip("/") + "/ails/#k=" + quote((key or "").strip(), safe="")


def relay_check(relay, timeout=10):
    import requests
    r = requests.get(relay.rstrip("/") + "/ails/", timeout=timeout)
    return r.status_code == 200 and "AILS_START" in r.text


def cloudflared_asset():
    import platform
    mach = platform.machine().lower()
    arm = mach in ("arm64", "aarch64")
    if sys.platform.startswith("win"):
        return "cloudflared-windows-amd64.exe", "cloudflared.exe"
    if sys.platform == "darwin":
        return ("cloudflared-darwin-arm64.tgz" if arm else "cloudflared-darwin-amd64.tgz"), "cloudflared"
    return ("cloudflared-linux-arm64" if arm else "cloudflared-linux-amd64"), "cloudflared"


def cloudflared_path(paths):
    return os.path.join(paths.models, "_tools", cloudflared_asset()[1])


def is_cloudflared_installed(paths):
    p = cloudflared_path(paths)
    return os.path.isfile(p) and os.path.getsize(p) > 1 * MB


def install_cloudflared(paths, progress_cb=None, abort_event=None):
    asset, exe = cloudflared_asset()
    dest = cloudflared_path(paths)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if asset.endswith(".tgz"):
        import tarfile
        tmp = dest + ".tgz"
        download_file(CLOUDFLARED_BASE + asset, tmp, progress_cb, abort_event, need_gb=0.1)
        with tarfile.open(tmp, "r:gz") as tf:
            member = next((m for m in tf.getmembers() if m.isfile() and os.path.basename(m.name) == exe), None)
            if member is None:
                raise RuntimeError("cloudflared not found in " + asset)
            with tf.extractfile(member) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
        os.remove(tmp)
    else:
        download_file(CLOUDFLARED_BASE + asset, dest, progress_cb, abort_event, need_gb=0.1)
    if not sys.platform.startswith("win"):
        os.chmod(dest, 0o755)
    if not is_cloudflared_installed(paths):
        raise RuntimeError("cloudflared download is incomplete")
    return dest


def phone_register(key, url, relay, timeout=15):
    import requests
    pid, w = phone_ids(key)
    r = requests.post(relay.rstrip("/") + "/ails/pc", json={"id": pid, "w": w, "url": url}, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"relay {r.status_code}: {r.text[:160]}")
    return True


class PhoneTunnel:

    def __init__(self, exe, port, key, relay, log=None, register=None):
        self.exe, self.port, self.key, self.relay = exe, int(port), key, relay
        self.log = log or (lambda *a, **k: None)
        self.register = register or phone_register
        self.url = None
        self.state = "starting"
        self.error = ""
        self.last = ""
        self.registered_at = 0.0
        self.proc = None
        self.stopping = threading.Event()
        self.changed = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        threading.Thread(target=self._keep_registered, daemon=True).start()
        return self

    def _spawn(self, proto, logf):
        import subprocess
        kw = {}
        if sys.platform.startswith("win"):
            kw["creationflags"] = 0x08000000
        cmd = [self.exe, "tunnel", "--no-autoupdate"]
        if proto:
            cmd += ["--protocol", proto]
        cmd += ["--url", f"http://127.0.0.1:{self.port}"]
        return subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, **kw)

    def _scan(self, path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
        except OSError:
            return None, ""
        url, last = None, ""
        for line in data.splitlines():
            s = line.strip()
            if s:
                last = s
            m = TUNNEL_RX.search(line)
            if m:
                url = m.group(0)
        return url, last

    def _run(self):
        try:
            self._run_loop()
        except Exception as e:
            self.url = None
            self.state, self.error = "error", f"{type(e).__name__}: {str(e)[:200]}"
            self.log("tunnel_crash", err=self.error)

    def _run_loop(self):
        import tempfile
        wait = 3.0
        proto = "http2"
        while not self.stopping.is_set():
            logf = tempfile.NamedTemporaryFile(prefix="ails_cf_", suffix=".log", delete=False,
                                               mode="w", encoding="utf-8", errors="replace")
            path = logf.name
            try:
                self.proc = self._spawn(proto, logf)
            except Exception as e:
                try:
                    logf.close()
                    os.remove(path)
                except OSError:
                    pass
                self.state, self.error = "error", f"{type(e).__name__}: {str(e)[:160]}"
                self.log("tunnel_fail", err=self.error)
                return
            try:
                logf.close()
            except Exception:
                pass
            self.state = "starting"
            self.log("tunnel_spawned", proto=proto)
            proc = self.proc
            got = False
            last = ""
            deadline = time.time() + PHONE_TUNNEL_TIMEOUT
            while not self.stopping.is_set():
                if not got:
                    url, last = self._scan(path)
                    if url:
                        self.url, self.state, self.error = url, "up", ""
                        self.last = last
                        wait = 3.0
                        got = True
                        self.changed.set()
                if proc.poll() is not None:
                    break
                if got:
                    if self.stopping.wait(2.0):
                        break
                elif time.time() > deadline:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    break
                else:
                    self.stopping.wait(0.5)
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
            try:
                os.remove(path)
            except OSError:
                pass
            if self.stopping.is_set():
                break
            self.url, self.state = None, "down"
            if not got:
                self.log("tunnel_no_addr", detail=(last or "no output"))
            self.log("tunnel_down", s=int(wait))
            self.stopping.wait(wait)
            wait = min(60.0, wait * 2)

    def _keep_registered(self):
        while not self.stopping.is_set():
            self.changed.wait(PHONE_REFRESH_S)
            self.changed.clear()
            url = self.url
            if not url or self.stopping.is_set():
                continue
            for attempt in range(4):
                try:
                    self.register(self.key, url, self.relay)
                    self.registered_at = time.time()
                    if self.state != "ready":
                        self.state, self.error = "ready", ""
                        self.log("tunnel_ready", url=url)
                    break
                except Exception as e:
                    self.error = f"{type(e).__name__}: {str(e)[:160]}"
                    if attempt == 3:
                        self.state = "relay_error"
                        self.log("tunnel_relay_fail", err=self.error)
                    if self.stopping.wait(5 * (attempt + 1)):
                        return

    def stop(self):
        self.stopping.set()
        self.changed.set()
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass


class ApiServer:

    def __init__(self, backend, lan=False, port=API_PORT, key="", internet=False, phone=False, static=None):
        self.backend = backend
        self.phone = bool(phone)
        self.static = static
        self.internet = bool(internet)
        self.lan = bool(lan) or self.internet
        self.port = int(port)
        self.key = key or ""
        if self.internet and not self.key:
            raise ValueError("internet mode requires a key")
        if self.phone and len(self.key) < 8:
            raise ValueError("phone mode requires a key of at least 8 characters")
        self.httpd = None
        self.jobs = {}
        self.queue = []
        self.lock = threading.Lock()
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.current = None
        self.requests = 0

    def start(self):
        from http.server import ThreadingHTTPServer
        bind = "0.0.0.0" if self.lan else "127.0.0.1"
        handler = _make_api_handler(self)
        self.httpd = ThreadingHTTPServer((bind, self.port), handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
        threading.Thread(target=self._worker, daemon=True).start()
        return self

    def stop(self):
        self.stopping.set()
        self.wake.set()
        with self.lock:
            for j in self.queue:
                j.state, j.error = "stopped", "server stopped"
                j.done.set()
            self.queue = []
            cur = self.current
        if cur is not None:
            cur.abort.set()
            try:
                self.backend.abort(cur)
            except Exception:
                pass
        if self.httpd is not None:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
            self.httpd = None

    def urls(self):
        if not self.lan:
            return [f"http://127.0.0.1:{self.port}"]
        local = [f"http://{ip}:{self.port}" for ip in lan_ipv4_addresses()] or [f"http://<IP>:{self.port}"]
        if self.internet:
            local.append(f"http://<genel-adres>:{self.port}")
        return local

    def authorized(self, headers, client_ip):
        if not self.key:
            return True
        if client_ip in ("127.0.0.1", "::1") and not self.lan and not self.internet and not self.phone:
            return True
        import base64
        import hmac
        cands = []
        auth = headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            cands.append(auth[7:].strip())
        elif auth.lower().startswith("basic "):
            try:
                user_pw = base64.b64decode(auth[6:].strip()).decode("utf-8", "replace")
                cands.append(user_pw.partition(":")[2])
            except Exception:
                pass
        if headers.get("X-API-Key"):
            cands.append(headers.get("X-API-Key").strip())
        return any(hmac.compare_digest(c.encode(), self.key.encode()) for c in cands if c)

    def local_request_ok(self, host, origin):
        if self.lan or self.phone:
            return True
        loc = ("127.0.0.1", "localhost", "::1")

        def name(v):
            v = (v or "").strip().lower()
            if "://" in v:
                v = v.split("://", 1)[1]
            v = v.split("/", 1)[0]
            if v.startswith("["):
                return v[1:].split("]", 1)[0]
            return v.rsplit(":", 1)[0] if v.count(":") == 1 else v
        if host and name(host) not in loc:
            return False
        if origin and origin.strip().lower() != "null" and name(origin) not in loc:
            return False
        if origin and origin.strip().lower() == "null":
            return False
        return True

    def client_allowed(self, ip):
        if self.internet:
            return True
        return ip in ("127.0.0.1", "::1") or is_private_lan_ip(ip)

    def submit(self, params, source):
        job = ApiJob(params, source)
        with self.lock:
            self._gc()
            if len(self.queue) >= 20:
                raise ApiError(503, "queue full")
            self.jobs[job.id] = job
            self.queue.append(job)
        self.wake.set()
        return job

    def cancel(self, job_id):
        with self.lock:
            job = self.jobs.get(job_id)
            if job is None:
                return False
            if job in self.queue:
                self.queue.remove(job)
                job.state, job.error = "stopped", "cancelled"
                job.done.set()
                return True
        job.abort.set()
        if job is self.current:
            try:
                self.backend.abort(job)
            except Exception:
                pass
        return True

    def _gc(self):
        now = time.time()
        for jid in [k for k, j in self.jobs.items() if j.finished and now - j.finished > API_KEEP_DONE]:
            del self.jobs[jid]

    def _worker(self):
        while not self.stopping.is_set():
            with self.lock:
                job = self.queue.pop(0) if self.queue else None
                self.current = job
            if job is None:
                self.wake.wait(1.0)
                self.wake.clear()
                continue
            job.state = "running"
            try:
                self.backend.run(job)
                has_out = bool(job.images or job.files or job.result)
                job.state = "stopped" if job.abort.is_set() and not has_out else "done"
            except AbortedError:
                job.state, job.error = "stopped", "stopped"
            except ApiError as e:
                job.state, job.error = "error", e.message
            except Exception as e:
                job.state, job.error = "error", f"{type(e).__name__}: {str(e)[:300]}"
            finally:
                job.progress = 100.0 if job.state == "done" else job.progress
                job.finished = time.time()
                with self.lock:
                    self.current = None
                job.done.set()

    def wait(self, job, timeout=3600):
        job.done.wait(timeout)
        if job.state == "error":
            raise ApiError(500, job.error or "generation failed")
        if job.state == "stopped" and not job.images:
            raise ApiError(409, job.error or "stopped")
        return job

    def a1111_params(self, body):
        prompt, loras = parse_a1111_loras(body.get("prompt", ""))
        ov = body.get("override_settings") or {}
        model = ov.get("sd_model_checkpoint") or body.get("model") or self.backend.current_model()
        n = int(body.get("batch_size") or 1) * int(body.get("n_iter") or 1)
        return {"prompt": prompt, "negative": body.get("negative_prompt", ""), "model": model,
                "width": body.get("width"), "height": body.get("height"), "steps": body.get("steps"),
                "cfg": body.get("cfg_scale"), "seed": body.get("seed", -1), "count": n,
                "loras": [{"name": a, "weight": w} for a, w in loras], "raw_prompt": False}

    def openai_params(self, body):
        size = str(body.get("size") or "")
        w = h = None
        if "x" in size:
            try:
                w, h = (int(x) for x in size.lower().split("x", 1))
            except ValueError:
                w = h = None
        prompt, loras = parse_a1111_loras(body.get("prompt", ""))
        return {"prompt": prompt, "negative": "", "model": body.get("model") or self.backend.current_model(),
                "width": w, "height": h, "count": int(body.get("n") or 1), "seed": -1,
                "loras": [{"name": a, "weight": wt} for a, wt in loras], "raw_prompt": False}


def _make_api_handler(server):
    from http.server import BaseHTTPRequestHandler
    import base64
    from urllib.parse import urlparse, parse_qs

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "AILocalImageStudio"

        def log_message(self, *a):
            pass

        def _cors(self):
            if server.phone:
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-API-Key")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
                self.send_header("Access-Control-Expose-Headers", "Content-Disposition, Content-Length")
                self.send_header("Access-Control-Max-Age", "600")

        def _send(self, status, obj=None, raw=None, ctype="application/json; charset=utf-8", cache="no-store"):
            body = raw if raw is not None else json.dumps(obj if obj is not None else {}, ensure_ascii=False).encode()
            self.send_response(status)
            self._cors()
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _err(self, status, msg):
            self._send(status, {"error": msg, "detail": msg})

        def _body(self, limit=API_MAX_BODY):
            n = int(self.headers.get("Content-Length") or 0)
            if n > limit:
                raise ApiError(413, "request too large")
            data = self.rfile.read(n) if n else b"{}"
            try:
                return json.loads(data.decode("utf-8") or "{}")
            except Exception:
                raise ApiError(400, "invalid JSON")

        def _guard(self):
            ip = self.client_address[0]
            if not server.client_allowed(ip):
                self._err(403, "only local network clients are allowed")
                return False
            if not server.local_request_ok(self.headers.get("Host"), self.headers.get("Origin")):
                self._err(403, "requests from web pages are not allowed in 'this computer only' mode")
                return False
            if not server.authorized(self.headers, ip):
                self.send_response(401)
                self._cors()
                if not server.phone:
                    self.send_header("WWW-Authenticate", 'Basic realm="AI Local Image Studio"')
                self.send_header("Content-Length", "0")
                self.end_headers()
                return False
            server.requests += 1
            return True

        def _route(self, method):
            u = urlparse(self.path)
            path, qs = u.path.rstrip("/") or "/", parse_qs(u.query)
            if path == "/api/ping":
                return self._send(200, {"app": "AI Local Image Studio", "version": server.backend.version()})
            if method == "GET" and path.startswith("/app/") and server.phone and server.static is not None:
                hit = server.static(path[len("/app/"):])
                if hit is None:
                    return self._err(404, "not found")
                return self._send(200, raw=hit[0], ctype=hit[1], cache="no-cache")
            if not self._guard():
                return
            b = server.backend
            try:
                if method == "GET" and path == "/api/phone" and hasattr(b, "phone_info"):
                    return self._send(200, b.phone_info(server, light=bool(qs.get("light"))))
                if method == "GET" and path == "/api/info":
                    return self._send(200, b.info(server))
                if method == "GET" and path == "/api/loras":
                    return self._send(200, {"loras": b.loras()})
                if method == "GET" and path == "/api/loras/file":
                    sha = (qs.get("sha1") or [""])[0]
                    p = b.lora_path(sha)
                    if not p:
                        raise ApiError(404, "LoRA not found")
                    return self._send_file(p)
                if method == "POST" and path == "/api/loras/upload":
                    return self._upload(qs)
                if path.startswith("/api/datasets") or path.startswith("/api/train"):
                    return self._train_route(method, path, qs)
                if method == "POST" and path == "/api/jobs":
                    params = b.prepare(self._body(), source=self.client_address[0], kind="ails")
                    job = server.submit(params, self.client_address[0])
                    return self._send(200, {"id": job.id})
                if method == "POST" and path == "/api/op":
                    params = b.prepare_op(self._body(API_MAX_UPLOAD), source=self.client_address[0])
                    job = server.submit(params, self.client_address[0])
                    return self._send(200, {"id": job.id, "kind": job.kind})
                if method == "GET" and path == "/api/job/image":
                    job = server.jobs.get((qs.get("id") or [""])[0])
                    i = int((qs.get("i") or ["-1"])[0])
                    if job is None or not 0 <= i < len(job.images):
                        raise ApiError(404, "image not found")
                    return self._send(200, raw=job.images[i][0], ctype="image/png")
                if method == "GET" and path == "/api/job/file":
                    jid = (qs.get("id") or [""])[0]
                    job = server.jobs.get(jid)
                    if job is None:
                        raise ApiError(404, "job not found")
                    i = int((qs.get("i") or ["0"])[0] or 0)
                    if not (0 <= i < len(job.files)):
                        raise ApiError(404, "file not found")
                    return self._send_file(job.files[i][0], name=job.files[i][1]["name"])
                if path.startswith("/api/jobs/"):
                    jid = path.rsplit("/", 1)[1]
                    job = server.jobs.get(jid)
                    if job is None:
                        raise ApiError(404, "job not found")
                    if method == "DELETE":
                        server.cancel(jid)
                        return self._send(200, {"ok": True})
                    since = int((qs.get("since") or ["0"])[0] or 0)
                    log_since = int((qs.get("logs") or ["0"])[0] or 0)
                    file_since = int((qs.get("files") or ["0"])[0] or 0)
                    return self._send(200, job.public(since, log_since, file_since, binary=qs.get("binary")==["1"]))
                if method == "POST" and path == "/api/generate":
                    params = b.prepare(self._body(), source=self.client_address[0], kind="ails")
                    job = server.wait(server.submit(params, self.client_address[0]))
                    return self._send(200, job.public(0))
                if path.startswith("/sdapi/v1/"):
                    return self._a1111(method, path[len("/sdapi/v1/"):])
                if method == "GET" and path == "/v1/models":
                    return self._send(200, {"object": "list", "data": [
                        {"id": m["key"], "object": "model", "owned_by": "local", "name": m["name"]}
                        for m in b.models()]})
                if method == "POST" and path == "/v1/images/generations":
                    body = self._body()
                    params = b.prepare(server.openai_params(body), source=self.client_address[0], kind="openai")
                    job = server.wait(server.submit(params, self.client_address[0]))
                    data = [{"b64_json": base64.b64encode(png).decode("ascii"),
                             "revised_prompt": meta.get("prompt", "")} for png, meta in job.images]
                    return self._send(200, {"created": int(time.time()), "data": data})
                raise ApiError(404, "unknown endpoint")
            except ApiError as e:
                return self._err(e.status, e.message)
            except Exception as e:
                return self._err(500, f"{type(e).__name__}: {str(e)[:200]}")

        def _a1111(self, method, ep):
            b = server.backend
            if method == "GET" and ep == "sd-models":
                return self._send(200, [{"title": m["name"], "model_name": m["key"], "hash": None, "sha256": None,
                                         "filename": m["key"], "config": None} for m in b.models()])
            if method == "GET" and ep == "loras":
                return self._send(200, [{"name": x["name"], "alias": x["name"], "path": x["name"],
                                         "metadata": {"base": x["base"]}} for x in b.loras()])
            if method == "GET" and ep == "options":
                return self._send(200, {"sd_model_checkpoint": b.current_model(), "samples_format": "png"})
            if method == "POST" and ep == "options":
                body = self._body()
                if body.get("sd_model_checkpoint"):
                    b.set_default_model(str(body["sd_model_checkpoint"]))
                return self._send(200, {})
            if method == "GET" and ep in ("samplers", "schedulers"):
                return self._send(200, [{"name": "Euler a", "aliases": []}, {"name": "DPM++ 2M Karras", "aliases": []}])
            if method == "GET" and ep in ("upscalers", "sd-vae", "hypernetworks", "embeddings", "prompt-styles",
                                          "face-restorers", "realesrgan-models", "scripts", "extensions"):
                return self._send(200, {"loaded": {}, "skipped": {}} if ep == "embeddings" else [])
            if method == "GET" and ep == "progress":
                cur = server.current
                return self._send(200, {"progress": (cur.progress / 100.0) if cur else 0.0, "eta_relative": 0,
                                        "state": {"job_count": len(server.queue) + (1 if cur else 0)},
                                        "current_image": None, "textinfo": cur.text if cur else ""})
            if method == "POST" and ep == "interrupt":
                if server.current is not None:
                    server.cancel(server.current.id)
                return self._send(200, {})
            if method == "POST" and ep in ("refresh-checkpoints", "refresh-loras"):
                return self._send(200, {})
            if method == "POST" and ep == "txt2img":
                body = self._body()
                params = b.prepare(server.a1111_params(body), source=self.client_address[0], kind="a1111")
                job = server.wait(server.submit(params, self.client_address[0]))
                imgs = [base64.b64encode(png).decode("ascii") for png, _m in job.images]
                info = job.images[0][1] if job.images else {}
                return self._send(200, {"images": imgs, "parameters": body, "info": json.dumps(info, ensure_ascii=False)})
            raise ApiError(404, "unsupported A1111 endpoint: " + ep)

        def _send_file(self, p, name=None):
            size = os.path.getsize(p)
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(size))
            from urllib.parse import quote
            fn = name or os.path.basename(p)
            ascii_fn = fn.encode("ascii", "replace").decode("ascii").replace('"', "").replace("?", "_")
            self.send_header("Content-Disposition",
                             "attachment; filename=\"%s\"; filename*=UTF-8''%s" % (ascii_fn, quote(fn)))
            self.end_headers()
            with open(p, "rb") as f:
                while True:
                    chunk = f.read(1 * MB)
                    if not chunk:
                        break
                    self.wfile.write(chunk)

        def _train_route(self, method, path, qs):
            b = server.backend
            if not hasattr(b, "phone_datasets"):
                raise ApiError(404, "unknown endpoint")
            if method == "GET" and path == "/api/datasets":
                return self._send(200, b.phone_datasets())
            if method == "POST" and path == "/api/datasets/upload":
                n = int(self.headers.get("Content-Length") or 0)
                if n <= 0 or n > API_MAX_UPLOAD:
                    raise ApiError(413, "file too large")
                tmp = b.upload_tmp_path()
                left = n
                with open(tmp, "wb") as f:
                    while left > 0:
                        chunk = self.rfile.read(min(1 * MB, left))
                        if not chunk:
                            break
                        f.write(chunk)
                        left -= len(chunk)
                if left:
                    os.remove(tmp)
                    raise ApiError(400, "upload incomplete")
                q = lambda k: (qs.get(k) or [""])[0]
                return self._send(200, b.phone_dataset_add(tmp, q("slug"), q("name"), q("learn"), q("fname")))
            if method == "GET" and path == "/api/train":
                return self._send(200, b.phone_train_state())
            if method == "GET" and path == "/api/train/sample":
                p = b.phone_train_sample()
                if not p:
                    raise ApiError(404, "no sample yet")
                return self._send_file(p)
            if method == "POST" and path == "/api/train":
                return self._send(200, b.phone_train(self._body()))
            if method == "POST" and path == "/api/train/stop":
                return self._send(200, b.phone_train_stop())
            raise ApiError(404, "unknown endpoint")

        def _upload(self, qs):
            b = server.backend
            if not b.allow_upload():
                raise ApiError(403, "this server does not accept LoRA uploads")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > API_MAX_UPLOAD:
                raise ApiError(413, "LoRA file too large")
            name = safe_folder_name((qs.get("name") or ["lora"])[0], "lora")[:60]
            want = ((qs.get("sha1") or [""])[0] or "").lower()
            tmp = b.upload_tmp_path()
            h = hashlib.sha1()
            left = n
            with open(tmp, "wb") as f:
                while left > 0:
                    chunk = self.rfile.read(min(1 * MB, left))
                    if not chunk:
                        break
                    h.update(chunk)
                    f.write(chunk)
                    left -= len(chunk)
            if left:
                os.remove(tmp)
                raise ApiError(400, "upload incomplete")
            if want and h.hexdigest() != want:
                os.remove(tmp)
                raise ApiError(400, "checksum mismatch")
            return self._send(200, b.store_upload(tmp, name, h.hexdigest()))

        def do_GET(self):
            self._route("GET")

        def do_POST(self):
            self._route("POST")

        def do_DELETE(self):
            self._route("DELETE")

        def do_OPTIONS(self):
            self.send_response(204 if server.phone else 405)
            self._cors()
            self.send_header("Content-Length", "0")
            self.end_headers()

    return Handler


class ImageServerClient:

    def __init__(self, host, key=""):
        self.host = host
        self.base = "http://" + host
        self.key = key or ""
        self._s = None

    def _sess(self):
        if self._s is None:
            import requests
            from requests.adapters import HTTPAdapter
            s = requests.Session()
            s.trust_env = False
            s.mount("http://", HTTPAdapter(pool_connections=1, pool_maxsize=2, max_retries=0))
            if self.key:
                s.headers["Authorization"] = "Bearer " + self.key
            self._s = s
        return self._s

    def close(self):
        if self._s is not None:
            try:
                self._s.close()
            except Exception:
                pass
            self._s = None

    def _req(self, method, path, timeout=15, **kw):
        import requests
        try:
            r = self._sess().request(method, self.base + path, timeout=timeout, **kw)
        except requests.exceptions.RequestException as e:
            raise NetworkError(f"{self.host}: {type(e).__name__}") from e
        if r.status_code == 401:
            raise ApiError(401, "wrong or missing access key")
        if r.status_code >= 400:
            try:
                msg = r.json().get("error") or r.text[:200]
            except Exception:
                msg = r.text[:200]
            raise ApiError(r.status_code, msg)
        return r

    def ping(self, timeout=3):
        try:
            return self._req("GET", "/api/ping", timeout=timeout).json()
        except Exception:
            return None

    def info(self):
        return self._req("GET", "/api/info", timeout=10).json()

    def loras(self):
        return self._req("GET", "/api/loras", timeout=120).json().get("loras", [])

    def upload_lora(self, path, sha1, name, progress_cb=None, abort_event=None):
        size = os.path.getsize(path)

        def gen():
            sent = 0
            with open(path, "rb") as f:
                while True:
                    if abort_event is not None and abort_event.is_set():
                        raise AbortedError("user")
                    chunk = f.read(1 * MB)
                    if not chunk:
                        break
                    sent += len(chunk)
                    if progress_cb:
                        progress_cb(sent, size)
                    yield chunk
        from urllib.parse import quote
        return self._req("POST", f"/api/loras/upload?name={quote(name)}&sha1={sha1}", timeout=(10, 600),
                         data=gen(), headers={"Content-Length": str(size),
                                              "Content-Type": "application/octet-stream"}).json()

    def download_lora(self, sha1, dest, progress_cb=None, abort_event=None):
        r = self._req("GET", f"/api/loras/file?sha1={sha1}", timeout=(10, 600), stream=True)
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        tmp = dest + ".part"
        with r, open(tmp, "wb") as f:
            for chunk in r.iter_content(1 * MB):
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                f.write(chunk)
                got += len(chunk)
                if progress_cb:
                    progress_cb(got, total)
        os.replace(tmp, dest)
        return dest

    def submit(self, params):
        return self._req("POST", "/api/jobs", timeout=30, json=params).json()["id"]

    def submit_op(self, params):
        return self._req("POST", "/api/op", timeout=60, json=params).json()["id"]

    def job(self, jid, since=0, logs=0, files=0):
        return self._req("GET", f"/api/jobs/{jid}?since={since}&logs={logs}&files={files}", timeout=60).json()

    def cancel(self, jid):
        try:
            self._req("DELETE", f"/api/jobs/{jid}", timeout=10)
        except Exception:
            pass

    def download_job_file(self, jid, i, dest, progress_cb=None, abort_event=None):
        r = self._req("GET", f"/api/job/file?id={jid}&i={i}", timeout=(10, 1200), stream=True)
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        tmp = dest + ".part"
        with r, open(tmp, "wb") as f:
            for chunk in r.iter_content(1 * MB):
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                f.write(chunk)
                got += len(chunk)
                if progress_cb:
                    progress_cb(got, total)
        os.replace(tmp, dest)
        return dest

    def run_op(self, kind, params, input_png=None, on_image=None, on_progress=None, on_log=None,
               abort_event=None, poll=0.4):
        import base64
        body = dict(params or {})
        body["_kind"] = kind
        if input_png is not None:
            body["_input_png"] = base64.b64encode(input_png).decode("ascii")
        jid = self.submit_op(body)
        img_cur = log_cur = file_cur = 0
        out = {"result": {}, "images": [], "files": [], "id": jid}
        try:
            while True:
                if abort_event is not None and abort_event.is_set():
                    self.cancel(jid)
                    raise AbortedError("user")
                st = self.job(jid, since=img_cur, logs=log_cur, files=file_cur)
                for ln in st.get("logs") or []:
                    log_cur = max(log_cur, ln["index"] + 1)
                    if on_log:
                        on_log(ln["line"])
                if st.get("progress") is not None and on_progress:
                    on_progress(float(st["progress"]), st.get("text") or "")
                for im in st.get("images") or []:
                    img_cur = max(img_cur, im["index"] + 1)
                    png = base64.b64decode(im["png"])
                    out["images"].append((png, im.get("meta") or {}))
                    if on_image:
                        on_image(png, im.get("meta") or {})
                for fd in st.get("files") or []:
                    file_cur = max(file_cur, fd["index"] + 1)
                    out["files"].append(fd)
                if st.get("result"):
                    out["result"] = st["result"]
                state = st.get("state")
                if state in ("done", "error", "stopped"):
                    if state == "error":
                        raise ApiError(500, st.get("error") or "server job failed")
                    if state == "stopped" and not (out["images"] or out["files"] or out["result"]):
                        raise AbortedError("user")
                    return out
                time.sleep(poll)
        finally:
            pass


def parse_json_loose(text):
    text = (text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    raise ValueError("LLM did not return valid JSON")


def llm_word_limit(model, user_text):
    n = max(1, len((user_text or "").split()))
    if model["prompt_style"] == "tags":
        return min(60, max(20, 6 + 4 * n))
    return min(90, max(25, 10 + 5 * n))


LANG_NAMES = {"tr": "Turkish", "de": "German", "ko": "Korean", "en": "English", "ja": "Japanese", "zh": "Chinese",
              "ru": "Russian", "ar": "Arabic", "fr": "French", "es": "Spanish", "it": "Italian", "pt": "Portuguese"}
_LANG_WORDS = {
    "tr": {"ve", "bir", "ile", "bu", "şu", "için", "gibi", "olsun", "yap", "yapın", "ekle", "kaldır", "değiştir",
           "olan", "çok", "daha", "onun", "ona", "onu", "kişi", "biri", "resim", "fotoğraf", "renk", "rengi", "kadın",
           "adam", "erkek", "kız", "çocuk", "saç", "saçını", "yüz", "elbise", "gömlek", "ağaç", "arka", "plan"},
    "de": {"und", "der", "die", "das", "mit", "ein", "eine", "einen", "ist", "mach", "mache", "auf", "im", "dem",
           "den", "nicht", "frau", "mann", "mädchen", "junge", "bild", "hintergrund"},
    "fr": {"et", "le", "la", "les", "une", "un", "avec", "dans", "sur", "est", "des", "du", "femme", "homme"},
    "es": {"y", "el", "la", "los", "las", "una", "un", "con", "en", "es", "del", "mujer", "hombre", "hazlo"},
    "it": {"e", "il", "lo", "la", "gli", "una", "un", "con", "nel", "della", "donna", "uomo"},
    "pt": {"e", "o", "a", "os", "as", "uma", "um", "com", "em", "do", "da", "mulher", "homem"},
    "en": {"the", "a", "an", "and", "with", "of", "in", "on", "make", "add", "remove", "change", "is", "her", "his",
           "woman", "man", "girl", "boy", "photo", "picture", "background", "wearing", "into", "to"},
}


def detect_lang(text, fallback="en"):
    t = text or ""
    if re.search(r"[\uac00-\ud7a3\u1100-\u11ff]", t):
        return "ko"
    if re.search(r"[\u3040-\u30ff]", t):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", t):
        return "zh"
    if re.search(r"[\u0400-\u04ff]", t):
        return "ru"
    if re.search(r"[\u0600-\u06ff]", t):
        return "ar"
    if re.search(r"[ğışİĞŞ]", t):
        return "tr"
    words = [w.lower() for w in re.findall(r"[^\W\d_]+", _tr_lower(t))]
    if not words:
        return fallback
    score = {k: sum(1 for w in words if w in v) for k, v in _LANG_WORDS.items()}
    if re.search(r"[äöüßÄÖÜ]", t):
        score["de"] = score.get("de", 0) + 2
        score["tr"] = score.get("tr", 0) + (1 if re.search(r"[öüçÖÜÇ]", t) else 0)
    if re.search(r"[çÇ]", t):
        score["tr"] = score.get("tr", 0) + 1
    best = max(score, key=lambda k: score[k])
    if score[best] == 0:
        return "en" if all(ord(c) < 128 for c in t) else fallback
    return best


def translate_request(text, src):
    name = LANG_NAMES.get(src, "the source language")
    code = src if src in LANG_NAMES else "auto"
    return (f"You are a professional {name} ({code}) to English (en) translator. Your goal is to accurately convey "
            f"the meaning and nuances of the original {name} text while adhering to English grammar, vocabulary, and "
            f"cultural sensitivities.\nProduce only the English translation, without any additional explanations or "
            f"commentary. Please translate the following {name} text into English:\n\n\n" + (text or "").strip())


def clean_translation(out, src_text):
    t = (out or "").strip()
    t = re.sub(r"^\s*(?:english|translation)\s*:\s*", "", t, flags=re.I)
    t = t.strip().strip('"').strip("“”").strip()
    if not t or len(t) > max(600, len(src_text or "") * 6):
        return None
    return " ".join(t.split())


def translate_to_english(client, model, text, fallback="en"):
    src = detect_lang(text, fallback)
    if src == "en" or not (text or "").strip():
        return None, src
    out = client.chat_text(model, translate_request(text, src), temperature=0.1, max_tokens=400)
    return clean_translation(out, text), src


_GENDER_TR = re.compile(
    r"\b(?:kadın\w*|kız(?!ıl)\w*|bayan\w*|hanım\w*|anne\w*|abla\w*|teyze\w*|nine\w*|gelin\w*|kraliçe\w*|"
    r"prenses\w*|erkek\w*|adam\w*|oğlan\w*|bay\b|baba\w*|abi\w*|ağabey\w*|amca\w*|dayı\w*|dede\w*|damat\w*|"
    r"kral\b|kralı\w*|prens\b|prensi\w*)\b", re.I)
_GENDER_EN = re.compile(
    r"\b(?:woman|women|girl\w*|lady|ladies|female\w*|she|her|hers|herself|mother|daughter|sister|wife|queen|"
    r"princess|bride|grandma\w*|man|men|boy\w*|male\w*|he|him|his|himself|father|son|brother|husband|king|"
    r"prince|groom|grandpa\w*|guy\w*|gentleman|gentlemen)\b", re.I)
_GENDER_DE = re.compile(
    r"\b(?:frau\w*|mädchen|dame\w*|mutter|tochter|schwester|königin|mann|männer|junge\w*|herr\w*|vater|sohn|"
    r"bruder|könig)\b", re.I)
_GENDER_KO = ("여자", "여성", "소녀", "아가씨", "그녀", "엄마", "어머니", "언니", "누나", "아내", "남자", "남성", "소년",
              "아저씨", "아빠", "아버지", "오빠", "형", "남편")
_GENDER_OUT = [
    (r"\bgentlemen\b|\bladies\b|\bwomen\b|\bmen\b", "people"),
    (r"\bgentleman\b|\blady\b|\bwoman\b|\bman\b|\bguy\b", "person"),
    (r"\bgirls\b|\bboys\b", "children"),
    (r"\bgirl\b|\bboy\b", "child"),
    (r"\bfemale\s+|\bmale\s+", ""),
    (r"\bherself\b|\bhimself\b", "themselves"),
    (r"\bshe\b|\bhe\b", "they"),
    (r"\bhim\b", "them"),
    (r"\bhers\b", "theirs"),
    (r"\bhis\b", "their"),
    (r"\bher\b(?=\s+(?:to|in|on|at|with|from|by|for|and|or|into|onto|up|down|out|off|a|an|the)\b|\s*[.,;:!?)]|\s*$)", "them"),
    (r"\bher\b", "their"),
]
_GENDER_OUT = [(re.compile(rx, re.I), rep) for rx, rep in _GENDER_OUT]


def has_gender_words(text):
    t = text or ""
    if not t.strip():
        return False
    if any(k in t for k in _GENDER_KO):
        return True
    low = _tr_lower(t)
    if _GENDER_TR.search(low):
        return True
    lang = detect_lang(t)
    if lang == "de" and _GENDER_DE.search(t):
        return True
    if lang not in ("tr", "ko") and _GENDER_EN.search(t):
        return True
    return False


def neutralize_gender(text):
    out = text or ""
    if not _GENDER_EN.search(out):
        return out, False

    def keep_case(rep):
        def f(m):
            w = m.group(0)
            if not rep:
                return ""
            return rep[:1].upper() + rep[1:] if w[:1].isupper() else rep
        return f
    before = out
    for rx, rep in _GENDER_OUT:
        out = rx.sub(keep_case(rep), out)
    for a, b in (("is", "are"), ("was", "were"), ("has", "have"), ("does", "do")):
        out = re.sub(r"\b([Tt]hey) " + a + r"\b", r"\1 " + b, out)
    out = re.sub(r"\b(a|A)n? person", lambda m: m.group(1) + " person", out)
    out = re.sub(r"\b(a|A) (?=[aeiouAEIOU])", lambda m: m.group(1) + "n ", out)
    out = re.sub(r"[ \t]{2,}", " ", out).strip()
    return out, out != before


_PERSON_HINT = re.compile(
    r"\b(?:o|onu|onun|ona|ondan|onlar\w*|kendi\w*|kişi\w*|insan\w*|biri\w*|çocu\w*|bebe\w*|saç\w*|yüz\w*|göz\w*|"
    r"dudak\w*|ten\w*|makyaj\w*|gömle\w*|elbise\w*|ceket\w*|tişört\w*|kazak\w*|pantolon\w*|etek\w*|şapka\w*|"
    r"gözlü\w*|ayakkabı\w*|kıyafet\w*|el\w*|kol\w*|bacak\w*|sakal\w*|bıyık\w*|"
    r"person|people|someone|they|them|their|child|kid|baby|hair|face|eyes?|lips|skin|makeup|shirt|dress|jacket|"
    r"sweater|pants|skirt|hat|glasses|shoes|clothes|outfit|hands?|arms?|legs?|beard|"
    r"jemand|person|kind|haare?|gesicht|augen|haut|hemd|kleid|jacke|hose|hut|brille)\b", re.I)
_PERSON_KO = ("그 ", "그의", "사람", "아이", "머리", "얼굴", "눈", "피부", "화장", "셔츠", "옷", "모자", "안경", "손")


def mentions_person(text):
    t = text or ""
    return bool(_PERSON_HINT.search(_tr_lower(t))) or any(k in t for k in _PERSON_KO)


def area_llm(app, area):
    f = getattr(app, "llm_for", None)
    v = f(area) if callable(f) else None
    return v if isinstance(v, str) and v else app.v_llm.get()


def area_translator(app, area):
    f = getattr(app, "translator_for", None)
    v = f(area) if callable(f) else ""
    return v if isinstance(v, str) else ""


def area_row(app, parent, area, **kw):
    f = getattr(app, "area_llm_row", None)
    row = f(parent, area, **kw) if callable(f) else None
    return row if row is not None and hasattr(row, "pack") and hasattr(row, "combos") else None


GENDER_RULE = ("Gender: many languages (Turkish, Korean, Finnish, Persian, Hungarian...) have no he/she and no "
               "gendered nouns, so 'o', 'onun', 'kişi', 'biri' can be anyone. Write man, woman, boy, girl, he, she, "
               "his or her ONLY when the text clearly says so (kadın, kız, erkek, adam, woman, man...) or the image "
               "description says so. Otherwise write 'person', 'people', 'child', 'they' and 'their'.")


def build_llm_request(model, user_text, extra_text, auto_fields):
    limit = llm_word_limit(model, user_text)
    n_words = max(1, len((user_text or "").split()))
    if model["prompt_style"] == "tags":
        style_rule = ("Write it as comma-separated tags and short phrases, main subject first. "
                      f"At most {limit} words.")
    else:
        style_rule = f"Write it as one or two plain English sentences, main subject first. At most {limit} words."
    if model["neg"]:
        neg_rule = ("an English comma-separated list of things to avoid: general defects (blurry, low quality, "
                    "deformed, watermark, text) plus everything the user wants to avoid. Maximum 25 words.")
    else:
        neg_rule = ("an empty string, because this model ignores negative prompts. If the user wants to avoid "
                    "something important, express it positively inside the positive prompt instead.")
    lines = [
        "You turn a short image description into an English prompt for an image model.",
        "The description can be in any language. Return ONLY a JSON object.",
        "Field \"positive\": the English prompt. " + style_rule,
        "RULE 1 - Be faithful: translate exactly what the user wrote. Keep every subject, count, color, clothing, "
        "age, gender, nationality, ethnicity and place with the same meaning. Never swap a word for a different one.",
        "RULE 2 - Invent nothing: do not add people, objects, places, nationality, ethnicity, actions, story, mood, "
        "clothing, colors or background details that the user did not mention. Do not assume any country or "
        "culture the user did not name.",
        f"RULE 3 - Short in, short out: the user wrote {n_words} word(s). Besides the translation you may only "
        "add a few general quality words (for example: photo, natural light, sharp focus, highly detailed).",
        "RULE 4 - " + GENDER_RULE,
        "If a person is in the image you may add 'detailed face'.",
        "Field \"negative\": " + neg_rule,
        "If the user gave extra instructions, follow them.",
    ]
    props = {"positive": {"type": "string"}, "negative": {"type": "string"}}
    required = ["positive", "negative"]
    if "aspect" in auto_fields:
        props["aspect"] = {"type": "string", "enum": list(ASPECTS.keys())}
        required.append("aspect")
        lines.append("Field \"aspect\": best aspect ratio for this image (landscapes and wide scenes 16:9 or 21:9, "
                     "single subjects 1:1 or 4:3 or 3:2).")
    if "orientation" in auto_fields:
        props["orientation"] = {"type": "string", "enum": ["landscape", "portrait"]}
        required.append("orientation")
        lines.append("Field \"orientation\": \"portrait\" for standing people, phone wallpapers, tall subjects; "
                     "otherwise \"landscape\".")
    if "creativity" in auto_fields:
        props["creativity"] = {"type": "integer", "minimum": 1, "maximum": 10}
        required.append("creativity")
        lines.append("Field \"creativity\": 1-10. Low (2-4) when the user gave precise details, high (6-8) when the "
                     "request is short, abstract or artistic.")
    schema = {"type": "object", "properties": props, "required": required}
    user = "Image description:\n" + user_text.strip()
    must = requested_demonyms(user_text)
    if must:
        user += "\n\nThe description says: " + ", ".join(must) + ". Use exactly this word in the prompt."
    if extra_text.strip():
        user += "\n\nExtra instructions / things to avoid:\n" + extra_text.strip()
    return "\n".join(lines), user, schema


def llm_too_long(model, user_text, positive):
    return len((positive or "").split()) > int(llm_word_limit(model, user_text) * 1.3)


def build_llm_cleanup(model, user_text, positive):
    limit = llm_word_limit(model, user_text)
    system = "\n".join([
        "You clean up an English image prompt so that it matches the user's description exactly.",
        "Return ONLY a JSON object with the field \"positive\".",
        "Delete every detail the description does not mention: places, buildings, objects, clothing, colors, "
        "actions, poses, mood, time of day, era, culture, nationality, ethnicity.",
        "Keep the English translation of everything the description says, with the same meaning.",
        "You may keep a few general quality words (photo, natural light, sharp focus, highly detailed).",
        f"At most {limit} words. Do not add anything new.",
    ])
    user = "Description:\n" + (user_text or "").strip() + "\n\nPrompt to clean:\n" + (positive or "").strip()
    must = requested_demonyms(user_text)
    if must:
        user += "\n\nThe description says: " + ", ".join(must) + ". Keep exactly this word."
    schema = {"type": "object", "properties": {"positive": {"type": "string"}}, "required": ["positive"]}
    return system, user, schema


def llm_make_prompt(client, llm_name, model, user_text, extra_text, auto_fields, park_cb=None, status_cb=None,
                    source_text=None):
    status = status_cb or (lambda *a, **k: None)
    if getattr(client, "is_local", False) and park_cb:
        park_cb()
    system, user, schema = build_llm_request(model, user_text, extra_text, auto_fields)
    status()
    raw = client.chat_json(llm_name, system, user, schema, temperature=0.2, max_tokens=600)
    res = sanitize_llm_result(raw, auto_fields)
    if not res["positive"]:
        raise ValueError("empty prompt")
    cleaned_from = None
    if llm_too_long(model, user_text, res["positive"]):
        try:
            s2, u2, sc2 = build_llm_cleanup(model, user_text, res["positive"])
            status()
            raw2 = client.chat_json(llm_name, s2, u2, sc2, temperature=0.1, max_tokens=400)
            cleaned = str(raw2.get("positive", "")).strip() if isinstance(raw2, dict) else ""
            if cleaned and len(cleaned.split()) < len(res["positive"].split()):
                cleaned_from = (len(res["positive"].split()), len(cleaned.split()))
                res["positive"] = cleaned
        except AbortedError:
            raise
        except Exception:
            pass
    res, notes = check_llm_prompt(model, user_text, extra_text, res)
    src = source_text if source_text is not None else user_text
    if not has_gender_words(src) and not has_gender_words(extra_text):
        fixed, changed = neutralize_gender(res["positive"])
        if changed:
            res["positive"] = fixed
            notes.append(("gender", {}))
    return res, notes, cleaned_from


def sanitize_llm_result(d, auto_fields):
    out = {"positive": str(d.get("positive", "")).strip(), "negative": str(d.get("negative", "")).strip()}
    if "aspect" in auto_fields:
        a = str(d.get("aspect", "1:1"))
        out["aspect"] = a if a in ASPECTS else "1:1"
    if "orientation" in auto_fields:
        o = str(d.get("orientation", "landscape"))
        out["orientation"] = o if o in ("landscape", "portrait") else "landscape"
    if "creativity" in auto_fields:
        try:
            out["creativity"] = min(10, max(1, int(d.get("creativity", 5))))
        except Exception:
            out["creativity"] = 5
    return out


_DEMONYMS = [
    ("Asian", r"asyal[ıi]\w*|asians?|asiat\w*", ["아시아", "동양"],
     r"(?:(?:east|south|southeast|south-east|central|west)[ -])?asians?"),
    ("Turkish", r"türk(ler\w*|ün|e|ü|ten|le|isch\w*|in(nen)?|en)?|turks?|turkish", ["터키", "튀르키예"],
     r"turks?|turkish"),
    ("Japanese", r"japon(lar\w*|un|a|u|dan)?|japanese|japan(isch\w*|erin(nen)?|er|ern)", ["일본"], r"japanese"),
    ("Korean", r"koreli\w*|koreans?|korean(isch\w*|erin(nen)?|er|ern)", ["한국"], r"koreans?"),
    ("Chinese", r"çinli\w*|chinese|chines(isch\w*|in(nen)?|en?)", ["중국"], r"chinese"),
    ("Indian", r"hintli\w*|indians?|ind(isch\w*|erin(nen)?|er|ern)", ["인도"], r"indians?"),
    ("African", r"afrikal[ıi]\w*|africans?|afrikan(isch\w*|erin(nen)?|er|ern)", ["아프리카"], r"africans?"),
    ("European", r"avrupal[ıi]\w*|europeans?|europä(isch\w*|erin(nen)?|er|ern)", ["유럽"], r"europeans?"),
    ("Arab", r"arap(lar\w*)?|arabs?|arabian|arab(erin(nen)?|er|ern)", ["아랍"], r"arabs?|arabian"),
    ("Middle Eastern", r"ortadoğulu\w*|nahöstlich\w*", ["중동"], r"middle[ -]eastern"),
    ("Latin American", r"latin(ler\w*|li\w*)|latin[ao]s?|hispanics?|lateinamerikan\w*", ["라틴"],
     r"latin[ao]s?|latinx|hispanics?|latin[ -]american"),
    ("Russian", r"rus(lar\w*|un|a)?|russians?|russ(isch\w*|in(nen)?|en?)", ["러시아"], r"russians?"),
    ("American", r"amerikal[ıi]\w*|americans?|amerikan(isch\w*|erin(nen)?|er|ern)", ["미국"], r"americans?"),
    ("British", r"ingiliz(ler\w*)?|british|englishwom[ae]n|englishm[ae]n|brit(isch\w*|in(nen)?|en?)", ["영국"],
     r"british|brits?"),
    ("German", r"alman(lar\w*)?|germans?|deutsch(e|er|en)?", ["독일"], r"germans?"),
    ("French", r"fransız(lar\w*)?|french|französ(isch\w*|in(nen)?|en?)", ["프랑스"], r"french"),
    ("Italian", r"italyan(lar\w*)?|italians?|italien(isch\w*|erin(nen)?|er|ern)", ["이탈리아"], r"italians?"),
    ("Spanish", r"ispanyol(lar\w*)?|spanish|spaniards?|spani(sch\w*|erin(nen)?|er|ern)", ["스페인"], r"spanish|spaniards?"),
    ("Greek", r"yunanl[ıi]\w*|greeks?|griech(isch\w*|in(nen)?|en?)", ["그리스"], r"greeks?"),
    ("Mexican", r"meksikal[ıi]\w*|mexicans?|mexikan\w*", ["멕시코"], r"mexicans?"),
    ("Brazilian", r"brezilyal[ıi]\w*|brazilians?|brasilian\w*", ["브라질"], r"brazilians?"),
    ("Iranian", r"iranl[ıi]\w*|iranians?|persians?|iran(isch\w*|erin(nen)?|er|ern)", ["이란"],
     r"iranians?|persians?"),
    ("Egyptian", r"mısırl[ıi]\w*|egyptians?|ägypt(isch\w*|erin(nen)?|er|ern)", ["이집트"], r"egyptians?"),
    ("Kurdish", r"kürt(ler\w*)?|kurds?|kurdish|kurd(isch\w*|in(nen)?|en?)", ["쿠르드"], r"kurds?|kurdish"),
    ("Scandinavian", r"iskandinav\w*|scandinavians?|nordic|skandinav\w*", ["북유럽"], r"scandinavians?|nordic"),
    ("Thai", r"taylandl[ıi]\w*|thai|thailänd\w*", ["태국"], r"thai"),
    ("Vietnamese", r"vietnaml[ıi]\w*|vietnamese|vietnames\w*", ["베트남"], r"vietnamese"),
    ("Filipino", r"filipinli\w*|filipin[oa]s?|philippin\w*", ["필리핀"], r"filipin[oa]s?"),
    ("Indonesian", r"endonezyal[ıi]\w*|indonesians?|indonesisch\w*", ["인도네시아"], r"indonesians?"),
    ("Caucasian", r"caucasians?", [], r"caucasians?"),
]
_KO_PEOPLE = ("인", " 여", " 남", "계", " 사람", " 소녀", " 소년", " 아이", " 할머니", " 할아버지")
_PERSON_NOUNS = (r"wom[ae]n|m[ae]n|girls?|boys?|lad(?:y|ies)|persons?|people|child(?:ren)?|kids?|guys?|couples?|"
                 r"famil(?:y|ies)|teen(?:ager)?s?|models?|warriors?|soldiers?|students?|"
                 r"grand(?:mother|father|ma|pa)s?|mothers?|fathers?|brides?|grooms?|females?|males?|characters?|"
                 r"faces?|portraits?|businesswom[ae]n|businessm[ae]n|princess(?:es)?|princes?|queens?|kings?|"
                 r"elders?|bab(?:y|ies)|toddlers?|actors?|actress(?:es)?|singers?|dancers?|athletes?|workers?|"
                 r"doctors?|nurses?|chefs?|farmers?|teachers?|monks?|nuns?|samurai|geishas?|ninjas?")
_DEM_ANY = "|".join("(?:%s)" % out for _n, _i, _k, out in _DEMONYMS)
_DEM_OUT = [(name, re.compile(r"\b(?:" + out + r")\b", re.I)) for name, _i, _k, out in _DEMONYMS]
_DEM_IN = [(name, re.compile(r"(?:" + inp + r")", re.I), ko) for name, inp, ko, _o in _DEMONYMS]
_DEM_PEOPLE = re.compile(
    r"\b(?P<d>" + _DEM_ANY + r")"
    r"(?P<mid>(?:[ \-]+(?!(?:and|or|with|in|of|on|at|by|from)\b)(?!(?:" + _DEM_ANY + r")\b)[a-z']+){0,3}?)"
    r"[ \-]+(?P<n>" + _PERSON_NOUNS + r")\b", re.I)
_PERSON_RE = re.compile(r"\b(?:" + _PERSON_NOUNS + r")\b", re.I)


def _tr_lower(text):
    return text.replace("I", "ı").replace("İ", "i").lower()


def requested_demonyms(text):
    text = text or ""
    low = text.lower()
    words = [(m.start(), m.group(0)) for m in re.finditer(r"[^\W\d_]+", text)]
    found = []
    for name, rx, ko in _DEM_IN:
        pos = [i for i, w in words if rx.fullmatch(w.lower()) or rx.fullmatch(_tr_lower(w))]
        for k in ko:
            for suf in _KO_PEOPLE:
                i = low.find(k + suf)
                if i >= 0:
                    pos.append(i)
        if name == "Middle Eastern":
            m = re.search(r"\bmiddle[ -]east(ern)?\b", low)
            if m:
                pos.append(m.start())
        if pos:
            found.append((min(pos), name))
    return [n for _i, n in sorted(found)]


def _demonym_of(word):
    for name, rx in _DEM_OUT:
        if rx.fullmatch((word or "").strip()):
            return name
    return None


def _needs_an(word):
    w = (word or "").lower()
    if w.startswith(("eu", "uni", "use", "usu", "uto", "one")):
        return False
    if w.startswith(("hour", "honest", "honor", "heir")):
        return True
    return w[:1] in ("a", "e", "i", "o", "u")


def _fix_article(before, next_word):
    m = re.search(r"\b([Aa])n? $", before)
    if not m or not next_word:
        return before
    return before[:m.start()] + m.group(1) + ("n " if _needs_an(next_word) else " ")


def _trim_words(text, limit, tags):
    parts = [p.strip() for p in (text.split(",") if tags else re.split(r"(?<=[.!?])\s+", text)) if p.strip()]
    out, n = [], 0
    for p in parts:
        w = len(p.split())
        if out and n + w > limit:
            break
        out.append(p)
        n += w
    return (", " if tags else " ").join(out)


def check_llm_prompt(model, user_text, extra_text, res):
    pos = str(res.get("positive", "")).strip()
    notes = []
    if not pos:
        return res, notes
    tags = model.get("prompt_style") == "tags"
    limit = llm_word_limit(model, user_text)
    n0 = len(pos.split())
    if n0 > int(limit * 1.3):
        short = _trim_words(pos, limit, tags)
        if short and len(short.split()) < n0:
            notes.append(("trimmed", {"n": n0, "m": len(short.split()), "w": len((user_text or "").split())}))
            pos = short
    want = requested_demonyms(user_text)
    allowed = set(want) | set(requested_demonyms(extra_text))
    present = {name for name, rx in _DEM_OUT if rx.search(pos)}
    missing = [w for w in want if w not in present]
    edits = []
    for m in _DEM_PEOPLE.finditer(pos):
        bad = m.group("d")
        name = _demonym_of(bad)
        if name is None or name in allowed:
            continue
        if missing:
            good = missing.pop(0)
            edits.append((m.start("d"), m.end("d"), good))
            notes.append(("swap", {"bad": bad, "good": good}))
        else:
            end = m.end("d")
            while end < len(pos) and pos[end] in " -":
                end += 1
            edits.append((m.start("d"), end, ""))
            notes.append(("removed", {"bad": bad}))
    for start, end, new in reversed(edits):
        after = pos[end:]
        nxt = new or (after.split()[0] if after.split() else "")
        pos = _fix_article(pos[:start], nxt) + new + after
    for good in missing:
        target = None
        for cand in _PERSON_RE.finditer(pos):
            prev = pos[:cand.start()].rstrip(" -").split()
            if not prev or _demonym_of(prev[-1]) is None:
                target = cand
                break
        if target is None:
            continue
        pos = _fix_article(pos[:target.start()], good) + good + " " + pos[target.start():]
        notes.append(("added", {"good": good}))
    res = dict(res)
    res["positive"] = re.sub(r"[ \t]{2,}", " ", pos).strip()
    return res, notes


def _patch_flux3_upsampler():
    try:
        import diffusers.modular_pipelines.flux3.prompt_upsampler as pu
    except Exception:
        return
    if getattr(pu, "_ails_patched", False):
        return
    orig = getattr(pu, "upsample_prompt", None)
    if orig is None:
        return

    def _req(args, kw):
        if isinstance(kw.get("request"), str):
            return kw["request"]
        if isinstance(kw.get("prompt"), str):
            return kw["prompt"]
        for x in args:
            if isinstance(x, str):
                return x
        return ""

    def safe_upsample(*args, **kw):
        mdl = kw.get("prompt_upsampler", args[0] if len(args) > 0 else None)
        proc = kw.get("prompt_upsampler_processor", args[1] if len(args) > 1 else None)
        if mdl is None or proc is None:
            return _req(args, kw)
        try:
            return orig(*args, **kw)
        except Exception:
            return _req(args, kw)
    pu.upsample_prompt = safe_upsample
    pu._ails_patched = True


class TextOnlyQwenProcessor:

    def __init__(self, tokenizer, chat_template=None):
        self.tokenizer = tokenizer
        self.chat_template = chat_template

    def apply_chat_template(self, conversation, **kw):
        if self.chat_template and "chat_template" not in kw:
            kw["chat_template"] = self.chat_template
        return self.tokenizer.apply_chat_template(conversation, **kw)


def _text_only_processor(folder, subfolder):
    from transformers import AutoTokenizer
    sub = os.path.join(folder, subfolder) if subfolder else folder
    tok = AutoTokenizer.from_pretrained(sub, local_files_only=True)
    ct = None
    p = os.path.join(sub, "chat_template.json")
    if os.path.isfile(p):
        with open(p, encoding="utf-8") as f:
            ct = json.load(f).get("chat_template")
    return TextOnlyQwenProcessor(tok, ct)


def modular_component_dirs(folder):
    try:
        with open(os.path.join(folder, "modular_model_index.json"), encoding="utf-8") as f:
            idx = json.load(f)
    except Exception:
        return {}
    out = {}
    for name, val in idx.items():
        if name.startswith("_") or "upsampl" in name or not isinstance(val, list) or len(val) < 3:
            continue
        spec = val[2] if isinstance(val[2], dict) else {}
        out[name] = spec.get("subfolder") or ""
    return out


def flux3_flow_map(folder):
    sub = modular_component_dirs(folder).get("transformer") or "transformer"
    try:
        with open(os.path.join(folder, sub, "config.json"), encoding="utf-8") as f:
            cfg = json.load(f) or {}
    except Exception:
        return None
    if not str(cfg.get("_class_name") or "").startswith("Flux3Transformer"):
        return None
    return bool(cfg.get("flow_map", False))


def load_modular_pipeline(model):
    import diffusers
    folder = model["file"]
    if "Flux3" in str(model.get("class_name") or ""):
        names = ("Flux3DistilledModularPipeline", "Flux3DistilledAutoBlocks") if model.get("distilled") \
            else ("Flux3ModularPipeline", "Flux3AutoBlocks")
        cls, bcls = getattr(diffusers, names[0], None), getattr(diffusers, names[1], None)
        if cls is not None and bcls is not None:
            mcd, cd = cls._load_pipeline_config(folder, local_files_only=True)
            return cls(blocks=bcls(), pretrained_model_name_or_path=folder, modular_config_dict=mcd, config_dict=cd)
    from diffusers import ModularPipeline
    return ModularPipeline.from_pretrained(folder, local_files_only=True)


def modular_load_size_gb(folder):
    subs = {s for s in modular_component_dirs(folder).values() if s}
    total = 0
    for s in subs:
        p = os.path.join(folder, s)
        if os.path.isdir(p):
            total += folder_size_bytes(p)
    return round(total / GB, 2)


def load_modular_components(pipe, folder, dtype):
    torch = import_torch()
    comps = modular_component_dirs(folder)
    names = [n for n in pipe.pretrained_component_names if n in comps]
    procs = [n for n in names if n == "tokenizer" or "processor" in n]
    models = [n for n in names if n not in procs]
    if models:
        pipe.load_components(names=models, pretrained_model_name_or_path=folder, local_files_only=True,
                             dtype={"vae": torch.float32, "default": dtype})
    for n in procs:
        try:
            pipe.load_components(names=[n], pretrained_model_name_or_path=folder, local_files_only=True)
        except Exception:
            pass
        if getattr(pipe, n, None) is None:
            pipe.update_components(**{n: _text_only_processor(folder, comps.get(n, ""))})
    missing = [n for n in names if getattr(pipe, n, None) is None]
    if missing:
        raise RuntimeError("model klasöründen yüklenemeyen bileşen(ler): " + ", ".join(missing)
                           + f" — {folder} içinde ilgili alt klasörleri kontrol edin")


def offload_modular(pipe, profile, dev, on_gpu):
    torch = import_torch()
    if not on_gpu:
        pipe.to("cpu")
        return
    if profile == "full":
        pipe.to(dev)
        return
    from diffusers.hooks import apply_group_offloading
    per_group = {"low": 1, "balanced": 2}.get(profile, 4)
    stream = torch.device(dev).type == "cuda"
    for name in ("transformer", "text_encoder", "vae"):
        comp = getattr(pipe, name, None)
        if not isinstance(comp, torch.nn.Module):
            continue
        kw = dict(onload_device=dev, offload_device="cpu")
        if name == "transformer":
            kw.update(offload_type="block_level", num_blocks_per_group=per_group)
        else:
            kw.update(offload_type="leaf_level")
        if stream:
            try:
                apply_group_offloading(comp, use_stream=True, low_cpu_mem_usage=True, **kw)
                continue
            except Exception:
                try:
                    from diffusers.hooks.hooks import HookRegistry
                    HookRegistry.check_if_exists_or_initialize(comp).remove_hook("group_offloading", recurse=True)
                except Exception:
                    pass
        apply_group_offloading(comp, **kw)
    vae = getattr(pipe, "vae", None)
    if vae is not None and hasattr(vae, "enable_tiling"):
        vae.enable_tiling()


def strip_prompt_upsampler(pipe):
    _patch_flux3_upsampler()

    def _strip(container):
        sb = getattr(container, "sub_blocks", None)
        if sb is None:
            return False
        try:
            keys = list(sb.keys())
        except Exception:
            return False
        for k in keys:
            if "upsampl" in str(k).lower():
                try:
                    sb.pop(k)
                    return True
                except Exception:
                    pass
        for k in keys:
            try:
                if _strip(sb[k]):
                    return True
            except Exception:
                pass
        return False
    for attr in ("blocks", "_blocks"):
        try:
            b = getattr(pipe, attr, None)
            if b is not None:
                _strip(b)
        except Exception:
            pass


class ImageEngine:

    def __init__(self):
        self.pipe = None
        self.key = None
        self.profile = None
        self.ram_tight = False
        self.device = "cpu"
        self.parked = False
        self.sampler = "default"
        self._orig_sched = None
        self._variant = None
        self._inpaint_variant = None
        self._loras = {}
        self.lora_report = []
        self.lock = threading.RLock()

    def unload(self):
        with self.lock:
            self.pipe = None
            self._variant = None
            self._inpaint_variant = None
            self._orig_sched = None
            self._loras = {}
            self.sampler = "default"
            self.key = None
            self.profile = None
            self.parked = False
            free_gpu_memory()

    def park(self):
        with self.lock:
            if self.pipe is not None and self.profile == "full" and not self.parked:
                self.pipe.to("cpu")
                self.parked = True
                free_gpu_memory()

    def unpark(self):
        with self.lock:
            if self.pipe is not None and self.parked:
                self.pipe.to(self.device)
                self.parked = False

    def load(self, model, path, profile, hw):
        with self.lock:
            if self.pipe is not None and self.key == model["key"] and self.profile == profile:
                self.unpark()
                return False
            self.unload()

            disk_gb = (model.get("size_gb") or (folder_size_bytes(path) / GB)) if model.get("modular") \
                else folder_size_bytes(path) / GB
            need = model_ram_need_gb(model, profile, disk_gb)
            ok, usable, tight = ram_can_load(need, hw.ram_total_gb)
            if not ok:
                raise MemoryGuardError((need, usable))
            self.ram_tight = tight

            torch = import_torch()
            try:
                import diffusers
                from diffusers import DiffusionPipeline
                try:
                    diffusers.utils.logging.disable_progress_bar()
                except Exception:
                    pass
                try:
                    import transformers
                    transformers.utils.logging.disable_progress_bar()
                except Exception:
                    pass
            except (KeyboardInterrupt, SystemExit):
                raise
            except BaseException as e:
                raise EngineBrokenError(f"diffusers: {type(e).__name__}: {str(e)[:200]}") from e

            ver = getattr(diffusers, "__version__", "?")
            if model.get("modular"):
                mcls = str(model.get("class_name") or "")
                mp = getattr(diffusers, "modular_pipelines", None)
                if not hasattr(diffusers, "ModularPipeline") or (
                        mcls and not hasattr(diffusers, mcls) and not hasattr(mp, mcls)):
                    raise EngineBrokenError(f"diffusers {ver} lacks {mcls or 'ModularPipeline'} — FLUX.3 needs a newer "
                                            f"diffusers")
            else:
                check_dir = model["file"] if model.get("diffusers_dir") else (None if model.get("custom") else path)
                if check_dir:
                    try:
                        with open(os.path.join(check_dir, "model_index.json"), encoding="utf-8") as f:
                            cls_name = json.load(f).get("_class_name", "")
                    except Exception:
                        cls_name = ""
                    if cls_name and not hasattr(diffusers, cls_name):
                        raise EngineBrokenError(f"diffusers {ver} lacks {cls_name}")

            on_gpu = profile != "cpu" and gpu_ready(hw)
            if model["dtype"] == "fp16":
                dtype = torch.float16 if on_gpu else torch.float32
            else:
                dtype = torch.bfloat16
            if on_gpu and hw.backend=="mps" and dtype==torch.bfloat16 and int(platform.mac_ver()[0].split(".")[0] or 0)<14:
                dtype=torch.float32
            kwargs = dict(torch_dtype=dtype)
            kwargs.update(model.get("load_kwargs", {}))
            variant = model.get("variant")
            dev = hw.device if on_gpu else "cpu"
            if model.get("modular"):
                pipe = load_modular_pipeline(model)
                strip_prompt_upsampler(pipe)
                load_modular_components(pipe, model["file"], dtype)
            elif model.get("custom") and not model.get("diffusers_dir"):
                pipe = load_custom_pipeline(model, kwargs)
            else:
                folder = model["file"] if model.get("diffusers_dir") else path
                try:
                    pipe = DiffusionPipeline.from_pretrained(folder, variant=variant, **kwargs) if variant \
                        else DiffusionPipeline.from_pretrained(folder, **kwargs)
                except (ValueError, OSError) as e:
                    if variant and "variant" in str(e).lower():
                        pipe = DiffusionPipeline.from_pretrained(folder, **kwargs)
                    else:
                        raise

            if model.get("modular"):
                offload_modular(pipe, "full" if dev=="mps" else profile, dev, on_gpu)
            elif on_gpu and (profile=="full" or hw.backend=="mps"):
                pipe.to(dev)
            elif profile in ("normal", "balanced") and on_gpu:
                pipe.enable_model_cpu_offload(device=dev)
            elif profile == "low" and on_gpu:
                pipe.enable_sequential_cpu_offload(device=dev)
            else:
                pipe.to("cpu")

            vae = getattr(pipe, "vae", None)
            if vae is not None:
                if hasattr(vae, "enable_slicing"):
                    vae.enable_slicing()
                if profile in ("balanced", "low", "cpu") and hasattr(vae, "enable_tiling"):
                    vae.enable_tiling()
            if profile in ("balanced", "low") and hasattr(pipe, "unet"):
                try:
                    pipe.enable_attention_slicing()
                except Exception:
                    pass
            try:
                pipe.set_progress_bar_config(disable=True)
            except Exception:
                pass

            self.pipe, self.key, self.profile, self.device, self.parked = pipe, model["key"], profile, dev, False
            self._orig_sched = getattr(pipe, "scheduler", None)
            self.sampler = "default"
            self._variant = None
            self._inpaint_variant = None
            self._loras = {}
            return True

    def _present_adapters(self):
        got = self.pipe.get_list_adapters() or {}
        return {n for names in got.values() for n in (names or [])}

    def _unload_all_loras(self):
        err = None
        try:
            self.pipe.unload_lora_weights()
        except Exception as e:
            err = f"unload_lora_weights: {type(e).__name__}: {str(e)[:160]}"
        self._loras = {}
        return err

    def set_loras(self, specs, keep_loaded=False):
        import hashlib
        with self.lock:
            if self.pipe is None:
                raise EngineNotLoaded("pipeline not loaded")
            self.lora_report = []
            want = {}
            for key, path, weight in specs:
                name = "l" + hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()[:12]
                want[name] = (path, float(weight), key)
            if not want:
                if self._loras:
                    if keep_loaded:
                        try:
                            self.pipe.set_adapters(list(self._loras), adapter_weights=[0.0] * len(self._loras))
                            return [], []
                        except Exception:
                            pass
                    self.pipe.unload_lora_weights()
                    self._loras = {}
                return [], []
            errors = []
            try:
                present = self._present_adapters()
            except Exception as e:
                errors.append(("LoRA", f"get_list_adapters: {type(e).__name__}: {str(e)[:160]}"))
                present = set()
            for n in [n for n in self._loras if n not in present]:
                self._loras.pop(n, None)
            stale = [] if keep_loaded else [n for n in self._loras if n not in want]
            if stale:
                try:
                    self.pipe.delete_adapters(stale)
                    for n in stale:
                        self._loras.pop(n, None)
                except Exception as e:
                    errors.append((os.path.basename(self._loras.get(stale[0], "LoRA")),
                                   f"delete_adapters: {type(e).__name__}: {str(e)[:160]}"))
                    err = self._unload_all_loras()
                    if err:
                        errors.append(("LoRA", err))
            for n, (path, _w, key) in want.items():
                if n in self._loras:
                    continue
                try:
                    self.pipe.load_lora_weights(os.path.dirname(path), weight_name=os.path.basename(path), adapter_name=n)
                except Exception as e:
                    errors.append((key, f"{type(e).__name__}: {str(e)[:180]}"))
                    continue
                try:
                    ok = n in self._present_adapters()
                except Exception as e:
                    errors.append((key, f"get_list_adapters: {type(e).__name__}: {str(e)[:160]}"))
                    ok = False
                if ok:
                    self._loras[n] = path
                else:
                    errors.append((key, "no matching layers in this model (LoRA made for another model or an "
                                        "unsupported LoRA type)"))
            names = [n for n in want if n in self._loras]
            if names:
                try:
                    self.pipe.set_adapters(names, adapter_weights=[want[n][1] for n in names])
                except Exception as e:
                    err = self._unload_all_loras()
                    errors += [(want[n][2], f"{type(e).__name__}: {str(e)[:180]}") for n in names]
                    if err:
                        errors.append(("LoRA", err))
                    names = []
            elif self._loras:
                err = self._unload_all_loras()
                if err:
                    errors.append(("LoRA", err))
            for n in names:
                path, w, key = want[n]
                st = lora_adapter_stats(self.pipe, n, weight=w)
                st.update(key=key, weight=w, total=lora_file_pairs(path))
                self.lora_report.append(st)
                fh = lora_file_health(path)
                nan_bad = bool(fh["bad"]) if fh else bool(st["bad"])
                all_zero = (fh["maxb"] == 0.0) if fh else (st["maxb"] == 0.0 and st["meta"] == 0 and st["layers"] > 0)
                if not st["layers"]:
                    errors.append((key, f"0/{st['total'] or '?'} layers bound — the LoRA has no effect on this model"))
                elif nan_bad:
                    errors.append((key, "layers contain NaN/Inf — the training diverged; this LoRA would break the image"))
                elif all_zero:
                    errors.append((key, "all LoRA weights are zero — it cannot change the image (training did not "
                                        "update it)"))
                elif not st["scale_ok"] or not st["active"]:
                    errors.append((key, f"strength {w:.2f} was not applied to every layer"))
            return [(want[n][2], want[n][1]) for n in names], errors

    def apply_sampler(self, model, name):
        with self.lock:
            if self.pipe is None or not model.get("samplers") or self._orig_sched is None:
                return "default"
            if name not in SAMPLERS or name == "auto":
                name = "dpmpp_2m_karras"
            if name == self.sampler:
                return name
            import diffusers
            cfg = self._orig_sched.config
            try:
                if name == "default":
                    sch = self._orig_sched
                elif name == "dpmpp_2m_karras":
                    sch = diffusers.DPMSolverMultistepScheduler.from_config(
                        cfg, use_karras_sigmas=True, algorithm_type="dpmsolver++", solver_order=2,
                        euler_at_final=(model_family(model) == "sdxl"))
                elif name == "euler_a":
                    sch = diffusers.EulerAncestralDiscreteScheduler.from_config(cfg)
                elif name == "euler":
                    sch = diffusers.EulerDiscreteScheduler.from_config(cfg)
                else:
                    sch = diffusers.UniPCMultistepScheduler.from_config(cfg)
            except Exception:
                sch, name = self._orig_sched, "default"
            self.pipe.scheduler = sch
            for v in (self._variant, self._inpaint_variant):
                if v is not None:
                    v.scheduler = sch
            self.sampler = name
            return name

    def generate(self, model, prompt, negative, width, height, steps, cfg, seed, step_cb, abort_event,
                 sampler="auto",reference=None):
        torch = import_torch()
        with self.lock:
            pipe = self.pipe
            if pipe is None:
                raise EngineNotLoaded("pipeline not loaded")
            if model.get("modular"):
                return self._generate_modular(pipe, model, prompt, width, height, steps, cfg, seed, step_cb,
                                              abort_event=abort_event, negative=negative)
            self.apply_sampler(model, sampler)
            self._tiling_for(width, height)
            kwargs = dict(prompt=prompt, width=width, height=height, num_inference_steps=steps,
                          guidance_scale=cfg, generator=torch.Generator(device="cpu").manual_seed(int(seed)),
                          num_images_per_prompt=1, callback_on_step_end=self._make_cb(steps, step_cb, abort_event))
            if model["neg"] and negative:
                kwargs["negative_prompt"] = negative
            kwargs.update(model.get("call_kwargs") or {})
            if reference is not None:
                if model_family(model)!="flux2_klein_4b":
                    raise ValueError("Karakter için FLUX.2 Klein 4B seçin.")
                kwargs["image"]=reference
            with torch.no_grad():
                out = pipe(**kwargs)
            return out.images[0]

    def _generate_modular(self, pipe, model, prompt, width, height, steps, cfg, seed, step_cb, image=None,
                          abort_event=None, negative=""):
        torch = import_torch()
        g = getattr(pipe, "guider", None)
        if g is not None and cfg is not None and not model.get("distilled"):
            try:
                if abs(float(getattr(g, "guidance_scale", cfg)) - float(cfg)) > 1e-6:
                    pipe.update_components(guider=g.new(guidance_scale=float(cfg)))
                    g = pipe.guider
            except Exception:
                pass
        try:
            per_step = max(1, int(g.num_conditions)) if g is not None else 1
        except Exception:
            per_step = 1
        calls = [0]

        def _pre(_mod, _args, _kwargs):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            calls[0] += 1
            if step_cb and calls[0] % per_step == 0:
                step_cb(min(int(steps), calls[0] // per_step), int(steps))

        tr = getattr(pipe, "transformer", None)
        hook = tr.register_forward_pre_hook(_pre, with_kwargs=True) if tr is not None else None
        gen = torch.Generator(device="cpu").manual_seed(int(seed))
        base = dict(prompt=prompt, num_inference_steps=int(steps), generator=gen, output="images")
        if negative and model.get("neg") and g is not None:
            base["negative_prompt"] = negative
        if image is not None:
            base["image"] = image
        attempts = [dict(base, height=int(height), width=int(width)), dict(base)]
        out, last = None, None
        try:
            with torch.no_grad():
                for kw in attempts:
                    try:
                        out = pipe(**kw)
                        last = None
                        break
                    except TypeError as e:
                        last = e
        finally:
            if hook is not None:
                hook.remove()
        if last is not None:
            raise last
        if step_cb and calls[0] // per_step < int(steps):
            step_cb(steps, steps)
        if isinstance(out, (list, tuple)):
            return out[0]
        if hasattr(out, "images"):
            return out.images[0]
        return out

    def _tiling_for(self, width, height):
        if self.profile in ("balanced", "low", "cpu") or width * height > 1024 * 1024 * 1.3:
            vae = getattr(self.pipe, "vae", None)
            if vae is not None and hasattr(vae, "enable_tiling"):
                vae.enable_tiling()

    @staticmethod
    def _make_cb(steps, step_cb, abort_event):
        def _cb(p, step, timestep, kw):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            if step_cb:
                total = getattr(p, "_num_timesteps", None) or steps
                step_cb(min(step + 1, total), total)
            return kw
        return _cb

    def supports_refine(self, model):
        if model.get("modular"):
            return True
        try:
            import diffusers
        except BaseException:
            return False
        return bool(model.get("img2img")) and hasattr(diffusers, model["img2img"])

    def _img2img(self, model):
        if self._variant is not None:
            return self._variant
        self._variant = self._build_variant(model.get("img2img") or "")
        return self._variant

    def _inpaint(self, model):
        name = inpaint_class(model)
        if not name:
            return None
        if name == model.get("img2img"):
            return self._img2img(model)
        if self._inpaint_variant is not None and type(self._inpaint_variant).__name__ == name:
            return self._inpaint_variant
        self._inpaint_variant = self._build_variant(name)
        return self._inpaint_variant

    def _build_variant(self, name):
        import inspect
        import diffusers
        cls = getattr(diffusers, name or "", None)
        if cls is None:
            raise RuntimeError("img2img pipeline not available in this diffusers version")
        params = inspect.signature(cls.__init__).parameters
        kw = {k: v for k, v in self.pipe.components.items() if k in params}
        cfg = dict(getattr(self.pipe, "config", {}) or {})
        for k in params:
            if k != "self" and k not in kw and k in cfg and not isinstance(cfg[k], (list, tuple, dict)):
                kw[k] = cfg[k]
        if "requires_safety_checker" in params:
            kw["requires_safety_checker"] = False
        v = cls(**kw)
        try:
            v.set_progress_bar_config(disable=True)
        except Exception:
            pass
        return v

    def refine(self, model, image, prompt, negative, strength, steps, cfg, seed, step_cb, abort_event):
        import inspect
        torch = import_torch()
        from PIL import Image
        with self.lock:
            if self.pipe is None:
                raise EngineNotLoaded("pipeline not loaded")
            if model.get("modular"):
                w, h = image.size
                res = self._generate_modular(self.pipe, model, prompt, w, h, steps, cfg, seed,
                                             step_cb=step_cb, image=[image.convert("RGB")],
                                             abort_event=abort_event, negative=negative)
                if res.size != (w, h):
                    res = res.resize((w, h), Image.LANCZOS)
                return res
            pipe = self._img2img(model)
            w, h = image.size
            self._tiling_for(w, h)
            params = inspect.signature(pipe.__call__).parameters
            kwargs = dict(prompt=prompt, image=image.convert("RGB"), strength=float(strength),
                          num_inference_steps=int(steps), guidance_scale=cfg,
                          generator=torch.Generator(device="cpu").manual_seed(int(seed)),
                          num_images_per_prompt=1, callback_on_step_end=self._make_cb(steps, step_cb, abort_event))
            if "width" in params and "height" in params:
                kwargs.update(width=w, height=h)
            if "mask_image" in params:
                kwargs["mask_image"] = Image.new("L", (w, h), 255)
            if model["neg"] and negative and "negative_prompt" in params:
                kwargs["negative_prompt"] = negative
            kwargs.update({k: v for k, v in (model.get("call_kwargs") or {}).items() if k in params})
            try:
                with torch.no_grad():
                    out = pipe(**kwargs)
            finally:
                if self.profile in ("normal", "balanced") and hasattr(self.pipe, "maybe_free_model_hooks"):
                    try:
                        self.pipe.maybe_free_model_hooks()
                    except Exception:
                        pass
            res = out.images[0]
            if res.size != (w, h):
                res = res.resize((w, h), Image.LANCZOS)
            return res


_ESRGAN_NET = {"net": None, "device": None}


def _build_rrdbnet(scale=2, num_feat=64, num_block=23, num_grow_ch=32):
    torch = import_torch()
    from torch import nn
    import torch.nn.functional as F

    class RDB(nn.Module):
        def __init__(self, nf, gc):
            super().__init__()
            self.conv1 = nn.Conv2d(nf, gc, 3, 1, 1)
            self.conv2 = nn.Conv2d(nf + gc, gc, 3, 1, 1)
            self.conv3 = nn.Conv2d(nf + 2 * gc, gc, 3, 1, 1)
            self.conv4 = nn.Conv2d(nf + 3 * gc, gc, 3, 1, 1)
            self.conv5 = nn.Conv2d(nf + 4 * gc, nf, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            x1 = self.lrelu(self.conv1(x))
            x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
            x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
            x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
            x5 = self.conv5(torch.cat((x, x1, x2, x3, x4), 1))
            return x5 * 0.2 + x

    class RRDB(nn.Module):
        def __init__(self, nf, gc):
            super().__init__()
            self.rdb1 = RDB(nf, gc)
            self.rdb2 = RDB(nf, gc)
            self.rdb3 = RDB(nf, gc)

        def forward(self, x):
            return self.rdb3(self.rdb2(self.rdb1(x))) * 0.2 + x

    class RRDBNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.scale = scale
            in_ch = 3 * (4 if scale == 2 else (16 if scale == 1 else 1))
            self.conv_first = nn.Conv2d(in_ch, num_feat, 3, 1, 1)
            self.body = nn.Sequential(*[RRDB(num_feat, num_grow_ch) for _ in range(num_block)])
            self.conv_body = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_up1 = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_up2 = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_hr = nn.Conv2d(num_feat, num_feat, 3, 1, 1)
            self.conv_last = nn.Conv2d(num_feat, 3, 3, 1, 1)
            self.lrelu = nn.LeakyReLU(0.2, inplace=True)

        def forward(self, x):
            if self.scale == 2:
                feat = F.pixel_unshuffle(x, 2)
            elif self.scale == 1:
                feat = F.pixel_unshuffle(x, 4)
            else:
                feat = x
            feat = self.conv_first(feat)
            feat = feat + self.conv_body(self.body(feat))
            feat = self.lrelu(self.conv_up1(F.interpolate(feat, scale_factor=2, mode="nearest")))
            feat = self.lrelu(self.conv_up2(F.interpolate(feat, scale_factor=2, mode="nearest")))
            return self.conv_last(self.lrelu(self.conv_hr(feat)))

    return RRDBNet()


def load_upscaler(weights_path, device):
    torch = import_torch()
    if _ESRGAN_NET["net"] is not None and _ESRGAN_NET["device"] == device:
        return _ESRGAN_NET["net"]
    net = _build_rrdbnet(scale=2)
    sd = torch.load(weights_path, map_location="cpu", weights_only=True)
    if isinstance(sd, dict):
        sd = sd.get("params_ema") or sd.get("params") or sd
    net.load_state_dict(sd, strict=True)
    net.eval()
    use_half = device.startswith("cuda")
    net = net.to(device, dtype=torch.float16 if use_half else torch.float32)
    _ESRGAN_NET.update(net=net, device=device)
    return net


def unload_upscaler():
    _ESRGAN_NET.update(net=None, device=None)
    free_gpu_memory()


def upscale_2x(img, net, device, tile=256, pad=16, progress_cb=None, abort_event=None):
    import numpy as np
    torch = import_torch()
    import torch.nn.functional as F
    from PIL import Image

    arr = np.array(img if img.mode == "RGB" else img.convert("RGB"), dtype=np.float32)
    arr /= 255.0
    x = torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)
    h0, w0 = x.shape[2], x.shape[3]
    ph, pw = h0 % 2, w0 % 2
    if ph or pw:
        x = F.pad(x, (0, pw, 0, ph), mode="replicate")
    h, w = x.shape[2], x.shape[3]
    out = np.empty((h0 * 2, w0 * 2, 3), dtype=np.uint8)
    dtype = next(net.parameters()).dtype
    tiles = [(ty, tx) for ty in range(0, h, tile) for tx in range(0, w, tile)]
    with torch.inference_mode():
        for n, (y0, x0) in enumerate(tiles):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            y1, x1 = min(y0 + tile, h), min(x0 + tile, w)
            py0, px0 = max(y0 - pad, 0), max(x0 - pad, 0)
            py1, px1 = min(y1 + pad, h), min(x1 + pad, w)
            t = x[:, :, py0:py1, px0:px1].to(device, dtype=dtype)
            o = net(t)
            oy, ox = (y0 - py0) * 2, (x0 - px0) * 2
            ey, ex = min(y1, h0) * 2, min(x1, w0) * 2
            patch = o[0, :, oy:oy + ey - y0 * 2, ox:ox + ex - x0 * 2].float()
            pixels = patch.clamp_(0, 1).mul_(255).round_().to(torch.uint8)
            out[y0 * 2:ey, x0 * 2:ex] = pixels.permute(1, 2, 0).contiguous().cpu().numpy()
            del t, o, patch, pixels
            if progress_cb:
                progress_cb(n + 1, len(tiles))
    return Image.fromarray(out)


DETECTOR_PIP = ["opencv-python-headless==4.14.0.94"]
DETECTOR_PIP_FALLBACK = ["opencv-python-headless==4.10.0.84"]
_ZOO = ("https://media.githubusercontent.com/media/opencv/opencv_zoo/"
        "48b10fa505aeb51fbd127fc60a5c660040e823b7/models/")
DETECTOR_FILES = [
    {"key": "face", "file": "face_detection_yunet_2023mar.onnx", "license": "MIT", "size": 232589,
     "url": _ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
     "sha256": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"},
    {"key": "hand", "file": "palm_detection_mediapipe_2023feb.onnx", "license": "Apache-2.0", "size": 3905734,
     "url": _ZOO + "palm_detection_mediapipe/palm_detection_mediapipe_2023feb.onnx",
     "sha256": "78ff51c38496b7fc8b8ebdb6cc8c1abb02fa6c38427c6848254cdaba57fcce7c"},
    {"key": "anime", "file": "lbpcascade_animeface.xml", "license": "MIT", "size": 246945,
     "url": ("https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/"
             "4433ab1ae1166ea75acfe99eb0f18709dac329a0/lbpcascade_animeface.xml"),
     "sha256": "9376d30ac38db6bda2a68b88b3b76bbd7e6aa33af47f7f5c76bc88ca75f1ce30"},
]
DETAILER = {"key": "detailer", "name": "Face & Hand Fixer (OpenCV + YuNet + MediaPipe Palm)",
            "short": "Face & Hand Fixer", "size": "~50 MB", "size_gb": 0.2,
            "license": "Apache-2.0 / MIT", "desc": "desc_detailer"}

ANATOMY_NEGATIVE = ("worst quality, low quality, lowres, blurry, jpeg artifacts, bad anatomy, bad proportions, "
                    "deformed, disfigured, poorly drawn face, ugly face, asymmetric eyes, cross-eyed, "
                    "bad hands, poorly drawn hands, mutated hands, extra fingers, missing fingers, fused fingers, "
                    "too many fingers, extra limbs, extra arms, missing arms, long neck, watermark, text, signature")


def merge_prompt_lists(first, second):
    items, seen = [], set()
    for part in ((first or "") + "," + (second or "")).split(","):
        s = part.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            items.append(s)
    return ", ".join(items)


def detector_dir(models_root):
    return os.path.join(models_root, "detect")


def detector_files_ok(models_root):
    d = detector_dir(models_root)
    for f in DETECTOR_FILES:
        p = os.path.join(d, f["file"])
        if not os.path.exists(p) or os.path.getsize(p) != f["size"]:
            return False
    return True


def cv2_installed(paths):
    return os.path.exists(os.path.join(paths.site_packages(), "cv2", "__init__.py"))


def is_detailer_installed(paths):
    return cv2_installed(paths) and detector_files_ok(paths.models)


_CV2_VERIFY = ("import json\ntry:\n    import cv2\n    print('AILS_CV2 ' + json.dumps({'ok': hasattr(cv2, 'FaceDetectorYN') "
               "and hasattr(cv2, 'dnn'), 'ver': cv2.__version__}))\n"
               "except BaseException as e:\n    print('AILS_CV2 ' + json.dumps({'ok': False, 'err': (type(e).__name__ "
               "+ ': ' + str(e))[:300]}))\n")


def verify_cv2(paths, timeout=300):
    try:
        r = subprocess.run([paths.venv_python, "-c", _CV2_VERIFY], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=sub_env(paths), **no_window_kwargs())
    except Exception as e:
        return {"ok": False, "err": str(e)}
    for line in (r.stdout or "").splitlines()[::-1]:
        if line.startswith("AILS_CV2 "):
            try:
                return json.loads(line[9:])
            except Exception:
                break
    return {"ok": False, "err": ((r.stderr or "") + (r.stdout or "")).strip()[-300:]}


CV2_SIZE = "~40 MB"


def install_cv2(paths, log_cb, msg, progress_cb=None, abort_event=None):
    if cv2_installed(paths) and verify_cv2(paths).get("ok"):
        return True
    check_space(paths.root, 0.5)
    log_cb(msg("log_det_pip"))
    args = ["--no-deps", "--only-binary=:all:"]
    status, out = run_pip(paths, args + DETECTOR_PIP, log_cb, abort_event, progress_cb)
    raise_for_pip(status, paths, 0.5, out)
    v = verify_cv2(paths)
    if not v.get("ok"):
        log_cb("   OpenCV: " + str(v.get("err", ""))[:200])
        status, out = run_pip(paths, args + ["--force-reinstall"] + DETECTOR_PIP_FALLBACK, log_cb, abort_event,
                              progress_cb)
        raise_for_pip(status, paths, 0.5, out)
        v = verify_cv2(paths)
        if not v.get("ok"):
            raise RuntimeError("OpenCV: " + str(v.get("err", "import failed")))
    log_cb(msg("log_det_cv2", ver=v.get("ver", "?")))
    importlib.invalidate_caches()
    return True


def install_detector(paths, log_cb, msg, progress_cb=None, abort_event=None):
    check_space(paths.root, 0.5)
    try:
        install_cv2(paths, log_cb, msg, progress_cb, abort_event)
        d = detector_dir(paths.models)
        for f in DETECTOR_FILES:
            dest = os.path.join(d, f["file"])
            if os.path.exists(dest) and os.path.getsize(dest) == f["size"]:
                continue
            log_cb(msg("log_det_file", name=f["file"], lic=f["license"]))
            download_file(f["url"], dest, progress_cb, abort_event, need_gb=0.05, sha256=f["sha256"])
        copy_license_files(d, DETECTOR_LICENSE)
    finally:
        clean_dir(paths.tmp)
    importlib.invalidate_caches()
    with _DETECTOR_LOCK:
        _DETECTOR.update(obj=None, dir=None)
    return True


def remove_detector(paths):
    with _DETECTOR_LOCK:
        _DETECTOR.update(obj=None, dir=None)
    delete_path(detector_dir(paths.models))


def _palm_anchors():
    import numpy as np
    pts = []
    for stride, per_cell in ((8, 2), (16, 6)):
        n = 192 // stride
        for y in range(n):
            for x in range(n):
                pts.extend([((x + 0.5) / n, (y + 0.5) / n)] * per_cell)
    return np.array(pts, dtype=np.float32)


def _overlap(a, b):
    ix = max(0.0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    small = min(a[2] * a[3], b[2] * b[3])
    return (ix * iy) / small if small > 0 else 0.0


def _suppress(dets, thr):
    out = []
    for d in sorted(dets, key=lambda d: -d[4]):
        if all(_overlap(d, o) < thr for o in out):
            out.append(d)
    return out


class FaceHandDetector:

    def __init__(self, det_dir):
        import cv2
        import numpy as np
        self.cv2, self.np = cv2, np
        f = {x["key"]: os.path.join(det_dir, x["file"]) for x in DETECTOR_FILES}
        self.yunet = cv2.FaceDetectorYN.create(f["face"], "", (320, 320), 0.5, 0.3, 200)
        self.palm = cv2.dnn.readNet(f["hand"])
        cas = cv2.CascadeClassifier(f["anime"]) if hasattr(cv2, "CascadeClassifier") else None
        self.anime = None if (cas is None or cas.empty()) else cas
        self.anchors = _palm_anchors()
        self.face_lock = threading.Lock()
        self.hand_lock = threading.Lock()

    def faces(self, rgb, score=0.5):
        cv2 = self.cv2
        h, w = rgb.shape[:2]
        dets = []
        target = min(1600, max(640, max(h, w)))
        for side in (target, 960 if target < 960 else 640):
            s = side / max(h, w)
            iw, ih = max(1, round(w * s)), max(1, round(h * s))
            small = rgb if (iw, ih) == (w, h) else cv2.resize(
                rgb, (iw, ih), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)
            img = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
            sx, sy = w / iw, h / ih
            if side == target and self.anime is not None:
                gray = cv2.equalizeHist(cv2.cvtColor(small, cv2.COLOR_RGB2GRAY))
            if iw % 32 or ih % 32:
                img = cv2.copyMakeBorder(img, 0, -ih % 32, 0, -iw % 32, cv2.BORDER_REPLICATE)
            with self.face_lock:
                self.yunet.setScoreThreshold(float(score))
                self.yunet.setInputSize((img.shape[1], img.shape[0]))
                _ok, res = self.yunet.detect(img)
            if res is not None:
                for r in res:
                    x, y, bw, bh = map(float, r[:4])
                    if bw > 0 and bh > 0 and 0 <= x + bw / 2 < iw and 0 <= y + bh / 2 < ih:
                        dets.append((x * sx, y * sy, bw * sx, bh * sy, float(r[-1]), "face"))
            if dets:
                break
        if self.anime is not None:
            gh, gw = gray.shape
            mn = max(24, int(min(gh, gw) * 0.05))
            with self.face_lock:
                found = self.anime.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(mn, mn))
            for x, y, bw, bh in found:
                dets.append((float(x) * w / gw, float(y) * h / gh, float(bw) * w / gw, float(bh) * h / gh, 0.45, "face"))
        return _suppress(dets, 0.4)

    def _palm_pass(self, rgb, score):
        cv2, np = self.cv2, self.np
        th, tw = rgb.shape[:2]
        ratio = 192.0 / max(th, tw)
        nw, nh = max(1, int(tw * ratio)), max(1, int(th * ratio))
        img = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA)
        left, top = (192 - nw) // 2, (192 - nh) // 2
        img = cv2.copyMakeBorder(img, top, 192 - nh - top, left, 192 - nw - left, cv2.BORDER_CONSTANT, value=(0, 0, 0))
        blob = (img.astype(np.float32) / 255.0)[np.newaxis]
        with self.hand_lock:
            self.palm.setInput(blob)
            outs = self.palm.forward(self.palm.getUnconnectedOutLayersNames())
        reg = next(o for o in outs if o.shape[-1] == 18)[0]
        raw = next(o for o in outs if o.shape[-1] == 1)[0, :, 0].astype(np.float64)
        sc = 1.0 / (1.0 + np.exp(-np.clip(raw, -60, 60)))
        scale = np.array([tw / nw, th / nh], dtype=np.float32) * 192
        bias = np.array([left, top], dtype=np.float32) * (scale / 192)
        dets = []
        for i in np.where(sc >= score)[0]:
            d = reg[i]
            c = (d[0:2] / 192.0 + self.anchors[i]) * scale - bias
            wh = d[2:4] / 192.0 * scale
            if not (0 <= c[0] < tw and 0 <= c[1] < th and wh.min() > 0 and np.isfinite(d).all()):
                continue
            kps = (d[4:18].reshape(7, 2) / 192.0 + self.anchors[i]) * scale - bias
            dets.append((float(c[0] - wh[0] / 2), float(c[1] - wh[1] / 2), float(wh[0]), float(wh[1]),
                         float(sc[i]), kps))
        return _suppress(dets, 0.3)

    def hands(self, rgb, score=0.5):
        np = self.np
        h, w = rgb.shape[:2]
        tiles = [(0, 0, w, h)]
        if min(h, w) >= 320:
            tw, th = int(w * 0.6), int(h * 0.6)
            for x0, y0 in ((0, 0), (w - tw, 0), (0, h - th), (w - tw, h - th), ((w - tw) // 2, (h - th) // 2)):
                tiles.append((x0, y0, tw, th))
        palms = []
        for x0, y0, tw, th in tiles:
            for d in self._palm_pass(rgb[y0:y0 + th, x0:x0 + tw], score):
                palms.append((d[0] + x0, d[1] + y0, d[2], d[3], d[4], d[5] + np.array([x0, y0], dtype=np.float32)))
        out = []
        for x, y, bw, bh, s, kps in _suppress(palms, 0.4):
            size = max(bw, bh)
            v = kps[2] - kps[0]
            n = float(np.hypot(v[0], v[1])) or 1.0
            cx = x + bw / 2 + v[0] / n * size * 0.5
            cy = y + bh / 2 + v[1] / n * size * 0.5
            side = size * 2.3
            out.append((cx - side / 2, cy - side / 2, side, side, s, "hand"))
        return _suppress(out, 0.5)


_DETECTOR = {"obj": None, "dir": None}
_DETECTOR_LOCK = threading.Lock()


def get_detector(models_root):
    d = detector_dir(models_root)
    with _DETECTOR_LOCK:
        if _DETECTOR["obj"] is None or _DETECTOR["dir"] != d:
            _DETECTOR.update(obj=FaceHandDetector(d), dir=d)
        return _DETECTOR["obj"]


REFINE_KINDS = {
    "face": {"pad": 0.38, "denoise": 0.42, "dmin": 0.20, "dmax": 0.70, "score": 0.5, "prefix": "Y",
             "pos": "sharp detailed face, natural skin texture, detailed eyes",
             "neg": "deformed face, ugly face, asymmetric eyes, blurry face, plastic skin"},
    "hand": {"pad": 0.55, "denoise": 0.50, "dmin": 0.30, "dmax": 0.70, "score": 0.33, "prefix": "E",
             "pos": "detailed natural human hand with five fingers, realistic skin texture, natural anatomy",
             "neg": "bad hands, extra fingers, missing fingers, fused fingers, mutated hands, deformed hand"},
}
FACE_SKIP_FRAC = 0.35
FACE_SKIP_PX = 256
FACE_LORA_WORDS = ("face", "character", "karakter", "yüz", "yuz", "person", "portrait", "subject", "kişi")


INPAINT_CLASSES = {"sd15": "StableDiffusionInpaintPipeline", "sdxl": "StableDiffusionXLInpaintPipeline",
                   "flux1_schnell": "FluxInpaintPipeline", "flux2_klein_4b": "Flux2KleinInpaintPipeline",
                   "zimage_turbo": "ZImageInpaintPipeline"}


def inpaint_class(model):
    if model.get("modular"):
        return ""
    i2i = model.get("img2img") or ""
    if "Inpaint" in i2i:
        return i2i
    return INPAINT_CLASSES.get(model_family(model), "")


def refine_px(model):
    return 768 if model_family(model) == "sdxl" else 512


def find_regions(models_root, img, kind, score=None, min_px=0):
    import numpy as np
    det = get_detector(models_root)
    rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    thr = REFINE_KINDS[kind]["score"] if score is None else float(score)
    raw = det.faces(rgb, thr) if kind == "face" else det.hands(rgb, thr)
    W, H = img.size
    out = []
    for d in raw:
        x0, y0 = max(0.0, d[0]), max(0.0, d[1])
        x1, y1 = min(float(W), d[0] + d[2]), min(float(H), d[1] + d[3])
        if x1 - x0 < max(8, min_px) or y1 - y0 < max(8, min_px):
            continue
        out.append({"box": (int(x0), int(y0), int(round(x1 - x0)), int(round(y1 - y0))), "score": float(d[4])})
    if kind=="hand" and len(out)>=3:
        central=[r for r in out if .18*H<r["box"][1]+r["box"][3]/2<.8*H and r["score"]>=max(.52,thr)]
        if len(central)>=2:
            for r in out:
                x,y,w,h=r["box"]
                if y+h>=.96*H and y>.78*H and .22*W<x+w/2<.78*W:
                    r["false_positive_risk"]=True
    return label_regions(out, kind)


def label_regions(regions, kind):
    pre = REFINE_KINDS[kind]["prefix"]
    regions = sorted(regions, key=lambda r: (r["box"][0] + r["box"][2] / 2.0, r["box"][1]))
    for i, r in enumerate(regions):
        r["id"] = pre + str(i + 1)
        r["kind"] = kind
    return regions


def boxes_close(a, b, gap=0.35):
    g = gap * max(min(a[2], a[3]), min(b[2], b[3]))
    return not (a[0] + a[2] + g < b[0] or b[0] + b[2] + g < a[0] or a[1] + a[3] + g < b[1] or b[1] + b[3] + g < a[1])


def merge_near_regions(regions, kind, gap=0.35):
    boxes = [list(r["box"]) for r in regions]
    scores = [r.get("score", 1.0) for r in regions]
    changed = True
    while changed:
        changed = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                if boxes_close(boxes[i], boxes[j], gap):
                    a, b = boxes[i], boxes[j]
                    x0, y0 = min(a[0], b[0]), min(a[1], b[1])
                    x1, y1 = max(a[0] + a[2], b[0] + b[2]), max(a[1] + a[3], b[1] + b[3])
                    boxes[i] = [x0, y0, x1 - x0, y1 - y0]
                    scores[i] = max(scores[i], scores[j])
                    del boxes[j], scores[j]
                    changed = True
                    break
            if changed:
                break
    return label_regions([{"box": tuple(b), "score": s} for b, s in zip(boxes, scores)], kind)


def square_crop(box, pad, W, H):
    x, y, w, h = box
    side = int(round(max(w, h) * (1.0 + 2.0 * pad)))
    side = min(max(16, side), W, H)
    cx, cy = x + w / 2.0, y + h / 2.0
    x0 = int(round(min(max(0.0, cx - side / 2.0), W - side)))
    y0 = int(round(min(max(0.0, cy - side / 2.0), H - side)))
    return x0, y0, side, side


def refine_mask(size, box_in_crop, kind):
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size
    bx, by, bw, bh = box_in_crop
    grow = 0.28 if kind == "face" else 0.35
    gx, gy = bw * grow, bh * grow
    x0, y0 = max(0.0, bx - gx), max(0.0, by - gy)
    x1, y1 = min(float(w), bx + bw + gx), min(float(h), by + bh + gy)
    m = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(m)
    if kind == "hand":
        draw.rounded_rectangle((x0, y0, x1, y1), radius=int(min(x1 - x0, y1 - y0) * 0.22), fill=255)
    else:
        draw.ellipse((x0, y0, x1, y1), fill=255)
    feather = max(3.0, 0.12 * max(x1 - x0, y1 - y0))
    return m.filter(ImageFilter.GaussianBlur(feather))


def refine_prompt(kind, extra=""):
    extra = ", ".join(x.strip() for x in str(extra or "").split(",") if x.strip())
    base = REFINE_KINDS[kind]["pos"]
    if kind == "face":
        return (extra + ", " + base) if extra else base
    return (base + ", " + extra) if extra else base


def refine_region(engine, model, img, box, kind, extra="", denoise=None, seed=None, step_cb=None, abort_event=None):
    from PIL import Image
    import random as _r
    spec = REFINE_KINDS[kind]
    st = float(spec["denoise"] if denoise is None else denoise)
    st = min(spec["dmax"], max(spec["dmin"], st))
    W, H = img.size
    cx, cy, cw, ch = square_crop(box, spec["pad"], W, H)
    px = refine_px(model)
    crop = img.crop((cx, cy, cx + cw, cy + ch)).convert("RGB")
    work = crop.resize((px, px), Image.LANCZOS)
    steps = refine_steps(model, model["steps"].get("balanced", 20), st)
    cfg = creativity_to_cfg(5, model) if model.get("cfg") else float(model.get("fixed_cfg") or 1.0)
    neg = spec["neg"] if model.get("neg") else ""
    sd = _r.randrange(1, 2 ** 31 - 1) if seed is None else int(seed)
    res = engine.refine(model, work, refine_prompt(kind, extra), neg, st, steps, cfg, sd, step_cb, abort_event)
    res = res.convert("RGB").resize((cw, ch), Image.LANCZOS)
    mask = refine_mask((cw, ch), (box[0] - cx, box[1] - cy, box[2], box[3]), kind)
    if abort_event is not None and abort_event.is_set():
        raise AbortedError("user")
    out = img.copy() if img.mode == "RGB" else img.convert("RGB")
    out.paste(res, (cx, cy), mask)
    return out, sd


def change_fraction(a, b, mask=None, box=None, thr=24, side=256):
    import numpy as np
    from PIL import Image
    if box is not None:
        x, y, w, h = [int(v) for v in box]
        a, b = a.crop((x, y, x + w, y + h)), b.crop((x, y, x + w, y + h))
        mask = mask.crop((x, y, x + w, y + h)) if mask is not None else None
    if b.size != a.size:
        b = b.resize(a.size, Image.BILINEAR)
    s = min(1.0, side / float(max(1, max(a.size))))
    size = (max(8, int(a.width * s)), max(8, int(a.height * s)))
    A = np.asarray(a.convert("RGB").resize(size, Image.BILINEAR)).astype(np.int16)
    B = np.asarray(b.convert("RGB").resize(size, Image.BILINEAR)).astype(np.int16)
    diff = np.abs(A - B).max(axis=2) > thr
    if mask is not None:
        M = np.asarray(mask.convert("L").resize(size, Image.BILINEAR)) > 127
        return float(diff[M].mean()) if M.any() else 0.0
    return float(diff.mean())


def is_face_lora(item):
    if not item or item.get("kind") == "card":
        return False
    if str(item.get("learn") or "") in ("face", "subject"):
        return True
    raw = " ".join(str(item.get(k) or "") for k in ("type", "tag", "learn", "views")).lower()
    return any(w in raw for w in FACE_LORA_WORDS)


def face_too_big(box, W, H):
    side = max(box[2], box[3])
    short = min(W, H)
    return side > FACE_SKIP_FRAC * short or side > FACE_SKIP_PX * max(1.0, short / 512.0)


def quick_face_refine(engine, model, img, models_root, specs, denoise=None, seed=None, step_cb=None,
                      abort_event=None):
    regs = [r for r in find_regions(models_root, img, "face") if r["score"] >= REFINE_KINDS["face"]["score"]]
    if not regs:
        return img, {"face": 0, "reason": "none"}
    big = max(regs, key=lambda r: r["box"][2] * r["box"][3])
    if face_too_big(big["box"], img.width, img.height):
        return img, {"face": 0, "reason": "big", "px": max(big["box"][2], big["box"][3])}
    trig = ", ".join(x for x in (lora_trigger_text(sp[3]) for sp in specs if len(sp) > 3 and is_face_lora(sp[3])) if x)
    out, _sd = refine_region(engine, model, img, big["box"], "face", trig, denoise, seed, step_cb, abort_event)
    free_gpu_memory()
    return out, {"face": 1, "reason": "done", "id": big["id"]}


def split_loras(specs):
    face = [sp for sp in specs if len(sp) > 3 and is_face_lora(sp[3])]
    other = [sp for sp in specs if not (len(sp) > 3 and is_face_lora(sp[3]))]
    return face, other


def region_lora_specs(main_specs, kind, row_spec=None):
    _face, other = split_loras(main_specs)
    out = [tuple(sp[:3]) for sp in other]
    if row_spec is not None:
        out = [sp for sp in out if sp[1] != row_spec[1]] + [tuple(row_spec[:3])]
    return out


def refine_regions(engine, model, img, rows, kind, main_specs, denoise=None, seed=None, progress_cb=None,
                   step_cb=None, abort_event=None):
    out = img
    seeds = {}
    todo = [r for r in rows if r.get("on")]
    bound = None
    try:
        for k, r in enumerate(todo):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            if progress_cb:
                progress_cb(k, len(todo), r["id"])
            wanted = region_lora_specs(main_specs, kind, r.get("lora"))
            if wanted != bound:
                bound = None
                _, errors = engine.set_loras(wanted, keep_loaded=True)
                if errors:
                    raise RuntimeError(f"{r['id']} · LoRA · {errors[0][1]}")
                bound = wanted
            sd = None if seed is None else (int(seed) + k) % (2 ** 31 - 1)
            out, seeds[r["id"]] = refine_region(engine, model, out, r["box"], kind, r.get("prompt") or "", denoise,
                                                sd, step_cb, abort_event)
            if k + 1 < len(todo) and getattr(engine, "ram_tight", False):
                free_gpu_memory()
    finally:
        try:
            original = [tuple(sp[:3]) for sp in main_specs]
            if bound != original:
                engine.set_loras(original, keep_loaded=True)
        except Exception:
            pass
        free_gpu_memory()
    if progress_cb:
        progress_cb(len(todo), len(todo), "")
    return out, seeds


def run_hires(engine, model, img, prompt, negative, steps, cfg, seed, step_cb, abort_event, scale=1.5):
    from PIL import Image
    size = hires_size(img.width, img.height, model, scale)
    if size is None:
        return img, None
    up = img.convert("RGB").resize(size, Image.LANCZOS)
    st = float(model.get("hires_strength", 0.45))
    out = engine.refine(model, up, prompt, negative, st, refine_steps(model, steps, st), cfg, seed, step_cb, abort_event)
    return out, size


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
DATASET_FILE = "dataset.json"
WEB_MAX_PER_BATCH = 500
WEB_MAX_MB = 25
WEB_MIN_DELAY = 1.0
APP_UA = "AILocalImageStudio (+https://github.com/etemcankvrc/AI-Local-Image-Studio; one request per second)"


def _nectar_cfg():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    try:
        with open(os.path.join(base, "com.kua8.nectar", "agent.json"), encoding="utf-8") as f:
            d = json.load(f)
        return int(d["port"]), str(d["token"])
    except Exception:
        return None


def nectar_notify(state, name="AI Local Image Studio", project="", detail="", enabled=True, timeout=0.8):
    if not enabled:
        return
    cfg = _nectar_cfg()
    if not cfg:
        return
    port, token = cfg
    body = json.dumps({"state": state, "name": name[:40], "project": str(project)[:40],
                       "detail": str(detail)[:600]}).encode("utf-8")

    def _send():
        import urllib.request
        req = urllib.request.Request("http://127.0.0.1:%d/activity" % port, data=body,
                                     headers={"Authorization": "Bearer " + token,
                                              "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=timeout).read()
        except Exception:
            pass
    threading.Thread(target=_send, daemon=True).start()

OPENVERSE_API = "https://api.openverse.org/v1/images/"
OPENVERSE_PAGE = 20
OPENVERSE_MAX_PAGES = 12
OPENVERSE_LICENSES = {"commercial": "cc0,pdm,by", "commercial_sa": "cc0,pdm,by,by-sa"}
OPENVERSE_CATEGORIES = ("all", "illustration", "digitized_artwork", "photograph")
SEARCH_COUNTS = (20, 40, 60, 100)
_WIN_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


class OfflineError(Exception):
    pass


class RateLimitedError(Exception):
    pass


def datasets_root(paths):
    return os.path.join(paths.root, "datasets")


def addons_dir(paths):
    return os.path.join(paths.root, "addons")


def list_addons(paths):
    d = addons_dir(paths)
    try:
        return sorted(f for f in os.listdir(d) if f.lower().endswith(".safetensors"))
    except OSError:
        return []


def safe_folder_name(name, fallback="dataset"):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    s = re.sub(r"\s+", "_", s).strip(" ._")[:60]
    if not s or s.lower() in _WIN_RESERVED:
        s = fallback
    return s


def _ds_dir(paths, slug):
    return os.path.join(datasets_root(paths), slug)


def load_dataset(paths, slug):
    try:
        with open(os.path.join(_ds_dir(paths, slug), DATASET_FILE), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("items", [])
            d.setdefault("name", slug)
            d.setdefault("tag", "")
            d["learn"] = norm_learn(d.get("learn"))
            return d
    except Exception:
        pass
    return None


def save_dataset(paths, slug, data):
    d = _ds_dir(paths, slug)
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, DATASET_FILE + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(d, DATASET_FILE))


def create_dataset(paths, name, tag="", learn="style"):
    base = safe_folder_name(name)
    slug, n = base, 2
    while os.path.exists(_ds_dir(paths, slug)):
        slug, n = f"{base}_{n}", n + 1
    os.makedirs(os.path.join(_ds_dir(paths, slug), "images"), exist_ok=True)
    save_dataset(paths, slug, {"name": (name or slug).strip() or slug, "tag": (tag or "").strip(), "items": [],
                               "learn": norm_learn(learn), "created": time.strftime("%Y-%m-%d %H:%M"), "version": 1})
    return slug


def delete_dataset(paths, slug):
    delete_path(_ds_dir(paths, slug))


def dataset_stats(paths, slug, data=None):
    data = data or load_dataset(paths, slug) or {"items": []}
    items = data.get("items", [])
    return {"count": len(items), "bytes": sum(int(i.get("bytes", 0)) for i in items),
            "local": sum(1 for i in items if i.get("origin") == "local"),
            "web": sum(1 for i in items if i.get("origin") == "web"),
            "video": sum(1 for i in items if i.get("origin") == "video"),
            "linked": sum(1 for i in items if i.get("linked"))}


def list_datasets(paths):
    root = datasets_root(paths)
    out = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return out
    for slug in names:
        d = load_dataset(paths, slug)
        if d is None:
            continue
        st = dataset_stats(paths, slug, d)
        out.append({"slug": slug, "name": d.get("name", slug), "tag": d.get("tag", ""), "learn": d["learn"],
                    "created": d.get("created", ""), "path": _ds_dir(paths, slug), **st})
    return out


COLLAGE_SIDE = 320
COLLAGE_EDGE = 16
COLLAGE_SIDE_DIFF = 25
COLLAGE_MIN_COVER = 0.8
COLLAGE_MAX_SEAMS = 4
EXCLUDED_DIR = "excluded"


def _collage_seams(a, lo=0.15, hi=0.85):
    import numpy as np
    H, W = a.shape
    if H < 40 or W < 40:
        return 0, []
    d = np.zeros((H, W), np.float32)
    d[1:-1] = np.abs(a[2:] - a[:-2])
    cov = (d > COLLAGE_EDGE).mean(axis=1)
    lines, hits = [], []
    for y in range(max(9, int(H * lo)), min(H - 9, int(H * hi))):
        c = float(cov[y])
        if c < 0.5:
            continue
        nb = np.r_[cov[max(0, y - 12):max(0, y - 4)], cov[y + 5:y + 13]]
        if nb.size == 0 or c - float(nb.max()) < 0.3:
            continue
        lines.append(y)
        if c < COLLAGE_MIN_COVER:
            continue
        side = float(np.abs(a[y - 8:y - 2].mean(0) - a[y + 3:y + 9].mean(0)).mean())
        if side >= COLLAGE_SIDE_DIFF:
            hits.append(y)

    std = a.std(axis=1)
    flat = std < 6.0
    y, max_run = max(9, int(H * lo)), max(3, int(H * 0.06))
    while y < min(H - 9, int(H * hi)):
        if not flat[y]:
            y += 1
            continue
        r0 = y
        while y < H and flat[y]:
            y += 1
        r1 = y - 1
        if r1 - r0 + 1 > max_run or r0 < 12 or r1 > H - 13:
            continue
        above, below = a[r0 - 10:r0 - 1], a[r1 + 2:r1 + 11]
        if float(above.std(axis=1).mean()) < 15 or float(below.std(axis=1).mean()) < 15:
            continue
        band = float(a[r0:r1 + 1].mean())
        if abs(float(above[-3:].mean()) - band) < 12 and abs(float(below[:3].mean()) - band) < 12:
            continue
        hits.append((r0 + r1) // 2)
        lines.append((r0 + r1) // 2)
    hits.sort()
    lines.sort()

    def group(ys):
        out = []
        for y in ys:
            if not out or y - out[-1] > 3:
                out.append(y)
        return out
    return len(group(lines)), group(hits)


def looks_like_collage(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            im.draft("L", (COLLAGE_SIDE * 2, COLLAGE_SIDE * 2))
            g = im.convert("L")
        return _collage_img(g)
    except Exception:
        return False


def _collage_img(g):
    try:
        import numpy as np
        from PIL import Image
        g = g.convert("L")
        s = float(COLLAGE_SIDE) / max(g.size)
        if s < 1:
            g = g.resize((max(1, round(g.width * s)), max(1, round(g.height * s))), Image.BOX)
        a = np.asarray(g, dtype=np.float32)
        nh, sh = _collage_seams(a)
        nv, sv = _collage_seams(np.ascontiguousarray(a.T))
        if nh > COLLAGE_MAX_SEAMS or nv > COLLAGE_MAX_SEAMS:
            return False
        return bool(sh or sv)
    except Exception:
        return False


def find_collage_items(paths, slug, progress_cb=None, abort_event=None):
    data = load_dataset(paths, slug)
    if not data:
        return []
    items = data["items"]
    todo = [it for it in items if "collage" not in it]
    for i, it in enumerate(todo):
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
        it["collage"] = looks_like_collage(dataset_item_path(paths, slug, it))
        if progress_cb and (i % 10 == 0 or i + 1 == len(todo)):
            progress_cb(i + 1, len(todo))
    if todo:
        save_dataset(paths, slug, data)
    return [it for it in items if it.get("collage") and not it.get("collage_ok")]


def keep_dataset_items(paths, slug, files):
    data = load_dataset(paths, slug)
    if not data:
        return 0
    files, n = set(files), 0
    for it in data["items"]:
        if it.get("file") in files:
            it["collage_ok"] = True
            n += 1
    save_dataset(paths, slug, data)
    return n


def exclude_dataset_items(paths, slug, files):
    data = load_dataset(paths, slug)
    if not data:
        return 0
    files = set(files)
    keep, moved = [], 0
    ex_dir = os.path.join(_ds_dir(paths, slug), EXCLUDED_DIR)
    for it in data["items"]:
        if it.get("file") not in files:
            keep.append(it)
            continue
        moved += 1
        if it.get("linked") or os.path.isabs(it.get("file") or ""):
            continue
        src = dataset_item_path(paths, slug, it)
        if not os.path.exists(src):
            continue
        os.makedirs(ex_dir, exist_ok=True)
        base, ext = os.path.splitext(os.path.basename(src))
        dst, k = os.path.join(ex_dir, base + ext), 2
        while os.path.exists(dst):
            dst, k = os.path.join(ex_dir, "%s_%d%s" % (base, k, ext)), k + 1
        try:
            shutil.move(src, dst)
        except OSError:
            pass
    data["items"] = keep
    save_dataset(paths, slug, data)
    return moved


def _trim_flat_edges(g, max_frac=0.03, flat=3.0):
    h, w = g.shape
    top, bottom, left, right = 0, h, 0, w
    my, mx = max(1, int(h * max_frac)), max(1, int(w * max_frac))
    rs, cs = g.std(axis=1), g.std(axis=0)
    while top < my and rs[top] < flat:
        top += 1
    while h - bottom < my and bottom - 1 > top and rs[bottom - 1] < flat:
        bottom -= 1
    while left < mx and cs[left] < flat:
        left += 1
    while w - right < mx and right - 1 > left and cs[right - 1] < flat:
        right -= 1
    return left, top, right, bottom


def _line_candidates(a, min_cov=0.3, lo=0.15, hi=0.85):
    import numpy as np
    H, W = a.shape
    if H < 40 or W < 20:
        return []
    d = np.zeros((H, W), np.float32)
    d[1:-1] = np.abs(a[2:] - a[:-2])
    cov = (d > COLLAGE_EDGE * 0.75).mean(axis=1)
    out = []
    for y in range(max(9, int(H * lo)), min(H - 9, int(H * hi))):
        c = float(cov[y])
        if c < min_cov:
            continue
        nb = np.r_[cov[max(0, y - 12):max(0, y - 3)], cov[y + 4:y + 13]]
        if nb.size and c - float(nb.max()) >= 0.18 and c >= float(cov[y - 1:y + 2].max()):
            out.append(y)
    return out


def _complete_grid(a, boxes):
    import numpy as np
    H, W = a.shape
    for axis in ("rows", "cols"):
        if axis == "rows":
            if not all(b[0] <= 1 and b[2] >= W - 1 for b in boxes):
                continue
            subs = [a[b[1]:b[3], :].T for b in boxes]
            length = W
        else:
            if not all(b[1] <= 1 and b[3] >= H - 1 for b in boxes):
                continue
            subs = [a[:, b[0]:b[2]] for b in boxes]
            length = H
        cand = [_line_candidates(np.ascontiguousarray(sb)) for sb in subs]
        if not cand or not all(cand):
            continue
        common = []
        for p in cand[0]:
            if all(any(abs(p - q) <= 2 for q in other) for other in cand[1:]):
                if not common or p - common[-1] > 3:
                    common.append(p)
        common = [p for p in common if length * 0.15 <= p <= length * 0.85][:3]
        if not common:
            continue
        cuts = [0] + common + [length]
        if min(b - a_ for a_, b in zip(cuts, cuts[1:])) < length * 0.15:
            continue
        out = []
        for b in boxes:
            for c0, c1 in zip(cuts, cuts[1:]):
                c0 = c0 + (1 if c0 else 0)
                if axis == "rows":
                    out.append((c0, b[1], c1, b[3]))
                else:
                    out.append((b[0], c0, b[2], c1))
        if axis == "rows":
            out.sort(key=lambda r: (r[1], r[0]))
        return out
    return _complete_partial(a, boxes)


def _complete_partial(a, boxes):
    import numpy as np
    xs = sorted({b[0] for b in boxes if b[0] > 1})
    ys = sorted({b[1] for b in boxes if b[1] > 1})
    out = []
    for b in boxes:
        x0, y0, x1, y1 = b
        w, h = x1 - x0, y1 - y0
        done = False
        for e in xs:
            if x0 + w * 0.15 <= e <= x1 - w * 0.15:
                cand = _line_candidates(np.ascontiguousarray(a[y0:y1, x0:x1].T), lo=0.1, hi=0.9)
                if any(abs((x0 + q) - e) <= 2 for q in cand):
                    q = min(cand, key=lambda q: abs((x0 + q) - e))
                    out += [(x0, y0, x0 + q, y1), (x0 + q + 1, y0, x1, y1)]
                    done = True
                    break
        if not done:
            for e in ys:
                if y0 + h * 0.15 <= e <= y1 - h * 0.15:
                    cand = _line_candidates(np.ascontiguousarray(a[y0:y1, x0:x1]), lo=0.1, hi=0.9)
                    if any(abs((y0 + q) - e) <= 2 for q in cand):
                        q = min(cand, key=lambda q: abs((y0 + q) - e))
                        out += [(x0, y0, x1, y0 + q), (x0, y0 + q + 1, x1, y1)]
                        done = True
                        break
        if not done:
            out.append(b)
    out.sort(key=lambda r: (r[1], r[0]))
    return out


def collage_boxes(img, min_side=256):
    mp = max(64, int(min_side or 0))
    panels = collage_panels(img, min_px=mp)
    final = []
    for (x0, y0, x1, y1) in panels:
        sub = img.crop((x0, y0, x1, y1))
        inner = collage_panels(sub, min_px=mp) if _collage_img(sub) else []
        final += [(x0 + a, y0 + b, x0 + c, y0 + d) for a, b, c, d in inner] if inner else [(x0, y0, x1, y1)]
    return final if len(final) >= 2 else []


def collage_grid_boxes(img, rows, cols, min_side=0):
    import numpy as np
    from PIL import Image
    img = img.convert("RGB")
    W, H = img.size
    s = min(1.0, float(COLLAGE_SIDE) / max(W, H))
    small = img.convert("L")
    if s < 1:
        small = small.resize((max(1, round(W * s)), max(1, round(H * s))), Image.BOX)
    a = np.asarray(small, dtype=np.float32)
    g_full = np.asarray(img.convert("L"), dtype=np.float32)

    def cuts(n, arr, length_full):
        L = arr.shape[0]
        cand = _line_candidates(np.ascontiguousarray(arr), min_cov=0.25, lo=0.05, hi=0.95) if n > 1 else []
        out = []
        for k in range(1, n):
            want = L * k / n
            near = [q for q in cand if abs(q - want) <= L * 0.15 / max(1, n - 1)]
            q = min(near, key=lambda q: abs(q - want)) if near else want
            out.append(int(round(q / s)))
        return [0] + out + [length_full]
    ys = cuts(rows, a, H)
    xs = cuts(cols, np.ascontiguousarray(a.T), W)
    boxes = []
    for y0, y1 in zip(ys, ys[1:]):
        for x0, x1 in zip(xs, xs[1:]):
            if x1 - x0 < 8 or y1 - y0 < 8:
                continue
            l, t, r, b = _trim_flat_edges(g_full[y0:y1, x0:x1])
            bx = (x0 + l, y0 + t, x0 + r, y0 + b)
            if min(bx[2] - bx[0], bx[3] - bx[1]) >= max(16, int(min_side or 0) // 2):
                boxes.append(bx)
    return boxes


def collage_panels(img, min_px=128, max_depth=3):
    import numpy as np
    from PIL import Image
    g_full = np.asarray(img.convert("L"), dtype=np.float32)
    H, W = g_full.shape
    s = min(1.0, float(COLLAGE_SIDE) / max(H, W))
    small = img.convert("L")
    if s < 1:
        small = small.resize((max(1, round(W * s)), max(1, round(H * s))), Image.BOX)
    a = np.asarray(small, dtype=np.float32)
    sh_, sw_ = a.shape

    def split(x0, y0, x1, y1, depth):
        sub = a[y0:y1, x0:x1]
        if depth >= max_depth or sub.shape[0] < 48 or sub.shape[1] < 48:
            return [(x0, y0, x1, y1)]
        nh, hs = _collage_seams(sub)
        nv, vs = _collage_seams(np.ascontiguousarray(sub.T))
        if nh > COLLAGE_MAX_SEAMS or nv > COLLAGE_MAX_SEAMS or not (hs or vs):
            return [(x0, y0, x1, y1)]
        out = []
        def pieces(seams, length):
            starts = [0] + [q + 1 for q in seams]
            ends = list(seams) + [length]
            return [(a_, b_) for a_, b_ in zip(starts, ends) if b_ - a_ >= 4]
        if vs:
            for a_, b_ in pieces(vs, x1 - x0):
                out += split(x0 + a_, y0, x0 + b_, y1, depth + 1)
        else:
            for a_, b_ in pieces(hs, y1 - y0):
                out += split(x0, y0 + a_, x1, y0 + b_, depth + 1)
        return out

    boxes = split(0, 0, sw_, sh_, 0)
    if len(boxes) < 2:
        return []
    boxes = _complete_grid(a, boxes)
    panels = []
    for x0, y0, x1, y1 in boxes:
        X0, Y0 = int(round(x0 / s)), int(round(y0 / s))
        X1, Y1 = min(W, int(round(x1 / s))), min(H, int(round(y1 / s)))
        if X1 - X0 < 8 or Y1 - Y0 < 8:
            continue
        crop = g_full[Y0:Y1, X0:X1]
        l, t, r, b = _trim_flat_edges(crop)
        X0, Y0, X1, Y1 = X0 + l, Y0 + t, X0 + r, Y0 + b
        if min(X1 - X0, Y1 - Y0) < min_px:
            continue
        if float(g_full[Y0:Y1, X0:X1].std()) < 3.0:
            continue
        panels.append((X0, Y0, X1, Y1))
    return panels


def split_collage_items(paths, slug, files, min_side=256, progress_cb=None, abort_event=None, boxes=None):
    import io
    from PIL import Image
    data = load_dataset(paths, slug)
    if not data:
        return {"split": 0, "new": 0, "failed": list(files)}
    want = set(files)
    boxes = boxes or {}
    hashes = {i.get("sha1") for i in data["items"]}
    done, failed, new = [], [], 0
    todo = [it for it in list(data["items"]) if it.get("file") in want]
    for n, it in enumerate(todo):
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
        chosen = boxes.get(it.get("file"))
        try:
            with Image.open(dataset_item_path(paths, slug, it)) as im:
                im.load()
                fmt = (im.format or "PNG").upper()
                img = im.convert("RGBA" if (fmt == "PNG" and "A" in im.getbands()) else "RGB")
            if chosen is not None:
                panels = [tuple(int(v) for v in b) for b in chosen
                          if 0 <= b[0] < b[2] <= img.width and 0 <= b[1] < b[3] <= img.height]
            else:
                panels = collage_boxes(img, min_side)
        except Exception:
            panels = []
        if not panels and chosen is None:
            failed.append(it.get("file"))
            continue
        added = 0
        for (x0, y0, x1, y1) in panels:
            crop = img.crop((x0, y0, x1, y1))
            buf = io.BytesIO()
            if crop.mode == "RGBA":
                crop.save(buf, "PNG", optimize=True)
                ofmt = "PNG"
            else:
                crop.save(buf, "JPEG", quality=95, subsampling=0)
                ofmt = "JPEG"
            meta = {"from_collage": it.get("file"), "collage": False}
            for k in ("license", "author", "title", "url"):
                if it.get(k):
                    meta[k] = it[k]
            if _add_item(paths, slug, data, hashes, buf.getvalue(), (ofmt, crop.width, crop.height),
                         it.get("origin") or "local", it.get("src") or it.get("file"), copy=True, meta=meta) == "added":
                added += 1
        new += added
        done.append(it.get("file"))
        if progress_cb:
            progress_cb(n + 1, len(todo))
    save_dataset(paths, slug, data)
    if done:
        exclude_dataset_items(paths, slug, done)
    return {"split": len(done), "new": new, "failed": failed}


def collage_preview_data(path, max_side=200, min_side=256):
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        img = im.convert("RGB")
    bx = collage_boxes(img, min_side)
    s = min(1.0, float(max_side) / max(img.size))
    th = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)
    return th, bx, s


def collage_preview(path, max_side=220, min_side=256):
    from PIL import ImageDraw
    th, panels, s = collage_preview_data(path, max_side, min_side)
    d = ImageDraw.Draw(th)
    for x0, y0, x1, y1 in panels:
        d.rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], outline=(255, 60, 60), width=2)
    return th, len(panels)


def scan_image_files(folder, recursive=True, limit=200000):
    found = []
    if not os.path.isdir(folder):
        return found
    if recursive:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if not d.startswith((".", "$")))
            for f in sorted(files):
                if f.lower().endswith(IMAGE_EXTS):
                    found.append(os.path.join(root, f))
                    if len(found) >= limit:
                        return found
    else:
        for f in sorted(os.listdir(folder)):
            p = os.path.join(folder, f)
            if f.lower().endswith(IMAGE_EXTS) and os.path.isfile(p):
                found.append(p)
    return found


VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".wmv", ".mpg", ".mpeg", ".ts", ".mts", ".m2ts",
              ".3gp", ".flv")
VIDEO_FRAME_CHOICES = (30, 60, 120, 200, 400)
FRAME_MAX_SIDE = 1920


def is_video_file(path):
    return path.lower().endswith(VIDEO_EXTS)


def scan_media_files(folder, recursive=True, limit=200000):
    images, videos = [], []
    if not os.path.isdir(folder):
        return images, videos
    walker = os.walk(folder) if recursive else [(folder, [], sorted(os.listdir(folder)))]
    for root, dirs, files in walker:
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "$")))
        for f in sorted(files):
            low = f.lower()
            p = os.path.join(root, f)
            if low.endswith(IMAGE_EXTS):
                images.append(p)
            elif low.endswith(VIDEO_EXTS):
                videos.append(p)
            else:
                continue
            if len(images) + len(videos) >= limit:
                return images, videos
    if not recursive:
        images = [p for p in images if os.path.isfile(p)]
        videos = [p for p in videos if os.path.isfile(p)]
    return images, videos


def split_media_files(files):
    files = list(files or [])
    return [f for f in files if f.lower().endswith(IMAGE_EXTS)], [f for f in files if is_video_file(f)]


def video_info(path):
    import cv2
    cap = cv2.VideoCapture(path)
    try:
        if not cap.isOpened():
            return None
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not (0.5 < fps < 1000):
            fps = 25.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n < 0 or n > 50_000_000:
            n = 0
        return {"fps": fps, "frames": n, "duration": n / fps if n else 0.0,
                "w": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0), "h": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)}
    finally:
        cap.release()


FRAME_DARK, FRAME_BRIGHT, FRAME_FLAT, FRAME_BLUR = 18, 240, 10.0, 25.0
FRAME_SIMILAR = 7.0


def frame_quality(frame):
    import cv2
    h, w = frame.shape[:2]
    s = 320.0 / max(h, w)
    small = cv2.resize(frame, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else frame
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    thumb = cv2.resize(gray, (32, 18), interpolation=cv2.INTER_AREA).astype("float32")
    mean = float(gray.mean())
    if mean < FRAME_DARK or mean > FRAME_BRIGHT:
        return 0.0, thumb, "dark"
    if float(gray.std()) < FRAME_FLAT:
        return 0.0, thumb, "flat"
    sharp = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return sharp, thumb, ("blur" if sharp < FRAME_BLUR else None)


def extract_video_frames(paths, slug, video_path, max_frames=120, min_side=256, progress_cb=None, abort_event=None):
    import cv2
    import numpy as np
    st = {"added": 0, "similar": 0, "unusable": 0, "dup": 0, "small": 0, "bad": 0, "bytes": 0, "seconds": 0.0}
    data = load_dataset(paths, slug)
    if data is None:
        raise RuntimeError("dataset not found: " + slug)
    hashes = {i.get("sha1") for i in data["items"]}
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        st["bad"] = 1
        return st
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if not (0.5 < fps < 1000):
            fps = 25.0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n < 0 or n > 50_000_000:
            n = 0
        vw, vh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        if vw and vh and min(vw, vh) < int(min_side or 0):
            st["small"] = 1
            return st
        max_frames = max(1, int(max_frames))
        if n > 0:
            seg = max(1, n // max_frames)
        else:
            seg = max(1, int(round(fps * 2)))
        cand = max(1, seg // 4)
        cand = min(cand, max(1, int(round(fps / 2))))
        recent = []
        best = None
        idx = 0
        last_prog = 0.0

        def flush():
            nonlocal best
            if best is None:
                st["unusable"] += 1
                return
            sharp, frame, fidx, thumb = best
            best = None
            if any(float(np.abs(thumb - r).mean()) < FRAME_SIMILAR for r in recent):
                st["similar"] += 1
                return
            h, w = frame.shape[:2]
            s = FRAME_MAX_SIDE / float(max(h, w))
            if s < 1.0:
                frame = cv2.resize(frame, (int(round(w * s)), int(round(h * s))), interpolation=cv2.INTER_AREA)
                h, w = frame.shape[:2]
            if min(h, w) < int(min_side or 0):
                st["small"] += 1
                return
            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            if not ok:
                st["bad"] += 1
                return
            raw = buf.tobytes()
            sec = round(fidx / fps, 1)
            res = _add_item(paths, slug, data, hashes, raw, ("JPEG", w, h), "video", f"{os.path.abspath(video_path)}#t={sec}",
                            copy=True, meta={"video": os.path.basename(video_path), "t": sec})
            if res == "added":
                st["added"] += 1
                st["bytes"] += len(raw)
                recent.append(thumb)
                del recent[:-3]
                if st["added"] % 50 == 0:
                    save_dataset(paths, slug, data)
            else:
                st["dup"] += 1

        def consider(frame, fidx):
            nonlocal best
            if frame is None:
                return
            sharp, thumb, problem = frame_quality(frame)
            if problem is None and (best is None or sharp > best[0]):
                best = (sharp, frame, fidx, thumb)

        seek_mode = n > 0 and seg > fps * 8
        if seek_mode:
            nseg = int(math.ceil(n / float(seg)))
            dead = 0
            for si in range(nseg):
                if st["added"] >= max_frames:
                    break
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                got = 0
                for q in (0.25, 0.5, 0.75):
                    pos = min(n - 1, int(si * seg + q * seg))
                    cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
                    ok, frame = cap.read()
                    if ok and frame is not None:
                        got += 1
                        consider(frame, pos)
                dead = 0 if got else dead + 1
                if dead >= 3 and st["added"] == 0 and si < 6:
                    seek_mode = False
                    break
                flush()
                idx = min(n, (si + 1) * seg)
                if progress_cb and (idx / n - last_prog) >= 0.01:
                    last_prog = idx / n
                    progress_cb(idx, n)
            if not seek_mode:
                cap.release()
                cap = cv2.VideoCapture(video_path)
                best, idx = None, 0
                st["unusable"] = 0
        if not seek_mode:
            while st["added"] < max_frames:
                if abort_event is not None and abort_event.is_set():
                    raise AbortedError("user")
                if not cap.grab():
                    break
                if idx % cand == 0:
                    ok, frame = cap.retrieve()
                    if ok:
                        consider(frame, idx)
                idx += 1
                if idx % seg == 0:
                    flush()
                    if progress_cb and n and (idx / n - last_prog) >= 0.01:
                        last_prog = idx / n
                        progress_cb(idx, n)
            if best is not None and st["added"] < max_frames:
                flush()
        st["seconds"] = (n if seek_mode else idx) / fps
    finally:
        cap.release()
        save_dataset(paths, slug, data)
    return st


def _image_info(data_or_path):
    import io
    from PIL import Image
    try:
        src = io.BytesIO(data_or_path) if isinstance(data_or_path, (bytes, bytearray)) else data_or_path
        with Image.open(src) as im:
            fmt, size = im.format, im.size
            im.verify()
        if not fmt or size[0] < 1 or size[1] < 1 or size[0] * size[1] > 200_000_000:
            return None
        return fmt.upper(), size[0], size[1]
    except Exception:
        return None


_FMT_EXT = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp", "BMP": ".bmp", "GIF": ".gif"}


def dataset_file_base(data, slug):
    return ascii_name((data or {}).get("name") or slug, maxlen=32)


def _next_file_name(paths, slug, data, ext):
    base = dataset_file_base(data, slug)
    d = os.path.join(_ds_dir(paths, slug), "images")
    no = int(data.get("next_no") or 0)
    if no <= 0:
        no = 1
        pat = re.compile(re.escape(base) + r"_(\d+)\.[a-z0-9]+$", re.I)
        for it in data.get("items", []):
            m = pat.search(it.get("file") or "")
            if m:
                no = max(no, int(m.group(1)) + 1)
    while True:
        stem = f"{base}_{no:04d}"
        if not any(os.path.exists(os.path.join(d, stem + e)) for e in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")):
            break
        no += 1
    name = stem + ext
    data["next_no"] = no + 1
    return name


def _add_item(paths, slug, data, hashes, raw, info, origin, src, copy=True, meta=None):
    import hashlib
    h = hashlib.sha1(raw).hexdigest()
    if h in hashes:
        return "dup"
    fmt, w, hh = info
    item = {"sha1": h, "w": w, "h": hh, "bytes": len(raw), "origin": origin, "src": src,
            "added": time.strftime("%Y-%m-%d %H:%M")}
    if meta:
        item.update({k: v for k, v in meta.items() if v not in (None, "")})
    if copy:
        name = _next_file_name(paths, slug, data, _FMT_EXT.get(fmt, ".png"))
        dest = os.path.join(_ds_dir(paths, slug), "images", name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        check_space(dest, len(raw) / GB + 0.2)
        with open(dest + ".part", "wb") as f:
            f.write(raw)
        os.replace(dest + ".part", dest)
        item["file"] = "images/" + name
    else:
        item["file"] = src
        item["linked"] = True
    data["items"].append(item)
    hashes.add(h)
    return "added"


def import_images(paths, slug, files, copy=True, min_side=256, progress_cb=None, abort_event=None):
    data = load_dataset(paths, slug)
    if data is None:
        raise RuntimeError("dataset not found: " + slug)
    hashes = {i.get("sha1") for i in data["items"]}
    st = {"added": 0, "dup": 0, "small": 0, "bad": 0, "bytes": 0}
    total = len(files)
    try:
        for n, fpath in enumerate(files):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            try:
                if os.path.getsize(fpath) > 200 * MB:
                    st["bad"] += 1
                    continue
                with open(fpath, "rb") as f:
                    raw = f.read()
            except OSError:
                st["bad"] += 1
                continue
            info = _image_info(raw)
            if info is None:
                st["bad"] += 1
            elif min(info[1], info[2]) < int(min_side or 0):
                st["small"] += 1
            elif _add_item(paths, slug, data, hashes, raw, info, "local", os.path.abspath(fpath), copy) == "added":
                st["added"] += 1
                st["bytes"] += len(raw) if copy else 0
            else:
                st["dup"] += 1
            if progress_cb and (n % 5 == 0 or n + 1 == total):
                progress_cb(n + 1, total)
            if st["added"] and st["added"] % 200 == 0:
                save_dataset(paths, slug, data)
    finally:
        save_dataset(paths, slug, data)
    return st


def clean_url_list(text, limit=WEB_MAX_PER_BATCH):
    out, seen = [], set()
    for tok in re.split(r"\s+", text or ""):
        tok = tok.strip().strip("<>\"'(),;")
        if re.match(r"^https?://[^\s/]+\.[^\s/]+", tok, re.I) and tok not in seen:
            seen.add(tok)
            out.append(tok)
            if len(out) >= limit:
                break
    return out


def download_images(paths, slug, urls, offline, min_side=256, progress_cb=None, abort_event=None, log_cb=None,
                    delay=WEB_MIN_DELAY, max_mb=WEB_MAX_MB, session=None, sleep=time.sleep):
    if offline:
        raise OfflineError("offline mode is on")
    import requests
    data = load_dataset(paths, slug)
    if data is None:
        raise RuntimeError("dataset not found: " + slug)
    urls = urls[:WEB_MAX_PER_BATCH]
    hashes = {i.get("sha1") for i in data["items"]}
    st = {"added": 0, "dup": 0, "small": 0, "bad": 0, "failed": 0, "bytes": 0, "stopped": False}
    own = session is None
    s = session or requests.Session()
    if own:
        s.headers["User-Agent"] = APP_UA
        adapter = requests.adapters.HTTPAdapter(pool_connections=1, pool_maxsize=1, max_retries=0)
        s.mount("http://", adapter)
        s.mount("https://", adapter)
    limit = int(max_mb * MB)
    fails = 0
    try:
        for n, entry in enumerate(urls):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            meta = dict(entry) if isinstance(entry, dict) else None
            url = meta.pop("url") if meta else entry
            if n:
                sleep(max(WEB_MIN_DELAY, float(delay)))
            try:
                with s.get(url, stream=True, timeout=(10, 30), allow_redirects=True) as r:
                    if r.status_code != 200:
                        raise ValueError(f"HTTP {r.status_code}")
                    ctype = (r.headers.get("content-type") or "").split(";")[0].strip().lower()
                    if ctype and not ctype.startswith("image/") and ctype != "application/octet-stream":
                        raise ValueError("not an image: " + ctype)
                    if int(r.headers.get("content-length") or 0) > limit:
                        raise ValueError("too large")
                    buf = bytearray()
                    for chunk in r.iter_content(256 * 1024):
                        if abort_event is not None and abort_event.is_set():
                            raise AbortedError("user")
                        buf += chunk
                        if len(buf) > limit:
                            raise ValueError("too large")
                fails = 0
            except AbortedError:
                raise
            except ValueError as e:
                st["bad"] += 1
                if log_cb:
                    log_cb(f"   ✗ {url[:90]} — {e}")
                continue
            except Exception as e:
                st["failed"] += 1
                fails += 1
                if log_cb:
                    log_cb(f"   ✗ {url[:90]} — {type(e).__name__}")
                if fails >= 5:
                    st["stopped"] = True
                    break
                continue
            finally:
                if progress_cb:
                    progress_cb(n + 1, len(urls))
            raw = bytes(buf)
            info = _image_info(raw)
            if info is None:
                st["bad"] += 1
            elif min(info[1], info[2]) < int(min_side or 0):
                st["small"] += 1
            elif _add_item(paths, slug, data, hashes, raw, info, "web", url, True, meta=meta) == "added":
                st["added"] += 1
                st["bytes"] += len(raw)
            else:
                st["dup"] += 1
    finally:
        save_dataset(paths, slug, data)
        if own:
            s.close()
    return st


def _rate_available(headers):
    vals = []
    for k, v in headers.items():
        if k.lower().startswith("x-ratelimit-available-"):
            try:
                vals.append(int(v))
            except (TypeError, ValueError):
                pass
    return min(vals) if vals else None


def openverse_search(query, max_results=40, licenses="cc0,pdm,by", category="all", min_side=0, session=None,
                     sleep=time.sleep, abort_event=None, api_url=None):
    import requests
    api_url = api_url or OPENVERSE_API
    info = {"pages": 0, "rate_limited": False, "available": None, "total": 0}
    results, seen = [], set()
    own = session is None
    s = session or requests.Session()
    if own:
        s.headers["User-Agent"] = APP_UA
    pages_needed = min(OPENVERSE_MAX_PAGES, max(1, int(math.ceil(max_results / float(OPENVERSE_PAGE))) + 1))
    try:
        for page in range(1, pages_needed + 1):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            if page > 1:
                sleep(WEB_MIN_DELAY)
            params = {"q": query, "license": licenses, "page_size": OPENVERSE_PAGE, "page": page}
            if category in OPENVERSE_CATEGORIES and category != "all":
                params["category"] = category
            r = s.get(api_url, params=params, timeout=(10, 30))
            info["pages"] += 1
            avail = _rate_available(r.headers)
            if avail is not None:
                info["available"] = avail
            if r.status_code == 429:
                info["rate_limited"] = True
                break
            if r.status_code in (400, 404) and page > 1:
                break
            r.raise_for_status()
            data = r.json()
            info["total"] = int(data.get("result_count") or 0)
            for it in data.get("results") or []:
                url = it.get("url")
                if not url or url in seen or it.get("mature"):
                    continue
                w, h = it.get("width") or 0, it.get("height") or 0
                if min_side and w and h and min(int(w), int(h)) < int(min_side):
                    continue
                seen.add(url)
                results.append({
                    "url": url, "title": (it.get("title") or "")[:200], "creator": (it.get("creator") or "")[:200],
                    "license": it.get("license") or "", "license_version": it.get("license_version") or "",
                    "license_url": it.get("license_url") or "", "source_page": it.get("foreign_landing_url") or "",
                    "provider": it.get("provider") or it.get("source") or "",
                    "attribution": (it.get("attribution") or "")[:500], "via": "openverse"})
                if len(results) >= max_results:
                    break
            if len(results) >= max_results or page >= int(data.get("page_count") or 0):
                break
    finally:
        if own:
            s.close()
    return results, info


def search_query_request(text):
    system = ("You convert a request into a short English search query for a database of openly licensed images "
              "(Creative Commons, public domain). Return ONLY a JSON object with the field \"query\": 2-6 English "
              "keywords. Keep proper names exactly as written. Do not add quotes or extra words.")
    schema = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    return system, "Request:\n" + (text or "").strip(), schema


def sanitize_search_query(d, fallback):
    q = re.sub(r"\s+", " ", str((d or {}).get("query", "")).replace('"', " ")).strip()
    return q[:120] if q else (fallback or "").strip()


PEFT_PIP = ["peft==0.22.0"]
PEFT_SIZE = "~1 MB"
LORA_MAX_FILES = 2000
BASE_LABELS = {"sd15": "SD 1.5", "sdxl": "SDXL", "sd2": "SD 2.x", "flux": "FLUX.1", "dit": "DiT", "any": "—",
               "unknown": "?", "flux2_klein_4b": "FLUX.2 4B", "flux2": "FLUX.2 (9B/dev)", "zimage_turbo": "Z-Image",
               "wan": "Wan (video)", "qwen_image": "Qwen-Image", "flow": "Diffusers", "flux3": "FLUX.3", "other": "?"}


def own_lora_dir(paths):
    return os.path.join(paths.root, "loras")


def peft_installed(paths):
    return os.path.exists(os.path.join(paths.site_packages(), "peft", "__init__.py"))


_PEFT_VERIFY = ("import json\ntry:\n    import peft\n    from diffusers.utils import USE_PEFT_BACKEND\n"
                "    print('AILS_PEFT ' + json.dumps({'ok': bool(USE_PEFT_BACKEND), 'ver': peft.__version__}))\n"
                "except BaseException as e:\n    print('AILS_PEFT ' + json.dumps({'ok': False, 'err': (type(e).__name__ + "
                "': ' + str(e))[:300]}))\n")


def verify_peft(paths, timeout=600):
    try:
        r = subprocess.run([paths.venv_python, "-c", _PEFT_VERIFY], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=sub_env(paths), **no_window_kwargs())
    except Exception as e:
        return {"ok": False, "err": str(e)}
    for line in (r.stdout or "").splitlines()[::-1]:
        if line.startswith("AILS_PEFT "):
            try:
                return json.loads(line[10:])
            except Exception:
                break
    return {"ok": False, "err": ((r.stderr or "") + (r.stdout or "")).strip()[-300:]}


def install_peft(paths, log_cb, msg, progress_cb=None, abort_event=None):
    check_space(paths.root, 0.2)
    try:
        log_cb(msg("log_peft_install"))
        status, _out = run_pip(paths, ["--no-deps", "--only-binary=:all:"] + PEFT_PIP, log_cb, abort_event, progress_cb)
        raise_for_pip(status, paths, 0.2, _out)
        v = verify_peft(paths)
        if not v.get("ok"):
            status, _out = run_pip(paths, ["--only-binary=:all:"] + PEFT_PIP, log_cb, abort_event, progress_cb)
            raise_for_pip(status, paths, 0.5, _out)
            v = verify_peft(paths)
            if not v.get("ok"):
                raise RuntimeError("PEFT: " + str(v.get("err", "import failed")))
    finally:
        clean_dir(paths.tmp)
    importlib.invalidate_caches()
    return v


def peft_ready_in_process():
    if "diffusers" not in sys.modules:
        return True
    try:
        from diffusers.utils import USE_PEFT_BACKEND
        return bool(USE_PEFT_BACKEND)
    except Exception:
        return False


def read_safetensors_header(path, limit=64 * MB):
    import struct
    with open(path, "rb") as f:
        raw = f.read(8)
        if len(raw) != 8:
            raise ValueError("not a safetensors file")
        n = struct.unpack("<Q", raw)[0]
        if n <= 2 or n > limit:
            raise ValueError("bad safetensors header")
        hdr = json.loads(f.read(n).decode("utf-8"))
    meta = hdr.pop("__metadata__", None) or {}
    shapes = {k: v.get("shape") for k, v in hdr.items() if isinstance(v, dict)}
    return meta, shapes


FLUX2_KLEIN_4B = {"double": 5, "single": 20, "hidden": 3072}
ZIMAGE_ARCH = {"layers": 30, "refiner": 2, "dim": 3840}
_LORA_PREFIXES = ("base_model.model.", "transformer.", "diffusion_model.", "model.diffusion_model.", "unet.")


def _lora_module_names(shapes):
    out = {}
    for k, shp in shapes.items():
        low = k.lower()
        m = re.match(r"(.+?)\.(lora_a|lora_b|lora_down|lora_up|lora\.down|lora\.up)(\.default)?\.weight$", low)
        if not m:
            continue
        name, part = m.group(1), m.group(2)
        if name.startswith("lora_unet_") or name.startswith("lora_transformer_"):
            name = name.split("_", 2)[2]
            name = re.sub(r"_(\d+)_", r".\1.", name)
            for a, b in (("double_blocks", "double_blocks"), ("single_blocks", "single_blocks")):
                name = name.replace(a + "_", a + ".")
            name = re.sub(r"(img|txt)_(attn|mlp|mod)_", r"\1_\2.", name)
        for pre in _LORA_PREFIXES:
            if name.startswith(pre):
                name = name[len(pre):]
                break
        cur = list(out.get(name, (None, None)))
        if shp and len(shp) >= 2:
            if part in ("lora_a", "lora_down", "lora.down"):
                cur[0] = int(shp[1])
            else:
                cur[1] = int(shp[0])
        out[name] = tuple(cur)
    return out


def _max_index(names, block):
    idx = [int(m.group(1)) for n in names for m in [re.match(r"(?:.*\.)?" + block + r"\.(\d+)\.", n + ".")] if m]
    return max(idx) if idx else -1


def detect_dit_lora(shapes):
    mods = _lora_module_names(shapes)
    if not mods:
        return None
    names = list(mods)
    joined = " ".join(names)
    if any(t in joined for t in ("down_blocks", "up_blocks", "mid_block", "input_blocks", "output_blocks",
                                 "middle_block")):
        return None
    if re.search(r"(^|\s)blocks\.\d+\.(cross_attn|self_attn|ffn)\.", " " + joined):
        return "wan"
    if "txt_mode_blocks." in joined or re.search(r"(^|\s)mode_blocks\.(image|image_cond)\.\d+\.", " " + joined):
        return "flux3"
    if "img_mlp.net" in joined or "txt_mlp.net" in joined or ".img_mod.1" in joined:
        return "qwen_image"
    if re.search(r"(^|\s)(layers|noise_refiner|context_refiner)\.\d+\.(attention|feed_forward|adaln_modulation)",
                 " " + joined):
        dims = {d for v in mods.values() for d in v if d}
        if _max_index(names, "layers") < ZIMAGE_ARCH["layers"] and ZIMAGE_ARCH["dim"] in dims:
            return "zimage_turbo"
        return "other"
    is_flux = any(t in joined for t in ("double_blocks", "single_blocks", "transformer_blocks", "single_transformer_blocks"))
    if not is_flux:
        return None
    flux2_marks = ("to_qkv_mlp_proj", "ff.linear_in", "ff_context.linear_in", "double_stream_modulation",
                   "single_stream_modulation")
    flux1_marks = ("proj_mlp", "ff.net.", "ff_context.net.", "norm1.linear", "norm.linear")
    out_dims = {v[1] for v in mods.values() if v[1]}
    in_dims = {v[0] for v in mods.values() if v[0]}
    dbl = max(_max_index(names, "double_blocks"), _max_index(names, "transformer_blocks"))
    sgl = max(_max_index(names, "single_blocks"), _max_index(names, "single_transformer_blocks"))
    if any(t in joined for t in flux1_marks) or out_dims & {21504, 12288}:
        return "flux"
    if any(t in joined for t in flux2_marks) or out_dims & {27648, 18432}:
        k = FLUX2_KLEIN_4B
        if dbl < k["double"] and sgl < k["single"] and (not in_dims or k["hidden"] in in_dims):
            return "flux2_klein_4b"
        return "flux2"
    if dbl >= FLUX2_KLEIN_4B["double"] or sgl >= FLUX2_KLEIN_4B["single"]:
        return "flux"
    return "other"


def detect_lora_base(meta, shapes):
    own = str(meta.get("ails_base", ""))
    if own in IMAGE_MODEL_BY_KEY:
        return own
    dit = detect_dit_lora(shapes)
    if dit:
        return dit
    mv = str(meta.get("ss_base_model_version", "")).lower()
    arch = str(meta.get("modelspec.architecture", "")).lower()
    if mv.startswith("sdxl") or "stable-diffusion-xl" in arch:
        return "sdxl"
    if mv.startswith("sd_v1") or "stable-diffusion-v1" in arch:
        return "sd15"
    if mv.startswith("sd_v2") or "stable-diffusion-v2" in arch:
        return "sd2"
    low = {k.lower(): v for k, v in shapes.items()}
    if any(k.startswith(("lora_te2_", "te2.", "text_encoder_2.")) for k in low):
        return "sdxl"
    for k, shp in low.items():
        if "attn2" in k and "to_k" in k and ("lora_down" in k or "lora_a" in k or "lora.down" in k) and shp and len(shp) >= 2:
            return {768: "sd15", 1024: "sd2", 2048: "sdxl"}.get(int(shp[-1]), "unknown")
    if any("input_blocks" in k for k in low):
        return "sdxl"
    if "flux" in mv or "flux" in arch:
        return "flux"
    if any(k.startswith(("transformer.", "diffusion_model.")) for k in low):
        return "other"
    return "unknown"


def lora_compat(base, model_key):
    if base == "any":
        return "yes"
    if base in ("sd15", "sdxl", "flux2_klein_4b", "zimage_turbo", "flux3"):
        return "yes" if base == model_key else "no"
    if base == "flux":
        return "yes" if model_key == "flux1_schnell" else "no"
    if base in ("sd2", "flux2", "wan", "qwen_image", "other", "dit"):
        return "no"
    return "maybe" if model_key in ("sd15", "sdxl") else "no"


def lora_file_pairs(path):
    try:
        from safetensors import safe_open
        with safe_open(path, "pt") as f:
            keys = list(f.keys())
    except Exception:
        return None
    return sum(1 for k in keys if ".lora_A." in k or ".lora_down." in k or k.endswith(".lora_down.weight")) or None


def lora_file_health(path):
    try:
        from safetensors import safe_open
        torch = import_torch()
        maxb = 0.0
        bad = False
        seen = 0
        with safe_open(path, "pt") as f:
            for k in f.keys():
                if k.endswith(("lora_B.weight", "lora_up.weight", "lora.up.weight")):
                    seen += 1
                    t = f.get_tensor(k).float()
                    if not bool(torch.isfinite(t).all()):
                        bad = True
                    elif t.numel():
                        v = float(t.abs().max())
                        if v > maxb:
                            maxb = v
    except Exception:
        return None
    if not seen:
        return None
    return {"maxb": maxb, "bad": bad, "pairs": seen}


def _lora_components(pipe):
    torch = import_torch()
    names = getattr(pipe, "_lora_loadable_modules", None) or ("transformer", "unet", "text_encoder", "text_encoder_2")
    out = []
    for n in names:
        try:
            comp = getattr(pipe, n, None)
        except Exception:
            comp = None
        if isinstance(comp, torch.nn.Module):
            out.append(comp)
    return out


def _sq_norm(t):
    return sum(float(c.float().pow(2).sum()) for c in t.detach().reshape(-1).split(1 << 22))


def lora_adapter_stats(pipe, adapter, weight=None, sample=16):
    return lora_layer_stats(_lora_components(pipe), adapter, weight=weight, sample=sample)


def lora_layer_stats(modules, adapter, weight=None, sample=16):
    import math
    torch = import_torch()
    layers = []
    for comp in modules:
        for _name, m in comp.named_modules():
            la = getattr(m, "lora_A", None)
            if la is not None and hasattr(la, "keys") and adapter in la.keys():
                layers.append(m)
    res = {"layers": len(layers), "maxb": 0.0, "strength": None, "scale_ok": True, "active": True, "moved": 0,
           "zero": 0, "bad": 0, "meta": 0}
    rels = []
    step = max(1, len(layers) // max(1, sample))
    with torch.no_grad():
        for i, m in enumerate(layers):
            a, b = m.lora_A[adapter].weight, m.lora_B[adapter].weight
            w = getattr(getattr(m, "base_layer", None), "weight", None)
            if w is not None and "meta" not in (a.device.type, w.device.type) and a.device != w.device \
                    and not hasattr(m, "_diffusers_hook") and not hasattr(getattr(m, "base_layer", None), "_diffusers_hook"):
                m.lora_A[adapter].to(w.device)
                m.lora_B[adapter].to(w.device)
                a, b = m.lora_A[adapter].weight, m.lora_B[adapter].weight
                res["moved"] += 1
            if b.device.type != "meta":
                bd, ad = b.detach(), a.detach()
                if not (bool(torch.isfinite(bd).all()) and bool(torch.isfinite(ad).all())):
                    res["bad"] += 1
                else:
                    mb = float(bd.abs().max()) if bd.numel() else 0.0
                    if mb == 0.0:
                        res["zero"] += 1
                    res["maxb"] = max(res["maxb"], mb)
            else:
                res["meta"] += 1
            if adapter not in (getattr(m, "active_adapters", None) or [adapter]) or getattr(m, "disable_adapters", False):
                res["active"] = False
            r, alpha = m.r.get(adapter), m.lora_alpha.get(adapter)
            sc = float(m.scaling.get(adapter, 0.0))
            if weight is not None and r and alpha:
                base = alpha / (math.sqrt(r) if getattr(m, "use_rslora", {}).get(adapter, False) else r)
                if abs(sc / base - float(weight)) > 1e-3:
                    res["scale_ok"] = False
            if i % step == 0 and len(rels) < sample and w is not None \
                    and "meta" not in (a.device.type, b.device.type, w.device.type):
                a32, b32 = a.detach().float(), b.detach().float().to(a.device)
                ba = float(((b32.t() @ b32) * (a32 @ a32.t())).sum().clamp_min(0.0)) ** 0.5
                wn = _sq_norm(w) ** 0.5
                if wn > 0:
                    rels.append(ba * abs(sc) / wn)
    if rels:
        rels.sort()
        res["strength"] = rels[len(rels) // 2]
    return res


def _top_tags(meta, n=4):
    try:
        freq = json.loads(meta.get("ss_tag_frequency") or "{}")
        counts = {}
        for d in freq.values():
            for tag, c in d.items():
                counts[tag.strip()] = counts.get(tag.strip(), 0) + int(c)
        return ", ".join(t for t, _c in sorted(counts.items(), key=lambda x: -x[1])[:n])
    except Exception:
        return ""


CUSTOM_MODELS_SUBDIR = "models"
CUSTOM_PREFIX = "custom:"
CUSTOM_FAMILIES = ("sd15", "sdxl")
UNSAFE_MODEL_EXTS = (".ckpt", ".pt", ".pth", ".bin")
_LORA_MARKERS = ("lora_down", "lora_up", "lora_a.", "lora_b.", ".lora.", "lora_te", "lora_unet", "hada_w",
                 "lokr_w", ".oft_", "lora_mid")
_custom_cache = {}


def custom_models_dir(paths):
    return os.path.join(addons_dir(paths), CUSTOM_MODELS_SUBDIR)


def classify_safetensors(meta, shapes):
    keys = [k.lower() for k in shapes]
    if any(m in k for k in keys for m in _LORA_MARKERS):
        return "lora", ""
    has_unet = any(k.startswith("model.diffusion_model.") for k in keys)
    if not has_unet:
        if any(("double_blocks" in k or "single_blocks" in k) for k in keys):
            return "unsupported", "flux"
        if any(k.startswith(("transformer.", "diffusion_model.", "model.diffusion_model.joint_blocks")) for k in keys):
            return "unsupported", "other"
        return "unknown", ""
    low = {k.lower(): v for k, v in shapes.items()}
    if any("double_blocks" in k or "single_blocks" in k for k in keys):
        return "unsupported", "flux"
    if any("joint_blocks" in k for k in keys):
        return "unsupported", "sd3"
    conv_in = low.get("model.diffusion_model.input_blocks.0.0.weight") or []
    if len(conv_in) >= 2 and int(conv_in[1]) != 4:
        return "unsupported", "inpaint"
    if not any(k.startswith(("first_stage_model.", "vae.")) for k in keys):
        return "unsupported", "novae"
    if any(k.startswith("conditioner.embedders.1.") for k in keys):
        return "sdxl", ""
    if any(k.startswith("conditioner.embedders.0.") for k in keys):
        return "unsupported", "refiner"
    if any(k.startswith("cond_stage_model.model.") for k in keys):
        return "unsupported", "sd2"
    if any(k.startswith("cond_stage_model.transformer.") for k in keys):
        for k, shp in low.items():
            if "attn2.to_k.weight" in k and shp and len(shp) == 2:
                return ("unsupported", "sd2") if int(shp[1]) == 1024 else ("sd15", "")
        return "sd15", ""
    return "unknown", ""


def _classify_file(path):
    try:
        st = os.stat(path)
    except OSError:
        return "unknown", ""
    sig = (st.st_size, int(st.st_mtime))
    hit = _custom_cache.get(path)
    if hit and hit[0] == sig:
        return hit[1]
    try:
        meta, shapes = read_safetensors_header(path)
        res = classify_safetensors(meta, shapes)
    except Exception:
        res = ("unknown", "broken")
    _custom_cache[path] = (sig, res)
    return res


def scan_custom_models(paths, limit=200):
    found, skipped = [], []
    seen = set()
    cands = []
    dir_models = []
    md = custom_models_dir(paths)
    if os.path.isdir(md):
        for root, dirs, files in os.walk(md):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            idx = next((x for x in DIFFUSERS_INDEX if x in files), None)
            if idx:
                dir_models.append((root, idx))
                dirs[:] = []
                continue
            cands += [os.path.join(root, f) for f in sorted(files)]
    img_dir = os.path.join(paths.models, "image")
    builtin = {m["key"] for m in IMAGE_MODELS}
    if os.path.isdir(img_dir):
        for name in sorted(os.listdir(img_dir)):
            if name in builtin or name.startswith("."):
                continue
            d = os.path.join(img_dir, name)
            if not os.path.isdir(d):
                continue
            idx = next((x for x in DIFFUSERS_INDEX if os.path.isfile(os.path.join(d, x))), None)
            if idx:
                dir_models.append((d, idx))
    ad = addons_dir(paths)
    if os.path.isdir(ad):
        cands += [os.path.join(ad, f) for f in sorted(os.listdir(ad)) if f.lower().endswith(".safetensors")]
    for p in cands[:limit * 4]:
        low = p.lower()
        in_models = os.path.normpath(os.path.dirname(p)).startswith(os.path.normpath(md))
        if low.endswith(UNSAFE_MODEL_EXTS) and in_models:
            skipped.append((os.path.basename(p), "unsafe"))
            continue
        if not low.endswith(".safetensors") or not os.path.isfile(p):
            continue
        kind, why = _classify_file(p)
        if kind in CUSTOM_FAMILIES:
            rel = os.path.relpath(p, ad).replace("\\", "/")
            if rel in seen:
                continue
            seen.add(rel)
            found.append(_custom_model_entry(paths, p, rel, kind))
        elif in_models or kind == "unsupported":
            skipped.append((os.path.basename(p), why or kind))
        if len(found) >= limit:
            break
    for d, idx in dir_models:
        rel = os.path.relpath(d, ad).replace("\\", "/")
        if not rel or rel.startswith(".."):
            rel = "image/" + os.path.basename(d.rstrip("/\\"))
        if rel in seen:
            continue
        try:
            with open(os.path.join(d, idx), encoding="utf-8") as f:
                cls_name = json.load(f).get("_class_name", "")
        except Exception:
            cls_name = ""
        if not cls_name:
            continue
        seen.add(rel)
        found.append(_custom_dir_entry(paths, d, rel, cls_name, modular=(idx == "modular_model_index.json")))
        if len(found) >= limit:
            break
    return found, skipped


def _custom_model_entry(paths, path, rel, family):
    base = IMAGE_MODEL_BY_KEY[family]
    m = dict(base)
    m.update({
        "key": CUSTOM_PREFIX + rel, "name": os.path.splitext(os.path.basename(path))[0], "family": family,
        "custom": True, "file": path, "repo": None, "variant": None, "license": "—", "desc": "desc_custom",
        "size_gb": round(os.path.getsize(path) / GB, 2), "models_root": paths.models,
        "misplaced": os.path.normpath(os.path.dirname(path)) == os.path.normpath(addons_dir(paths)),
        "load_kwargs": dict(base.get("load_kwargs", {})),
    })
    return m


def _custom_dir_entry(paths, folder, rel, cls_name, modular=False):
    try:
        size = modular_load_size_gb(folder) if modular else 0.0
        if not size:
            for sub in os.listdir(folder):
                if sub in ("variants", ".cache") or sub.startswith("."):
                    continue
                pth = os.path.join(folder, sub)
                size += (folder_size_bytes(pth) if os.path.isdir(pth) else os.path.getsize(pth)) / GB
            size = round(size, 2) or round(folder_size_bytes(folder) / GB, 2)
    except Exception:
        size = 0.0
    rec, guidance = None, None
    try:
        with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
            smp = (json.load(f) or {}).get("sampler") or {}
        rec, guidance = smp.get("steps"), smp.get("guidance")
    except Exception:
        pass
    flux3 = "Flux3" in cls_name
    fm = flux3_flow_map(folder) if flux3 and modular else None
    if fm is None:
        fm = "Distilled" in cls_name or (rec is not None and guidance is None and rec <= 24)
    distilled = bool(fm)
    base = not distilled
    n = int(rec) if rec and (int(rec) > 24) == base else (50 if base else 16)
    mid = float(guidance or 3.5)
    tunable = flux3 and base
    if base:
        steps = {"fast": max(16, round(n * 0.4)), "balanced": max(20, round(n * 0.56)), "detailed": round(n * 0.8),
                 "ultra": n}
    else:
        steps = {"fast": max(4, n // 2), "balanced": max(6, round(n * 0.75)), "detailed": n, "ultra": n}
    return {
        "key": CUSTOM_PREFIX + rel, "name": os.path.basename(folder.rstrip("/\\")) or rel,
        "family": "flux3" if flux3 else "flow",
        "custom": True, "diffusers_dir": True, "modular": modular, "class_name": cls_name, "file": folder,
        "repo": None, "variant": None, "license": "—", "desc": "desc_custom", "dtype": "bf16", "base_px": 1024,
        "steps": steps, "cfg": tunable, "neg": tunable,
        "fixed_cfg": mid if base else (1.0 if flux3 else None),
        "cfg_map": (mid, round(mid / 8, 2)) if tunable else None,
        "distilled": distilled,
        "prompt_style": "natural", "vram_full": 48.0, "vram_offload": 6.0, "samplers": False, "img2img": None,
        "min_refine": 3, "detail_strength": {"face": 0.35, "hand": 0.4}, "hires_strength": 0.35,
        "hires_max_mp": 2.4, "ignore": [], "load_kwargs": {}, "size_gb": size, "models_root": paths.models,
        "misplaced": False,
    }


def refresh_custom_models(paths):
    found, skipped = scan_custom_models(paths)
    for k in [k for k in IMAGE_MODEL_BY_KEY if k.startswith(CUSTOM_PREFIX)]:
        del IMAGE_MODEL_BY_KEY[k]
    for m in found:
        IMAGE_MODEL_BY_KEY[m["key"]] = m
    sync_train_bases(found)
    return found, skipped


def custom_config_dir(models_root, family):
    base = IMAGE_MODEL_BY_KEY[family]
    if is_image_model_installed(models_root, base):
        return image_model_dir(models_root, base)
    d = os.path.join(models_root, "configs", family)
    return d if os.path.exists(os.path.join(d, MARKER)) else None


CONFIG_PACK_SIZE = "~4 MB"


def download_model_config(models_root, family, progress_cb=None, abort_event=None):
    from huggingface_hub import snapshot_download
    base = IMAGE_MODEL_BY_KEY[family]
    dest = os.path.join(models_root, "configs", family)
    os.makedirs(dest, exist_ok=True)
    result = {"err": None}

    def _run():
        try:
            hf_try_repos(model_repos(base), lambda r: snapshot_download(
                r, local_dir=dest, allow_patterns=["model_index.json", "*/*.json", "*/*.txt"],
                ignore_patterns=["*.safetensors", "*.bin", "*.ckpt", "*.onnx*", "*.msgpack", "*.h5"], max_workers=2))
        except Exception as e:
            result["err"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    while t.is_alive():
        t.join(0.5)
        if progress_cb:
            progress_cb(folder_size_bytes(dest), 4 * MB)
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
    if result["err"] is not None:
        raise result["err"]
    if not os.path.exists(os.path.join(dest, "model_index.json")):
        raise RuntimeError("model_index.json missing — config download incomplete")
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
        json.dump({"repo": base["repo"], "config_only": True, "date": time.strftime("%Y-%m-%d %H:%M")}, f)
    return dest


class CustomModelConfigMissing(RuntimeError):
    pass


def load_custom_pipeline(model, kwargs):
    import diffusers
    family = model["family"]
    cfg = custom_config_dir(model["models_root"], family)
    if not cfg:
        raise CustomModelConfigMissing(family)
    cls = diffusers.StableDiffusionXLPipeline if family == "sdxl" else diffusers.StableDiffusionPipeline
    return cls.from_single_file(model["file"], config=cfg, local_files_only=True, **kwargs)


def preview_hints(meta, info):
    fields=("ss_output_name","modelspec.title","modelspec.tags","modelspec.description","ss_training_comment","trigger_words")
    values=[str(meta.get(k) or "")[:260] for k in fields]
    values.extend(str(info.get(k) or "")[:320] for k in ("preview_tags","sample_prompt","description","gender","tags"))
    values.insert(0,_top_tags(meta,20))
    return ", ".join(v for v in values if v)


def preview_terms(text,kind):
    vocab={"place":PLACE_WORDS,"anatomy":ANATOMY_WORDS,"style":STYLE_WORDS,
           "face":["curly hair","long hair","short hair","freckles","glasses","beard","smiling"],
           "subject":["car","cat","dog","bird","horse","robot","vehicle","building","flower","tree"]}.get(kind,[])
    terms=_doc_freq_terms([text.replace("_"," ")],vocab)
    return ", ".join(w for _,w in terms[:6])


def scan_loras(paths):
    out = []
    for origin, d in (("own", own_lora_dir(paths)), ("external", addons_dir(paths))):
        if not os.path.isdir(d):
            continue
        for root, dirs, files in os.walk(d):
            dirs[:] = sorted(x for x in dirs if not x.endswith("_samples") and not x.startswith(".") and
                             not (origin == "external" and os.path.normpath(root) == os.path.normpath(d) and
                                  x.lower() == CUSTOM_MODELS_SUBDIR))
            for fn in sorted(files):
                if len(out) >= LORA_MAX_FILES:
                    return out
                p = os.path.join(root, fn)
                low = fn.lower()
                if low.endswith(".card.json") and origin == "own":
                    try:
                        with open(p, encoding="utf-8") as f:
                            card = json.load(f)
                    except Exception:
                        continue
                    out.append({"id": "card:" + fn, "kind": "card", "origin": "own", "name": card.get("name", fn),
                                "path": p, "base": "any", "size_mb": 0.0, "trigger": "", "tag": card.get("tag", ""),
                                "style": card.get("style", ""), "avoid": card.get("avoid", ""),
                                "type": "card", "learn": norm_learn(card.get("learn")),
                                "created": card.get("created", ""), "sample": ""})
                elif low.endswith(".safetensors"):
                    info = {}
                    side = os.path.splitext(p)[0] + ".json"
                    if os.path.exists(side):
                        try:
                            with open(side, encoding="utf-8") as f:
                                info = json.load(f)
                        except Exception:
                            info = {}
                    try:
                        meta, shapes = read_safetensors_header(p)
                        if origin == "external" and classify_safetensors(meta, shapes)[0] in \
                                CUSTOM_FAMILIES + ("unsupported",):
                            continue
                        base = info.get("base") or detect_lora_base(meta, shapes)
                    except Exception:
                        meta, base = {}, "unknown"
                    typ = info.get("type", "")
                    learn = info.get("learn") or (typ if typ in LEARN_KINDS else "")
                    out.append({"id": f"{origin}:" + os.path.relpath(p, d).replace("\\", "/"), "kind": "lora",
                                "origin": origin, "name": info.get("name") or os.path.splitext(fn)[0], "path": p,
                                "base": base, "size_mb": os.path.getsize(p) / MB, "trigger": info.get("trigger", ""),
                                "tag": info.get("tag") or _top_tags(meta), "type": typ, "learn": learn, "preview_hints": preview_hints(meta,info),
                                "created": info.get("created", ""), "sample": info.get("sample", "")})
    return out


def trash_dir(paths):
    return os.path.join(own_lora_dir(paths), ".trash")


def _move_to_trash(src, dst, tries=6):
    import gc
    last = None
    for i in range(tries):
        try:
            shutil.move(src, dst)
            return
        except (PermissionError, OSError) as e:
            last = e
            gc.collect()
            try:
                free_gpu_memory()
            except Exception:
                pass
            time.sleep(0.4 + 0.2 * i)
    if last:
        raise last


def trash_own_item(paths, item):
    d = os.path.join(trash_dir(paths), time.strftime("%Y%m%d-%H%M%S"))
    n = 2
    while os.path.exists(d):
        d = os.path.join(trash_dir(paths), time.strftime("%Y%m%d-%H%M%S") + f"_{n}")
        n += 1
    os.makedirs(d)
    path = item["path"]
    if item.get("kind") == "card":
        files = [path]
    else:
        base = os.path.splitext(path)[0]
        files = [path, base + ".json", base + "_samples"]
    moved = []
    for f in files:
        if os.path.exists(f):
            dst = os.path.join(d, os.path.basename(f))
            _move_to_trash(f, dst)
            moved.append(dst)
    return d, moved


def find_lora(items, lora_id):
    for it in items:
        if it["id"] == lora_id:
            return it
    return None


def lora_trigger_text(item):
    return (item.get("trigger") or "").strip() if item.get("origin") in ("own", "network") else ""


CAPTIONER = {"key": "florence2_base_ft", "name": "Florence-2 base (Microsoft)", "repo": "florence-community/Florence-2-base-ft",
             "size": "~0.5–0.9 GB", "size_gb": 0.9, "license": "MIT", "desc": "desc_captioner"}
CAPTION_TASK = "<DETAILED_CAPTION>"


def captioner_dir(models_root):
    return os.path.join(models_root, "caption", CAPTIONER["key"])


def is_captioner_installed(models_root):
    return os.path.exists(os.path.join(captioner_dir(models_root), MARKER))


def download_captioner(models_root, progress_cb, abort_event):
    from huggingface_hub import snapshot_download
    dest = captioner_dir(models_root)
    allow = ["*.json", "*.safetensors", "*.txt", "*.model", "*.jinja"]
    total = int(CAPTIONER["size_gb"] * GB)
    try:
        infos = snapshot_download(CAPTIONER["repo"], allow_patterns=allow, dry_run=True)
        total = sum((i.file_size or 0) for i in infos) or total
    except Exception:
        pass
    already = folder_size_bytes(dest) if os.path.isdir(dest) else 0
    check_space(models_root, max(0, total - already) / GB + 0.5)
    os.makedirs(dest, exist_ok=True)
    result = {"err": None}

    def _run():
        try:
            hf_snapshot_retry(abort_event, repo_id=CAPTIONER["repo"], local_dir=dest, allow_patterns=allow,
                              max_workers=2)
        except Exception as e:
            result["err"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    while t.is_alive():
        t.join(1.0)
        if progress_cb:
            progress_cb(folder_size_bytes(dest), total)
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
    if result["err"] is not None:
        err = result["err"]
        if isinstance(err, OSError) and getattr(err, "errno", None) == 28:
            raise DiskFullError(drive_label(models_root), total / GB, disk_free_gb(models_root))
        raise err
    if not os.path.exists(os.path.join(dest, "config.json")):
        raise RuntimeError("config.json missing — download incomplete")
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
        json.dump({"repo": CAPTIONER["repo"], "size_gb": round(folder_size_bytes(dest) / GB, 2),
                   "date": time.strftime("%Y-%m-%d %H:%M")}, f)
    copy_license_files(dest, CAPTIONER_LICENSE)
    return dest


_CAP_PREFIX = re.compile(r"^(the image (shows|depicts|features|is)|this image (shows|depicts|is)|in this image,?|"
                         r"the picture (shows|depicts)|an image of)\s+", re.I)


def clean_caption(text):
    t = re.sub(r"</?s>|<pad>", "", text or "").strip()
    t = _CAP_PREFIX.sub("", t).strip()
    return (t[:1].upper() + t[1:])[:600] if t else ""


class Captioner:

    def __init__(self, path, device="cpu"):
        torch = import_torch()
        from transformers import AutoProcessor, Florence2ForConditionalGeneration
        self.torch = torch
        self.device = device
        self.dtype = torch.float16 if str(device).startswith("cuda") else torch.float32
        self.processor = AutoProcessor.from_pretrained(path)
        self.model = Florence2ForConditionalGeneration.from_pretrained(path).to(device=device, dtype=self.dtype).eval()

    def caption(self, img, task=CAPTION_TASK, max_new_tokens=160):
        torch = self.torch
        img = img.convert("RGB")
        inputs = self.processor(text=task, images=img, return_tensors="pt").to(self.device, self.dtype)
        with torch.inference_mode():
            ids = self.model.generate(**inputs, max_new_tokens=max_new_tokens, num_beams=3, do_sample=False)
        text = self.processor.batch_decode(ids, skip_special_tokens=False)[0]
        try:
            parsed = self.processor.post_process_generation(text, task=task, image_size=(img.width, img.height))
            text = parsed.get(task, text) if isinstance(parsed, dict) else text
        except Exception:
            pass
        return clean_caption(text if isinstance(text, str) else str(text))

    def close(self):
        self.model = None
        self.processor = None
        free_gpu_memory()


def dataset_item_path(paths, slug, item):
    f = item.get("file") or ""
    return f if (item.get("linked") or os.path.isabs(f)) else os.path.join(_ds_dir(paths, slug), f)


def caption_dataset(paths, slug, caption_fn, overwrite=False, progress_cb=None, abort_event=None):
    from PIL import Image
    data = load_dataset(paths, slug)
    if data is None:
        raise RuntimeError("dataset not found: " + slug)
    todo = [it for it in data["items"] if overwrite or not it.get("caption")]
    st = {"done": 0, "failed": 0, "total": len(todo)}
    try:
        for n, it in enumerate(todo):
            if abort_event is not None and abort_event.is_set():
                raise AbortedError("user")
            try:
                with Image.open(dataset_item_path(paths, slug, it)) as im:
                    im.load()
                    cap = caption_fn(im)
                if cap:
                    it["caption"] = cap
                    st["done"] += 1
                else:
                    st["failed"] += 1
            except AbortedError:
                raise
            except Exception:
                st["failed"] += 1
            if progress_cb:
                progress_cb(n + 1, len(todo))
            if st["done"] and st["done"] % 20 == 0:
                save_dataset(paths, slug, data)
    finally:
        save_dataset(paths, slug, data)
    return st


STYLE_WORDS = [
    "watercolor", "oil painting", "acrylic", "gouache", "pastel", "charcoal", "pencil", "sketch", "ink", "line art",
    "lineart", "manga", "anime", "comic", "cartoon", "cel shading", "pixel art", "3d render", "low poly", "vector",
    "flat colors", "minimalist", "impressionist", "ukiyo-e", "woodblock", "art nouveau", "baroque", "surreal",
    "abstract", "photograph", "photo", "film grain", "black and white", "monochrome", "sepia", "vintage", "retro",
    "neon", "cyberpunk", "fantasy", "dark", "moody", "bright", "vibrant", "colorful", "muted colors", "pastel colors",
    "warm tones", "cool tones", "soft lighting", "dramatic lighting", "backlight", "sunset", "golden hour",
    "high contrast", "bokeh", "close-up", "portrait", "landscape", "cinematic", "detailed", "textured", "brush strokes",
    "halftone", "screentone", "chibi", "realistic", "illustration", "digital painting", "concept art", "glitch",
]


PLACE_WORDS = [
    "street", "narrow street", "alley", "cobblestone", "sidewalk", "road", "avenue", "square", "plaza", "market",
    "bazaar", "shop", "storefront", "cafe", "restaurant", "street vendor", "sign", "building", "old building",
    "apartment building", "balcony", "facade", "brick", "stone", "wooden house", "architecture", "ottoman", "mosque",
    "minaret", "dome", "church", "tower", "castle", "bridge", "waterfront", "sea", "river", "harbor", "pier", "ferry",
    "boat", "seagull", "tram", "bus", "taxi", "car", "traffic", "tree", "park",
    "hill", "stairs", "graffiti", "street lamp", "lights", "night", "evening", "sunset", "daytime", "sunny", "cloudy",
    "rain", "wet", "snow", "skyline", "city", "cityscape", "downtown", "neighborhood", "historic", "modern", "urban",
    "village", "countryside", "mountain", "beach", "garden", "fountain", "statue", "flag",
]
ANATOMY_WORDS = [
    "full body", "upper body", "standing", "sitting", "kneeling", "lying", "walking", "running", "jumping", "dancing",
    "stretching", "crouching", "leaning", "pose", "dynamic pose", "front view", "side view", "back view",
    "three-quarter view", "from above", "from below", "hands", "hand", "fingers", "arms", "legs", "feet", "torso",
    "shoulders", "neck", "muscular", "athletic", "slim", "proportions", "anatomy", "hands on hips", "arms crossed",
    "arms raised", "holding", "reaching", "pointing", "gesture", "figure", "figure drawing", "life drawing",
    "mannequin", "plain background", "white background", "studio",
]
_CARD_STOP = set("""a an the of in on at to by for from with without and or but is are was were be been being it its
this that these those there here which who whom whose what when where while as into onto over under above below near
next behind front back left right top bottom middle center side sides image picture photo photograph shows showing
show depicts depicting features featuring appears appear seems looks look visible also very some several many other
another one two three has have having can could may might would will just only each both all any more most such than
then their them they he she his her him we our you your i me my out up down off about around through between among
background foreground scene view close""".split())
FACE_WORDS = [
    "long hair", "short hair", "curly hair", "straight hair", "wavy hair", "bangs", "ponytail", "braid", "bun",
    "blonde hair", "brown hair", "black hair", "red hair", "gray hair", "white hair", "bald", "beard", "mustache",
    "glasses", "sunglasses", "freckles", "mole", "dimples", "smile", "smiling", "serious", "blue eyes", "brown eyes",
    "green eyes", "makeup", "lipstick", "earrings", "round face", "oval face", "sharp jawline", "high cheekbones",
    "thick eyebrows", "young", "elderly", "close-up", "portrait",
]
ANATOMY_AVOID = ("bad anatomy, bad proportions, extra fingers, missing fingers, fused fingers, extra limbs, "
                 "mutated hands, twisted limbs")
_CARD_VOCAB = {"style": STYLE_WORDS, "place": PLACE_WORDS, "anatomy": ANATOMY_WORDS, "subject": None,
               "face": FACE_WORDS}
_PEOPLE_TERMS = re.compile(r"^(people|persons?|walking|standing|sitting|crowds?|pedestrians?|tourists?|wearing|shirts?|"
                           r"jackets?|dress|hair|smiling|holding|looking|carrying|talking|young|old)$")
_CARD_FILL = {"style": False, "place": True, "anatomy": False, "subject": True, "face": False}


def _doc_freq_terms(captions, vocab):
    low = [" " + (c or "").lower() + " " for c in captions if c]
    out = []
    for w in vocab:
        pat = re.compile(r"(?<![a-z])" + re.escape(w) + r"s?(?![a-z])")
        df = sum(1 for c in low if pat.search(c))
        if df:
            out.append((df, w))
    out.sort(key=lambda x: (-x[0], x[1]))
    return out


def _common_words(captions, min_share=0.25):
    caps = [c for c in captions if c]
    if not caps:
        return []
    df = {}
    for c in caps:
        for w in set(re.findall(r"[a-z][a-z\-]{2,}", c.lower())):
            if w not in _CARD_STOP:
                df[w] = df.get(w, 0) + 1
    need = max(2, int(math.ceil(min_share * len(caps)))) if len(caps) >= 4 else 1
    return sorted(((n, w) for w, n in df.items() if n >= need), key=lambda x: (-x[0], x[1]))


def heuristic_card(captions, learn="style", n=14):
    learn = norm_learn(learn)
    words, seen = [], set()
    vocab = _CARD_VOCAB[learn]
    if vocab:
        for _df, w in _doc_freq_terms(captions, vocab):
            key = w.rstrip("s")
            if key not in seen and len(words) < n:
                seen.add(key)
                words.append(w)
    if _CARD_FILL[learn] and len(words) < n:
        have = " " + " ".join(words) + " "
        for _df, w in _common_words(captions):
            if len(words) >= n:
                break
            if learn == "place" and (PERSON_WORDS.search(w) or _PEOPLE_TERMS.match(w)):
                continue
            key = w.rstrip("s")
            if key not in seen and (" " + key) not in have:
                seen.add(key)
                words.append(w)
    avoid = ANATOMY_AVOID if learn == "anatomy" else ""
    return {"style": ", ".join(words), "avoid": avoid, "summary": ""}


def heuristic_style_card(captions, n=14):
    return heuristic_card(captions, "style", n)


_CARD_SYSTEM = {
    "style": ("You analyze captions of images that share a common visual STYLE. Return ONLY a JSON object with: "
              "\"style\": 8-16 comma-separated English style tags describing what the images have in common (medium, "
              "technique, line work, color palette, lighting, composition, mood, level of detail); "
              "\"avoid\": 3-8 comma-separated things that would break this style; "
              "\"summary\": one short English sentence. Describe the style only — never name or describe specific "
              "people, characters, identities, brands or logos."),
    "place": ("You analyze captions of images that all show the same kind of PLACE (for example the streets of one "
              "city). Return ONLY a JSON object with: \"style\": 8-16 comma-separated English tags describing what "
              "this place looks like in common (architecture, street features, materials, landmarks, vegetation, "
              "typical vehicles and objects, light, weather, atmosphere). Focus on the environment, not on the people in "
              "it; \"avoid\": 3-8 comma-separated things that would not fit this place; \"summary\": one short "
              "English sentence. Never describe or identify specific people."),
    "subject": ("You analyze captions of images that all show the same SUBJECT (an object, product, animal or "
                "character). Return ONLY a JSON object with: \"style\": 8-16 comma-separated English tags describing "
                "the subject's consistent visual features (shape, colors, materials, parts, distinctive details); "
                "\"avoid\": 3-8 comma-separated things that would contradict them; \"summary\": one short English "
                "sentence. Never name real people, brands or logos."),
    "anatomy": ("You analyze captions of images collected to teach correct HUMAN ANATOMY and poses. Return ONLY a "
                "JSON object with: \"style\": 8-16 comma-separated English tags for the poses, viewpoints, framing "
                "and anatomical qualities the images have in common (for example full body, natural proportions, "
                "correct hand anatomy); \"avoid\": 3-8 comma-separated anatomy mistakes to avoid (for example extra "
                "fingers, fused fingers, extra limbs, bad proportions); \"summary\": one short English sentence. "
                "Never describe or identify specific people."),
    "face": ("You analyze captions of images that all show the same FACE (one person or character). Return ONLY a "
             "JSON object with: \"style\": 8-16 comma-separated English tags for the consistent facial and hair "
             "features (face shape, hair color and style, eye color, skin details, typical expression, glasses, "
             "facial hair); \"avoid\": 3-8 comma-separated things that would contradict them; \"summary\": one "
             "short English sentence. Never name or identify the person."),
}
_CARD_NAME_LABEL = {"style": "Style name", "place": "Place name", "subject": "Subject name", "anatomy": "Name",
                    "face": "Name"}


def card_request(captions, tag, learn="style"):
    learn = norm_learn(learn)
    caps = []
    total = 0
    for c in captions:
        c = (c or "").strip()[:220]
        if not c:
            continue
        if total + len(c) > 7000 or len(caps) >= 60:
            break
        caps.append("- " + c)
        total += len(c)
    user = f"{_CARD_NAME_LABEL[learn]} chosen by the user: {tag or '-'}\nCaptions:\n" + "\n".join(caps)
    schema = {"type": "object", "properties": {"style": {"type": "string"}, "avoid": {"type": "string"},
                                               "summary": {"type": "string"}}, "required": ["style", "avoid", "summary"]}
    return _CARD_SYSTEM[learn], user, schema


def style_card_request(captions, tag):
    return card_request(captions, tag, "style")


def save_card(paths, name, tag, card, dataset_slug, n_images, learn="style"):
    learn = norm_learn(learn)
    d = own_lora_dir(paths)
    os.makedirs(d, exist_ok=True)
    fn = safe_folder_name(name or tag or dataset_slug, learn) + ".card.json"
    body = {"name": name or tag or dataset_slug, "tag": tag, "style": merge_prompt_lists(card.get("style", ""), ""),
            "avoid": merge_prompt_lists(card.get("avoid", ""), ""), "summary": (card.get("summary") or "")[:300],
            "dataset": dataset_slug, "images": n_images, "created": time.strftime("%Y-%m-%d %H:%M"), "type": "card",
            "learn": learn}
    with open(os.path.join(d, fn), "w", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False, indent=1)
    return os.path.join(d, fn), body


def save_style_card(paths, name, tag, card, dataset_slug, n_images):
    return save_card(paths, name, tag, card, dataset_slug, n_images, "style")


PERSON_WORDS = re.compile(r"\b(woman|women|man|men|girl|boy|person|people|portrait|face|faces|hand|hands|child|"
                          r"kid|lady|guy|couple|family|selfie|character|warrior|knight|dancer|model)\b", re.I)


def feedback_path(paths):
    return os.path.join(paths.root, "feedback", "ratings.jsonl")


def add_feedback(paths, image_path, meta, rating, score=None):
    p = feedback_path(paths)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    meta = meta or {}
    if score is not None:
        score = max(1, min(10, int(score)))
        rating = 1 if score >= 6 else (-1 if score <= 4 else 0)
    rec = {"path": os.path.abspath(image_path), "rating": int(rating), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
           "score": score,
           "prompt": meta.get("prompt", ""), "negative": meta.get("negative", ""), "model_key": meta.get("model_key", ""),
           "seed": meta.get("seed"), "width": meta.get("width"), "height": meta.get("height")}
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def load_feedback(paths, with_scores=False):
    out = {}
    try:
        with open(feedback_path(paths), encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    out[r["path"]] = r
                except Exception:
                    continue
    except OSError:
        return {}
    return {k: v for k, v in out.items() if v.get("rating") in (1, -1) or (with_scores and v.get("score"))}


def _norm_prompt(p):
    return re.sub(r"\s+", " ", (p or "").lower()).strip()


def feedback_training_data(paths, model_key="sd15", max_pairs_per_prompt=4):
    fb = [r for r in load_feedback(paths).values() if r.get("model_key") == model_key and os.path.exists(r["path"])]
    groups = {}
    for r in fb:
        groups.setdefault(_norm_prompt(r.get("prompt")), []).append(r)
    pairs, liked_single = [], []
    for _k, rs in groups.items():
        good = [r for r in rs if r["rating"] > 0]
        bad = [r for r in rs if r["rating"] < 0]
        made = 0
        for g in good:
            for b in bad:
                if made < max_pairs_per_prompt:
                    pairs.append((g, b))
                    made += 1
        if good and not bad:
            liked_single += good
    stats = {"liked": sum(1 for r in fb if r["rating"] > 0), "disliked": sum(1 for r in fb if r["rating"] < 0),
             "pairs": len(pairs)}
    return pairs, liked_single, stats


def judge_image(models_root, img, prompt=""):
    import numpy as np
    import cv2
    rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    parts = {"sharp": min(1.0, float(cv2.Laplacian(gray, cv2.CV_64F).var()) / 400.0)}
    dark, bright = float((gray < 12).mean()), float((gray > 243).mean())
    parts["exposure"] = max(0.0, 1.0 - (dark + bright) * 2.0)
    person = bool(PERSON_WORDS.search(prompt or ""))
    if person and detector_files_ok(models_root):
        try:
            det = get_detector(models_root)
            faces = det.faces(rgb, 0.3)
            parts["face"] = max((f[4] for f in faces), default=0.0)
            hands = det.hands(rgb, 0.5)
            if hands:
                parts["hand"] = sum(h[4] for h in hands) / len(hands)
        except Exception:
            pass
    weights = {"face": 0.5, "hand": 0.15, "sharp": 0.2, "exposure": 0.15}
    tw = sum(weights[k] for k in parts)
    score = sum(weights[k] * v for k, v in parts.items()) / tw if tw else 0.0
    return round(score, 4), parts


def collect_prompt_pool(paths, outdir, limit=300, model_key="sd15"):
    seen, pool = set(), []
    for r in load_feedback(paths, with_scores=True).values():
        if r.get("model_key") and r.get("model_key") != model_key:
            continue
        k = _norm_prompt(r.get("prompt"))
        if k and k not in seen:
            seen.add(k)
            pool.append(r["prompt"])
    try:
        from PIL import Image
        files = sorted(glob.glob(os.path.join(outdir, "*.png")), key=os.path.getmtime, reverse=True)[:limit]
        for f in files:
            try:
                with Image.open(f) as im:
                    meta = json.loads(im.info.get("ails", "{}"))
                if meta.get("model_key") == model_key and meta.get("prompt"):
                    k = _norm_prompt(meta["prompt"])
                    if k not in seen:
                        seen.add(k)
                        pool.append(meta["prompt"])
            except Exception:
                continue
    except Exception:
        pass
    return pool[:limit]


DEFAULT_SELF_PROMPTS = [
    "portrait of a smiling woman, detailed face, natural light, highly detailed",
    "a man waving his hand, upper body, detailed face, detailed hands",
    "a girl holding a cup of coffee with both hands, cafe, soft light",
    "close-up of two hands playing piano, detailed fingers",
    "an old man reading a book, detailed face and hands, warm light",
    "a dancer raising her arms, full body, studio lighting",
]


TRAIN_BASES = ("sd15", "sdxl", "flux2_klein_4b", "zimage_turbo")
TRAIN_SPECS = {
    "sd15": {"vram": 3.5, "res": 512, "fallback": (384,), "cpu_ok": True, "ram": 8},
    "sdxl": {"vram": 10.0, "res": 1024, "fallback": (768, 512), "cpu_ok": False, "ram": 16, "res_swap": 768},
    "flux2_klein_4b": {"vram": 12.0, "res": 512, "fallback": (384,), "cpu_ok": False, "ram": 24,
                       "base_repo": "black-forest-labs/FLUX.2-klein-base-4B", "base_name": "FLUX.2 [klein] base 4B",
                       "base_gb": 7.8, "license": "Apache-2.0", "sample_steps": 24, "sample_cfg": 4.0},
    "zimage_turbo": {"vram": 16.0, "res": 512, "fallback": (384,), "cpu_ok": False, "ram": 28,
                     "base_repo": "Tongyi-MAI/Z-Image", "base_name": "Z-Image (base)", "base_gb": 12.3,
                     "license": "Apache-2.0", "sample_steps": 28, "sample_cfg": 4.0},
}


FLUX3_TRAIN_SPEC = {"vram": 16.0, "res": 512, "fallback": (384,), "cpu_ok": False, "ram": 24, "sample_steps": 20,
                    "sample_cfg": 3.5}
_STATIC_TRAIN_BASES = TRAIN_BASES

SWAP_MIN_VRAM = 3.5


def is_flux3_model(model):
    return bool(model) and bool(model.get("modular")) and "Flux3" in str(model.get("class_name") or "")


def sync_train_bases(models):
    global TRAIN_BASES
    for k in [k for k in TRAIN_SPECS if k.startswith(CUSTOM_PREFIX)]:
        TRAIN_SPECS.pop(k, None)
        TRAIN_SUFFIX.pop(k, None)
    extra = []
    for m in models:
        if is_flux3_model(m):
            if m.get("distilled"):
                TRAIN_SPECS[m["key"]] = dict(FLUX3_TRAIN_SPEC, sample_steps=int((m.get("steps") or {}).get("detailed") or 16),
                                             sample_cfg=1.0)
                TRAIN_SUFFIX[m["key"]] = "flux3d"
            else:
                TRAIN_SPECS[m["key"]] = dict(FLUX3_TRAIN_SPEC)
                TRAIN_SUFFIX[m["key"]] = "flux3"
            extra.append(m["key"])
    TRAIN_BASES = _STATIC_TRAIN_BASES + tuple(extra)
    return TRAIN_BASES


def train_lora_base(key):
    return "flux3" if is_flux3_model(IMAGE_MODEL_BY_KEY.get(key)) else key


def train_note_key(key):
    return "flux3" if is_flux3_model(IMAGE_MODEL_BY_KEY.get(key)) else key


def train_ready(hw, key):
    sp = TRAIN_SPECS[key]
    if sp["cpu_ok"]:
        return True, ""
    if not hw.cuda_usable or hw.vram_gb < SWAP_MIN_VRAM - 0.3:
        return False, "vram"
    if hw.vram_gb >= sp["vram"] - 0.3:
        return True, ""
    if hw.ram_total_gb + 0.5 < sp["ram"]:
        return False, "ram"
    return True, "swap"


def train_base_dir(models_root, key):
    sp = TRAIN_SPECS[key]
    if sp.get("base_repo"):
        return os.path.join(models_root, "train", key)
    return image_model_dir(models_root, IMAGE_MODEL_BY_KEY[key])


def is_train_base_installed(models_root, key):
    if not TRAIN_SPECS[key].get("base_repo"):
        return is_image_model_installed(models_root, IMAGE_MODEL_BY_KEY[key])
    return os.path.exists(os.path.join(train_base_dir(models_root, key), MARKER))


def download_train_base(models_root, key, progress_cb=None, abort_event=None):
    from huggingface_hub import snapshot_download
    sp = TRAIN_SPECS[key]
    dest = train_base_dir(models_root, key)
    allow = ["transformer/*.json", "transformer/*.safetensors"]
    total = int(sp["base_gb"] * GB)
    try:
        infos = snapshot_download(sp["base_repo"], allow_patterns=allow, dry_run=True)
        total = sum((i.file_size or 0) for i in infos) or total
    except Exception:
        pass
    already = folder_size_bytes(dest) if os.path.isdir(dest) else 0
    check_space(models_root, max(0, total - already) / GB + 1.0)
    os.makedirs(dest, exist_ok=True)
    result = {"err": None}

    def _run():
        try:
            hf_snapshot_retry(abort_event, repo_id=sp["base_repo"], local_dir=dest, allow_patterns=allow,
                              max_workers=2)
        except Exception as e:
            result["err"] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    while t.is_alive():
        t.join(1.0)
        if progress_cb:
            progress_cb(folder_size_bytes(dest), total)
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
    if result["err"] is not None:
        err = result["err"]
        if isinstance(err, OSError) and getattr(err, "errno", None) == 28:
            raise DiskFullError(drive_label(models_root), total / GB, disk_free_gb(models_root))
        raise err
    if not os.path.exists(os.path.join(dest, "transformer", "config.json")):
        raise RuntimeError("transformer/config.json missing — download incomplete")
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
        json.dump({"repo": sp["base_repo"], "size_gb": round(folder_size_bytes(dest) / GB, 2),
                   "date": time.strftime("%Y-%m-%d %H:%M")}, f)
    copy_license_files(dest, {"license": sp.get("license", "")})
    return dest


def make_trainer(paths, key, device, rank, lr, resolution=None):
    model = IMAGE_MODEL_BY_KEY[key]
    path = image_model_dir(paths.models, model)
    if key == "sd15":
        return LoraTrainer(path, model, device, rank=rank, lr=lr, resolution=resolution)
    if key == "sdxl":
        return SDXLLoraTrainer(path, model, device, rank=rank, lr=lr, resolution=resolution)
    if is_flux3_model(model):
        return Flux3LoraTrainer(path, path, model, device, rank=rank, lr=lr, resolution=resolution)
    return FlowLoraTrainer(path, train_base_dir(paths.models, key), model, device, rank=rank, lr=lr,
                           resolution=resolution)
STYLE_RANK, PREF_RANK = 16, 8
OOM_RESERVE_GB = 3.5
STYLE_LR, PREF_LR = 1e-4, 1e-5

LEARN_KINDS = ("style", "place", "subject", "anatomy", "face")
LEARN_PRESETS = {
    "style":   {"icon": "🎨", "rank": 16, "lr": 1e-4, "noise_offset": 0.05, "views": ("c", "f")},
    "place":   {"icon": "🏙️", "rank": 16, "lr": 1e-4, "noise_offset": 0.03, "views": ("c", "a", "b")},
    "subject": {"icon": "🧸", "rank": 16, "lr": 1e-4, "noise_offset": 0.0, "views": ("c",)},
    "anatomy": {"icon": "🧍", "rank": 16, "lr": 5e-5, "noise_offset": 0.0, "views": ("c", "f")},
    "face":    {"icon": "👤", "rank": 16, "lr": 1e-4, "noise_offset": 0.0, "views": ("face",)},
}
FACE_PROMPT = "close-up face portrait"
FACE_MIN_PX = 40
FACE_BG_WEIGHT = 0.2


PLACE_PERSON_WEIGHT = 0.35
HIDE_FACE_SCORE = 0.45


def find_people(models_root, img):
    import numpy as np
    det = get_detector(models_root)
    rgb = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    return [(float(d[0]), float(d[1]), float(d[2]), float(d[3])) for d in det.faces(rgb, HIDE_FACE_SCORE)]


def hide_people(img, faces, body_weight=None):
    import numpy as np
    from PIL import ImageFilter
    W, H = img.size
    wmap = np.ones((H, W), np.float32)
    out = img.copy()
    for (x, y, w, h) in faces:
        cx, cy = x + w / 2.0, y + h / 2.0
        bx0, bx1 = int(max(0, cx - 1.8 * w)), int(min(W, cx + 1.8 * w))
        by0, by1 = int(max(0, y - 0.4 * h)), int(min(H, y + 8.0 * h))
        if bx1 > bx0 and by1 > by0:
            wmap[by0:by1, bx0:bx1] = np.minimum(wmap[by0:by1, bx0:bx1],
                                                PLACE_PERSON_WEIGHT if body_weight is None else body_weight)
        fx0, fx1 = int(max(0, cx - 0.8 * w)), int(min(W, cx + 0.8 * w))
        fy0, fy1 = int(max(0, cy - 0.95 * h)), int(min(H, cy + 0.8 * h))
        if fx1 > fx0 and fy1 > fy0:
            wmap[fy0:fy1, fx0:fx1] = 0.0
            region = out.crop((fx0, fy0, fx1, fy1))
            small = region.resize((max(1, region.width // 10), max(1, region.height // 10)))
            region = small.resize(region.size).filter(ImageFilter.GaussianBlur(max(3, max(region.size) // 6)))
            out.paste(region, (fx0, fy0))
    return out, wmap


def face_crop(img, box):
    import numpy as np
    W, H = img.size
    x, y, w, h = box
    cx, cy = x + w / 2.0, y + h / 2.0 - 0.1 * h
    side = max(1, min(int(round(max(w, h) * 2.4)), W, H))
    left = int(round(min(max(0, cx - side / 2.0), W - side)))
    top = int(round(min(max(0, cy - side / 2.0), H - side)))
    crop = img.crop((left, top, left + side, top + side))
    wmap = np.full((side, side), FACE_BG_WEIGHT, np.float32)
    fx0, fx1 = int(max(0, cx - 0.8 * w - left)), int(min(side, cx + 0.8 * w - left))
    fy0, fy1 = int(max(0, (y + h / 2.0) - 0.95 * h - top)), int(min(side, (y + h / 2.0) + 0.8 * h - top))
    if fx1 > fx0 and fy1 > fy0:
        wmap[fy0:fy1, fx0:fx1] = 1.0
    return crop, wmap


def _lora_sidecar(path):
    try:
        with open(os.path.splitext(path)[0] + ".json", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


TRAIN_SUFFIX = {"sd15": "sd15", "sdxl": "sdxl", "flux2_klein_4b": "flux2", "zimage_turbo": "zimage"}


class TrainVramError(RuntimeError):
    pass


def pick_lora_path(d, name, slug, learn, rank, base="sd15"):
    cands = [name, f"{name}_{learn}"] + [f"{name}_{learn}_{i}" for i in range(2, 100)]
    free = None
    for c in cands:
        p = os.path.join(d, c + ".safetensors")
        if os.path.exists(p):
            info = _lora_sidecar(p)
            if info.get("dataset") == slug and info.get("rank") == rank and \
                    norm_learn(info.get("learn") or info.get("type")) == learn and \
                    (info.get("base") or "sd15") == base:
                return p, info
        elif free is None and not os.path.exists(os.path.splitext(p)[0] + ".json"):
            free = p
    return free or os.path.join(d, f"{name}_{learn}_{int(time.time())}.safetensors"), {}


def norm_learn(kind):
    return kind if kind in LEARN_KINDS else "style"


def learn_icon(kind):
    return LEARN_PRESETS[norm_learn(kind)]["icon"]


def image_views(w, h, wanted):
    out = []
    long_ratio = max(w, h) / float(max(1, min(w, h)))
    for v in wanted:
        if v in ("a", "b") and long_ratio < 1.3:
            continue
        out.append(v)
    return out or ["c"]
DPO_BETA = 2500.0
PREF_LORA_NAME = "ails_tercih_sd15"


def ascii_name(text, maxlen=40):
    import hashlib
    import unicodedata
    tr = str.maketrans("ıİşŞğĞüÜöÖçÇ", "iIsSgGuUoOcC")
    s = unicodedata.normalize("NFKD", (text or "").translate(tr)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()[:maxlen].strip("_")
    if not s:
        s = "ails" + hashlib.sha1((text or "x").encode("utf-8")).hexdigest()[:6]
    return s


def ascii_trigger(tag, learn="style"):
    s = ascii_name(tag)
    return s + " style" if learn == "style" else s


def train_device(hw):
    return hw.device if (hw.cuda_usable and hw.vram_gb >= 3.5) else "cpu"


EMB_CACHE_BYTES = 256 * MB


def tensor_nbytes(obj):
    if obj is None:
        return 0
    if isinstance(obj, (tuple, list)):
        return sum(tensor_nbytes(o) for o in obj)
    try:
        return int(obj.numel() * obj.element_size())
    except Exception:
        return 0


def _lora_is_kohya(raw):
    for k in raw:
        if k.startswith(("lora_unet_", "lora_te", "lora_transformer")) or ".lora_down." in k or ".lora_up." in k:
            return True
    return False


def _lora_kohya_to_diffusers(raw, unet, flux):
    try:
        if flux:
            from diffusers.loaders.lora_conversion_utils import _convert_kohya_flux_lora_to_diffusers as fn
        elif unet:
            from diffusers.loaders.lora_conversion_utils import _convert_non_diffusers_lora_to_diffusers as fn
        else:
            from diffusers.loaders.lora_conversion_utils import _convert_non_diffusers_lora_to_diffusers as fn
        out = fn(raw)
    except Exception:
        return {}
    d = out[0] if isinstance(out, (tuple, list)) else out
    if not isinstance(d, dict):
        return {}
    pre = "unet." if unet else "transformer."
    return {k[len(pre):]: v for k, v in d.items() if k.startswith(pre)}


def _lora_to_peft(sd, unet):
    if not sd:
        return {}
    if any(".lora_A" in k or ".lora_B" in k for k in sd):
        return sd
    if unet:
        try:
            from diffusers.utils import convert_unet_state_dict_to_peft
            return convert_unet_state_dict_to_peft(sd)
        except Exception:
            return sd
    return sd


def _lora_peft_sd(raw, prefix, unet=False, flux=False):
    own = {k[len(prefix):]: v for k, v in raw.items() if k.startswith(prefix)}
    if own:
        return _lora_to_peft(own, unet)
    if _lora_is_kohya(raw):
        conv = _lora_kohya_to_diffusers(raw, unet, flux)
        return _lora_to_peft(conv, unet) if conv else {}
    stripped = {}
    for k, v in raw.items():
        kk = k
        for p in ("base_model.model.", "unet.", "transformer."):
            if kk.startswith(p):
                kk = kk[len(p):]
                break
        stripped[kk] = v
    return _lora_to_peft(stripped, unet)


def apply_lora_file(module, path, prefix, unet=False, flux=False):
    from safetensors.torch import load_file
    from peft import set_peft_model_state_dict
    sd = _lora_peft_sd(load_file(path), prefix, unet, flux)
    if not sd:
        return 0, {}
    res = set_peft_model_state_dict(module, sd, adapter_name="default")
    unexp = len(getattr(res, "unexpected_keys", []) or [])
    return max(0, len(sd) - unexp), sd


class LoraTrainer:
    def _cache_emb(self, text, emb, force=False):
        used = getattr(self, "_emb_cache_bytes", 0)
        b = tensor_nbytes(emb)
        if force or text == "" or len(self._emb_cache) < 2 or used + b <= EMB_CACHE_BYTES:
            self._emb_cache[text] = emb
            self._emb_cache_bytes = used + b

    def __init__(self, model_path, model, device, rank=STYLE_RANK, lr=STYLE_LR, resolution=None):
        torch = import_torch()
        import contextlib
        from diffusers import AutoencoderKL, UNet2DConditionModel, DDPMScheduler
        from transformers import CLIPTextModel, CLIPTokenizer
        from peft import LoraConfig
        self.torch, self._ctx = torch, contextlib
        self.device = torch.device(device)
        self.on_gpu = self.device.type == "cuda"
        self.wdtype = torch.float16 if self.on_gpu else torch.float32
        self.res = int(resolution or model["base_px"])
        kw = dict(torch_dtype=self.wdtype)
        variant = model.get("variant")

        def _load(cls, sub):
            try:
                return cls.from_pretrained(model_path, subfolder=sub, variant=variant, **kw) if variant \
                    else cls.from_pretrained(model_path, subfolder=sub, **kw)
            except (OSError, ValueError):
                return cls.from_pretrained(model_path, subfolder=sub, **kw)

        self.tokenizer = CLIPTokenizer.from_pretrained(model_path, subfolder="tokenizer")
        self.text_encoder = _load(CLIPTextModel, "text_encoder")
        self.vae = _load(AutoencoderKL, "vae")
        self.unet = _load(UNet2DConditionModel, "unet")
        self.noise_scheduler = DDPMScheduler.from_pretrained(model_path, subfolder="scheduler")
        for m in (self.text_encoder, self.vae, self.unet):
            m.requires_grad_(False)
        self.lora_config = LoraConfig(r=rank, lora_alpha=rank, init_lora_weights="gaussian",
                                      target_modules=["to_k", "to_q", "to_v", "to_out.0"])
        self.unet.add_adapter(self.lora_config)
        for p in self.unet.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        self.params = [p for p in self.unet.parameters() if p.requires_grad]
        try:
            self.unet.enable_gradient_checkpointing()
        except Exception:
            pass
        self.unet.to(self.device)
        self.unet.train()
        self.opt = torch.optim.AdamW(self.params, lr=lr, weight_decay=1e-2)
        self.scaler = torch.amp.GradScaler("cuda") if self.on_gpu else None
        self.pred_type = self.noise_scheduler.config.get("prediction_type", "epsilon")
        self.steps = 0
        self._emb_cache = {}
        self.noise_offset = 0.05
        try:
            self.vae_scale = 2 ** (len(self.vae.config.block_out_channels) - 1)
        except Exception:
            self.vae_scale = 8

    def _autocast(self):
        if self.on_gpu:
            return self.torch.autocast("cuda", dtype=self.torch.float16)
        return self._ctx.nullcontext()

    def _geometry(self, w, h, view):
        s = self.res / float(min(w, h))
        nw, nh = max(self.res, int(round(w * s))), max(self.res, int(round(h * s)))
        if view == "a":
            left, top = 0, 0
        elif view == "b":
            left, top = nw - self.res, nh - self.res
        else:
            left, top = (nw - self.res) // 2, (nh - self.res) // 2
        return nw, nh, left, top

    def _resize_source(self, img):
        from PIL import Image
        nw, nh, _, _ = self._geometry(img.width, img.height, "c")
        return img.convert("RGB").resize((nw, nh), Image.BICUBIC)

    def _prep(self, img, view="c", resized=False):
        import numpy as np
        from PIL import Image
        torch = self.torch
        if not resized:
            img = self._resize_source(img)
        _, _, left, top = self._geometry(img.width, img.height, view)
        img = img.crop((left, top, left + self.res, top + self.res))
        if view == "f":
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        arr = np.array(img, dtype=np.float32)
        arr /= 127.5
        arr -= 1.0
        return torch.from_numpy(arr).permute(2, 0, 1).unsqueeze(0)

    def _people_tensors(self, img, view, people):
        if view == "face":
            crop, wmap = face_crop(img, people[0])
            return self._prep(crop, "c"), self._prep_weight(wmap, "c")
        shown, wmap = hide_people(img, people, getattr(self, "person_weight", None))
        return self._prep(shown, view), self._prep_weight(wmap, view)

    def _prep_weight(self, wmap, view="c"):
        import numpy as np
        from PIL import Image
        torch = self.torch
        h, w = wmap.shape
        nw, nh, left, top = self._geometry(w, h, view)
        m = Image.fromarray((np.clip(wmap, 0, 1) * 255).astype("uint8"), "L").resize((nw, nh), Image.NEAREST)
        m = np.asarray(m.crop((left, top, left + self.res, top + self.res))).astype("float32") / 255.0
        if view == "f":
            m = m[:, ::-1]
        k = self.vae_scale
        n = self.res // k
        m = m[:n * k, :n * k].reshape(n, k, n, k).min(axis=(1, 3))
        return torch.from_numpy(np.ascontiguousarray(m)).view(1, 1, n, n).to(torch.float16)

    def encode_images(self, imgs, progress_cb=None, abort_event=None, skip_bad=False, with_weights=False):
        from PIL import Image
        torch = self.torch
        out, weights = [], []
        cached_path = cached_image = None
        self.vae.to(self.device)
        try:
            with torch.no_grad():
                for n, im in enumerate(imgs):
                    if abort_event is not None and abort_event.is_set():
                        raise AbortedError("user")
                    view, people = "c", None
                    if isinstance(im, tuple):
                        if len(im) == 3:
                            im, view, people = im
                        else:
                            im, view = im
                    wt = None
                    try:
                        if not isinstance(im, str) or im != cached_path or people is not None:
                            cached_path = cached_image = None
                        if isinstance(im, str) and people is None:
                            if cached_image is None:
                                with Image.open(im) as f:
                                    f.draft("RGB", (self.res * 2, self.res * 2))
                                    cached_image = self._resize_source(f)
                                cached_path = im
                            x = self._prep(cached_image, view, resized=True)
                            if cached_image.width * cached_image.height > 4194304:
                                cached_path = cached_image = None
                        elif isinstance(im, str):
                            with Image.open(im) as f:
                                x, wt = self._people_tensors(f.convert("RGB"), view, people)
                        elif people is not None:
                            x, wt = self._people_tensors(im.convert("RGB"), view, people)
                        else:
                            x = self._prep(im, view)
                    except Exception:
                        if not skip_bad:
                            raise
                        out.append(None)
                        weights.append(None)
                        continue
                    lat = self._encode_latent(x)
                    out.append(lat.to("cpu"))
                    weights.append(wt)
                    if progress_cb:
                        progress_cb(n + 1, len(imgs))
        finally:
            self.vae.to("cpu")
            free_gpu_memory()
        return (out, weights) if with_weights else out

    def _abort_cb(self, _pipe, _i, _t, kw):
        ab = getattr(self, "abort_event", None)
        if ab is not None and ab.is_set():
            raise AbortedError("user")
        return kw

    def _encode_latent(self, x):
        return self.vae.encode(x.to(self.device, self.wdtype)).latent_dist.sample() * self.vae.config.scaling_factor

    def _encode_text_on_device(self, text):
        torch = self.torch
        if text in self._emb_cache:
            return self._emb_cache[text]
        with torch.no_grad():
            ids = self.tokenizer(text, padding="max_length", max_length=self.tokenizer.model_max_length,
                                 truncation=True, return_tensors="pt").input_ids.to(self.device)
            emb = self.text_encoder(ids)[0].to("cpu")
        self._cache_emb(text, emb)
        return emb

    def encode_text(self, text):
        if text in self._emb_cache:
            return self._emb_cache[text]
        self.text_encoder.to(self.device)
        try:
            return self._encode_text_on_device(text)
        finally:
            self.text_encoder.to("cpu")

    def encode_texts(self, texts, progress_cb=None, sink=None):
        self.text_encoder.to(self.device)
        try:
            out = []
            ab = getattr(self, "abort_event", None)
            for n, t in enumerate(texts):
                if ab is not None and ab.is_set():
                    raise AbortedError("user")
                e = self._encode_text_on_device(t)
                if sink is not None:
                    sink(n, e)
                else:
                    out.append(e)
                if progress_cb:
                    progress_cb(n + 1, len(texts))
            return None if sink is not None else out
        finally:
            self.text_encoder.to("cpu")
            free_gpu_memory()

    def _target(self, lat, noise, t):
        if self.pred_type == "v_prediction":
            return self.noise_scheduler.get_velocity(lat, noise, t)
        return noise

    def _mse(self, pred, target):
        return ((pred.float() - target.float()) ** 2).mean()

    def _backward(self, loss):
        if self.scaler is not None:
            self.scaler.scale(loss).backward()
        else:
            loss.backward()

    def _opt_step(self):
        torch = self.torch
        if self.scaler is not None:
            self.scaler.unscale_(self.opt)
            torch.nn.utils.clip_grad_norm_(self.params, 1.0)
            self.scaler.step(self.opt)
            self.scaler.update()
        else:
            torch.nn.utils.clip_grad_norm_(self.params, 1.0)
            self.opt.step()
        self.opt.zero_grad(set_to_none=True)
        self.steps += 1

    def step_sft(self, lat, emb, noise=None, t=None, weight=None):
        torch = self.torch
        lat = lat.to(self.device, self.wdtype)
        emb = emb.to(self.device, self.wdtype)
        if noise is None:
            noise = torch.randn_like(lat)
            if self.noise_offset:
                noise = noise + self.noise_offset * torch.randn(lat.shape[0], lat.shape[1], 1, 1, device=lat.device,
                                                                dtype=lat.dtype)
        if t is None:
            t = torch.randint(0, self.noise_scheduler.config.num_train_timesteps, (lat.shape[0],), device=lat.device)
        noisy = self.noise_scheduler.add_noise(lat, noise, t.long())
        with self._autocast():
            pred = self.unet(noisy, t, emb).sample
        target = self._target(lat, noise, t)
        if weight is None:
            loss = self._mse(pred, target)
        else:
            w = weight.to(self.device, torch.float32)
            err = (pred.float() - target.float()) ** 2
            loss = (err * w).sum() / (w.sum() * err.shape[1]).clamp_min(1e-6)
        self._backward(loss)
        self._opt_step()
        return float(loss.detach())

    def dpo_terms(self, lat_w, lat_l, emb, noise, t):
        torch = self.torch
        noisy_w = self.noise_scheduler.add_noise(lat_w, noise, t)
        noisy_l = self.noise_scheduler.add_noise(lat_l, noise, t)
        tw, tl = self._target(lat_w, noise, t), self._target(lat_l, noise, t)
        with torch.no_grad(), self._autocast():
            m_w = self._mse(self.unet(noisy_w, t, emb).sample, tw)
            m_l = self._mse(self.unet(noisy_l, t, emb).sample, tl)
            self.unet.disable_adapters()
            try:
                r_w = self._mse(self.unet(noisy_w, t, emb).sample, tw)
                r_l = self._mse(self.unet(noisy_l, t, emb).sample, tl)
            finally:
                self.unet.enable_adapters()
        return noisy_w, noisy_l, tw, tl, m_w, m_l, r_w, r_l

    def step_dpo(self, lat_w, lat_l, emb, beta=DPO_BETA, noise=None, t=None, apply=True):
        torch = self.torch
        import torch.nn.functional as F
        lat_w = lat_w.to(self.device, self.wdtype)
        lat_l = lat_l.to(self.device, self.wdtype)
        emb = emb.to(self.device, self.wdtype)
        if noise is None:
            noise = torch.randn_like(lat_w)
        if t is None:
            t = torch.randint(0, self.noise_scheduler.config.num_train_timesteps, (1,), device=lat_w.device)
        t = t.long()
        noisy_w, noisy_l, tw, tl, m_w, m_l, r_w, r_l = self.dpo_terms(lat_w, lat_l, emb, noise, t)
        z = -0.5 * beta * ((m_w - m_l) - (r_w - r_l))
        loss = float(-F.logsigmoid(z))
        coef = float(0.5 * beta * torch.sigmoid(-z))
        if apply:
            with self._autocast():
                lw = self._mse(self.unet(noisy_w, t, emb).sample, tw)
            self._backward(coef * lw)
            with self._autocast():
                ll = self._mse(self.unet(noisy_l, t, emb).sample, tl)
            self._backward(-coef * ll)
            self._opt_step()
        return loss, 1.0 if float(z) > 0 else 0.0

    def lora_state(self):
        from peft.utils import get_peft_model_state_dict
        from diffusers.utils import convert_state_dict_to_diffusers
        return convert_state_dict_to_diffusers(get_peft_model_state_dict(self.unet))

    def save(self, out_path, info):
        from diffusers import StableDiffusionPipeline
        d, fn = os.path.split(out_path)
        os.makedirs(d, exist_ok=True)
        check_space(d, 0.2)
        part = fn + ".part"
        StableDiffusionPipeline.save_lora_weights(save_directory=d, unet_lora_layers=self.lora_state(),
                                                  weight_name=part, safe_serialization=True)
        os.replace(os.path.join(d, part), out_path)
        with open(os.path.splitext(out_path)[0] + ".json", "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        return out_path

    def load_state(self, path):
        n, _sd = apply_lora_file(self.unet, path, "unet.", unet=True)
        for p in self.unet.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        return n

    def sample(self, prompt, negative="", seed=1234, steps=20, cfg=7.0, size=None):
        torch = self.torch
        from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
        sched = DPMSolverMultistepScheduler.from_config(self.noise_scheduler.config, use_karras_sigmas=True,
                                                        algorithm_type="dpmsolver++")
        pipe = StableDiffusionPipeline(vae=self.vae, text_encoder=self.text_encoder, tokenizer=self.tokenizer,
                                       unet=self.unet, scheduler=sched, safety_checker=None, feature_extractor=None,
                                       requires_safety_checker=False)
        pipe.set_progress_bar_config(disable=True)
        size = int(size or self.res)
        self.vae.to(self.device)
        self.text_encoder.to(self.device)
        self.unet.eval()
        try:
            with torch.no_grad(), self._autocast():
                img = pipe(prompt, negative_prompt=negative or None, num_inference_steps=steps, guidance_scale=cfg,
                           width=size, height=size, generator=torch.Generator("cpu").manual_seed(int(seed)),
                           callback_on_step_end=self._abort_cb).images[0]
        finally:
            self.unet.train()
            self.vae.to("cpu")
            self.text_encoder.to("cpu")
            free_gpu_memory()
        return img

    def close(self):
        self.unet = self.vae = self.text_encoder = None
        self.opt = None
        free_gpu_memory()


class ParamSwapper:
    SMALL = 32 * MB
    MAX_UNIT = 400 * MB

    def __init__(self, model, device, budget_bytes, pin=True, small=None, max_unit=None, abort_event=None):
        torch = import_torch()
        self.abort_event = abort_event
        if small is not None:
            self.SMALL = small
        if max_unit is not None:
            self.MAX_UNIT = max_unit
        self.torch = torch
        self.device = torch.device(device)
        self.model = model
        self.handles = []
        self.units = []
        self.backward = False
        self.held = []
        seen = set()
        units = []
        nn = torch.nn
        holders = (nn.ModuleList, nn.ModuleDict)
        never_called = (nn.ModuleList, nn.ModuleDict, nn.ParameterList, nn.ParameterDict)

        def frozen_bytes(m, recurse=True):
            return sum(p.numel() * p.element_size() for p in m.parameters(recurse=recurse)
                       if not p.requires_grad and id(p) not in seen)

        def walk(m):
            own = [p for p in m.parameters(recurse=False) if not p.requires_grad and id(p) not in seen]
            total = frozen_bytes(m)
            if not isinstance(m, holders) and (total <= self.MAX_UNIT or not list(m.children())):
                ps = [p for p in m.parameters() if not p.requires_grad and id(p) not in seen]
                for p in ps:
                    seen.add(id(p))
                if ps:
                    units.append((m, ps))
                return
            if own:
                for p in own:
                    seen.add(id(p))
                units.append((m, own))
            for c in m.children():
                walk(c)

        walk(model)
        used = 0
        plan = []
        for m, ps in units:
            size = sum(p.numel() * p.element_size() for p in ps)
            keep = size <= self.SMALL or used + size <= budget_bytes or isinstance(m, never_called)
            if keep:
                used += size
            plan.append((m, ps, size, keep))
        if pin:
            need = sum(pinned_bytes(p.numel() * p.element_size()) for _m, ps, _s, keep in plan if not keep for p in ps)
            rt = ram_total_gb()
            cap = 0.20 * rt
            if rt >= 24:
                try:
                    cap = max(cap, min(0.35 * rt, ram_available_gb() - 8.0))
                except Exception:
                    pass
            pin = need < cap * GB
        for b in model.buffers():
            b.data = b.data.to(self.device)
        for p in model.parameters():
            if p.requires_grad:
                p.data = p.data.to(self.device)
        swapped_bytes = 0
        for m, ps, size, keep in plan:
            if keep:
                for p in ps:
                    p.data = p.data.to(self.device)
                continue
            pairs = []
            for p in ps:
                cpu = p.data.to("cpu")
                if pin:
                    try:
                        cpu = cpu.pin_memory()
                    except Exception:
                        pin = False
                p.data = cpu
                pairs.append((p, cpu))
            swapped_bytes += size
            self.units.append((m, pairs))
            self.handles.append(m.register_forward_pre_hook(self._make_pre(pairs)))
            self.handles.append(m.register_forward_hook(self._make_post(pairs)))
        self.resident_bytes = used
        self.swapped_bytes = swapped_bytes

    def _make_pre(self, pairs):
        dev = self.device

        def pre(_m, _args):
            ab = self.abort_event
            if ab is not None and ab.is_set():
                raise AbortedError("user")
            for p, cpu in pairs:
                p.data = cpu.to(dev, non_blocking=True)
            if self.backward:
                self.held.append(pairs)
        return pre

    def _make_post(self, pairs):
        def post(_m, _args, _out):
            if self.backward:
                return
            for p, cpu in pairs:
                p.data = cpu
        return post

    def new_region(self):
        if self.backward:
            self.release_held()

    def release_held(self):
        held, self.held = self.held, []
        for pairs in held:
            for p, cpu in pairs:
                p.data = cpu

    def remove(self, to="cpu"):
        for h in self.handles:
            h.remove()
        self.handles = []
        self.held = []
        self.backward = False
        for _m, pairs in self.units:
            for p, cpu in pairs:
                p.data = cpu
        self.units = []
        if to is not None:
            self.model.to(to)
        gc.collect()
        release_pinned_cache()


def pinned_bytes(n):
    n = int(n)
    return 1 << (n - 1).bit_length() if n > 1 else n


def release_pinned_cache():
    torch = sys.modules.get("torch")
    if torch is None:
        return
    for fn in ("_host_emptyCache", "_accelerator_emptyHostCache"):
        try:
            getattr(torch._C, fn)()
            return
        except Exception:
            continue


def gpu_free_bytes(device):
    torch = import_torch()
    try:
        free, _total = torch.cuda.mem_get_info(torch.device(device))
        return int(free)
    except Exception:
        return 0


def module_bytes(m):
    return sum(p.numel() * p.element_size() for p in m.parameters())


class SDXLLoraTrainer(LoraTrainer):

    def __init__(self, model_path, model, device, rank=STYLE_RANK, lr=STYLE_LR, resolution=None):
        torch = import_torch()
        import contextlib
        from diffusers import AutoencoderKL, UNet2DConditionModel, DDPMScheduler
        from transformers import CLIPTextModel, CLIPTextModelWithProjection, AutoTokenizer
        from peft import LoraConfig
        self.torch, self._ctx = torch, contextlib
        self.device = torch.device(device)
        self.on_gpu = self.device.type == "cuda"
        self.wdtype = torch.float16 if self.on_gpu else torch.float32
        self.res = int(resolution or TRAIN_SPECS["sdxl"]["res"])
        kw = dict(torch_dtype=self.wdtype)
        variant = model.get("variant")

        def _load(cls, sub, **extra):
            k = dict(kw, **extra)
            try:
                return cls.from_pretrained(model_path, subfolder=sub, variant=variant, **k) if variant \
                    else cls.from_pretrained(model_path, subfolder=sub, **k)
            except (OSError, ValueError):
                return cls.from_pretrained(model_path, subfolder=sub, **k)

        self.tokenizer = AutoTokenizer.from_pretrained(model_path, subfolder="tokenizer")
        self.tokenizer_2 = AutoTokenizer.from_pretrained(model_path, subfolder="tokenizer_2")
        self.text_encoder = _load(CLIPTextModel, "text_encoder")
        self.text_encoder_2 = _load(CLIPTextModelWithProjection, "text_encoder_2")
        self.vae = _load(AutoencoderKL, "vae", torch_dtype=torch.float32)
        self.unet = _load(UNet2DConditionModel, "unet")
        self.noise_scheduler = DDPMScheduler.from_pretrained(model_path, subfolder="scheduler")
        for m in (self.text_encoder, self.text_encoder_2, self.vae, self.unet):
            m.requires_grad_(False)
        self.lora_config = LoraConfig(r=rank, lora_alpha=rank, init_lora_weights="gaussian",
                                      target_modules=["to_k", "to_q", "to_v", "to_out.0"])
        self.unet.add_adapter(self.lora_config)
        for p in self.unet.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        self.params = [p for p in self.unet.parameters() if p.requires_grad]
        try:
            self.unet.enable_gradient_checkpointing()
        except Exception:
            pass
        self.unet.train()
        self._on_device = False
        self.swapper = None
        self.swap_info = None
        self.reserve = int(2.5 * GB)
        if self.on_gpu and resolution is None and \
                module_bytes(self.unet) + self.reserve > gpu_free_bytes(self.device):
            self.res = int(TRAIN_SPECS["sdxl"]["res_swap"])
        self.opt = torch.optim.AdamW(self.params, lr=lr, weight_decay=1e-2)
        self.scaler = torch.amp.GradScaler("cuda") if self.on_gpu else None
        self.pred_type = self.noise_scheduler.config.get("prediction_type", "epsilon")
        self.steps = 0
        self._emb_cache = {}
        self.noise_offset = 0.05
        try:
            self.vae_scale = 2 ** (len(self.vae.config.block_out_channels) - 1)
        except Exception:
            self.vae_scale = 8

    def _ensure_unet(self):
        if self._on_device:
            return
        self._on_device = True
        if not self.on_gpu:
            self.unet.to(self.device)
            return
        free_gpu_memory()
        free = gpu_free_bytes(self.device)
        if module_bytes(self.unet) + self.reserve <= free:
            self.unet.to(self.device)
            return
        self.swapper = ParamSwapper(self.unet, self.device, max(0, free - self.reserve),
                                    abort_event=getattr(self, "abort_event", None))
        self.swap_info = (self.swapper.resident_bytes / GB, self.swapper.swapped_bytes / GB)

    def prepare_device(self):
        self._ensure_unet()
        return self.swap_info

    def _encode_latent(self, x):
        return self.vae.encode(x.to(self.device, self.torch.float32)).latent_dist.sample() * self.vae.config.scaling_factor

    def _encode_text_on_device(self, text):
        torch = self.torch
        if text in self._emb_cache:
            return self._emb_cache[text]
        with torch.no_grad():
            embs = []
            pooled = None
            for tok, te in ((self.tokenizer, self.text_encoder), (self.tokenizer_2, self.text_encoder_2)):
                ids = tok(text, padding="max_length", max_length=tok.model_max_length, truncation=True,
                          return_tensors="pt").input_ids.to(self.device)
                out = te(ids, output_hidden_states=True)
                embs.append(out.hidden_states[-2])
                if te is self.text_encoder_2:
                    pooled = out[0]
            emb = (torch.cat(embs, dim=-1).to("cpu"), pooled.to("cpu"))
        self._cache_emb(text, emb)
        return emb

    def _te_to(self, dev):
        self.text_encoder.to(dev)
        self.text_encoder_2.to(dev)

    def encode_text(self, text):
        if text in self._emb_cache:
            return self._emb_cache[text]
        self._te_to(self.device)
        try:
            return self._encode_text_on_device(text)
        finally:
            self._te_to("cpu")

    def encode_texts(self, texts, progress_cb=None, sink=None):
        self._te_to(self.device)
        try:
            out = []
            ab = getattr(self, "abort_event", None)
            for n, t in enumerate(texts):
                if ab is not None and ab.is_set():
                    raise AbortedError("user")
                e = self._encode_text_on_device(t)
                if sink is not None:
                    sink(n, e)
                else:
                    out.append(e)
                if progress_cb:
                    progress_cb(n + 1, len(texts))
            return None if sink is not None else out
        finally:
            self._te_to("cpu")
            free_gpu_memory()

    def _added(self, pooled, n):
        torch = self.torch
        r = float(self.res)
        tid = torch.tensor([[r, r, 0.0, 0.0, r, r]] * n, device=self.device, dtype=self.wdtype)
        return {"text_embeds": pooled.to(self.device, self.wdtype), "time_ids": tid}

    def step_sft(self, lat, emb, noise=None, t=None, weight=None):
        torch = self.torch
        self._ensure_unet()
        prompt, pooled = emb
        lat = lat.to(self.device, self.wdtype)
        prompt = prompt.to(self.device, self.wdtype)
        if noise is None:
            noise = torch.randn_like(lat)
            if self.noise_offset:
                noise = noise + self.noise_offset * torch.randn(lat.shape[0], lat.shape[1], 1, 1, device=lat.device,
                                                                dtype=lat.dtype)
        if t is None:
            t = torch.randint(0, self.noise_scheduler.config.num_train_timesteps, (lat.shape[0],), device=lat.device)
        noisy = self.noise_scheduler.add_noise(lat, noise, t.long())
        with self._autocast():
            pred = self.unet(noisy, t, prompt, added_cond_kwargs=self._added(pooled, lat.shape[0])).sample
        target = self._target(lat, noise, t)
        if weight is None:
            loss = self._mse(pred, target)
        else:
            w = weight.to(self.device, torch.float32)
            err = (pred.float() - target.float()) ** 2
            loss = (err * w).sum() / (w.sum() * err.shape[1]).clamp_min(1e-6)
        self._backward(loss)
        self._opt_step()
        return float(loss.detach())

    def step_dpo(self, *a, **k):
        raise NotImplementedError("preference training is SD 1.5 only")

    def save(self, out_path, info):
        from diffusers import StableDiffusionXLPipeline
        d, fn = os.path.split(out_path)
        os.makedirs(d, exist_ok=True)
        check_space(d, 0.3)
        part = fn + ".part"
        StableDiffusionXLPipeline.save_lora_weights(save_directory=d, unet_lora_layers=self.lora_state(),
                                                    weight_name=part, safe_serialization=True)
        os.replace(os.path.join(d, part), out_path)
        with open(os.path.splitext(out_path)[0] + ".json", "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        return out_path

    def sample(self, prompt, negative="", seed=1234, steps=20, cfg=7.0, size=None):
        torch = self.torch
        from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler
        sched = DPMSolverMultistepScheduler.from_config(self.noise_scheduler.config, use_karras_sigmas=True,
                                                        algorithm_type="dpmsolver++")
        self._ensure_unet()
        dev = self.device
        cls = type("AilsSampleXL", (StableDiffusionXLPipeline,), {"_execution_device": property(lambda _s: dev)})
        pipe = cls(vae=self.vae, text_encoder=self.text_encoder, text_encoder_2=self.text_encoder_2,
                   tokenizer=self.tokenizer, tokenizer_2=self.tokenizer_2, unet=self.unet, scheduler=sched)
        pipe.set_progress_bar_config(disable=True)
        size = int(size or self.res)
        self.vae.to(self.device)
        self._te_to(self.device)
        self.unet.eval()
        try:
            with torch.no_grad(), self._autocast():
                img = pipe(prompt, negative_prompt=negative or None, num_inference_steps=steps, guidance_scale=cfg,
                           width=size, height=size, generator=torch.Generator("cpu").manual_seed(int(seed)),
                           callback_on_step_end=self._abort_cb).images[0]
        finally:
            self.unet.train()
            self.vae.to("cpu")
            self._te_to("cpu")
            free_gpu_memory()
        return img

    def close(self):
        if self.swapper is not None:
            try:
                self.swapper.remove(to=None)
            except Exception:
                pass
        self.swapper = None
        self.unet = self.vae = self.text_encoder = self.text_encoder_2 = None
        self.opt = None
        free_gpu_memory()


class FlowLoraTrainer(LoraTrainer):

    def __init__(self, model_path, base_dir, model, device, rank=STYLE_RANK, lr=STYLE_LR, resolution=None):
        torch = import_torch()
        import contextlib
        import importlib
        import diffusers
        import transformers
        from peft import LoraConfig
        self.torch, self._ctx = torch, contextlib
        self.key = model["key"]
        self.flux = self.key == "flux2_klein_4b"
        self.device = torch.device(device)
        self.on_gpu = self.device.type == "cuda"
        self.wdtype = torch.bfloat16 if self.on_gpu else torch.float32
        self.res = int(resolution or TRAIN_SPECS[self.key]["res"])
        self.res = max(64, self.res // 16 * 16)
        with open(os.path.join(model_path, "model_index.json"), encoding="utf-8") as f:
            idx = json.load(f)

        def cls_of(comp):
            lib, name = idx[comp]
            return getattr(diffusers if lib == "diffusers" else transformers, name)

        kw = dict(torch_dtype=self.wdtype)
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(model_path, subfolder="tokenizer")
        self.text_encoder = cls_of("text_encoder").from_pretrained(model_path, subfolder="text_encoder", **kw)
        self.vae = cls_of("vae").from_pretrained(model_path, subfolder="vae", **kw)
        tdir = base_dir if os.path.isdir(os.path.join(base_dir, "transformer")) else model_path
        self.transformer = cls_of("transformer").from_pretrained(tdir, subfolder="transformer", **kw)
        self.noise_scheduler = diffusers.FlowMatchEulerDiscreteScheduler.from_pretrained(model_path,
                                                                                          subfolder="scheduler")
        self._pipe_cls = cls_of_pipe = getattr(diffusers, idx["_class_name"])
        self._pipe_mod = importlib.import_module(cls_of_pipe.__module__)
        for m in (self.text_encoder, self.vae, self.transformer):
            m.requires_grad_(False)
        if self.flux:
            targets = ["to_q", "to_k", "to_v", "to_out.0", "add_q_proj", "add_k_proj", "add_v_proj", "to_add_out",
                       "to_qkv_mlp_proj"]
        else:
            targets = ["to_q", "to_k", "to_v", "to_out.0"]
        self.lora_config = LoraConfig(r=rank, lora_alpha=rank, init_lora_weights="gaussian", target_modules=targets)
        self.transformer.add_adapter(self.lora_config)
        for p in self.transformer.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        self.params = [p for p in self.transformer.parameters() if p.requires_grad]
        self.swapper = None
        self._enable_checkpointing(self.transformer)
        self.transformer.train()
        self._on_device = False
        self.swap_info = None
        self.reserve = int(2.0 * GB)
        self.opt = torch.optim.AdamW(self.params, lr=lr, weight_decay=1e-2)
        self.scaler = None
        self.pred_type = "flow"
        self.steps = 0
        self._emb_cache = {}
        self.noise_offset = 0.0
        vs = 2 ** (len(self.vae.config.block_out_channels) - 1)
        self.vae_scale = vs * 2 if self.flux else vs

    def _autocast(self):
        if self.on_gpu:
            return self.torch.autocast("cuda", dtype=self.torch.bfloat16)
        return self._ctx.nullcontext()

    def _enable_checkpointing(self, model):
        from torch.utils.checkpoint import checkpoint

        def run(module, *args):
            def fn(*a):
                sw = getattr(self, "swapper", None)
                if sw is not None:
                    sw.new_region()
                return module(*a)
            return checkpoint(fn, *args, use_reentrant=False)
        try:
            model.enable_gradient_checkpointing(gradient_checkpointing_func=run)
        except TypeError:
            try:
                model.enable_gradient_checkpointing()
            except Exception:
                pass
        except Exception:
            pass

    def _backward(self, loss):
        sw = self.swapper
        if sw is None:
            loss.backward()
            return
        sw.backward = True
        try:
            loss.backward()
        finally:
            sw.backward = False
            sw.release_held()

    def _ensure_transformer(self):
        if self._on_device:
            return
        self._on_device = True
        if not self.on_gpu:
            self.transformer.to(self.device)
            return
        free_gpu_memory()
        need = module_bytes(self.transformer)
        free = gpu_free_bytes(self.device)
        if need + self.reserve <= free:
            self.transformer.to(self.device)
            return
        self.swapper = ParamSwapper(self.transformer, self.device, max(0, free - self.reserve),
                                    abort_event=getattr(self, "abort_event", None))
        self.swap_info = (self.swapper.resident_bytes / GB, self.swapper.swapped_bytes / GB)

    def prepare_device(self):
        self._ensure_transformer()
        return self.swap_info

    def _encode_latent(self, x):
        torch = self.torch
        x = x.to(self.device, self.wdtype)
        if self.flux:
            lat = self.vae.encode(x).latent_dist.mode()
            lat = self._pipe_cls._patchify_latents(lat)
            mean = self.vae.bn.running_mean.view(1, -1, 1, 1).to(lat.device, lat.dtype)
            std = torch.sqrt(self.vae.bn.running_var.view(1, -1, 1, 1) + self.vae.config.batch_norm_eps).to(
                lat.device, lat.dtype)
            return (lat - mean) / std
        lat = self.vae.encode(x).latent_dist.sample()
        return (lat - self.vae.config.shift_factor) * self.vae.config.scaling_factor

    def _encode_text_on_device(self, text):
        torch = self.torch
        if text in self._emb_cache:
            return self._emb_cache[text]
        with torch.no_grad():
            if self.flux:
                msgs = [{"role": "user", "content": text}]
                t = self.tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                                       enable_thinking=False)
                ti = self.tokenizer(t, return_tensors="pt", padding="max_length", truncation=True, max_length=512)
                backbone = getattr(self.text_encoder, "model", self.text_encoder)
                out = backbone(input_ids=ti["input_ids"].to(self.device),
                               attention_mask=ti["attention_mask"].to(self.device),
                               output_hidden_states=True, use_cache=False)
                hs = torch.stack([out.hidden_states[k] for k in (9, 18, 27)], dim=1)
                b, ch, ln, d = hs.shape
                emb = hs.permute(0, 2, 1, 3).reshape(b, ln, ch * d).to("cpu", self.wdtype)
            else:
                msgs = [{"role": "user", "content": text}]
                t = self.tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                                       enable_thinking=True)
                ti = self.tokenizer([t], padding="max_length", max_length=512, truncation=True, return_tensors="pt")
                ids = ti.input_ids.to(self.device)
                mask = ti.attention_mask.to(self.device).bool()
                backbone = getattr(self.text_encoder, "model", self.text_encoder)
                hs = backbone(input_ids=ids, attention_mask=mask, output_hidden_states=True).hidden_states[-2]
                emb = hs[0][mask[0]].to("cpu", self.wdtype)
        self._cache_emb(text, emb)
        return emb

    def encode_text(self, text):
        if text in self._emb_cache:
            return self._emb_cache[text]
        if self.text_encoder is None:
            raise RuntimeError("text encoder already released")
        sw = self._te_on_device()
        try:
            return self._encode_text_on_device(text)
        finally:
            self._te_off(sw)

    def encode_texts(self, texts, progress_cb=None, sink=None):
        sw = self._te_on_device()
        try:
            out = []
            ab = getattr(self, "abort_event", None)
            for n, t in enumerate(texts):
                if ab is not None and ab.is_set():
                    raise AbortedError("user")
                e = self._encode_text_on_device(t)
                if sink is not None:
                    sink(n, e)
                else:
                    out.append(e)
                if progress_cb:
                    progress_cb(n + 1, len(texts))
            self._encode_text_on_device("")
            return None if sink is not None else out
        finally:
            self._te_off(sw)
            self.text_encoder = None
            free_gpu_memory()

    def _te_on_device(self):
        if not self.on_gpu:
            return None
        free_gpu_memory()
        need = module_bytes(self.text_encoder)
        free = gpu_free_bytes(self.device)
        if need + int(1.0 * GB) <= free:
            self.text_encoder.to(self.device)
            return None
        return ParamSwapper(self.text_encoder, self.device, max(0, free - int(1.5 * GB)), pin=False,
                            abort_event=getattr(self, "abort_event", None))

    def _te_off(self, sw):
        if sw is not None:
            sw.remove(to="cpu")
        elif self.text_encoder is not None:
            self.text_encoder.to("cpu")
        free_gpu_memory()

    def _sigmas(self, n, seq_len):
        torch = self.torch
        u = torch.sigmoid(torch.randn(n, device=self.device))
        if self.flux:
            mu = self._pipe_mod.compute_empirical_mu(image_seq_len=seq_len, num_steps=50)
        else:
            mu = self._pipe_mod.calculate_shift(seq_len)
        e = math.exp(mu)
        return (e / (e + (1.0 / u.clamp(1e-4, 1 - 1e-4) - 1.0))).clamp(1e-3, 1.0)

    def _predict(self, noisy, sigma, emb):
        torch = self.torch
        if self.flux:
            pc = self._pipe_cls
            tokens = pc._pack_latents(noisy)
            img_ids = pc._prepare_latent_ids(noisy).to(self.device)
            txt = emb.to(self.device, self.wdtype)
            txt_ids = pc._prepare_text_ids(txt).to(self.device)
            out = self.transformer(hidden_states=tokens.to(self.wdtype), timestep=sigma.to(self.wdtype), guidance=None,
                                   encoder_hidden_states=txt, txt_ids=txt_ids, img_ids=img_ids, return_dict=False)[0]
            b, c, h, w = noisy.shape
            return out.permute(0, 2, 1).reshape(b, c, h, w)
        x = [noisy[0].unsqueeze(1).to(self.wdtype)]
        cap = [emb.to(self.device, self.wdtype)]
        out = self.transformer(x, (1.0 - sigma).to(self.wdtype), cap, return_dict=False)[0]
        return -torch.stack([o.float() for o in out], dim=0).squeeze(2)

    def step_sft(self, lat, emb, noise=None, t=None, weight=None):
        torch = self.torch
        self._ensure_transformer()
        x0 = lat.to(self.device, torch.float32)
        if noise is None:
            noise = torch.randn_like(x0)
        seq = (x0.shape[2] * x0.shape[3]) if self.flux else (x0.shape[2] // 2) * (x0.shape[3] // 2)
        sigma = self._sigmas(x0.shape[0], seq) if t is None else t.to(self.device, torch.float32)
        s = sigma.view(-1, 1, 1, 1)
        noisy = (1.0 - s) * x0 + s * noise
        with self._autocast():
            pred = self._predict(noisy, sigma, emb)
        target = noise - x0
        if weight is None:
            loss = self._mse(pred, target)
        else:
            w = weight.to(self.device, torch.float32)
            if w.shape[-2:] != pred.shape[-2:]:
                w = torch.nn.functional.interpolate(w, size=pred.shape[-2:], mode="nearest")
            err = (pred.float() - target.float()) ** 2
            loss = (err * w).sum() / (w.sum() * err.shape[1]).clamp_min(1e-6)
        self._backward(loss)
        self._opt_step()
        return float(loss.detach())

    def step_dpo(self, *a, **k):
        raise NotImplementedError("preference training is SD 1.5 only")

    def lora_state(self):
        from peft.utils import get_peft_model_state_dict
        return get_peft_model_state_dict(self.transformer)

    def save(self, out_path, info):
        d, fn = os.path.split(out_path)
        os.makedirs(d, exist_ok=True)
        check_space(d, 0.5)
        part = fn + ".part"
        self._pipe_cls.save_lora_weights(save_directory=d, transformer_lora_layers=self.lora_state(),
                                         weight_name=part, safe_serialization=True)
        os.replace(os.path.join(d, part), out_path)
        with open(os.path.splitext(out_path)[0] + ".json", "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, indent=1)
        return out_path

    def load_state(self, path):
        n, _sd = apply_lora_file(self.transformer, path, "transformer.", flux=bool(getattr(self, "flux", False)))
        for p in self.transformer.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        return n

    def sample(self, prompt, negative="", seed=1234, steps=None, cfg=None, size=None):
        torch = self.torch
        sp = TRAIN_SPECS[self.key]
        steps = int(steps or sp["sample_steps"])
        cfg = float(sp["sample_cfg"] if cfg is None else cfg)
        pos = self.encode_text(prompt)
        neg = self.encode_text(negative or "")
        self._ensure_transformer()
        kwargs = dict(scheduler=self.noise_scheduler, vae=self.vae, text_encoder=None, tokenizer=self.tokenizer,
                      transformer=self.transformer)
        if self.flux:
            kwargs["is_distilled"] = False
        dev = self.device
        cls = type("AilsSamplePipe", (self._pipe_cls,), {"_execution_device": property(lambda _s: dev)})
        pipe = cls(**kwargs)
        pipe.set_progress_bar_config(disable=True)
        size = int(size or self.res)
        self.vae.to(self.device)
        self.transformer.eval()
        g = torch.Generator("cpu").manual_seed(int(seed))
        ab = getattr(self, "abort_event", None)

        def _cb(_p, _i, _t, kw):
            if ab is not None and ab.is_set():
                raise AbortedError("user")
            return kw
        try:
            with torch.no_grad(), self._autocast():
                if self.flux:
                    img = pipe(prompt_embeds=pos.to(self.device, self.wdtype),
                               negative_prompt_embeds=neg.to(self.device, self.wdtype), num_inference_steps=steps,
                               guidance_scale=cfg, width=size, height=size, generator=g,
                               callback_on_step_end=_cb).images[0]
                else:
                    img = pipe(prompt_embeds=[pos.to(self.device, self.wdtype)],
                               negative_prompt_embeds=[neg.to(self.device, self.wdtype)], num_inference_steps=steps,
                               guidance_scale=cfg, width=size, height=size, generator=g,
                               callback_on_step_end=_cb).images[0]
        finally:
            self.transformer.train()
            self.vae.to("cpu")
            free_gpu_memory()
        return img

    def close(self):
        if self.swapper is not None:
            try:
                self.swapper.remove(to=None)
            except Exception:
                pass
        self.swapper = None
        self.transformer = self.vae = self.text_encoder = None
        self.opt = None
        free_gpu_memory()


def flux3_recipe(folder):
    out = {"shift": 6.93, "rope": 0.5, "layers": (4, 8, 12, 16, 20, 24, 28, 32), "pad": 80}
    try:
        with open(os.path.join(folder, "config.json"), encoding="utf-8") as f:
            c = json.load(f) or {}
        out["shift"] = float((c.get("sampler") or {}).get("alpha") or out["shift"])
        out["rope"] = float((c.get("dit") or {}).get("image_rope_scale") or out["rope"])
        te = c.get("text_encoder") or {}
        if te.get("layers"):
            out["layers"] = tuple(int(x) for x in te["layers"])
        out["pad"] = int(te.get("pad_multiple") or out["pad"])
    except Exception:
        pass
    return out


def flux3_patchify(lat):
    b, c, h, w = lat.shape
    lat = lat.view(b, c, h // 2, 2, w // 2, 2).permute(0, 1, 3, 5, 2, 4)
    return lat.reshape(b, c * 4, h // 2, w // 2)


def flux3_image_ids(h, w, rope_scale=0.5):
    torch = import_torch()
    ids = torch.cartesian_prod(torch.arange(1), torch.arange(h), torch.arange(w), torch.tensor([0])).to(torch.float32)
    ids[:, 1:3] = ids[:, 1:3] * rope_scale
    return ids


def flux3_text_ids(seq_len):
    torch = import_torch()
    return torch.cartesian_prod(torch.arange(1), torch.arange(1), torch.arange(1),
                                torch.arange(int(seq_len))).to(torch.float32)


def flux3_prompt_embeds(text_encoder, tokenizer, prompt, device, max_len=8192, pad=80,
                        layers=(4, 8, 12, 16, 20, 24, 28, 32)):
    torch = import_torch()
    text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                         add_generation_prompt=True)
    real = tokenizer.tokenizer(text, return_tensors="pt", truncation=True, max_length=max_len)["input_ids"].shape[1]
    length = min(math.ceil(real / pad) * pad, max_len)
    enc = tokenizer.tokenizer(text, return_tensors="pt", padding="max_length", padding_side="right", truncation=True,
                              max_length=length)
    ids, mask = enc["input_ids"].to(device), enc["attention_mask"].to(device)
    pos = torch.arange(length, device=device)[None].masked_fill(mask == 0, 1)
    backbone = getattr(text_encoder, "model", text_encoder)
    out = backbone(input_ids=ids, attention_mask=mask, position_ids=pos, output_hidden_states=True, use_cache=False)
    hs = torch.stack([out.hidden_states[k] for k in layers], dim=1).to(dtype=text_encoder.dtype, device=device)
    b, n, ln, d = hs.shape
    return hs.permute(0, 2, 1, 3).reshape(b, ln, n * d)


class Flux3LoraTrainer(FlowLoraTrainer):
    TARGETS = ["to_q", "to_k", "to_v", "to_out.0", "ff.linear_in", "ff.linear_out"]
    MAX_TOKENS = 512

    def __init__(self, model_path, base_dir, model, device, rank=STYLE_RANK, lr=STYLE_LR, resolution=None):
        torch = import_torch()
        import contextlib
        import transformers
        from diffusers import AutoencoderKLFlux2
        from peft import LoraConfig
        self.torch, self._ctx = torch, contextlib
        self.key = model["key"]
        self.flux = False
        self.folder = model_path
        fm = flux3_flow_map(model_path)
        self.flow_map = bool(model.get("distilled")) if fm is None else fm
        self.device = torch.device(device)
        self.on_gpu = self.device.type == "cuda"
        self.wdtype = torch.bfloat16 if self.on_gpu else torch.float32
        self.res = max(64, int(resolution or TRAIN_SPECS[self.key]["res"]) // 16 * 16)
        rc = flux3_recipe(model_path)
        self.shift, self.rope_scale, self.layers, self.pad = rc["shift"], rc["rope"], rc["layers"], rc["pad"]
        comps = modular_component_dirs(model_path)
        self._tdir = comps.get("transformer", "transformer")
        self.tokenizer = _text_only_processor(model_path, comps.get("tokenizer", "text_encoder"))
        self.text_encoder = transformers.Qwen3VLForConditionalGeneration.from_pretrained(
            model_path, subfolder=comps.get("text_encoder", "text_encoder"), dtype=self.wdtype, local_files_only=True)
        te_body = getattr(self.text_encoder, "model", None)
        if getattr(te_body, "visual", None) is not None:
            te_body.visual = None
        self.vae = AutoencoderKLFlux2.from_pretrained(model_path, subfolder=comps.get("vae", "vae"),
                                                      torch_dtype=torch.float32, local_files_only=True)
        for m in (self.text_encoder, self.vae):
            m.requires_grad_(False)
        self.lora_config = LoraConfig(r=rank, lora_alpha=rank, init_lora_weights="gaussian", target_modules=self.TARGETS)
        self.lr = lr
        self.transformer = None
        self.params, self.opt = [], None
        self._resume_sd = None
        self._spipe = None
        self._on_device = False
        self.swapper = None
        self.swap_info = None
        self.reserve = int(2.0 * GB)
        self.scaler = None
        self.pred_type = "flow"
        self.steps = 0
        self._emb_cache = {}
        self.noise_offset = 0.0
        self.vae_scale = 2 ** (len(self.vae.config.block_out_channels) - 1) * 2
        from diffusers.modular_pipelines import Flux3ModularPipeline
        self._pipe_cls = Flux3ModularPipeline

    def _load_transformer(self):
        from diffusers import Flux3Transformer2DModel
        from peft import set_peft_model_state_dict
        torch = self.torch
        tr = Flux3Transformer2DModel.from_pretrained(self.folder, subfolder=self._tdir, torch_dtype=self.wdtype,
                                                     local_files_only=True)
        tr.requires_grad_(False)
        blocks = getattr(tr, "mode_blocks", None)
        if blocks is not None and "image_cond" in blocks:
            del blocks["image_cond"]
            gc.collect()
        tr.add_adapter(self.lora_config)
        if self._resume_sd is not None:
            set_peft_model_state_dict(tr, self._resume_sd, adapter_name="default")
            self._resume_sd = None
        for p in tr.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        self.params = [p for p in tr.parameters() if p.requires_grad]
        self._enable_checkpointing(tr)
        tr.train()
        self.transformer = tr
        self.opt = torch.optim.AdamW(self.params, lr=self.lr, weight_decay=1e-2)

    def _ensure_transformer(self):
        if self.transformer is None:
            if self.text_encoder is not None:
                self.text_encoder = None
                free_gpu_memory()
            self._load_transformer()
        FlowLoraTrainer._ensure_transformer(self)

    def _encode_latent(self, x):
        torch = self.torch
        vae = self.vae
        lat = vae.encode(x.to(self.device, vae.dtype)).latent_dist.mode()
        lat = flux3_patchify(lat)
        mean = vae.bn.running_mean.view(1, -1, 1, 1).to(lat.device, lat.dtype)
        std = torch.sqrt(vae.bn.running_var.view(1, -1, 1, 1) + vae.config.batch_norm_eps).to(lat.device, lat.dtype)
        return ((lat - mean) / std).to(self.wdtype)

    def _encode_text_on_device(self, text):
        torch = self.torch
        if text in self._emb_cache:
            return self._emb_cache[text]
        with torch.no_grad():
            emb = flux3_prompt_embeds(self.text_encoder, self.tokenizer, text, self.device, max_len=self.MAX_TOKENS,
                                      pad=self.pad, layers=self.layers)
        emb = emb.to("cpu", self.wdtype)
        self._cache_emb(text, emb)
        return emb

    def _sigmas(self, n, seq_len):
        torch = self.torch
        u = torch.sigmoid(torch.randn(n, device=self.device)).clamp(1e-4, 1 - 1e-4)
        return (self.shift * u / (1.0 + (self.shift - 1.0) * u)).clamp(1e-3, 1.0)

    def _predict(self, noisy, sigma, emb):
        b, c, h, w = noisy.shape
        tokens = noisy.flatten(2).transpose(1, 2).to(self.wdtype)
        txt = emb.to(self.device, self.wdtype)
        if txt.dim() == 2:
            txt = txt.unsqueeze(0)
        if txt.shape[0] != b:
            txt = txt.expand(b, -1, -1)
        img_ids = flux3_image_ids(h, w, self.rope_scale).to(self.device)
        txt_ids = flux3_text_ids(txt.shape[1]).to(self.device)
        extra = {"target_timestep": sigma.to(self.wdtype)} if getattr(self, "flow_map", False) else {}
        out = self.transformer(hidden_states=tokens, encoder_hidden_states=txt, timestep=sigma.to(self.wdtype),
                               img_ids=img_ids, txt_ids=txt_ids, return_dict=False, **extra)[0]
        return out.transpose(1, 2).reshape(b, c, h, w)

    def lora_state(self):
        from peft.utils import get_peft_model_state_dict
        if self.transformer is None:
            raise RuntimeError("transformer not loaded")
        return get_peft_model_state_dict(self.transformer)

    def load_state(self, path):
        from safetensors.torch import load_file
        sd = _lora_peft_sd(load_file(path), "transformer.", flux=True)
        if not sd:
            raise RuntimeError("unsupported LoRA format: " + os.path.basename(path))
        if self.transformer is None:
            self._resume_sd = sd
            return len(sd)
        from peft import set_peft_model_state_dict
        res = set_peft_model_state_dict(self.transformer, sd, adapter_name="default")
        for p in self.transformer.parameters():
            if p.requires_grad:
                p.data = p.data.float()
        return max(0, len(sd) - len(getattr(res, "unexpected_keys", []) or []))

    def _sample_pipe(self):
        if self._spipe is None:
            pipe = load_modular_pipeline({"file": self.folder, "class_name": "Flux3ModularPipeline",
                                          "distilled": bool(getattr(self, "flow_map", False))})
            strip_prompt_upsampler(pipe)
            for blocks in (getattr(pipe, "blocks", None), getattr(pipe, "_blocks", None)):
                subs = getattr(blocks, "sub_blocks", None)
                if subs is not None and "text_encoder" in subs:
                    subs.pop("text_encoder")
            dev = self.device
            pipe.__class__ = type("AilsFlux3Sample", (type(pipe),), {"_execution_device": property(lambda _s: dev)})
            self._spipe = pipe
        return self._spipe

    def sample(self, prompt, negative="", seed=1234, steps=None, cfg=None, size=None):
        torch = self.torch
        sp = TRAIN_SPECS.get(self.key) or FLUX3_TRAIN_SPEC
        steps = int(steps or sp["sample_steps"])
        cfg = float(sp["sample_cfg"] if cfg is None else cfg)
        pos = self.encode_text(prompt)
        neg = None if getattr(self, "flow_map", False) else self.encode_text(negative or "")
        self._ensure_transformer()
        pipe = self._sample_pipe()
        pipe.update_components(transformer=self.transformer, vae=self.vae)
        g0 = getattr(pipe, "guider", None)
        if g0 is not None and abs(float(getattr(g0, "guidance_scale", cfg)) - cfg) > 1e-6:
            pipe.update_components(guider=g0.new(guidance_scale=cfg))
        size = int(size or self.res) // 16 * 16
        ab = getattr(self, "abort_event", None)

        def _pre(_m, _a, _k):
            if ab is not None and ab.is_set():
                raise AbortedError("user")

        hook = self.transformer.register_forward_pre_hook(_pre, with_kwargs=True)
        self.vae.to(self.device)
        self.transformer.eval()
        g = torch.Generator("cpu").manual_seed(int(seed))
        try:
            with torch.no_grad(), self._autocast():
                kw = dict(prompt_embeds=pos.to(self.device, self.wdtype), num_inference_steps=steps, height=size,
                          width=size, generator=g, output="images")
                if neg is not None:
                    kw["negative_prompt_embeds"] = neg.to(self.device, self.wdtype)
                out = pipe(**kw)
        finally:
            hook.remove()
            self.transformer.train()
            self.vae.to("cpu")
            free_gpu_memory()
        return out[0] if isinstance(out, (list, tuple)) else out

    def close(self):
        self._spipe = None
        self._resume_sd = None
        FlowLoraTrainer.close(self)


class TrainStore:
    MIN_FREE_GB = 2.0

    def __init__(self, folder, budget):
        self.folder = folder
        self.budget = budget
        self.items = []
        self.on_disk = 0
        self.disk_bytes = 0

    def add(self, obj):
        b = tensor_nbytes(obj)
        if b <= self.budget["left"]:
            self.items.append(obj)
            self.budget["left"] -= b
            return len(self.items) - 1
        torch = import_torch()
        os.makedirs(self.folder, exist_ok=True)
        if self.on_disk % 64 == 0 and disk_free_gb(self.folder) < self.MIN_FREE_GB + b / GB:
            raise DiskFullError(drive_label(self.folder), self.MIN_FREE_GB, disk_free_gb(self.folder))
        p = os.path.join(self.folder, "%07d.pt" % len(self.items))
        torch.save(obj, p)
        self.items.append(p)
        self.on_disk += 1
        self.disk_bytes += b
        return len(self.items) - 1

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        o = self.items[i]
        if isinstance(o, str):
            return import_torch().load(o, map_location="cpu", weights_only=True)
        return o

    def close(self):
        self.items = []
        if os.path.isdir(self.folder):
            shutil.rmtree(self.folder, ignore_errors=True)


def train_ram_budget():
    try:
        import psutil
        avail = psutil.virtual_memory().available
    except Exception:
        avail = 8 * GB
    return int(max(0.5 * GB, min(avail * 0.30, 8 * GB)))


class NothingToTrainError(Exception):
    pass


def _open_rgb(path):
    from PIL import Image
    with Image.open(path) as im:
        im.load()
        return im.convert("RGB")


class _TrainClock:

    def __init__(self, minutes, checkpoint_min, abort_event, clock=time.time):
        self.clock = clock
        self.start = clock()
        self.limit = float(minutes) * 60.0 if minutes else None
        self.ck = max(1.0, float(checkpoint_min or 15)) * 60.0
        self.last_ck = self.start
        self.abort = abort_event

    def elapsed(self):
        return self.clock() - self.start

    def should_stop(self):
        if self.abort is not None and self.abort.is_set():
            return "stop"
        if self.limit is not None and self.elapsed() >= self.limit:
            return "time"
        return None

    def checkpoint_due(self):
        if self.clock() - self.last_ck >= self.ck:
            self.last_ck = self.clock()
            return True
        return False

    def fraction(self):
        return min(1.0, self.elapsed() / self.limit) if self.limit else None


def _train_progress(progress_cb, clock, steps):
    if progress_cb:
        f = clock.fraction()
        progress_cb(f, steps, clock.elapsed())


def item_tags_text(item):
    tags = item.get("tags") or ""
    if isinstance(tags, (list, tuple)):
        tags = ", ".join(str(x) for x in tags)
    cap = (item.get("caption") or "").lower()
    return ", ".join(t.strip() for t in str(tags).split(",") if t.strip() and t.strip().lower() not in cap)


TRAIN_SPEED_FILE = "train_speed.json"


def record_train_speed(paths, model_key, res, sec_per_step, steps, device=""):
    p = os.path.join(paths.logs, TRAIN_SPEED_FILE)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except Exception:
        d = {}
    d[f"{model_key}@{int(res)}"] = {"sec_per_step": round(float(sec_per_step), 4), "steps": int(steps),
                                     "device": str(device), "date": time.strftime("%Y-%m-%d %H:%M")}
    try:
        os.makedirs(paths.logs, exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        os.replace(tmp, p)
    except OSError:
        pass


def report_lora_health(trainer, log, msg):
    mods = [m for m in (getattr(trainer, "transformer", None), getattr(trainer, "unet", None)) if m is not None]
    try:
        st = lora_layer_stats(mods, "default") if mods else None
    except Exception:
        st = None
    if not st or not st["layers"]:
        return st
    if st["bad"]:
        log(msg("tr_log_lora_nan", bad=st["bad"], n=st["layers"]))
    elif st["maxb"] == 0.0 and not st["meta"] and st["zero"] == st["layers"]:
        log(msg("tr_log_lora_zero"))
    else:
        if st["zero"]:
            log(msg("tr_log_lora_partial", z=st["zero"], n=st["layers"]))
        if st["strength"] is not None:
            log(msg("tr_log_lora_effect", n=st["layers"] - st["zero"], e=100.0 * st["strength"]))
    return st


def run_style_training(paths, hw, slug, tag, minutes=None, checkpoint_min=15, sample_each=True, log_cb=None, msg=None,
                       progress_cb=None, abort_event=None, on_sample=None, model_key="sd15", resolution=None,
                       max_images=None, clock=time.time, sample_steps=20, learn=None, hide_faces=False, reserve_gb=None,
                       lightning_base=None, clock_cb=None):
    log = log_cb or (lambda s: None)
    msg = msg or (lambda k, **kw: k)
    model = IMAGE_MODEL_BY_KEY[model_key]
    if model_key not in TRAIN_BASES:
        raise RuntimeError("training is only supported for: " + ", ".join(TRAIN_BASES))
    data = load_dataset(paths, slug)
    if not data or not data["items"]:
        raise NothingToTrainError("empty dataset")
    learn = norm_learn(learn or data.get("learn"))
    preset = LEARN_PRESETS[learn]
    tag = (tag or data.get("tag") or data.get("name") or slug).strip()
    trigger = ascii_trigger(tag, learn)
    base_name = safe_folder_name(tag, learn) + ("" if model_key == "sd15" else "_" + TRAIN_SUFFIX[model_key])
    lora_dir = own_lora_dir(paths)
    os.makedirs(lora_dir, exist_ok=True)
    if lightning_base is not None:
        if model_key != "sd15":
            raise ValueError(model_key)
        base_name += "_lightning_sd15"
    lbase = train_lora_base(model_key)
    out, prev = pick_lora_path(lora_dir, base_name, slug, learn, preset["rank"], base=lbase)
    name = os.path.splitext(os.path.basename(out))[0]
    hide = bool(hide_faces) and learn in ("place", "anatomy")
    face_mode = learn == "face"
    if (hide or face_mode) and not (detector_files_ok(paths.models) and cv2_installed(paths)):
        raise RuntimeError("face detector is not installed (needed to " + ("find faces)" if face_mode else
                                                                           "hide faces)"))
    ok, _why = train_ready(hw, model_key)
    if not ok:
        raise TrainVramError((model_key, TRAIN_SPECS[model_key]["vram"], hw.vram_gb if hw.cuda_usable else 0.0))
    if TRAIN_SPECS[model_key].get("base_repo") and not is_train_base_installed(paths.models, model_key):
        raise RuntimeError("training base model is not installed: " + model_key)
    device = train_device(hw) if model_key == "sd15" else hw.device
    log(msg("tr_log_load_model", model=model["name"], device="GPU" if device != "cpu" else "CPU"))
    log(msg("tr_log_kind", kind=msg("learn_" + learn)))
    log(msg("tr_log_base", base=model["name"]))
    if name != base_name and os.path.exists(os.path.join(lora_dir, base_name + ".safetensors")):
        log(msg("tr_log_keep_old", old=base_name + ".safetensors", new=name + ".safetensors"))
    if lightning_base is not None:
        base_path, variant = lightning_base
        trainer = LoraTrainer(base_path, dict(model, variant=variant), device, rank=preset["rank"],
                              lr=preset["lr"], resolution=resolution)
    else:
        trainer = make_trainer(paths, model_key, device, rank=preset["rank"], lr=preset["lr"], resolution=resolution)
    if reserve_gb:
        trainer.reserve = int(float(reserve_gb) * GB)
    trainer.person_weight = 1.0 if learn == "anatomy" else None
    trainer.abort_event = abort_event
    trainer.noise_offset = preset["noise_offset"]
    if prev:
        try:
            trainer.load_state(out)
            log(msg("tr_log_resume", steps=prev.get("steps", 0)))
        except Exception:
            prev = {}
    from PIL import Image
    entries, texts = [], []
    n_img = n_faces = n_with = n_noface = 0
    items = data["items"] if not max_images else data["items"][:max_images]
    n_skip = sum(1 for it in items if it.get("train_skip"))
    if n_skip:
        items = [it for it in items if not it.get("train_skip")]
        log(msg("tr_log_ds_skip", n=n_skip))
    for it in items:
        if abort_event is not None and abort_event.is_set():
            raise AbortedError("user")
        p = dataset_item_path(paths, slug, it)
        try:
            with Image.open(p) as im:
                w, h = im.size
                people = find_people(paths.models, im) if (hide or face_mode) else None
        except Exception:
            continue
        if face_mode:
            big = [b for b in (people or []) if max(b[2], b[3]) >= FACE_MIN_PX]
            if not big:
                n_noface += 1
                continue
            n_img += 1
            entries.append((p, "face", [max(big, key=lambda b: b[2] * b[3])]))
            texts.append(trigger + ", " + FACE_PROMPT)
            continue
        n_img += 1
        if people:
            n_faces += len(people)
            n_with += 1
        cap = it.get("caption", "") or ""
        trig = "" if (trigger and cap.strip().lower().lstrip(",: ").startswith(trigger.lower())) else trigger
        text = ", ".join(x for x in (trig, cap, item_tags_text(it)) if x)
        for v in image_views(w, h, preset["views"]):
            entries.append((p, v, people or []) if hide else (p, v))
            texts.append(text)
    if face_mode:
        log(msg("tr_log_face_mode", n=n_img, skipped=n_noface))
    if not entries:
        raise NothingToTrainError("no readable images")
    log(msg("tr_log_encode", n=n_img) + ("" if len(entries) == n_img else "  " + msg("tr_log_views", v=len(entries))))
    if hide:
        log(msg("tr_log_faces_anatomy" if learn == "anatomy" else "tr_log_faces", faces=n_faces, images=n_with))
    shutil.rmtree(os.path.join(paths.tmp, "train_cache"), ignore_errors=True)
    cache_dir = os.path.join(paths.tmp, "train_cache", "%s_%d" % (ascii_name(slug, 24) or "data", int(time.time())))
    budget = {"left": train_ram_budget()}
    lat_store, emb_store = TrainStore(os.path.join(cache_dir, "lat"), budget), TrainStore(
        os.path.join(cache_dir, "txt"), budget)
    stores_closed = [False]

    def close_stores():
        if not stores_closed[0]:
            stores_closed[0] = True
            lat_store.close()
            emb_store.close()
            shutil.rmtree(cache_dir, ignore_errors=True)
    try:
        kept_texts = []
        disk_full = False
        told_disk = False
        chunk = 64
        for c0 in range(0, len(entries), chunk):
            part = entries[c0:c0 + chunk]
            lats, ws = trainer.encode_images(part, abort_event=abort_event, skip_bad=True, with_weights=True)
            for j, lat in enumerate(lats):
                if lat is None or (ws[j] is not None and float(ws[j].float().mean()) < 0.05):
                    continue
                try:
                    lat_store.add((lat, ws[j]))
                except DiskFullError:
                    disk_full = True
                    break
                kept_texts.append(texts[c0 + j])
                if lat_store.on_disk and not told_disk:
                    told_disk = True
                    log(msg("tr_log_disk_cache", path=cache_dir))
            del lats, ws
            if disk_full:
                log(msg("tr_log_disk_cap", n=len(lat_store), total=len(entries)))
                break
        if not len(lat_store):
            raise NothingToTrainError("no readable images")
        texts = kept_texts
        uniq, text_idx = {}, []
        for tx in texts:
            text_idx.append(uniq.setdefault(tx, len(uniq)))
        trainer.encode_texts(list(uniq), sink=lambda _n, e: emb_store.add(e))
    except BaseException:
        close_stores()
        trainer.close()
        raise
    sample_prompt = texts[0]
    if hasattr(trainer, "prepare_device"):
        sw = trainer.prepare_device()
        if sw:
            log(msg("tr_log_swap", gpu=sw[0], ram=sw[1]))
    base_steps = int(prev.get("steps", 0))
    info = {"name": tag, "tag": tag, "trigger": trigger, "base": lbase, "type": learn, "learn": learn,
            "dataset": slug, "images": n_img, "views": len(lat_store), "rank": preset["rank"], "res": trainer.res,
            "faces_hidden": hide, "face_only": face_mode,
            "preview_tags": ", ".join(w for _,w in _doc_freq_terms(texts[:128],list(_CARD_VOCAB.get(learn) or [])+["woman","man"])[:12]),
            "created": prev.get("created") or time.strftime("%Y-%m-%d %H:%M")}
    ck = _TrainClock(minutes, checkpoint_min, abort_event, clock)
    if clock_cb:
        clock_cb(ck)
    import random as _r
    losses = []
    log(msg("tr_log_train", trigger=trigger))

    def checkpoint(final=False, stopped=False):
        info.update(steps=base_steps + trainer.steps, updated=time.strftime("%Y-%m-%d %H:%M"),
                    loss=round(sum(losses[-200:]) / max(1, len(losses[-200:])), 5) if losses else None)
        if sample_each and not stopped:
            try:
                d = os.path.join(own_lora_dir(paths), name + "_samples")
                os.makedirs(d, exist_ok=True)
                sp = os.path.join(d, "step_%06d.png" % info["steps"])
                seed = _r.randrange(1, 2_000_000_000)
                prompt = _r.choice(texts) if texts else sample_prompt
                if prompt in uniq and prompt not in getattr(trainer, "_emb_cache", {prompt: 1}):
                    trainer._cache_emb(prompt, emb_store[uniq[prompt]], force=True)
                info["sample_seed"] = seed
                info["sample_prompt"] = prompt
                trainer.sample(prompt, seed=seed, steps=sample_steps).save(sp)
                info["sample"] = sp
                if on_sample:
                    on_sample(sp, info)
            except AbortedError:
                stopped = True
            except Exception as e:
                if is_oom_error(e):
                    log(msg("tr_log_sample_oom"))
                else:
                    raise
        trainer.save(out, info)
        log(msg("tr_log_saved_final" if final else "tr_log_saved", steps=info["steps"], loss=info.get("loss") or 0.0))
        if final:
            report_lora_health(trainer, log, msg)
        return stopped

    reason = None
    last_report = [0.0]

    def report(force=False):
        now = time.monotonic()
        if force or now - last_report[0] >= 1.0:
            last_report[0] = now
            _train_progress(progress_cb, ck, base_steps + trainer.steps)

    try:
        report(force=True)
        step_time = [0.0, 0]
        while True:
            reason = ck.should_stop()
            if reason:
                break
            i = _r.randrange(len(lat_store))
            lat_i, w_i = lat_store[i]
            try:
                t_step = time.perf_counter()
                losses.append(trainer.step_sft(lat_i, emb_store[text_idx[i]], weight=w_i))
                if trainer.steps > 3:
                    step_time[0] += time.perf_counter() - t_step
                    step_time[1] += 1
            except AbortedError:
                try:
                    trainer.opt.zero_grad(set_to_none=True)
                except Exception:
                    pass
                reason = "stop"
                break
            report()
            if trainer.steps % 200 == 0:
                log(msg("tr_log_step", steps=base_steps + trainer.steps,
                        loss=sum(losses[-200:]) / len(losses[-200:])))
            if ck.checkpoint_due():
                if checkpoint():
                    reason = "stop"
                    break
        report(force=True)
        if step_time[1] >= 20:
            sps = step_time[0] / step_time[1]
            info["sec_per_step"] = round(sps, 4)
            record_train_speed(paths, model_key, trainer.res, sps, step_time[1], device)
        if reason == "stop":
            log(msg("tr_log_stopping"))
        checkpoint(final=True, stopped=(reason == "stop"))
    finally:
        trainer.close()
        close_stores()
    info["stop_reason"] = reason
    info["path"] = out
    return info


def run_preference_training(paths, hw, minutes=None, checkpoint_min=15, sample_each=True, auto_judge=True,
                            prompt_pool=None, log_cb=None, msg=None, progress_cb=None, abort_event=None, on_sample=None,
                            resolution=None, clock=time.time, gen_steps=20, judge_margin=0.05, reserve_gb=None):
    log = log_cb or (lambda s: None)
    msg = msg or (lambda k, **kw: k)
    model = IMAGE_MODEL_BY_KEY["sd15"]
    pairs, singles, stats = feedback_training_data(paths, "sd15")
    if not pairs and not singles and not auto_judge:
        raise NothingToTrainError("no ratings")
    device = train_device(hw)
    log(msg("tr_log_load", device="GPU" if device != "cpu" else "CPU"))
    trainer = LoraTrainer(image_model_dir(paths.models, model), model, device, rank=PREF_RANK, lr=PREF_LR,
                          resolution=resolution)
    if reserve_gb:
        trainer.reserve = int(float(reserve_gb) * GB)
    out = os.path.join(own_lora_dir(paths), PREF_LORA_NAME + ".safetensors")
    prev = {}
    if os.path.exists(out):
        try:
            with open(os.path.splitext(out)[0] + ".json", encoding="utf-8") as f:
                prev = json.load(f)
            trainer.load_state(out)
            log(msg("tr_log_resume", steps=prev.get("steps", 0)))
        except Exception:
            prev = {}
    user_pairs, user_singles = [], []
    for g, b in pairs:
        try:
            lw, ll = trainer.encode_images([_open_rgb(g["path"]), _open_rgb(b["path"])])
            user_pairs.append((lw, ll, trainer.encode_text(g.get("prompt") or "")))
        except Exception:
            continue
    for s in singles:
        try:
            user_singles.append((trainer.encode_images([_open_rgb(s["path"])])[0], trainer.encode_text(s.get("prompt") or "")))
        except Exception:
            continue
    pool = [p for p in (prompt_pool or []) if p] or list(DEFAULT_SELF_PROMPTS)
    log(msg("tr_log_pref", pairs=len(user_pairs), singles=len(user_singles),
            judge=msg("on") if auto_judge else msg("off")))
    base_steps = int(prev.get("steps", 0))
    counters = {"judged": int(prev.get("judged", 0)), "user_steps": 0, "acc": []}
    info = {"name": "AILS tercih (SD 1.5)", "tag": "tercih", "trigger": "", "base": "sd15", "type": "preference",
            "rank": PREF_RANK, "res": trainer.res, "created": prev.get("created") or time.strftime("%Y-%m-%d %H:%M")}
    ck = _TrainClock(minutes, checkpoint_min, abort_event, clock)
    import random as _r

    def checkpoint(final=False):
        acc = counters["acc"][-100:]
        info.update(steps=base_steps + trainer.steps, judged=counters["judged"], pairs=len(user_pairs),
                    accuracy=round(sum(acc) / len(acc), 3) if acc else None, updated=time.strftime("%Y-%m-%d %H:%M"))
        if sample_each:
            try:
                d = os.path.join(own_lora_dir(paths), PREF_LORA_NAME + "_samples")
                os.makedirs(d, exist_ok=True)
                sp = os.path.join(d, "step_%06d.png" % info["steps"])
                seed = _r.randrange(1, 2_000_000_000)
                prompt = _r.choice(pool) if pool else pool[0]
                info["sample_seed"] = seed
                trainer.sample(prompt, seed=seed, steps=gen_steps).save(sp)
                info["sample"] = sp
                if on_sample:
                    on_sample(sp, info)
            except Exception as e:
                if is_oom_error(e):
                    log(msg("tr_log_sample_oom"))
                else:
                    raise
        trainer.save(out, info)
        if final:
            report_lora_health(trainer, log, msg)
        log(msg("tr_log_pref_saved", steps=info["steps"], judged=info["judged"],
                acc=(info["accuracy"] if info["accuracy"] is not None else 0.0) * 100.0))

    k = 0
    reason = None
    try:
        while True:
            reason = ck.should_stop()
            if reason:
                break
            did = False
            if user_pairs:
                w, lo, e = user_pairs[k % len(user_pairs)]
                _l, a = trainer.step_dpo(w, lo, e)
                counters["acc"].append(a)
                did = True
            if user_singles and k % 3 == 0:
                lat, e = user_singles[(k // 3) % len(user_singles)]
                trainer.step_sft(lat, e)
                did = True
            if auto_judge and (k % 2 == 0 or not did):
                prompt = _r.choice(pool)
                s1, s2 = _r.randrange(1, 2 ** 31 - 1), _r.randrange(1, 2 ** 31 - 1)
                ia = trainer.sample(prompt, seed=s1, steps=gen_steps)
                if ck.should_stop():
                    reason = ck.should_stop()
                    break
                ib = trainer.sample(prompt, seed=s2, steps=gen_steps)
                sa, _pa = judge_image(paths.models, ia, prompt)
                sb, _pb = judge_image(paths.models, ib, prompt)
                counters["judged"] += 1
                if abs(sa - sb) >= judge_margin:
                    win, lose = (ia, ib) if sa > sb else (ib, ia)
                    lw, ll = trainer.encode_images([win, lose])
                    _l, a = trainer.step_dpo(lw, ll, trainer.encode_text(prompt))
                    counters["acc"].append(a)
            k += 1
            _train_progress(progress_cb, ck, base_steps + trainer.steps)
            if ck.checkpoint_due():
                checkpoint()
        checkpoint(final=True)
    finally:
        trainer.close()
    info["stop_reason"] = reason
    info["path"] = out
    return info


PHONE_CSS = r'''
:root{--bg:#121212;--frm:#1e1e1e;--card:#181818;--txt:#fff;--lbl:#ccc;--btn:#333;--or:#D83B01;--gr:#00e676;--bl:#00aaff;--warn:#ffb74d;--red:#e53935}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
#ails{max-width:760px;margin:0 auto;padding:0 0 150px}
header{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:8px;padding:calc(10px + env(safe-area-inset-top)) 12px 10px;background:#0d0d0d;border-bottom:1px solid #2a2a2a}
header b{font-size:16px}
header .ver{color:#888;font-size:12px}
header .sp{flex:1}
.dot{width:10px;height:10px;border-radius:50%;background:#666;display:inline-block}
.dot.ok{background:var(--gr)}.dot.bad{background:var(--red)}.dot.busy{background:var(--warn)}
.ib{background:none;border:0;color:var(--txt);font-size:20px;padding:4px 8px}
nav{position:sticky;top:calc(45px + env(safe-area-inset-top));z-index:4;display:flex;background:#0d0d0d;border-bottom:1px solid #2a2a2a}
nav button{flex:1 1 0;min-width:0;background:none;border:0;color:#aaa;padding:10px 2px;font-size:12px;border-bottom:3px solid transparent;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
nav button.on{color:#fff;border-bottom-color:var(--or)}
section{display:none;padding:10px}
section.on{display:block}
.card{background:var(--card);border:1px solid #262626;border-radius:10px;padding:12px;margin:0 0 10px}
.card h3{margin:0 0 8px;font-size:14px;color:var(--bl);font-weight:600}
textarea,select,input[type=text],input[type=password],input[type=number]{width:100%;background:var(--frm);color:var(--txt);border:1px solid #333;border-radius:8px;padding:10px;font:inherit}
textarea{min-height:96px;resize:vertical}
textarea:disabled{background:var(--bg);color:#666}
.row{display:flex;gap:8px;align-items:center;margin:6px 0}
.row>label{min-width:96px;color:var(--lbl);font-size:13px}
.row>select,.row>input{flex:1}
.chk{display:flex;gap:8px;align-items:flex-start;margin:8px 0;color:var(--lbl);font-size:14px}
.chk input{width:20px;height:20px;margin:0;flex:none}
.hint{color:#888;font-size:12px;margin-top:6px}
.hint.warn{color:var(--warn)}
.big{display:block;width:100%;border:0;border-radius:10px;padding:15px;font-size:16px;font-weight:700;color:#fff;background:var(--or);margin:12px 0 0}
.big:disabled{background:var(--btn);color:#888}
.btn{background:var(--btn);color:#fff;border:0;border-radius:8px;padding:9px 12px;font-size:14px}
.btns{display:flex;flex-wrap:wrap;gap:8px}
.pick{display:flex;gap:8px;flex-wrap:wrap}
.prev{margin-top:8px;max-width:100%;max-height:300px;border-radius:8px;display:none}
.prev.on{display:block}
:root{--bg:#191a1c;--card:#252629;--frm:#303236;--btn:#383d40;--or:#10765f;--bl:#87dccb;--gr:#87dccb}
nav{overflow-x:auto;scrollbar-width:none}
nav button{flex:1 0 auto;padding:12px 10px}
.row>select,.row>input{min-width:0}
.stage{position:relative;line-height:0;margin:10px auto 0}
#pv_edit.on{margin:0;width:100%;height:auto;max-height:none}
#brush{position:absolute;inset:0;width:100%;height:100%;opacity:.55;touch-action:none;user-select:none}
#brushBox{margin-top:10px}
#brushToggle{width:100%}
#brushBox button[aria-pressed="true"]{background:var(--or);outline:1px solid var(--bl)}
#brushSize{accent-color:var(--bl)}
#brushTools .hint{margin-top:8px}
#retryJob{margin:12px}
.grid .it .saveImage{position:absolute;right:6px;bottom:6px;background:#121618dc}

input[type=range]{width:100%}
.lock{text-align:center;padding:24px 12px}
.lock p{color:var(--lbl)}
.lock a{display:inline-block;margin-top:8px;background:#ff424d;color:#fff;padding:10px 16px;border-radius:8px;text-decoration:none;font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.grid .it{position:relative;background:#000;border-radius:8px;overflow:hidden;aspect-ratio:1}
.grid .it img,.grid .it video{width:100%;height:100%;object-fit:cover}
.grid .it span{position:absolute;left:6px;bottom:6px;background:#000a;padding:2px 6px;border-radius:6px;font-size:12px}
.empty{color:#888;text-align:center;padding:30px 10px}
#job{position:fixed;left:0;right:0;bottom:0;z-index:6;background:#0d0d0d;border-top:1px solid #2a2a2a;padding:10px 12px calc(10px + env(safe-area-inset-bottom));display:none}
#job.on{display:block}
#job .bar{height:8px;background:#333;border-radius:4px;overflow:hidden}
#job .bar i{display:block;height:100%;width:0;background:var(--or);transition:width .4s}
#job .bar.ind i{width:30%;animation:ind 1.2s infinite linear}
#tr_bar{height:8px;background:#333;border-radius:4px;overflow:hidden}
#tr_bar i{display:block;height:100%;width:0;background:var(--or);transition:width .4s}
#tr_bar.ind i{width:30%;animation:ind 1.2s infinite linear}
@keyframes ind{0%{margin-left:-30%}100%{margin-left:100%}}
#job .t{display:flex;gap:8px;align-items:center;margin-top:8px;font-size:13px;color:var(--lbl)}
#job .t span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#job .t .btn{background:var(--red)}
#job .log{font-size:11px;color:#888;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#viewer{position:fixed;inset:0;z-index:9;background:#000;display:none;flex-direction:column}
#viewer.on{display:flex}
#viewer .m{flex:1;display:flex;align-items:center;justify-content:center;overflow:auto}
#viewer .m img,#viewer .m video{max-width:100%;max-height:100%}
#viewer .a{display:flex;flex-wrap:wrap;gap:8px;padding:10px 10px calc(10px + env(safe-area-inset-bottom));background:#0d0d0d}
#viewer .a .btn{flex:1 0 auto}
#toast{position:fixed;left:50%;bottom:calc(110px + env(safe-area-inset-bottom));transform:translateX(-50%);z-index:10;background:#333;color:#fff;padding:10px 14px;border-radius:8px;max-width:90%;display:none;font-size:14px}
#toast.on{display:block}
#toast.err{background:var(--red)}
.lora{display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid #262626}
.lora input[type=checkbox]{width:20px;height:20px}
.lora .n{flex:1;font-size:14px}
.lora input[type=number]{width:72px;padding:6px}
.sub{color:#888;font-size:12px}
'''

PHONE_JS = r'''
(function(){
var BASE="",KEY="",RESET=null,INFO=null,S={},LORAS=[],JOB=null,RESULTS=[],PICK={edit:null,video:null,up:null,vup:null,rf:null},OFF=0;
var EN={ph_tab_gen:"🖼 Generate",ph_tab_edit:"✏️ Edit",ph_tab_video:"🎬 Video",ph_tab_up:"⬆️ Upscale",ph_tab_res:"📁 Results",
ph_pick:"📷 From gallery",ph_last:"↩ Last result",ph_pro_only:"This part is in AI Local Image Studio PRO.",ph_get_pro:"Get PRO (one-time purchase)",
ph_offline:"The PC cannot be reached. Is it on, and is phone access enabled?",ph_busy:"The PC is busy with another job — waiting…",
ph_save:"💾 Save",ph_share:"↗ Share",ph_to_edit:"✏️ Edit",ph_to_video:"🎬 Video",ph_to_up:"⬆️ Upscale",ph_close:"✕",
ph_change_key:"🔑 Change key",ph_reload:"🔄 Reload",ph_no_results:"Results from this session appear here.",ph_img_up:"Picture × 2 (Real-ESRGAN)",
ph_video_up:"Video upscale",ph_last_video:"🎬 Last video on the PC",ph_pick_video:"🎞 Video from gallery",ph_too_big:"The file is too big to send (max {mb} MB).",
ph_err:"Error: {e}",ph_done:"Done.",ph_stopped:"Stopped.",ph_queued:"Waiting in the PC's queue…",ph_conn_lost:"Connection lost — retrying…",
ph_lora:"🧩 LoRA",ph_lora_none:"No LoRA for this model on the PC.",ph_need_image:"Choose a picture first.",ph_need_text:"Write something first.",
ph_up_scale:"Enlarge:",ph_up_kind:"Model:",ph_not_installed:"not downloaded on the PC",ph_seed_note:"Seed is random each time.",
ph_creat_cfg:"CFG ≈ {v}",ph_sending:"Sending…",ph_downloading:"Receiving the video…",ph_count:"Count:",ph_none_installed:"Nothing installed on the PC for this yet — download it on the PC first."};
function L(k,d,v){var s=S[k]||EN[k]||d||k;if(v){for(var a in v){s=s.split("{"+a+"}").join(v[a]);}}return s.replace(/\{[a-z_]+:[^}]*\}/g,"");}
function el(t,a){var e=document.createElement(t);a=a||{};for(var k in a){if(k==="text")e.textContent=a[k];else if(k==="html")e.innerHTML=a[k];else if(k.slice(0,2)==="on")e.addEventListener(k.slice(2),a[k]);else if(k==="cls")e.className=a[k];else e.setAttribute(k,a[k]);}for(var i=2;i<arguments.length;i++){var c=arguments[i];if(c==null)continue;if(Array.isArray(c))c.forEach(function(x){if(x!=null)e.appendChild(x);});else e.appendChild(typeof c==="string"?document.createTextNode(c):c);}return e;}
function $(id){return document.getElementById(id);}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms);});}
var store={get:function(k,d){try{var v=localStorage.getItem("ails_"+k);return v===null?d:JSON.parse(v);}catch(e){return d;}},set:function(k,v){try{localStorage.setItem("ails_"+k,JSON.stringify(v));}catch(e){}}};
function toast(msg,err){var t=$("toast");t.textContent=msg;t.className="on"+(err?" err":"");clearTimeout(toast.h);toast.h=setTimeout(function(){t.className="";},err?6000:2500);}
function api(path,opt){opt=opt||{};var h={"Authorization":"Bearer "+KEY};if(opt.body)h["Content-Type"]="application/json";
return fetch(BASE+path,{cache:"no-store",method:opt.method||"GET",headers:h,body:opt.body}).then(function(r){if(r.ok)return r;return r.text().then(function(t){var m=String(r.status);try{var j=JSON.parse(t);m=j.error||j.detail||m;}catch(e){}var er=new Error(m);er.status=r.status;throw er;});});}
function jget(p){return api(p).then(function(r){return r.json();});}
function jpost(p,b){return api(p,{method:"POST",body:JSON.stringify(b)}).then(function(r){return r.json();});}
function opt(sel,items,cur){sel.innerHTML="";items.forEach(function(it){var o=el("option",{value:it[0]},it[1]);if(it[2])o.disabled=true;sel.appendChild(o);});if(cur!=null&&items.some(function(it){return String(it[0])===String(cur)&&!it[2];}))sel.value=cur;}
function row(lbl,ctrl){return el("div",{cls:"row"},el("label",{},lbl),ctrl);}
function chk(id,lbl,on){var i=el("input",{type:"checkbox",id:id});i.checked=!!on;return el("label",{cls:"chk"},i,el("span",{},lbl));}
function card(title){var c=el("div",{cls:"card"});if(title)c.appendChild(el("h3",{},title));for(var i=1;i<arguments.length;i++)if(arguments[i])c.appendChild(arguments[i]);return c;}
function b64ToBlob(b64,type){var bin=atob(b64),n=bin.length,u=new Uint8Array(n);for(var i=0;i<n;i++)u[i]=bin.charCodeAt(i);return new Blob([u],{type:type});}
function blobToB64(blob){return new Promise(function(res,rej){var r=new FileReader();r.onload=function(){res(String(r.result).split(",")[1]);};r.onerror=rej;r.readAsDataURL(blob);});}
function loadImg(url){return new Promise(function(res,rej){var i=new Image();i.onload=function(){res(i);};i.onerror=rej;i.src=url;});}
function prepImage(file,max){max=max||2048;var u=URL.createObjectURL(file);return loadImg(u).then(function(img){var w=img.naturalWidth,h=img.naturalHeight,s=Math.min(1,max/Math.max(w,h));var c=document.createElement("canvas");c.width=Math.round(w*s);c.height=Math.round(h*s);c.getContext("2d").drawImage(img,0,0,c.width,c.height);URL.revokeObjectURL(u);return new Promise(function(r){c.toBlob(function(b){r(b);},"image/jpeg",0.95);});}).then(function(b){return blobToB64(b).then(function(x){return{b64:x,url:URL.createObjectURL(b),blob:b};});});}
function model(){var k=$("g_model").value;return(INFO.models||[]).filter(function(m){return m.key===k;})[0]||{};}
function cfgOf(c,m){var mp=m.cfg_map||[7.0,0.9];return Math.round(Math.max(1,mp[0]+(5-c)*mp[1])*10)/10;}
function proLock(){return card(null,el("div",{cls:"lock"},el("p",{},L("ph_pro_only")),el("a",{href:"https://www.patreon.com/GTEtemcan/posts/ai-local-image-176779143",target:"_blank",rel:"noopener"},L("ph_get_pro"))));}
function picker(key,accept,onpick,extra){var inp=el("input",{type:"file",accept:accept,style:"display:none"});var pv=el(accept.indexOf("video")===0?"video":"img",{cls:"prev",id:"pv_"+key,controls:"",playsinline:""});
inp.addEventListener("change",function(){var f=inp.files&&inp.files[0];if(!f)return;onpick(f,pv);inp.value="";});
var b=el("div",{cls:"pick"},el("button",{cls:"btn",onclick:function(){inp.click();}},accept.indexOf("video")===0?L("ph_pick_video"):L("ph_pick")),extra||null,inp);return el("div",{},b,pv);}
function setPick(key,v){if(key==="edit"&&$("brush"))resetBrush();PICK[key]=v;var pv=$("pv_"+key);if(pv){if(v&&v.url){pv.src=v.url;pv.className="prev on";}else{pv.removeAttribute("src");pv.className="prev";}}}
function imgPicker(key){return picker(key,"image/*",function(f){toast(L("ph_sending"));prepImage(f).then(function(v){setPick(key,v);}).catch(function(e){toast(L("ph_err",0,{e:e.message||e}),true);});},
el("button",{cls:"btn",onclick:function(){var r=RESULTS.filter(function(x){return x.kind==="image";})[0];if(!r){toast(L("ph_no_results"));return;}blobToB64(r.blob).then(function(b){setPick(key,{b64:b,url:r.url,blob:r.blob});});}},L("ph_last")));}
function saveForm(name,ids){var o={};ids.forEach(function(i){var e=$(i);if(!e)return;o[i]=e.type==="checkbox"?e.checked:e.value;});store.set("f_"+name,o);}
function loadForm(name,ids){var o=store.get("f_"+name,{});ids.forEach(function(i){var e=$(i);if(!e||!(i in o))return;if(e.type==="checkbox")e.checked=!!o[i];else{var v=o[i];if(e.tagName==="SELECT"&&![].some.call(e.options,function(x){return x.value===String(v)&&!x.disabled;}))return;e.value=v;}});}
var GEN_IDS=["g_text","g_llm","g_det","g_aspect","g_orient","g_res","g_count","g_model","g_quality","g_creat","g_neg"];
function buildGen(sec){
var m0=INFO.default_model;
var tx=el("textarea",{id:"g_text",placeholder:"…"});
var llm=chk("g_llm",L("use_llm"),INFO.llm&&INFO.llm.ok);if(!(INFO.llm&&INFO.llm.ok))llm.querySelector("input").disabled=true;
var asp=el("select",{id:"g_aspect"});opt(asp,(INFO.aspects||["1:1"]).map(function(a){return[a,a];}),"1:1");
var ori=el("select",{id:"g_orient"});opt(ori,[["landscape",L("orient_landscape")],["portrait",L("orient_portrait")]]);
var res=el("select",{id:"g_res"});opt(res,[["low",L("res_low")],["normal",L("res_normal")],["high",L("res_high")]],"normal");
var cnt=el("select",{id:"g_count"});opt(cnt,[1,2,3,4].map(function(n){return[n,String(n)];}),1);
var mdl=el("select",{id:"g_model"});opt(mdl,(INFO.models||[]).map(function(m){return[m.key,m.name];}),m0);
var q=el("select",{id:"g_quality"});opt(q,[["fast",L("q_fast")],["balanced",L("q_balanced")],["detailed",L("q_detailed")],["ultra",L("q_ultra")]],"balanced");
var cr=el("input",{type:"range",id:"g_creat",min:"1",max:"10",step:"1",value:"5"});var crl=el("div",{cls:"hint",id:"g_creat_l"});
var crw=el("div",{id:"g_creat_w"},row(L("adv_creativity"),cr),el("div",{cls:"hint"},L("adv_creat_low")+" ← → "+L("adv_creat_high")),crl);
var lb=el("button",{cls:"btn",id:"g_lora_b",onclick:function(){var b=$("g_loras");b.style.display=b.style.display==="none"?"block":"none";}},L("ph_lora"));
var lbox=el("div",{id:"g_loras",style:"display:none;margin-top:6px"});
var neg=el("textarea",{id:"g_neg",placeholder:"…"});var nh=el("div",{cls:"hint",id:"g_neg_h"});
var go=el("button",{cls:"big",id:"g_go",onclick:doGen},L("btn_start"));
var det=chk("g_det",L("use_detailer"),false);
sec.appendChild(card(L("sec1"),tx,llm,det));
sec.appendChild(card(L("sec3"),row(L("lbl_aspect"),asp),row(L("lbl_orient"),ori),row(L("lbl_res"),res),row(L("lbl_count"),cnt)));
sec.appendChild(card(L("sec4"),row(L("lbl_image_model"),mdl),row(L("adv_quality"),q),crw,el("div",{cls:"btns",style:"margin-top:8px"},lb),lbox));
sec.appendChild(card(L("sec5"),neg,nh));
sec.appendChild(go);
loadForm("gen",GEN_IDS);
function sync(){var m=model();var on=!!m.neg;neg.disabled=!on;nh.textContent=on?L("sec5_hint"):L("sec5_na",0,{name:m.name||""});nh.className="hint"+(on?"":" warn");
crw.style.display=m.cfg?"block":"none";crl.textContent=L("ph_creat_cfg",0,{v:cfgOf(+cr.value,m)});renderLoras();}
mdl.addEventListener("change",sync);cr.addEventListener("input",sync);sync();
GEN_IDS.forEach(function(i){var e=$(i);if(e)e.addEventListener("change",function(){saveForm("gen",GEN_IDS);});});
}
function renderLoras(){var box=$("g_loras");if(!box)return;var m=model(),sel=store.get("loras",{});box.innerHTML="";
var list=LORAS.filter(function(x){var c=(x.compat||{})[m.key];return c&&c!=="no";});
if(!list.length){box.appendChild(el("div",{cls:"hint"},L("ph_lora_none")));}
list.forEach(function(x){var s=sel[x.sha1]||{on:false,w:0.8};var c=el("input",{type:"checkbox"});c.checked=!!s.on;var w=el("input",{type:"number",step:"0.05",min:"-2",max:"2",value:String(s.w)});
function upd(){sel[x.sha1]={on:c.checked,w:parseFloat(w.value)||0.8};store.set("loras",sel);cntL();}
c.addEventListener("change",upd);w.addEventListener("change",upd);
box.appendChild(el("div",{cls:"lora"},c,el("div",{cls:"n"},x.name,x.trigger?el("div",{cls:"sub"},x.trigger):null),w));});
function cntL(){var n=list.filter(function(x){return(sel[x.sha1]||{}).on;}).length;$("g_lora_b").textContent=L("ph_lora")+(n?" ("+n+")":"");}cntL();}
function genBody(){var m=model(),sel=store.get("loras",{});var loras=LORAS.filter(function(x){var c=(x.compat||{})[m.key];return c&&c!=="no"&&(sel[x.sha1]||{}).on;}).map(function(x){return{sha1:x.sha1,name:x.name,weight:sel[x.sha1].w};});
return{phone:true,prompt:$("g_text").value.trim(),negative:m.neg?$("g_neg").value.trim():"",model:m.key,aspect:$("g_aspect").value,orient:$("g_orient").value,res:$("g_res").value,quality:$("g_quality").value,count:+$("g_count").value,use_llm:$("g_llm").checked,detailer:$("g_det").checked,creativity:+$("g_creat").value,seed:-1,loras:loras};}
function doGen(){var b=genBody();if(!b.prompt){toast(L("ph_need_text"));return;}saveForm("gen",GEN_IDS);runJob(function(){return jpost("/api/jobs",b);},"gen");}
var ED_IDS=["e_text","e_engine","e_strength","e_count","e_llm","e_region","e_skin"];
var strokes=[],activeStroke=null,painting=false,erasing=false;
function local(tr,en,de,ko){return ({tr:tr,de:de,ko:ko})[INFO.lang]||en;}
function strokeLine(c,s,a,b){
 var g=c.getContext("2d");
 g.globalCompositeOperation=s.erase?"destination-out":"source-over";
 g.strokeStyle="#ff354a";g.lineWidth=s.width;g.lineCap="round";
 g.beginPath();g.moveTo(a.x,a.y);g.lineTo(b.x+0.001,b.y);g.stroke();
}
function redraw(){
 var c=$("brush"),g=c.getContext("2d");
 g.clearRect(0,0,c.width,c.height);
 strokes.forEach(function(s){s.points.forEach(function(p,i){strokeLine(c,s,s.points[i-1]||p,p);});});
}
function togglePaint(enabled){
 painting=enabled;activeStroke=null;
 $("brush").style.pointerEvents=enabled?"auto":"none";
 $("brushToggle").setAttribute("aria-pressed",String(enabled));
 $("brushTools").hidden=!enabled;
}
function resetBrush(){
 strokes=[];erasing=false;togglePaint(false);
 $("erase").setAttribute("aria-pressed","false");
 var c=$("brush");c.width=c.height=1;
 $("brushBox").hidden=true;
}
function brushUI(){
 var pv=$("pv_edit"),c=el("canvas",{id:"brush"}),stage=el("div",{cls:"stage"});
 pv.parentNode.appendChild(stage);stage.appendChild(pv);stage.appendChild(c);
 var size=el("input",{id:"brushSize",type:"range",min:1,max:30,value:6});
 var box=el("div",{id:"brushBox"},el("button",{id:"brushToggle",cls:"btn",onclick:function(){togglePaint(!painting);}},L("ed_brush")),
 el("div",{id:"brushTools"},row(L("ed_brush_size"),size),el("div",{cls:"btns"},
 el("button",{id:"erase",cls:"btn",onclick:function(){erasing=!erasing;this.setAttribute("aria-pressed",String(erasing));}},local("Silgi","Eraser","Radierer","지우개")),
 el("button",{id:"undo",cls:"btn",onclick:function(){activeStroke=null;strokes.pop();redraw();}},local("Geri al","Undo","Zurück","실행 취소")),
 el("button",{id:"clearMask",cls:"btn",onclick:function(){activeStroke=null;strokes=[];redraw();}},L("ed_clear"))),
 el("div",{cls:"hint"},L("ed_brush_hint"))));
 stage.parentNode.appendChild(box);resetBrush();
 pv.onload=function(){
  if(!PICK.edit||pv.src!==PICK.edit.url)return;
  var scale=Math.min(1,2048/Math.max(pv.naturalWidth,pv.naturalHeight));
  c.width=Math.max(1,Math.round(pv.naturalWidth*scale));c.height=Math.max(1,Math.round(pv.naturalHeight*scale));
  box.hidden=false;
 };
 function point(e){var r=c.getBoundingClientRect();return {x:(e.clientX-r.left)*c.width/r.width,y:(e.clientY-r.top)*c.height/r.height};}
 c.onpointerdown=function(e){
  if(!painting||activeStroke||e.button!==0)return;
  e.preventDefault();if(c.hasPointerCapture||c.setPointerCapture){try{c.setPointerCapture(e.pointerId);}catch(_){}}
  var p=point(e);
  activeStroke={id:e.pointerId,width:Math.min(c.width,c.height)*Number(size.value)/100,erase:erasing,points:[p]};
  strokes.push(activeStroke);strokeLine(c,activeStroke,p,p);
 };
 c.onpointermove=function(e){
  var s=activeStroke;if(!s||e.pointerId!==s.id)return;
  var p=point(e);strokeLine(c,s,s.points[s.points.length-1],p);s.points.push(p);
 };
 c.onpointerup=c.onpointercancel=c.onlostpointercapture=function(e){if(activeStroke&&activeStroke.id===e.pointerId)activeStroke=null;};
}
function maskData(){
 var c=$("brush");
 if(!strokes.length)return "";
 var data=c.getContext("2d").getImageData(0,0,c.width,c.height).data;
 for(var i=3;i<data.length;i+=4)if(data[i]>96)return c.toDataURL("image/png").split(",")[1];
 return "";
}


function buildEdit(sec){var f=INFO.features||{};if(!f.edit){sec.appendChild(proLock());return;}
var E=INFO.edit||{};var eng=el("select",{id:"e_engine"});opt(eng,(E.engines||[]).map(function(x){return[x.key,x.name+(x.installed?"":" — "+L("ph_not_installed")),!x.installed];}),E.default);
var st=el("select",{id:"e_strength"});opt(st,[["low",L("ed_str_low")],["mid",L("ed_str_mid")],["high",L("ed_str_high")]],"mid");
var cnt=el("select",{id:"e_count"});opt(cnt,[1,2,3,4].map(function(n){return[n,String(n)];}),1);
sec.appendChild(card(L("ed_sec_image"),imgPicker("edit")));brushUI();
sec.appendChild(card(L("ed_sec_prompt"),el("textarea",{id:"e_text",placeholder:L("ed_examples")}),chk("e_llm",L("ed_use_llm"),INFO.llm&&INFO.llm.ok),chk("e_region",L("ed_auto_region"),true),chk("e_skin",L("ed_keep_skin"),true)));
sec.appendChild(card(null,row(L("ed_engine"),eng),row(L("ed_strength"),st),row(L("ed_count"),cnt)));
sec.appendChild(el("button",{cls:"big",onclick:doEdit},L("ed_btn_edit")));
if(f.expand){var dirs=el("div",{cls:"btns"},[["l","ed_ph_left"],["r","ed_ph_right"],["t","ed_ph_top"],["b","ed_ph_bottom"]].map(function(d){return chk("x_"+d[0],L(d[1]),d[0]==="r");}));
var am=el("select",{id:"x_amt"});opt(am,[["0.1","10%"],["0.25","25%"],["0.5","50%"],["0.75","75%"],["1","100%"]],"0.25");
sec.appendChild(card(L("ed_ph_exp_title"),el("div",{cls:"hint"},L("ed_ph_exp_hint")),row(L("ed_ph_exp_dirs"),dirs),row(L("ed_ph_exp_amount"),am),el("button",{cls:"big",onclick:doExpand},L("ed_ph_exp_btn"))));}
if(!(INFO.llm&&INFO.llm.ok))$("e_llm").disabled=true;
loadForm("edit",ED_IDS);ED_IDS.forEach(function(i){var e=$(i);if(e)e.addEventListener("change",function(){saveForm("edit",ED_IDS);});});}
function doExpand(){var p=PICK.edit;if(!p){toast(L("ph_need_image"));return;}var eng=$("e_engine").value;if(!eng){toast(L("ph_none_installed"),true);return;}
var e=((INFO.edit||{}).engines||[]).filter(function(x){return x.key===eng;})[0]||{};if(e.expand===false){toast(L("ph_none_installed"),true);return;}
var d=["l","r","t","b"].filter(function(k){var c=$("x_"+k);return c&&c.checked;});if(!d.length){toast(L("ed_ph_exp_dirs"),true);return;}
var b={_kind:"expand",_input_png:p.b64,text:$("e_text").value.trim(),engine:eng,dirs:d,amount:parseFloat($("x_amt").value)||0.25,use_llm:$("e_llm").checked};
runJob(function(){return jpost("/api/op",b);},"expand");}
function doEdit(){var p=PICK.edit;if(!p){toast(L("ph_need_image"));return;}var t=$("e_text").value.trim();if(!t){toast(L("ph_need_text"));return;}if(!$("e_engine").value){toast(L("ph_none_installed"),true);return;}saveForm("edit",ED_IDS);
var b={_kind:"edit",_input_png:p.b64,text:t,engine:$("e_engine").value,strength:$("e_strength").value,count:+$("e_count").value,use_llm:$("e_llm").checked,auto_region:$("e_region").checked,keep_skin:$("e_skin").checked};
var mask=maskData();
if(mask){b.mask_png=mask;b.auto_region=false;}
else if(painting){toast(L("ed_brush_hint"),true);return;}
runJob(function(){return jpost("/api/op",b);},"edit");}
var VD_IDS=["v_text","v_model","v_sec","v_quality","v_res","v_motion","v_llm","v_mem","v_up"];
function buildVideo(sec){var f=INFO.features||{};if(!f.video){sec.appendChild(proLock());return;}
var V=INFO.video||{};var md=el("select",{id:"v_model"});opt(md,(V.models||[]).map(function(x){return[x.key,x.name+(x.installed?"":" — "+L("ph_not_installed")),!x.installed];}),V.default);
var sc=el("select",{id:"v_sec"});opt(sc,(V.seconds||[3,5,8]).map(function(n){return[n,String(n)];}),5);
var q=el("select",{id:"v_quality"});opt(q,[["draft",L("vd_q_draft")],["fast",L("vd_q_fast")],["balanced",L("vd_q_balanced")],["detailed",L("vd_q_detailed")]],"balanced");
var r=el("select",{id:"v_res"});opt(r,[["mini",L("vd_res_mini")],["low",L("vd_res_low")],["normal",L("vd_res_normal")]],"normal");
var mo=el("select",{id:"v_motion"});opt(mo,[["low",L("vd_mo_low","Calm")],["mid",L("vd_mo_mid","Normal")],["high",L("vd_mo_high","Lively")]],"mid");
var up=el("select",{id:"v_up"});opt(up,[["off",L("vd_up_off")]].concat(V.upscale?[["2","2×"],["4","4×"]]:[]),"off");
sec.appendChild(card(L("vd_sec_image"),imgPicker("video")));
sec.appendChild(card(L("vd_sec_prompt"),el("textarea",{id:"v_text",placeholder:L("vd_prompt_hint")}),chk("v_llm",L("vd_use_llm"),INFO.llm&&INFO.llm.ok)));
sec.appendChild(card(L("vd_sec_settings"),row(L("vd_model"),md),row(L("vd_duration"),sc),row(L("vd_quality"),q),row(L("vd_res"),r),row(L("vd_motion"),mo),row(L("vd_up_scale"),up)));
sec.appendChild(card(L("vd_sec_cons"),chk("v_mem",L("vd_memory"),true)));
sec.appendChild(el("button",{cls:"big",onclick:doVideo},L("vd_btn_go")));
if(!(INFO.llm&&INFO.llm.ok))$("v_llm").disabled=true;
loadForm("video",VD_IDS);VD_IDS.forEach(function(i){var e=$(i);if(e)e.addEventListener("change",function(){saveForm("video",VD_IDS);});});}
function doVideo(){var p=PICK.video;if(!p){toast(L("ph_need_image"));return;}var t=$("v_text").value.trim();if(!t){toast(L("ph_need_text"));return;}if(!$("v_model").value){toast(L("ph_none_installed"),true);return;}saveForm("video",VD_IDS);
var b={_kind:"video",_input_png:p.b64,text:t,model:$("v_model").value,seconds:+$("v_sec").value,quality:$("v_quality").value,res:$("v_res").value,motion:$("v_motion").value,use_llm:$("v_llm").checked,memory:$("v_mem").checked,up_after:$("v_up").value};
runJob(function(){return jpost("/api/op",b);},"video");}
function buildRefine(sec){var f=INFO.features||{},R=INFO.refine||{};if(!f.refine)return;
var md=el("select",{id:"r_model"});opt(md,(R.models||[]).map(function(m){return[m.key,m.name];}),R.default);
var st=el("select",{id:"r_str"});opt(st,[["low",L("rf_ph_low")],["mid",L("rf_ph_mid")],["high",L("rf_ph_high")]],"mid");
var c=card(L("rf_ph_title"),el("div",{cls:"hint"},L("rf_ph_hint")),imgPicker("rf"),el("div",{cls:"btns"},chk("r_face",L("rf_ph_face"),true),chk("r_hand",L("rf_ph_hand"),false)),row(L("rf_ph_strength"),st),row(L("rf_ph_model"),md),el("button",{cls:"big",onclick:doRefine},L("rf_ph_btn")));
if(!(R.models||[]).length)c.appendChild(el("div",{cls:"hint warn"},L("ph_none_installed")));sec.appendChild(c);}
function doRefine(){var p=PICK.rf;if(!p){toast(L("ph_need_image"));return;}var k=[];if($("r_face").checked)k.push("face");if($("r_hand").checked)k.push("hand");if(!k.length){toast(L("rf_ph_kind"),true);return;}
if(!$("r_model").value){toast(L("ph_none_installed"),true);return;}
runJob(function(){return jpost("/api/op",{_kind:"refine",_input_png:p.b64,kinds:k,strength:$("r_str").value,model:$("r_model").value});},"refine");}
function buildUp(sec){var f=INFO.features||{};buildRefine(sec);
var c1=card(L("ph_img_up"),imgPicker("up"),el("button",{cls:"big",onclick:doUpImg},L("btn_upscale")));if(!f.upscale){c1.appendChild(el("div",{cls:"hint warn"},L("ph_none_installed")));}
sec.appendChild(c1);
if(!f.vupscale){var c=card(L("ph_video_up"));c.appendChild(proLock());sec.appendChild(c);return;}
var U=INFO.vupscale||{};var k=el("select",{id:"u_kind"});opt(k,(U.kinds||[]).map(function(x){return[x.key,x.name+(x.installed?"":" — "+L("ph_not_installed")),!x.installed];}),U.default);
var s=el("select",{id:"u_scale"});opt(s,[["2","2×"],["4","4×"]],"2");
var vp=picker("vup","video/*",function(f,pv){var mx=INFO.max_upload_mb||70;if(f.size>mx*1048576){toast(L("ph_too_big",0,{mb:mx}),true);return;}toast(L("ph_sending"));blobToB64(f).then(function(b){setPick("vup",{b64:b,url:URL.createObjectURL(f),name:f.name});});},
el("button",{cls:"btn",onclick:function(){setPick("vup",{last:true});var pv=$("pv_vup");pv.className="prev";toast(L("ph_last_video"));}},L("ph_last_video")));
sec.appendChild(card(L("ph_video_up"),vp,row(L("ph_up_scale"),s),row(L("ph_up_kind"),k),el("button",{cls:"big",onclick:doUpVid},L("vd_tab_up"))));}
function doUpImg(){var p=PICK.up;if(!p){toast(L("ph_need_image"));return;}runJob(function(){return jpost("/api/op",{_kind:"upscale",_input_png:p.b64,meta:{}});},"up");}
function doUpVid(){var p=PICK.vup;if(!p){toast(L("ph_need_image"));return;}if(!$("u_kind").value){toast(L("ph_none_installed"),true);return;}var b={_kind:"vupscale",scale:+$("u_scale").value,kind:$("u_kind").value};if(p.last)b.use_last=true;else{b._input_video=p.b64;b.name=p.name||"video.mp4";}
runJob(function(){return jpost("/api/op",b);},"vup");}
var TR={ds:null,h:null,ss:null,url:null,up:false};
function fmtT(sec){sec=Math.max(0,Math.round(sec||0));var h=Math.floor(sec/3600),m=Math.floor(sec%3600/60),x=sec%60;return(h?h+":"+(m<10?"0":"")+m:m)+":"+(x<10?"0":"")+x;}
function buildTrain(sec){var f=INFO.features||{};if(!f.train){sec.appendChild(card(null,el("div",{cls:"hint"},L("ph_none_installed"))));return;}
sec.appendChild(el("div",{id:"tr_box"},el("div",{cls:"hint"},"…")));loadTrain();}
function loadTrain(sel){return jget("/api/datasets").then(function(d){TR.ds=d;if(sel!=null)store.set("tr_set",sel);renderTrain();}).catch(function(e){toast(L("ph_err",0,{e:e.message}),true);});}
function curSet(){var d=TR.ds||{datasets:[]},v=($("tr_set")||{}).value;return d.datasets.filter(function(x){return x.slug===v;})[0]||null;}
function renderTrain(){var d=TR.ds,box=$("tr_box");if(!box||!d)return;box.innerHTML="";
var items=d.datasets.map(function(x){return[x.slug,x.name+" ("+x.count+")"];});items.push(["",L("ph_tr_new")]);
var sel=el("select",{id:"tr_set"});opt(sel,items,store.get("tr_set",d.datasets.length?d.datasets[0].slug:""));
var nm=el("input",{type:"text",id:"tr_name",placeholder:L("ph_tr_name")});
var lr=el("select",{id:"tr_learn"});opt(lr,d.learn||[],store.get("tr_learn","style"));
var nw=el("div",{id:"tr_neww"},row(L("ph_tr_name"),nm),row(L("ph_tr_learn"),lr));
var cnt=el("div",{cls:"hint",id:"tr_cnt"});var upi=el("div",{cls:"hint",id:"tr_upinfo"},TR.msg||"");
var inp=el("input",{type:"file",accept:"image/*,video/*",multiple:"",style:"display:none"});
inp.addEventListener("change",function(){var fs=[].slice.call(inp.files||[]);inp.value="";if(fs.length)uploadFiles(fs);});
var add=el("button",{cls:"big",id:"tr_add",onclick:function(){if(!sel.value&&!nm.value.trim()){toast(L("ph_tr_name"),true);nm.focus();return;}inp.click();}},L("ph_tr_add"));
box.appendChild(card(L("ph_tr_sec_data"),row(L("ph_tr_set"),sel),nw,cnt,add,inp,upi));
var bs=el("select",{id:"tr_base"});opt(bs,(d.bases||[]).map(function(b){return[b.key,b.name+(b.installed?"":" — "+L("ph_tr_need_dl"))+(b.slow?" · "+L("ph_tr_slow"):""),!b.ready];}),store.get("tr_base",d.base));
var mn=el("input",{type:"number",id:"tr_min",min:"5",step:"5",value:String(store.get("tr_min",d.minutes||60))});
var cons=chk("tr_consent",L("ph_tr_consent"),false);
var go=el("button",{cls:"big",id:"tr_go",onclick:startTrain},L("ph_tr_start"));
box.appendChild(card(L("ph_tr_sec_train"),row(L("ph_tr_base"),bs),row(L("ph_tr_minutes"),mn),cons,go));
var stx=el("div",{id:"tr_state",cls:"hint"},L("ph_tr_idle"));var bar=el("div",{cls:"bar",id:"tr_bar",style:"margin-top:8px"},el("i"));
var im=el("img",{cls:"prev",id:"tr_img"});var cap=el("div",{cls:"hint",id:"tr_cap"});
var stop=el("button",{cls:"btn",id:"tr_stop",style:"margin-top:8px;display:none",onclick:function(){api("/api/train/stop",{method:"POST",body:"{}"}).catch(function(){});}},L("ph_tr_stop"));
box.appendChild(card(L("ph_tr_sec_state"),stx,bar,stop,im,cap));
function sync(){var c=curSet();nw.style.display=sel.value?"none":"block";store.set("tr_set",sel.value);
cnt.textContent=c?L("ph_tr_count",0,{n:c.count}):"";var lk=c?c.learn:lr.value;cons.style.display=lk==="face"?"flex":"none";
go.disabled=!c||!c.count||TR.up;}
sel.addEventListener("change",sync);lr.addEventListener("change",function(){store.set("tr_learn",lr.value);sync();});
bs.addEventListener("change",function(){store.set("tr_base",bs.value);});mn.addEventListener("change",function(){store.set("tr_min",+mn.value||60);});
sync();if(TR.url){im.src=TR.url;im.className="prev on";}
if(!TR.h){TR.h=setInterval(trainPoll,3000);}trainPoll();}
function uploadFiles(fs){var mx=(TR.ds&&TR.ds.max_upload_mb)||70,i=0,ok=0,fail=0;TR.up=true;$("tr_go").disabled=true;$("tr_add").disabled=true;
function next(){if(i>=fs.length){TR.up=false;$("tr_add").disabled=false;TR.msg=L("ph_tr_uploaded",0,{n:ok,c:TR.last||0})+(fail?" · "+L("ph_tr_upfail",0,{n:fail}):"");$("tr_upinfo").textContent=TR.msg;loadTrain(store.get("tr_set",""));return;}
var f=fs[i++];$("tr_upinfo").textContent=L("ph_tr_uploading",0,{i:i,n:fs.length});
var isV=(f.type||"").indexOf("video")===0;var prep=isV?(f.size>mx*1048576?Promise.reject(new Error(L("ph_too_big",0,{mb:mx}))):Promise.resolve({blob:f,name:f.name})):prepImage(f,2048).then(function(v){return{blob:v.blob,name:(f.name||"photo").replace(/\.[^.]+$/,"")+".jpg"};});
prep.then(function(p){var sel=$("tr_set");var q="?slug="+encodeURIComponent(sel.value)+"&name="+encodeURIComponent(($("tr_name")||{}).value||"")+"&learn="+encodeURIComponent(($("tr_learn")||{}).value||"style")+"&fname="+encodeURIComponent(p.name);
return fetch(BASE+"/api/datasets/upload"+q,{method:"POST",headers:{"Authorization":"Bearer "+KEY,"Content-Type":"application/octet-stream"},body:p.blob}).then(function(r){return r.json().then(function(j){if(!r.ok)throw new Error(j.error||r.status);return j;});});})
.then(function(j){ok+=j.added>0?1:0;TR.last=j.count;var sel=$("tr_set");if(sel.value!==j.slug){store.set("tr_set",j.slug);if(![].some.call(sel.options,function(o){return o.value===j.slug;}))sel.appendChild(el("option",{value:j.slug},j.slug));sel.value=j.slug;$("tr_neww").style.display="none";}next();})
.catch(function(e){fail++;toast(L("ph_err",0,{e:e.message||e}),true);next();});}
next();}
function startTrain(){var c=curSet();if(!c)return;if(!$("tr_base").value){toast(L("ph_tr_need_dl"),true);return;}var b={slug:c.slug,base:$("tr_base").value,minutes:+$("tr_min").value||60,consent:$("tr_consent").checked};
$("tr_go").disabled=true;jpost("/api/train",b).then(function(){toast(L("ph_tr_started"));trainPoll();}).catch(function(e){toast(L("ph_err",0,{e:e.message}),true);$("tr_go").disabled=false;});}
function trainPoll(){if(!$("tr_state"))return;if(document.hidden)return;jget("/api/train").then(function(st){var stx=$("tr_state"),bar=$("tr_bar"),stop=$("tr_stop"),go=$("tr_go");if(!stx)return;
if(st.on){stx.textContent=L("ph_tr_running",0,{steps:st.steps||0,time:fmtT(st.elapsed)})+(st.tag?" · "+st.tag:"");stop.style.display="inline-block";
if(st.frac==null){bar.className="bar ind";}else{bar.className="bar";bar.querySelector("i").style.width=Math.round(st.frac*100)+"%";}go.disabled=true;}
else{stop.style.display="none";bar.className="bar";bar.querySelector("i").style.width=st.result?"100%":"0%";var r=st.result;
stx.textContent=r?(r.stopped?L("ph_tr_stopped_saved",0,{name:r.name,steps:r.steps}):L("ph_tr_done",0,{name:r.name,steps:r.steps})):(st.ok===false?L("ph_tr_failed"):L("ph_tr_idle"));
var c=curSet();go.disabled=!c||!c.count||TR.up||st.busy;}
if(st.has_sample&&st.sample_steps!==TR.ss){var want=st.sample_steps;api("/api/train/sample").then(function(r){return r.blob();}).then(function(b){if(TR.url)URL.revokeObjectURL(TR.url);TR.url=URL.createObjectURL(b);TR.ss=want;var im=$("tr_img");if(im){im.src=TR.url;im.className="prev on";$("tr_cap").textContent=L("ph_tr_sample",0,{s:want});}}).catch(function(){});}
}).catch(function(){});}
function addResult(r){RESULTS.unshift(r);renderRes();}
function renderRes(){var sec=$("s_res");sec.innerHTML="";if(!RESULTS.length){sec.appendChild(el("div",{cls:"empty"},L("ph_no_results")));return;}
var g=el("div",{cls:"grid"});RESULTS.forEach(function(r){var m=r.kind==="video"?el("video",{src:r.url,muted:"",playsinline:"",preload:"metadata"}):el("img",{src:r.url,loading:"lazy"});
g.appendChild(el("div",{cls:"it",onclick:function(){view(r); }},m,r.kind==="video"?el("span",{},"🎬"):null,el("button",{cls:"btn saveImage",onclick:function(e){e.stopPropagation();save(r);}},L("ph_save"))));});sec.appendChild(g);}
function view(r){var v=$("viewer"),m=v.querySelector(".m"),a=v.querySelector(".a");m.innerHTML="";a.innerHTML="";
m.appendChild(r.kind==="video"?el("video",{src:r.url,controls:"",autoplay:"",playsinline:""}):el("img",{src:r.url}));
a.appendChild(el("button",{cls:"btn",onclick:function(){save(r);}},L("ph_save")));
if(navigator.share)a.appendChild(el("button",{cls:"btn",onclick:function(){share(r);}},L("ph_share")));
if(r.kind==="image"){var f=INFO.features||{};
if(f.edit)a.appendChild(el("button",{cls:"btn",onclick:function(){useIn("edit",r);}},L("ph_to_edit")));
if(f.video)a.appendChild(el("button",{cls:"btn",onclick:function(){useIn("video",r);}},L("ph_to_video")));
a.appendChild(el("button",{cls:"btn",onclick:function(){useIn("up",r);}},L("ph_to_up")));
if(f.refine)a.appendChild(el("button",{cls:"btn",onclick:function(){useIn("rf",r);}},"🙂"));}
a.appendChild(el("button",{cls:"btn",onclick:function(){v.className="";m.innerHTML="";}},L("ph_close")));v.className="on";}
function useIn(tab,r){blobToB64(r.blob).then(function(b){setPick(tab,{b64:b,url:r.url,blob:r.blob});$("viewer").className="";show(tab==="up"||tab==="rf"?"up":tab);});}
function save(r){var a=el("a",{href:r.url,download:r.name});document.body.appendChild(a);a.click();a.remove();}
function share(r){try{var f=new File([r.blob],r.name,{type:r.blob.type});if(navigator.canShare&&navigator.canShare({files:[f]}))navigator.share({files:[f]}).catch(function(){});else save(r);}catch(e){save(r);}}
function jobUI(on,pct,text,log){var j=$("job");j.className=on?"on":"";if(!on)return;var bar=j.querySelector(".bar");if(pct==null){bar.className="bar ind";}else{bar.className="bar";bar.querySelector("i").style.width=Math.max(0,Math.min(100,pct))+"%";}
j.querySelector(".t span").textContent=text||"";if(log!=null)j.querySelector(".log").textContent=log;}
function setBusy(b){[].forEach.call(document.querySelectorAll(".big"),function(x){x.disabled=b;});}
function runJob(submit,kind){if(JOB){toast(L("ph_busy"));return;}$("retryJob").hidden=true;setBusy(true);jobUI(true,null,L("ph_sending"),"");
submit().then(function(r){JOB={id:r.id,kind:kind,since:0,logs:0,files:0,t0:Date.now()};store.set("job",{id:r.id,kind:kind});poll();}).catch(function(e){setBusy(false);jobUI(false);toast(L("ph_err",0,{e:e.message}),true);});}
function finishJob(msg,err){JOB=null;store.set("job",null);setBusy(false);jobUI(false);if(msg)toast(msg,err);}
function poll(){
 var J=JOB,fails=0;
 async function step(){
  if(!J||JOB!==J)return;
  try{
   var st=await jget("/api/jobs/"+J.id+"?binary=1&since="+J.since+"&logs="+J.logs+"&files="+J.files);
   var lg=null;
   (st.logs||[]).forEach(function(l){lg=l.line;J.logs=Math.max(J.logs,l.index+1);});
   var txt=st.text==="busy"?L("ph_busy"):(st.state==="queued"?L("ph_queued"):(st.text||""));
   jobUI(true,st.state==="queued"||st.text==="busy"?null:st.progress,txt,lg);
   for(var im of st.images||[]){
    if(im.index<J.since)continue;
    jobUI(true,null,local("Görsel alınıyor…","Receiving image…","Bild wird geladen…","이미지 수신 중…"));
    var blob=im.png?b64ToBlob(im.png,"image/png"):await (await api("/api/job/image?id="+J.id+"&i="+im.index)).blob();
    if(!blob.size)throw new Error("Empty image");
    var url=URL.createObjectURL(blob);
    try{await loadImg(url);}catch(e){URL.revokeObjectURL(url);throw new Error("Invalid image");}
    addResult({kind:"image",blob:blob,url:url,name:"ails_"+J.id+"_"+im.index+".png"});
    J.since=im.index+1;
   }
   for(var f of st.files||[]){
    if(f.index<J.files)continue;
    jobUI(true,null,L("ph_downloading"));
    var file=await (await api("/api/job/file?id="+J.id+"&i="+f.index)).blob();
    if(!file.size||(f.bytes&&file.size!==f.bytes))throw new Error("Incomplete file");
    if(!file.type||file.type==="application/octet-stream")file=file.slice(0,file.size,f.kind==="video"?"video/mp4":"image/png");
    addResult({kind:f.kind==="video"?"video":"image",blob:file,url:URL.createObjectURL(file),name:f.name});
    J.files=f.index+1;
   }
   if(st.state==="done"){
    if(!J.since&&!J.files)throw new Error(local("Sonuç alınamadı","No output received","Kein Ergebnis","결과 없음"));
    finishJob(L("ph_done"));show("res");window.scrollTo(0,0);return;
   }
   if(st.state==="error"||st.state==="stopped"){
    finishJob(st.state==="error"?L("ph_err",0,{e:st.error||"?"}):L("ph_stopped"),st.state==="error");
    if(J.since||J.files)show("res");return;
   }
   fails=0;setTimeout(step,1000);
  }catch(e){
   if(e.status===404||e.status===401||++fails>=5){
    finishJob(L("ph_err",0,{e:e.message}),true);
    if(e.status!==404&&e.status!==401){store.set("job",{id:J.id,kind:J.kind});$("retryJob").hidden=false;}
    return;
   }
   jobUI(true,null,L("ph_conn_lost"),"");setTimeout(step,Math.min(10000,1000*fails));
  }
 }
 step();
}


function stopJob(){if(!JOB)return;api("/api/jobs/"+JOB.id,{method:"DELETE"}).catch(function(){});}
function show(tab){[].forEach.call(document.querySelectorAll("nav button"),function(b){b.className=b.getAttribute("data-t")===tab?"on":"";});[].forEach.call(document.querySelectorAll("section"),function(s){s.className=s.id==="s_"+tab?"on":"";});store.set("tab",tab);var active=document.querySelector("nav button.on");if(active)active.parentNode.scrollLeft=active.offsetLeft-(active.parentNode.clientWidth-active.offsetWidth)/2;}
function ping(){jget("/api/phone?light=1").then(function(i){var d=$("dot");d.className="dot "+(i.busy?"busy":"ok");OFF=0;}).catch(function(e){var d=$("dot");d.className="dot bad";OFF++;if(OFF===1)toast(L("ph_offline"),true);});}
function build(){var root=$("ails");root.innerHTML="";
var hd=el("header",{},el("b",{},"AI Local Image Studio"),el("span",{cls:"ver"},"v"+(INFO.version||"")+(INFO.pro?" PRO":"")),el("span",{cls:"sp"}),el("span",{cls:"dot ok",id:"dot"}),
el("button",{cls:"ib",onclick:function(){var o=$("menu");o.style.display=o.style.display==="block"?"none":"block";}},"⋮"));
var menu=el("div",{id:"menu",cls:"card",style:"display:none;position:fixed;right:8px;top:56px;z-index:8;min-width:200px"},
el("div",{cls:"btns",style:"flex-direction:column"},el("button",{cls:"btn",onclick:function(){location.reload();}},L("ph_reload")),el("button",{cls:"btn",onclick:function(){if(RESET)RESET();}},L("ph_change_key"))));
var tabs=[["gen",L("ph_tab_gen")],["edit",L("ph_tab_edit")],["video",L("ph_tab_video")],["up",L("ph_tab_up")],["train",L("ph_tab_train")],["res",L("ph_tab_res")]];
var nav=el("nav",{});tabs.forEach(function(t){nav.appendChild(el("button",{"data-t":t[0],onclick:function(){show(t[0]);}},t[1]));});
root.appendChild(hd);root.appendChild(menu);root.appendChild(nav);
var retry=el("button",{id:"retryJob",cls:"btn",onclick:function(){location.reload();}},local("Sonucu yeniden al","Retry result","Erneut abrufen","다시 받기"));
retry.hidden=true;root.appendChild(retry);
tabs.forEach(function(t){root.appendChild(el("section",{id:"s_"+t[0]}));});
buildGen($("s_gen"));buildEdit($("s_edit"));buildVideo($("s_video"));buildUp($("s_up"));buildTrain($("s_train"));renderRes();
var job=el("div",{id:"job"},el("div",{cls:"bar"},el("i")),el("div",{cls:"t"},el("span"),el("button",{cls:"btn",onclick:stopJob},L("btn_stop"))),el("div",{cls:"log"}));
document.body.appendChild(job);document.body.appendChild(el("div",{id:"viewer"},el("div",{cls:"m"}),el("div",{cls:"a"})));document.body.appendChild(el("div",{id:"toast"}));
show(store.get("tab","gen"));}
window.AILS_START=function(cfg){BASE=String(cfg.base||"").replace(/\/+$/,"");KEY=cfg.key||"";RESET=cfg.reset||null;
return jget("/api/phone").then(function(i){INFO=i;S=i.strings||{};LORAS=i.loras||[];document.documentElement.lang=i.lang||"en";build();
var pj=store.get("job",null);if(pj&&pj.id){JOB={id:pj.id,kind:pj.kind,since:0,logs:0,files:0};setBusy(true);jobUI(true,null,"…");poll();}
setInterval(ping,30000);document.addEventListener("visibilitychange",function(){if(!document.hidden)ping();});return true;});};
})();
'''

WORKER_JS = r'''const ICON192 = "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";
const ICON512 = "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";
const ID_RX = /^[0-9a-f]{40}$/;
const W_RX = /^[0-9a-f]{64}$/;
const URL_RX = /^https:\/\/[a-z0-9-]+\.trycloudflare\.com$/;
const KEEP_S = 60 * 60 * 24 * 30;
const REFRESH_S = 60 * 60 * 6;

const MANIFEST = JSON.stringify({
  name: "AI Local Image Studio",
  short_name: "AI Studio",
  start_url: "/ails/",
  scope: "/ails/",
  display: "standalone",
  orientation: "portrait",
  background_color: "#121212",
  theme_color: "#121212",
  icons: [
    { src: "/ails/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
    { src: "/ails/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    { src: "/ails/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" }
  ]
});

const SW = `
const C = "ails-shell-v1";
self.addEventListener("install", e => { e.waitUntil(caches.open(C).then(c => c.addAll(["/ails/", "/ails/icon-192.png"]))); self.skipWaiting(); });
self.addEventListener("activate", e => { e.waitUntil(self.clients.claim()); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (u.origin !== location.origin || e.request.method !== "GET") return;
  if (u.pathname === "/ails/" || u.pathname === "/ails") {
    e.respondWith(fetch(e.request).then(r => { const k = r.clone(); caches.open(C).then(c => c.put("/ails/", k)); return r; }).catch(() => caches.match("/ails/")));
  }
});
`;

const SHELL = `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#121212"><meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="manifest" href="/ails/manifest.webmanifest"><link rel="icon" href="/ails/icon-192.png"><link rel="apple-touch-icon" href="/ails/icon-192.png">
<title>AI Local Image Studio</title>
<style>
body{margin:0;background:#121212;color:#fff;font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
#boot{max-width:520px;margin:0 auto;padding:calc(40px + env(safe-area-inset-top)) 20px 20px;text-align:center}
#boot img{width:96px;height:96px;border-radius:20px}
#boot h1{font-size:20px;margin:14px 0 4px}#boot p{color:#bbb}
#boot input{width:100%;box-sizing:border-box;background:#1e1e1e;color:#fff;border:1px solid #333;border-radius:8px;padding:12px;font:inherit;margin-top:10px}
#boot button{width:100%;border:0;border-radius:10px;padding:14px;margin-top:10px;font-size:16px;font-weight:700;color:#fff;background:#D83B01}
#boot button.sec{background:#333;font-weight:400}
.spin{width:34px;height:34px;border:4px solid #333;border-top-color:#D83B01;border-radius:50%;margin:20px auto;animation:s 1s linear infinite}
@keyframes s{to{transform:rotate(360deg)}}
</style></head><body><div id="ails"><div id="boot"></div></div>
<script>
(function(){
var TR=(navigator.language||"en").toLowerCase().indexOf("tr")===0;
var T=TR?{title:"AI Local Image Studio",key:"PC'deki programda Ağ ayarları → Telefon erişimi bölümündeki QR kodu okutun ya da anahtarı buraya yapıştırın.",ph:"Anahtar",go:"Bağlan",look:"PC aranıyor…",none:"Bu anahtarla açık bir PC bulunamadı. Programın açık ve 'Telefon erişimi'nin açık olduğundan emin olun.",off:"PC'ye ulaşılamıyor. Bilgisayar açık mı, program çalışıyor mu?",retry:"Tekrar dene",change:"Anahtarı değiştir",bad:"Anahtar geçersiz ya da PC'de değiştirilmiş."}
:{title:"AI Local Image Studio",key:"Scan the QR code in the PC program (Network settings → Phone access) or paste the key here.",ph:"Key",go:"Connect",look:"Looking for your PC…",none:"No running PC was found for this key. Make sure the program is open and 'Phone access' is on.",off:"The PC cannot be reached. Is the computer on and the program running?",retry:"Try again",change:"Change key",bad:"The key is wrong or was changed on the PC."};
var box=document.getElementById("boot");
function get(){try{return localStorage.getItem("ails_key")||"";}catch(e){return "";}}
function put(k){try{if(k)localStorage.setItem("ails_key",k);else localStorage.removeItem("ails_key");}catch(e){}}
function reset(){put("");location.replace("/ails/");}
function screen(html){box.innerHTML='<img src="/ails/icon-192.png" alt=""><h1>'+T.title+'</h1>'+html;}
function ask(msg){screen('<p>'+(msg||T.key)+'</p><input id="k" type="password" autocomplete="off" placeholder="'+T.ph+'"><button id="g">'+T.go+'</button>');
document.getElementById("g").onclick=function(){var k=document.getElementById("k").value.trim();if(k.length>=8){put(k);start();}};}
function fail(msg){screen('<p>'+msg+'</p><button id="r">'+T.retry+'</button><button class="sec" id="c">'+T.change+'</button>');
document.getElementById("r").onclick=start;document.getElementById("c").onclick=reset;}
function hex(buf){return Array.prototype.map.call(new Uint8Array(buf),function(x){return("0"+x.toString(16)).slice(-2);}).join("");}
function load(tag,attrs){return new Promise(function(res,rej){var e=document.createElement(tag);for(var a in attrs)e[a]=attrs[a];e.onload=res;e.onerror=rej;document.head.appendChild(e);});}
var timer=null;
function start(){clearTimeout(timer);var key=get();if(!key){ask();return;}screen('<p>'+T.look+'</p><div class="spin"></div>');
crypto.subtle.digest("SHA-256",new TextEncoder().encode("ails-phone-id:"+key)).then(function(h){var id=hex(h).slice(0,40);
return fetch("/ails/where?id="+id,{cache:"no-store"});}).then(function(r){if(r.status===404){fail(T.none);timer=setTimeout(start,15000);throw 0;}if(!r.ok)throw new Error(r.status);return r.json();})
.then(function(w){var base=w.url,v=Date.now();return load("link",{rel:"stylesheet",href:base+"/app/app.css?v="+v}).then(function(){return load("script",{src:base+"/app/app.js?v="+v});}).then(function(){
return window.AILS_START({base:base,key:key,reset:reset});}).catch(function(e){if(e&&e.status===401){fail(T.bad);throw 0;}fail(T.off);timer=setTimeout(start,15000);throw 0;});})
.catch(function(e){if(e!==0){fail(T.off);timer=setTimeout(start,15000);}});}
var m=location.hash.match(/k=([^&]+)/);if(m){put(decodeURIComponent(m[1]));history.replaceState(null,"","/ails/");}
if("serviceWorker" in navigator)navigator.serviceWorker.register("/ails/sw.js",{scope:"/ails/"}).catch(function(){});
start();
})();
</script></body></html>`;

function bin(b64) {
  const s = atob(b64);
  const u = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
  return u;
}

async function sha256hex(text) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, "0")).join("");
}

function json(obj, status = 200) {
  return new Response(JSON.stringify(obj), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } });
}

async function register(request, env) {
  let b;
  try { b = await request.json(); } catch (e) { return json({ error: "bad json" }, 400); }
  const id = String(b.id || ""), w = String(b.w || ""), url = String(b.url || "");
  if (!ID_RX.test(id) || !W_RX.test(w) || !URL_RX.test(url)) return json({ error: "bad request" }, 400);
  const wh = await sha256hex("ails-phone-own:" + w);
  const key = "pc:" + id;
  const now = Math.floor(Date.now() / 1000);
  const old = await env.AILS_PHONE.get(key, "json");
  if (old && old.wh !== wh) return json({ error: "forbidden" }, 403);
  if (old && old.url === url && now - (old.ts || 0) < REFRESH_S) return json({ ok: true, stored: false });
  await env.AILS_PHONE.put(key, JSON.stringify({ url, wh, ts: now }), { expirationTtl: KEEP_S });
  return json({ ok: true, stored: true });
}

async function where(url, env) {
  const id = url.searchParams.get("id") || "";
  if (!ID_RX.test(id)) return json({ error: "bad id" }, 400);
  const rec = await env.AILS_PHONE.get("pc:" + id, "json");
  if (!rec) return json({ error: "not found" }, 404);
  return json({ url: rec.url, ts: rec.ts });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const p = url.pathname;
    if (request.method === "POST" && p === "/ails/pc") return register(request, env);
    if (request.method !== "GET" && request.method !== "HEAD") return json({ error: "method" }, 405);
    if (p === "/ails/where") return where(url, env);
    if (p === "/ails" ) return Response.redirect(url.origin + "/ails/" + url.search + url.hash, 301);
    if (p === "/ails/") return new Response(SHELL, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-cache" } });
    if (p === "/ails/manifest.webmanifest") return new Response(MANIFEST, { headers: { "content-type": "application/manifest+json", "cache-control": "max-age=3600" } });
    if (p === "/ails/sw.js") return new Response(SW, { headers: { "content-type": "application/javascript; charset=utf-8", "cache-control": "no-cache" } });
    if (p === "/ails/icon-192.png") return new Response(bin(ICON192), { headers: { "content-type": "image/png", "cache-control": "max-age=86400" } });
    if (p === "/ails/icon-512.png") return new Response(bin(ICON512), { headers: { "content-type": "image/png", "cache-control": "max-age=86400" } });
    if (p === "/") return Response.redirect(url.origin + "/ails/", 302);
    return json({ error: "not found" }, 404);
  }
};
'''

FILES = {"app.js": (PHONE_JS, "application/javascript; charset=utf-8"),
         "app.css": (PHONE_CSS, "text/css; charset=utf-8")}


def static(name):
    hit = FILES.get(str(name or "").split("?", 1)[0])
    if hit is None:
        return None
    return hit[0].encode("utf-8"), hit[1]
