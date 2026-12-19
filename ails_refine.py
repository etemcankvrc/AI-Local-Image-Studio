# -*- coding: utf-8 -*-
import os
import json
import time
import random
import traceback

import ails_core as core

NS = None
KINDS = ("face", "hand")

STR = {
    "en": {
        "rf_small_box": "Draw a box at least 8 x 8 pixels in the original image.",
        "rf_ph_title": "🙂 Face & hand fix",
        "rf_ph_face": "Faces",
        "rf_ph_hand": "Hands",
        "rf_ph_strength": "Strength:",
        "rf_ph_low": "Light",
        "rf_ph_mid": "Normal",
        "rf_ph_high": "Strong",
        "rf_ph_model": "Model:",
        "rf_ph_btn": "🙂 Fix faces / hands",
        "rf_ph_hint": "Finds the faces and hands by itself and redraws them. For drawing boxes by hand use the PC.",
        "rf_ph_none": "No face or hand found in this picture.",
        "rf_ph_need_det": "The face/hand finder is not downloaded on the PC yet — download it there first.",
        "rf_ph_kind": "Choose faces, hands or both.",
        "rf_ph_log": "🙂 Phone fix: {n} region(s) — {ids}",
        "rf_denoise_hint": "0.30–0.45: same face, sharper · 0.55–0.70: the chosen LoRA character / a new expression takes over",
        "rf_low_change": "⚠️ {ids}: almost unchanged — raise Denoise and try again.",
        "rf_title": "🙂 Face & Hand Refine Studio",
        "rf_tab_face": "🙂 Faces",
        "rf_tab_hand": "✋ Hands",
        "rf_intro_face": "Every face found is boxed and numbered left to right. Tick the faces to redraw, pick a LoRA "
                         "for each one and press “Process selected faces”. Only that face is redrawn; other "
                         "character LoRAs are switched off while it is processed.",
        "rf_intro_hand": "Hands found are boxed (E1, E2…). Drag on the image to draw a box around a hand the detector "
                         "missed, drag a box to move it, drag its corner to resize it. Tick only the broken hands.",
        "rf_denoise": "Denoise:",
        "rf_sens": "Sensitivity:",
        "rf_minpx": "Min. size:",
        "rf_rescan": "🔄 Scan again",
        "rf_merge": "🔗 Merge nearby boxes",
        "rf_delete": "🗑 Delete box",
        "rf_seed": "Seed:",
        "rf_seed_random": "New random seed",
        "rf_seed_fixed": "Fixed",
        "rf_process_face": "▶ Process selected faces",
        "rf_process_hand": "▶ Process selected hands",
        "rf_retry": "🎲 Try again with a new seed",
        "rf_revert": "↶ Back to original",
        "rf_compare": "👁 Hold to compare",
        "rf_save": "💾 Save",
        "rf_stop": "■ Stop",
        "rf_lora_none_face": "No LoRA (sharpen only)",
        "rf_lora_none_hand": "No LoRA (base model)",
        "rf_weight": "Weight",
        "rf_prompt": "Prompt",
        "rf_none_face": "No face found. Raise the sensitivity or lower the minimum size and scan again.",
        "rf_none_hand": "No hand found. Draw a box around the hand with the mouse.",
        "rf_need_det": "The face & hand detector is not installed yet — it will be offered when you scan.",
        "rf_found": "{n} found.",
        "rf_doing": "{id} / {last} processing…",
        "rf_done": "✔ Done — {n} region(s) redrawn. Seeds: {seeds}",
        "rf_saved": "💾 Saved: {path}",
        "rf_nothing": "Tick at least one box first.",
        "rf_remote": "The refine studio always works with the image model on this computer.",
        "rf_model": "Model: {name}",
        "rf_unsupported": "{name} cannot redraw parts of an image. Pick another model in the main window.",
        "rf_showing_orig": "Original",
        "rf_log_start": "🙂 Refine studio: {n} {what}, model {model}, denoise {d:.2f}",
        "rf_what_face": "face(s)",
        "rf_what_hand": "hand(s)",
    },
    "tr": {
        "rf_small_box": "Kutuyu orijinal resimde en az 8 x 8 piksel olacak kadar geniş çizin.",
        "rf_ph_title": "🙂 Yüz ve el düzeltme",
        "rf_ph_face": "Yüzler",
        "rf_ph_hand": "Eller",
        "rf_ph_strength": "Güç:",
        "rf_ph_low": "Hafif",
        "rf_ph_mid": "Normal",
        "rf_ph_high": "Güçlü",
        "rf_ph_model": "Model:",
        "rf_ph_btn": "🙂 Yüzleri / elleri düzelt",
        "rf_ph_hint": "Yüzleri ve elleri kendisi bulup yeniden çizer. Elle kutu çizmek için bilgisayarı kullan.",
        "rf_ph_none": "Bu görselde yüz ya da el bulunamadı.",
        "rf_ph_need_det": "Yüz/el bulucu bilgisayarda henüz indirilmemiş — önce orada indir.",
        "rf_ph_kind": "Yüzleri, elleri ya da ikisini seç.",
        "rf_ph_log": "🙂 Telefondan düzeltme: {n} bölge — {ids}",
        "rf_denoise_hint": "0.30–0.45: aynı yüz, daha net · 0.55–0.70: seçilen LoRA karakteri / yeni ifade öne çıkar",
        "rf_low_change": "⚠️ {ids}: neredeyse değişmedi — Denoise'u artırıp tekrar dene.",
        "rf_title": "🙂 Yüz ve El Düzeltme Stüdyosu",
        "rf_tab_face": "🙂 Yüzler",
        "rf_tab_hand": "✋ Eller",
        "rf_intro_face": "Bulunan her yüz kutuya alınır ve soldan sağa numaralanır. Düzeltilecek yüzleri işaretle, her "
                         "birine LoRA seç ve “Seçili yüzleri işle”ye bas. Yalnızca o yüz yeniden çizilir; o sırada "
                         "diğer karakter LoRA'ları kapatılır.",
        "rf_intro_hand": "Bulunan eller kutulanır (E1, E2…). Dedektörün kaçırdığı eli fareyle resmin üstünde sürükleyerek "
                         "kutuya al; kutuyu sürükleyerek taşı, köşesinden çekerek büyüt. Yalnızca bozuk elleri işaretle.",
        "rf_denoise": "Denoise:",
        "rf_sens": "Hassasiyet:",
        "rf_minpx": "En küçük boyut:",
        "rf_rescan": "🔄 Yeniden tara",
        "rf_merge": "🔗 Yakın kutuları birleştir",
        "rf_delete": "🗑 Kutuyu sil",
        "rf_seed": "Seed:",
        "rf_seed_random": "Rastgele yeni seed",
        "rf_seed_fixed": "Sabit",
        "rf_process_face": "▶ Seçili yüzleri işle",
        "rf_process_hand": "▶ Seçili elleri işle",
        "rf_retry": "🎲 Farklı seed ile tekrar dene",
        "rf_revert": "↶ Orijinale dön",
        "rf_compare": "👁 Basılı tut: karşılaştır",
        "rf_save": "💾 Kaydet",
        "rf_stop": "■ Durdur",
        "rf_lora_none_face": "LoRA yok (sadece netleştir)",
        "rf_lora_none_hand": "LoRA yok (taban model)",
        "rf_weight": "Ağırlık",
        "rf_prompt": "Prompt",
        "rf_none_face": "Yüz bulunamadı. Hassasiyeti artırıp ya da en küçük boyutu azaltıp yeniden tara.",
        "rf_none_hand": "El bulunamadı. Elin çevresine fareyle kutu çiz.",
        "rf_need_det": "Yüz ve el dedektörü henüz kurulu değil — tarama sırasında onayınla kurulur.",
        "rf_found": "{n} bulundu.",
        "rf_doing": "{id} / {last} işleniyor…",
        "rf_done": "✔ Bitti — {n} bölge yeniden çizildi. Seed: {seeds}",
        "rf_saved": "💾 Kaydedildi: {path}",
        "rf_nothing": "Önce en az bir kutuyu işaretle.",
        "rf_remote": "Düzeltme stüdyosu her zaman bu bilgisayardaki görsel modeliyle çalışır.",
        "rf_model": "Model: {name}",
        "rf_unsupported": "{name} görselin bir kısmını yeniden çizemiyor. Ana pencerede başka bir model seç.",
        "rf_showing_orig": "Orijinal",
        "rf_log_start": "🙂 Düzeltme stüdyosu: {n} {what}, model {model}, denoise {d:.2f}",
        "rf_what_face": "yüz",
        "rf_what_hand": "el",
    },
    "de": {
        "rf_small_box": "Der Rahmen muss im Originalbild mindestens 8 x 8 Pixel groß sein.",
        "rf_ph_title": "🙂 Gesicht & Hand korrigieren",
        "rf_ph_face": "Gesichter",
        "rf_ph_hand": "Hände",
        "rf_ph_strength": "Stärke:",
        "rf_ph_low": "Leicht",
        "rf_ph_mid": "Normal",
        "rf_ph_high": "Stark",
        "rf_ph_model": "Modell:",
        "rf_ph_btn": "🙂 Gesichter / Hände korrigieren",
        "rf_ph_hint": "Findet Gesichter und Hände selbst und zeichnet sie neu. Zum Boxen-Zeichnen den PC nutzen.",
        "rf_ph_none": "In diesem Bild wurde kein Gesicht und keine Hand gefunden.",
        "rf_ph_need_det": "Der Gesichts-/Handfinder ist am PC noch nicht geladen — zuerst dort laden.",
        "rf_ph_kind": "Gesichter, Hände oder beides wählen.",
        "rf_ph_log": "🙂 Korrektur vom Telefon: {n} Bereich(e) — {ids}",
        "rf_denoise_hint": "0.30–0.45: gleiches Gesicht, schärfer · 0.55–0.70: der gewählte LoRA-Charakter / ein neuer Ausdruck setzt sich durch",
        "rf_low_change": "⚠️ {ids}: fast unverändert — Denoise erhöhen und erneut versuchen.",
        "rf_title": "🙂 Gesichts- & Hand-Studio",
        "rf_tab_face": "🙂 Gesichter",
        "rf_tab_hand": "✋ Hände",
        "rf_intro_face": "Jedes gefundene Gesicht wird umrahmt und von links nach rechts nummeriert. Hake die Gesichter "
                         "an, wähle für jedes ein LoRA und drücke „Ausgewählte Gesichter bearbeiten“. Nur dieses Gesicht "
                         "wird neu gezeichnet; andere Charakter-LoRAs sind dabei aus.",
        "rf_intro_hand": "Gefundene Hände werden umrahmt (E1, E2…). Ziehe auf dem Bild einen Rahmen um eine übersehene "
                         "Hand, ziehe einen Rahmen zum Verschieben, ziehe an seiner Ecke zum Vergrößern. Hake nur "
                         "fehlerhafte Hände an.",
        "rf_denoise": "Denoise:",
        "rf_sens": "Empfindlichkeit:",
        "rf_minpx": "Mindestgröße:",
        "rf_rescan": "🔄 Neu suchen",
        "rf_merge": "🔗 Nahe Rahmen zusammenfassen",
        "rf_delete": "🗑 Rahmen löschen",
        "rf_seed": "Seed:",
        "rf_seed_random": "Neuer zufälliger Seed",
        "rf_seed_fixed": "Fest",
        "rf_process_face": "▶ Ausgewählte Gesichter bearbeiten",
        "rf_process_hand": "▶ Ausgewählte Hände bearbeiten",
        "rf_retry": "🎲 Mit neuem Seed erneut versuchen",
        "rf_revert": "↶ Zurück zum Original",
        "rf_compare": "👁 Gedrückt halten: vergleichen",
        "rf_save": "💾 Speichern",
        "rf_stop": "■ Stopp",
        "rf_lora_none_face": "Kein LoRA (nur schärfen)",
        "rf_lora_none_hand": "Kein LoRA (Basismodell)",
        "rf_weight": "Stärke",
        "rf_prompt": "Prompt",
        "rf_none_face": "Kein Gesicht gefunden. Empfindlichkeit erhöhen oder Mindestgröße senken und neu suchen.",
        "rf_none_hand": "Keine Hand gefunden. Ziehe mit der Maus einen Rahmen um die Hand.",
        "rf_need_det": "Der Gesichts- & Handdetektor ist noch nicht installiert — er wird beim Suchen angeboten.",
        "rf_found": "{n} gefunden.",
        "rf_doing": "{id} / {last} wird bearbeitet…",
        "rf_done": "✔ Fertig — {n} Bereich(e) neu gezeichnet. Seeds: {seeds}",
        "rf_saved": "💾 Gespeichert: {path}",
        "rf_nothing": "Hake zuerst mindestens einen Rahmen an.",
        "rf_remote": "Das Studio arbeitet immer mit dem Bildmodell auf diesem Computer.",
        "rf_model": "Modell: {name}",
        "rf_unsupported": "{name} kann keine Bildteile neu zeichnen. Wähle im Hauptfenster ein anderes Modell.",
        "rf_showing_orig": "Original",
        "rf_log_start": "🙂 Studio: {n} {what}, Modell {model}, Denoise {d:.2f}",
        "rf_what_face": "Gesicht(er)",
        "rf_what_hand": "Hand/Hände",
    },
    "ko": {
        "rf_small_box": "원본 이미지에서 8 x 8픽셀 이상의 상자를 그리세요.",
        "rf_ph_title": "🙂 얼굴·손 보정",
        "rf_ph_face": "얼굴",
        "rf_ph_hand": "손",
        "rf_ph_strength": "강도:",
        "rf_ph_low": "약하게",
        "rf_ph_mid": "보통",
        "rf_ph_high": "강하게",
        "rf_ph_model": "모델:",
        "rf_ph_btn": "🙂 얼굴 / 손 보정",
        "rf_ph_hint": "얼굴과 손을 자동으로 찾아 다시 그립니다. 직접 상자를 그리려면 PC를 사용하세요.",
        "rf_ph_none": "이 이미지에서 얼굴이나 손을 찾지 못했습니다.",
        "rf_ph_need_det": "얼굴/손 탐지기가 아직 PC에 없습니다 — 먼저 PC에서 내려받으세요.",
        "rf_ph_kind": "얼굴, 손 또는 둘 다 고르세요.",
        "rf_ph_log": "🙂 휴대폰 보정: {n}개 영역 — {ids}",
        "rf_denoise_hint": "0.30–0.45: 같은 얼굴, 더 선명 · 0.55–0.70: 고른 LoRA 캐릭터 / 새 표정이 드러남",
        "rf_low_change": "⚠️ {ids}: 거의 바뀌지 않았습니다 — 디노이즈를 높여 다시 시도하세요.",
        "rf_title": "🙂 얼굴·손 보정 스튜디오",
        "rf_tab_face": "🙂 얼굴",
        "rf_tab_hand": "✋ 손",
        "rf_intro_face": "찾은 얼굴마다 상자로 표시하고 왼쪽부터 번호를 붙입니다. 다시 그릴 얼굴을 체크하고 각각 LoRA를 고른 뒤 "
                         "“선택한 얼굴 처리”를 누르세요. 그 얼굴만 다시 그리며, 그동안 다른 캐릭터 LoRA는 꺼집니다.",
        "rf_intro_hand": "찾은 손은 상자로 표시됩니다 (E1, E2…). 감지기가 놓친 손은 이미지 위를 드래그해 상자를 그리고, 상자를 "
                         "끌어 옮기거나 모서리를 끌어 크기를 바꾸세요. 망가진 손만 체크하세요.",
        "rf_denoise": "디노이즈:",
        "rf_sens": "감도:",
        "rf_minpx": "최소 크기:",
        "rf_rescan": "🔄 다시 찾기",
        "rf_merge": "🔗 가까운 상자 합치기",
        "rf_delete": "🗑 상자 삭제",
        "rf_seed": "시드:",
        "rf_seed_random": "새 무작위 시드",
        "rf_seed_fixed": "고정",
        "rf_process_face": "▶ 선택한 얼굴 처리",
        "rf_process_hand": "▶ 선택한 손 처리",
        "rf_retry": "🎲 새 시드로 다시 시도",
        "rf_revert": "↶ 원본으로",
        "rf_compare": "👁 누르고 있으면 비교",
        "rf_save": "💾 저장",
        "rf_stop": "■ 중지",
        "rf_lora_none_face": "LoRA 없음 (선명하게만)",
        "rf_lora_none_hand": "LoRA 없음 (기본 모델)",
        "rf_weight": "강도",
        "rf_prompt": "프롬프트",
        "rf_none_face": "얼굴을 찾지 못했습니다. 감도를 높이거나 최소 크기를 낮춰 다시 찾으세요.",
        "rf_none_hand": "손을 찾지 못했습니다. 마우스로 손 주위에 상자를 그리세요.",
        "rf_need_det": "얼굴·손 감지기가 아직 설치되지 않았습니다 — 찾을 때 동의를 받아 설치합니다.",
        "rf_found": "{n}개 찾음.",
        "rf_doing": "{id} / {last} 처리 중…",
        "rf_done": "✔ 완료 — {n}개 영역을 다시 그렸습니다. 시드: {seeds}",
        "rf_saved": "💾 저장됨: {path}",
        "rf_nothing": "먼저 상자를 하나 이상 체크하세요.",
        "rf_remote": "보정 스튜디오는 항상 이 컴퓨터의 이미지 모델로 작동합니다.",
        "rf_model": "모델: {name}",
        "rf_unsupported": "{name}은(는) 이미지 일부를 다시 그릴 수 없습니다. 메인 창에서 다른 모델을 고르세요.",
        "rf_showing_orig": "원본",
        "rf_log_start": "🙂 보정 스튜디오: {what} {n}개, 모델 {model}, 디노이즈 {d:.2f}",
        "rf_what_face": "얼굴",
        "rf_what_hand": "손",
    },
}


def tr(key, **kw):
    code = getattr(getattr(NS, "T", None), "code", "en") if NS is not None else "en"
    s = STR.get(code, {}).get(key) or STR["en"].get(key)
    if s is None:
        return NS.t(key, **kw) if NS is not None else key
    if kw:
        try:
            s = s.format(**kw)
        except Exception:
            pass
    return s


def attach(ns):
    global NS
    NS = ns


def current_window(app):
    return getattr(app, "refine_win", None)


def open_window(app, path):
    w = current_window(app)
    if w is not None and w.alive():
        w.w.lift()
        w.load_path(path)
        return w
    app.refine_win = RefineWindow(app, path)
    return app.refine_win


def read_meta(path):
    from PIL import Image
    try:
        with Image.open(path) as im:
            data=json.loads(im.info.get("ails", "{}"))
            if not isinstance(data,dict):
                data={}
            if not data.get("model_key") and im.info.get("prompt"):
                try:
                    graph=json.loads(im.info["prompt"])
                    known={"StudioSD15":"sd15","StudioSDXL":"sdxl"}
                    detected={known[n["class_type"]] for n in graph.values() if isinstance(n,dict) and n.get("class_type") in known}
                    if len(detected)==1:
                        data["model_key"]=detected.pop()
                except (ValueError,TypeError,AttributeError):
                    pass
            return data
    except Exception:
        return {}


def pick_model(app, meta):
    m = core.IMAGE_MODEL_BY_KEY.get(meta.get("model_key") or "")
    if m is not None and core.is_image_model_installed(app.paths.models, m):
        return m
    if not app.image_remote():
        return app.model()
    return m or core.IMAGE_MODEL_BY_KEY.get(app.st.get("model") or "", core.IMAGE_MODELS[1])


def load_image(path):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im.load()
        img = ImageOps.exif_transpose(im)
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGBA")
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        return img.convert("RGB")


def save_refined(img, outdir, src_path, meta):
    from PIL.PngImagePlugin import PngInfo
    os.makedirs(outdir, exist_ok=True)
    core.check_space(outdir, 0.2)
    info = PngInfo()
    info.add_text("ails", json.dumps(meta, ensure_ascii=False))
    base = (os.path.splitext(os.path.basename(src_path or ""))[0] or time.strftime("%Y%m%d_%H%M%S"))[:60] + "_refined"
    path = os.path.join(outdir, base + ".png")
    n = 2
    while os.path.exists(path):
        path = os.path.join(outdir, f"{base}_{n}.png")
        n += 1
    img.save(path, pnginfo=info)
    return path


class Row:
    def __init__(self, tk, region, on, lora_id="", weight=1.0, prompt=""):
        self.region = region
        self.on = tk.BooleanVar(value=on)
        self.lora = tk.StringVar(value=lora_id)
        self.weight = tk.DoubleVar(value=weight)
        self.prompt = tk.StringVar(value=prompt)

    @property
    def id(self):
        return self.region["id"]

    @property
    def box(self):
        return self.region["box"]


class RefineTab:
    CW, CH = 620, 560
    HANDLE = 9

    def __init__(self, win, parent, kind):
        import tkinter as tk
        self.tk = tk
        self.win = win
        self.app = win.app
        self.f = win.f
        self.kind = kind
        self.spec = core.REFINE_KINDS[kind]
        self.rows = []
        self.sel = None
        self.drag = None
        self.disp = None
        self._ph = None
        self._thumbs = []
        self.frame = tk.Frame(parent, bg=NS.BG)
        self.v_denoise = tk.DoubleVar(value=self.spec["denoise"])
        self.v_sens = tk.DoubleVar(value=self.spec["score"])
        self.v_minpx = tk.IntVar(value=12 if kind == "face" else 16)
        self.v_seed_mode = tk.StringVar(value="random")
        self.v_seed = tk.StringVar(value="12345")
        self.last_seed = None
        self._build()

    def _build(self):
        tk = self.tk
        from tkinter import ttk
        f = self.f
        self.win._note(self.frame, tr("rf_intro_" + self.kind)).pack(fill="x", padx=8, pady=(6, 4))
        body = tk.Frame(self.frame, bg=NS.BG)
        body.pack(fill="both", expand=True, padx=8)
        left = tk.Frame(body, bg=NS.BG)
        left.pack(side="left", fill="both", expand=True)
        self.cv = tk.Canvas(left, width=self.CW, height=self.CH, bg=NS.CANVAS_BG, highlightthickness=1,
                            highlightbackground="#2a2a2a")
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Button-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Configure>", lambda e: self.render())
        self.cv.bind("<Delete>", lambda e: self.delete_selected())
        right = tk.Frame(body, bg=NS.BG, width=470)
        right.pack(side="left", fill="both", padx=(10, 0))
        c = tk.Frame(right, bg=NS.BG)
        c.pack(fill="x")
        tk.Label(c, text=tr("rf_denoise"), bg=NS.BG, fg=NS.TXT, font=f.b9).grid(row=0, column=0, sticky="w")
        self.lbl_den = tk.Label(c, bg=NS.BG, fg=NS.BLUE, font=f.b9, width=5)
        self.sc_den = ttk.Scale(c, from_=self.spec["dmin"], to=self.spec["dmax"], variable=self.v_denoise,
                                orient="horizontal", length=200, command=lambda v: self._labels())
        self.sc_den.grid(row=0, column=1, sticky="w", padx=6)
        self.lbl_den.grid(row=0, column=2, sticky="w")
        tk.Label(c, text=tr("rf_denoise_hint"), bg=NS.BG, fg=NS.LBL, font=f.n9, anchor="w", justify="left",
                 wraplength=440).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))
        tk.Label(c, text=tr("rf_sens"), bg=NS.BG, fg=NS.TXT, font=f.b9).grid(row=1, column=0, sticky="w")
        self.lbl_sens = tk.Label(c, bg=NS.BG, fg=NS.BLUE, font=f.b9, width=5)
        lo, hi = (0.25, 0.9) if self.kind == "face" else (0.15, 0.8)
        self.sc_sens = ttk.Scale(c, from_=hi, to=lo, variable=self.v_sens, orient="horizontal", length=200,
                                 command=lambda v: self._labels())
        self.sc_sens.grid(row=1, column=1, sticky="w", padx=6)
        self.lbl_sens.grid(row=1, column=2, sticky="w")
        tk.Label(c, text=tr("rf_minpx"), bg=NS.BG, fg=NS.TXT, font=f.b9).grid(row=2, column=0, sticky="w")
        self.sp_min = ttk.Spinbox(c, from_=8, to=400, increment=4, textvariable=self.v_minpx, width=6)
        self.sp_min.grid(row=2, column=1, sticky="w", padx=6)
        r = tk.Frame(right, bg=NS.BG)
        r.pack(fill="x", pady=(6, 0))
        self.b_scan = self.win._btn(r, "rf_rescan", self.on_rescan)
        self.b_scan.pack(side="left")
        self.b_del = self.win._btn(r, "rf_delete", self.delete_selected)
        self.b_del.pack(side="left", padx=6)
        self.b_merge = None
        if self.kind == "hand":
            self.b_merge = self.win._btn(r, "rf_merge", self.on_merge)
            self.b_merge.pack(side="left")
            sr = tk.Frame(right, bg=NS.BG)
            sr.pack(fill="x", pady=(6, 0))
            tk.Label(sr, text=tr("rf_seed"), bg=NS.BG, fg=NS.TXT, font=f.b9).pack(side="left")
            self.kc_seed = NS.KeyCombo(sr, self.v_seed_mode, lambda: [("random", tr("rf_seed_random")),
                                                                      ("fixed", tr("rf_seed_fixed"))], width=18)
            self.kc_seed.cb.pack(side="left", padx=6)
            self.ent_seed = tk.Entry(sr, textvariable=self.v_seed, bg=NS.FRM, fg=NS.TXT, insertbackground=NS.TXT,
                                     width=12, font=f.n10, relief="flat")
            self.ent_seed.pack(side="left")
            self.v_seed_mode.trace_add("write", lambda *a: self.update_state())
        self.lbl_info = tk.Label(right, bg=NS.BG, fg=NS.WARN, font=f.n9, anchor="w", justify="left", wraplength=450)
        self.lbl_info.pack(fill="x", pady=(6, 2))
        lw = tk.Frame(right, bg=NS.BG)
        lw.pack(fill="both", expand=True)
        self.list_cv = tk.Canvas(lw, bg=NS.BG, highlightthickness=0, width=450)
        sb = ttk.Scrollbar(lw, orient="vertical", command=self.list_cv.yview)
        self.list_cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.list_cv.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.list_cv, bg=NS.BG)
        self.list_cv.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.list_cv.configure(scrollregion=self.list_cv.bbox("all")))
        self.list_cv.bind("<MouseWheel>", lambda e: self.list_cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        pr = tk.Frame(right, bg=NS.BG)
        pr.pack(fill="x", pady=(6, 0))
        self.b_go = tk.Button(pr, text=tr("rf_process_" + self.kind), bg=NS.ORANGE, fg="white", font=f.b11,
                              relief="flat", cursor="hand2", activebackground="#ff5722", command=self.on_process)
        self.b_go.pack(side="left", fill="x", expand=True, ipady=4)
        self.b_retry = None
        if self.kind == "hand":
            self.b_retry = self.win._btn(pr, "rf_retry", self.on_retry)
            self.b_retry.pack(side="left", padx=(6, 0))
        self._labels()

    def _labels(self):
        self.lbl_den.config(text=f"{float(self.v_denoise.get()):.2f}")
        self.lbl_sens.config(text=f"{float(self.v_sens.get()):.2f}")

    def lora_items(self):
        fam = core.model_family(self.win.model)
        out = []
        for it in self.app.lora_items():
            if it.get("kind") != "lora" or not it.get("path"):
                continue
            if core.lora_compat(it.get("base"), fam) == "no":
                continue
            out.append(it)
        return out

    def _lora_choices(self):
        items = [("", tr("rf_lora_none_" + self.kind))]
        for it in self.lora_items():
            mark = core.learn_icon(it.get("learn")) + " " if it.get("learn") else ""
            items.append((it["id"], mark + it["name"]))
        return items

    def default_lora(self, row_index, regions):
        if self.kind != "face":
            return "", ""
        face = [sp for sp in self.win.main_specs if len(sp) > 3 and core.is_face_lora(sp[3])]
        if not face or not regions:
            return "", ""
        big = max(range(len(regions)), key=lambda i: regions[i]["box"][2] * regions[i]["box"][3])
        if row_index != big:
            return "", ""
        sp = face[0]
        return sp[0], (sp[3].get("trigger") or "").strip()

    def set_regions(self, regions):
        old = list(self.rows)
        self.drag = None
        self.rows = []
        for i, reg in enumerate(regions):
            def similarity(row):
                if bool(row.region.get("manual")) != bool(reg.get("manual")):
                    return 0.0
                x, y, w, h = row.box
                a, b, u, v = reg["box"]
                area = max(0, min(x + w, a + u) - max(x, a)) * max(0, min(y + h, b + v) - max(y, b))
                return area / max(1, w * h + u * v - area)
            prev = max(old, key=similarity, default=None)
            if prev is not None and similarity(prev) >= 0.5:
                old.remove(prev)
                if reg.get("false_positive_risk") and not prev.region.get("false_positive_risk"):
                    prev.on.set(False)
                prev.region = reg
                self.rows.append(prev)
                continue
            lid, trig = self.default_lora(i, regions)
            pr = trig if self.kind == "face" else ""
            self.rows.append(Row(self.tk, reg, self.kind == "face" and not reg.get("false_positive_risk"), lid, 1.0, pr))
        self.sel = None
        self.rebuild_rows()
        self.render()
        n = len(self.rows)
        self.lbl_info.config(text=tr("rf_found", n=n) if n else tr("rf_none_" + self.kind),
                             fg=NS.GREEN if n else NS.WARN)

    def detect(self):
        img = self.win.cur
        if img is None:
            return
        if not core.is_detailer_installed(self.app.paths):
            self.lbl_info.config(text=tr("rf_need_det"), fg=NS.WARN)
            return
        try:
            regs = core.find_regions(self.app.paths.models, img, self.kind, float(self.v_sens.get()),
                                     int(self.v_minpx.get() or 0))
        except Exception as e:
            self.app._write_file_log(traceback.format_exc())
            self.lbl_info.config(text=NS.friendly_error(e), fg=NS.WARN)
            return
        manual = [r.region for r in self.rows if r.region.get("manual")]
        if manual:
            regs = [r for r in regs if all(_api_overlap(r["box"], m["box"]) < 0.6 for m in manual)]
            regs = core.label_regions(regs + manual, self.kind)
        self.set_regions(regs)

    def on_rescan(self):
        if core.is_detailer_installed(self.app.paths):
            self.detect()
            return
        plan = self.app._plan(detailer=True)
        if plan is None:
            return

        def job():
            self.app._ensure_detailer()
            self.app.post(self.win.detect_all)
        self.win.run_job(job)

    def relabel(self):
        regs = core.label_regions([r.region for r in self.rows], self.kind)
        self.rows.sort(key=lambda r: regs.index(r.region))

    def on_merge(self):
        if len(self.rows) < 2:
            return
        merged = core.merge_near_regions([r.region for r in self.rows], self.kind)
        for m in merged:
            m["manual"] = True
        self.set_regions(merged)
        for r in self.rows:
            r.on.set(False)

    def delete_selected(self):
        if self.app.running() or self.sel is None or self.sel not in self.rows:
            return
        self.drag = None
        self.rows.remove(self.sel)
        self.sel = None
        self.relabel()
        self.rebuild_rows()
        self.render()
        self.lbl_info.config(text=tr("rf_found", n=len(self.rows)) if self.rows else tr("rf_none_" + self.kind),
                             fg=NS.GREEN if self.rows else NS.WARN)

    def rebuild_rows(self):
        tk = self.tk
        from tkinter import ttk
        from PIL import ImageTk
        for c in self.inner.winfo_children():
            c.destroy()
        self._thumbs = []
        self.row_frames = {}
        choices = self._lora_choices()
        by_id = {it["id"]: it for it in self.lora_items()}
        for r in self.rows:
            fr = tk.Frame(self.inner, bg=NS.BLUE if r is self.sel else NS.CARD_BG, bd=0)
            fr.pack(fill="x", pady=2)
            inner = tk.Frame(fr, bg=NS.CARD_BG)
            inner.pack(fill="x", padx=2, pady=2)
            self.row_frames[id(r)] = fr
            top = tk.Frame(inner, bg=NS.CARD_BG)
            top.pack(fill="x")
            ch = NS.dark_check(top, r.on, self.f, fg=NS.ORANGE, bg=NS.CARD_BG, command=self.render)
            ch.config(text=r.id)
            ch.pack(side="left")
            th = self.win.thumb(r.box, self.kind)
            if th is not None:
                ph = ImageTk.PhotoImage(th)
                self._thumbs.append(ph)
                lb = tk.Label(top, image=ph, bg=NS.CARD_BG, cursor="hand2")
                lb.pack(side="left", padx=4)
                lb.bind("<Button-1>", lambda e, r=r: self.select(r))
            col = tk.Frame(top, bg=NS.CARD_BG)
            col.pack(side="left", fill="x", expand=True)
            kc = NS.KeyCombo(col, r.lora, lambda c=choices: c, width=30,
                             on_change=lambda r=r, b=by_id: self._lora_changed(r, b))
            kc.cb.pack(fill="x")
            wr = tk.Frame(col, bg=NS.CARD_BG)
            wr.pack(fill="x", pady=(2, 0))
            tk.Label(wr, text=tr("rf_weight"), bg=NS.CARD_BG, fg=NS.TXT, font=self.f.n9).pack(side="left")
            ttk.Spinbox(wr, from_=0.0, to=1.5, increment=0.05, textvariable=r.weight, width=5,
                        format="%.2f").pack(side="left", padx=4)
            tk.Label(wr, text=tr("rf_prompt"), bg=NS.CARD_BG, fg=NS.TXT, font=self.f.n9).pack(side="left", padx=(6, 2))
            tk.Entry(wr, textvariable=r.prompt, bg=NS.FRM, fg=NS.TXT, insertbackground=NS.TXT, font=self.f.n9,
                     relief="flat").pack(side="left", fill="x", expand=True)
            for wdg in (fr, inner, top):
                wdg.bind("<Button-1>", lambda e, r=r: self.select(r))
        self.update_state()

    def _lora_changed(self, row, by_id):
        it = by_id.get(row.lora.get())
        if it is not None and self.kind == "face":
            row.prompt.set((it.get("trigger") or "").strip())

    def select(self, row):
        self.sel = row
        for r in self.rows:
            fr = self.row_frames.get(id(r))
            if fr is not None:
                fr.config(bg=NS.BLUE if r is row else NS.CARD_BG)
        fr = self.row_frames.get(id(row))
        if fr is not None and self.rows:
            i = self.rows.index(row)
            self.list_cv.yview_moveto(max(0.0, i / float(len(self.rows)) - 0.05))
        self.render()

    def _geo(self):
        img = self.win.display_image()
        if img is None:
            return None
        cw = max(50, self.cv.winfo_width() - 2) if self.cv.winfo_width() > 10 else self.CW
        ch = max(50, self.cv.winfo_height() - 2) if self.cv.winfo_height() > 10 else self.CH
        s = min(cw / float(img.width), ch / float(img.height), 2.0)
        dw, dh = max(1, int(img.width * s)), max(1, int(img.height * s))
        return img, s, (cw - dw) // 2, (ch - dh) // 2, dw, dh

    def to_disp(self, box):
        _img, s, ox, oy, _w, _h = self.disp
        x, y, w, h = box
        return ox + x * s, oy + y * s, ox + (x + w) * s, oy + (y + h) * s

    def to_img(self, x, y):
        img, s, ox, oy, _w, _h = self.disp
        return min(img.width, max(0.0, (x - ox) / s)), min(img.height, max(0.0, (y - oy) / s))

    def render(self):
        from PIL import Image, ImageTk
        cv = self.cv
        cv.delete("all")
        g = self._geo()
        if g is None:
            self.disp = None
            return
        img, s, ox, oy, dw, dh = g
        if self.disp is None or self.disp[0] is not img or self.disp[4:] != (dw, dh):
            self._ph = ImageTk.PhotoImage(img.resize((dw, dh), Image.LANCZOS if s < 1 else Image.BILINEAR))
        self.disp = g
        cv.create_image(ox, oy, image=self._ph, anchor="nw")
        if self.win.showing_orig:
            cv.create_text(ox + 8, oy + 8, text=tr("rf_showing_orig"), anchor="nw", fill="white", font=self.f.b10)
            return
        for r in self.rows:
            x0, y0, x1, y1 = self.to_disp(r.box)
            col = NS.BLUE if r is self.sel else (NS.ORANGE if r.on.get() else "#9e9e9e")
            cv.create_rectangle(x0, y0, x1, y1, outline=col, width=3 if r is self.sel else 2)
            ty = y0 - 10 if y0 > 18 else y1 + 10
            cv.create_rectangle(x0, ty - 9, x0 + 12 + 8 * len(r.id), ty + 9, fill=col, outline="")
            cv.create_text(x0 + 6, ty, text=r.id, anchor="w", fill="white", font=self.f.b10)
            if r is self.sel:
                radius = min(5, (x1 - x0) / 4, (y1 - y0) / 4)
                for hx, hy in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                    cv.create_rectangle(hx - radius, hy - radius, hx + radius, hy + radius, fill=NS.BLUE, outline="white")
        if self.drag and self.drag[0] == "new":
            _m, x0, y0, x1, y1 = self.drag
            cv.create_rectangle(x0, y0, x1, y1, outline=NS.GREEN, width=2, dash=(5, 3))

    def _hit(self, x, y):
        if self.sel is not None and self.sel in self.rows:
            x0, y0, x1, y1 = self.to_disp(self.sel.box)
            handle = min(self.HANDLE, (x1 - x0) / 3, (y1 - y0) / 3)
            for name, hx, hy in (("tl", x0, y0), ("tr", x1, y0), ("bl", x0, y1), ("br", x1, y1)):
                if abs(x - hx) <= handle and abs(y - hy) <= handle:
                    return self.sel, name
        for r in reversed(self.rows):
            x0, y0, x1, y1 = self.to_disp(r.box)
            if x0 <= x <= x1 and y0 <= y <= y1:
                return r, "move"
        return None, None

    def _press(self, ev):
        self.cv.focus_set()
        if self.disp is None or self.app.running() or self.win.showing_orig:
            return
        row, what = self._hit(ev.x, ev.y)
        if row is None:
            self.drag = ("new", ev.x, ev.y, ev.x, ev.y)
            return
        if row is not self.sel:
            self.select(row)
        self.drag = (what, row, ev.x, ev.y, tuple(row.box))

    def _motion(self, ev):
        if self.drag is None or self.disp is None:
            return
        if self.drag[0] == "new":
            self.drag = ("new", self.drag[1], self.drag[2], ev.x, ev.y)
            self.render()
            return
        self._update_box(self.drag, ev)
        self.render()

    def _update_box(self, drag, ev):
        what, row, sx, sy, b0 = drag
        img, s = self.disp[0], self.disp[1]
        dx, dy = (ev.x - sx) / s, (ev.y - sy) / s
        x, y, w, h = b0
        if what == "move":
            x = min(max(0.0, x + dx), img.width - w)
            y = min(max(0.0, y + dy), img.height - h)
        else:
            x0, y0, x1, y1 = x, y, x + w, y + h
            if "l" in what:
                x0 = min(x1 - 8, max(0.0, x0 + dx))
            if "r" in what:
                x1 = max(x0 + 8, min(float(img.width), x1 + dx))
            if "t" in what:
                y0 = min(y1 - 8, max(0.0, y0 + dy))
            if "b" in what:
                y1 = max(y0 + 8, min(float(img.height), y1 + dy))
            x, y, w, h = x0, y0, x1 - x0, y1 - y0
        row.region["box"] = (round(x), round(y), round(w), round(h))

    def _release(self, ev):
        d, self.drag = self.drag, None
        if d is None or self.disp is None:
            return
        if d[0] == "new":
            x0, y0, x1, y1 = d[1], d[2], ev.x, ev.y
            ax, ay = self.to_img(min(x0, x1), min(y0, y1))
            bx, by = self.to_img(max(x0, x1), max(y0, y1))
            ax, ay, bx, by = map(round, (ax, ay, bx, by))
            if bx - ax < 8 or by - ay < 8:
                if x1 != x0 or y1 != y0:
                    self.lbl_info.config(text=tr("rf_small_box"), fg=NS.WARN)
                self.render()
                return
            reg = {"box": (ax, ay, bx - ax, by - ay), "score": 1.0, "manual": True,
                   "id": "", "kind": self.kind}
            row = Row(self.tk, reg, True, "", 1.0, "")
            self.rows.append(row)
            self.relabel()
            self.sel = row
            self.rebuild_rows()
            self.render()
            self.lbl_info.config(text=tr("rf_found", n=len(self.rows)), fg=NS.GREEN)
            return
        self._update_box(d, ev)
        if d[1].box != d[4]:
            d[1].region["manual"] = True
            self.relabel()
            self.rebuild_rows()
        self.render()

    def row_payload(self):
        by_id = {it["id"]: it for it in self.lora_items()}
        out = []
        for r in self.rows:
            it = by_id.get(r.lora.get())
            try:
                w = max(0.0, min(1.5, float(r.weight.get())))
            except Exception:
                w = 1.0
            out.append({"id": r.id, "box": tuple(r.box), "on": bool(r.on.get()),
                        "lora": (it["id"], it["path"], w, it) if it is not None else None,
                        "prompt": " ".join(r.prompt.get().split())})
        return out

    def seed_value(self, new=False):
        if self.kind == "hand" and self.v_seed_mode.get() == "fixed" and not new:
            try:
                return int(self.v_seed.get())
            except ValueError:
                return 12345
        return random.randint(1, 2 ** 31 - 2)

    def on_process(self, retry=False):
        from tkinter import messagebox
        rows = self.row_payload()
        if not any(r["on"] for r in rows):
            messagebox.showinfo(NS.APP_NAME, tr("rf_nothing"), parent=self.win.w)
            return
        self.win.start(self, rows, float(self.v_denoise.get()), self.seed_value(new=retry), retry)

    def on_retry(self):
        self.on_process(retry=True)

    def update_state(self):
        busy = self.app.running()
        st = ["disabled"] if busy else ["!disabled"]
        for b in (self.b_scan, self.b_del, self.b_merge, self.b_retry):
            if b is not None:
                b.state(st)
        if self.b_retry is not None and (self.win.before_last is None or self.win.last_info.get("kind") != self.kind):
            self.b_retry.state(["disabled"])
        self.b_go.config(state="disabled" if busy or not self.rows else "normal")
        if self.kind == "hand":
            self.ent_seed.config(state="normal" if self.v_seed_mode.get() == "fixed" else "disabled")


class RefineWindow:
    def __init__(self, app, path):
        import tkinter as tk
        from tkinter import ttk
        self.tk = tk
        self.app = app
        self.f = app.f
        self.path = ""
        self.meta = {}
        self.orig = None
        self.cur = None
        self.before_last = None
        self.worker = None
        self.showing_orig = False
        self.model = app.model()
        self.main_specs = []
        w = self.w = app.tool_page()
        w.title(tr("rf_title"))
        w.configure(bg=NS.BG)
        tk.Label(w, text=tr("rf_title"), bg=NS.BG, fg=NS.ORANGE, font=self.f.b12).pack(pady=(10, 2))
        self.lbl_model = tk.Label(w, bg=NS.BG, fg=NS.BLUE, font=self.f.n9)
        self.lbl_model.pack()
        self.nb = ttk.Notebook(w)
        self.nb.pack(fill="both", expand=True, padx=10, pady=6)
        self.tabs = {}
        for k in KINDS:
            t = RefineTab(self, self.nb, k)
            self.nb.add(t.frame, text=tr("rf_tab_" + k))
            self.tabs[k] = t
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.active().render())
        bot = tk.Frame(w, bg=NS.BG)
        bot.pack(fill="x", padx=12, pady=(0, 10))
        self.pg = ttk.Progressbar(bot, mode="determinate", maximum=100)
        self.pg.pack(fill="x")
        self.lbl_status = tk.Label(bot, text="", bg=NS.BG, fg=NS.BLUE, font=self.f.b9, anchor="w", wraplength=1000, justify="left")
        self.lbl_status.pack(fill="x", pady=(2, 6))
        bb = tk.Frame(bot, bg=NS.BG)
        bb.pack(fill="x")
        self.b_revert = self._btn(bb, "rf_revert", self.on_revert)
        self.b_revert.pack(side="left")
        self.b_cmp = ttk.Button(bb, text=tr("rf_compare"))
        self.b_cmp.pack(side="left", padx=6)
        self.b_cmp.bind("<ButtonPress-1>", lambda e: self.set_compare(True))
        self.b_cmp.bind("<ButtonRelease-1>", lambda e: self.set_compare(False))
        self.b_save = self._btn(bb, "rf_save", self.on_save)
        self.b_save.pack(side="left")
        self.b_stop = tk.Button(bb, text=tr("rf_stop"), bg=NS.RED, fg="white", font=self.f.b10, relief="flat",
                                cursor="hand2", activebackground="#d32f2f", command=self.on_stop)
        self.b_stop.pack(side="right", ipadx=12)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.update_idletasks()
        NS.fit_minsize(w)
        self.load_path(path)

    def _btn(self, parent, key, cmd, **kw):
        from tkinter import ttk
        return ttk.Button(parent, text=tr(key), command=cmd, **kw)

    def _note(self, parent, text="", fg=None, wrap=1080):
        return self.tk.Label(parent, text=text, bg=NS.BG, fg=fg or NS.LBL, font=self.f.n9, justify="left",
                             anchor="w", wraplength=wrap)

    def alive(self):
        try:
            return bool(self.w.winfo_exists())
        except Exception:
            return False

    def active(self):
        try:
            return self.tabs[KINDS[self.nb.index(self.nb.select())]]
        except Exception:
            return self.tabs["face"]

    def load_path(self, path):
        from tkinter import messagebox
        if self.owns_job():
            messagebox.showinfo(NS.APP_NAME, NS.t("busy"), parent=self.w)
            return False
        try:
            img = load_image(path)
        except Exception as e:
            messagebox.showerror(NS.APP_NAME, str(e)[:200], parent=self.w)
            return False
        self.set_progress(0)
        self.lbl_status.config(text="")
        self.path = path
        self.meta = read_meta(path)
        self.orig = img
        self.cur = img
        self.before_last = None
        self.model = pick_model(self.app, self.meta)
        self.main_specs = self.app._lora_plan(self.model)[0]
        txt = tr("rf_model", name=self.model["name"]) + f"   •   {os.path.basename(path)}  {img.width}×{img.height}"
        if self.app.image_remote():
            txt += "   •   " + tr("rf_remote")
        self.lbl_model.config(text=txt)
        self.showing_orig = False
        self.last_info = {}
        for t in self.tabs.values():
            t.rows.clear()
            t.sel = t.drag = None
            t.rebuild_rows()
        self.detect_all()
        self.update_state()
        return True

    def detect_all(self):
        if not self.alive():
            return
        for t in self.tabs.values():
            t.detect()
            t.render()

    def display_image(self):
        return self.orig if self.showing_orig else self.cur

    def thumb(self, box, kind):
        if self.orig is None:
            return None
        x, y, w, h = box
        cx, cy, cw, ch = core.square_crop(box, 0.15 if kind == "face" else 0.25, self.orig.width, self.orig.height)
        th = self.cur.crop((cx, cy, cx + cw, cy + ch))
        return th.resize((56, 56))

    def set_compare(self, on):
        if self.orig is None:
            return
        self.showing_orig = bool(on)
        self.active().render()

    def on_revert(self):
        if self.orig is None:
            return
        self.cur = self.orig
        self.last_info = {}
        self.before_last = None
        for t in self.tabs.values():
            t.rebuild_rows()
            t.render()
        self.update_state()

    def on_save(self):
        if self.cur is None:
            return
        meta = dict(self.meta)
        meta.update({"app": f"{NS.APP_NAME} {NS.APP_VERSION}", "stage": "refine", "source": self.path,
                     "width": self.cur.width, "height": self.cur.height, "refine_model": self.model["name"],
                     "refine": getattr(self, "last_info", {})})
        try:
            out = save_refined(self.cur, os.path.join(self.app.v_outdir.get(), "refined"), self.path, meta)
        except Exception as e:
            self.app.log(NS.friendly_error(e))
            self.lbl_status.config(text=NS.friendly_error(e)[:240])
            return
        self.app.log(tr("rf_saved", path=out))
        self.lbl_status.config(text=tr("rf_saved", path=out))
        self.app.add_to_gallery(out, meta, False)

    def on_stop(self):
        if self.owns_job():
            self.app.abort.set()

    def owns_job(self):
        return self.worker is not None and self.worker is self.app.job

    def run_job(self, fn, *args):
        def run():
            try:
                fn(*args)
            except core.AbortedError:
                self._prog(0, NS.t("status_stopped"))
                raise
            except Exception as exc:
                text = NS.t("status_error") if isinstance(exc, NS.JobFail) else NS.friendly_error(exc)
                self._prog(0, text[:240] or NS.t("status_error"))
                raise

        if self.app.start_job("refine", run):
            self.worker = self.app.job
            self.update_state()

    def start(self, tab, rows, denoise, seed, retry):
        from tkinter import messagebox
        app = self.app
        if app.running():
            messagebox.showinfo(NS.APP_NAME, NS.t("busy"), parent=self.w)
            return
        m = self.model
        if m.get("key") == "edit_ip2p" or not (m.get("img2img") or m.get("modular")):
            messagebox.showinfo(NS.APP_NAME, tr("rf_unsupported", name=m["name"]), parent=self.w)
            return
        used = [r["lora"] for r in rows if r["on"] and r["lora"]] + list(self.main_specs)
        plan = app._plan(engine=True, model=m, peft=bool(used))
        if plan is None:
            return
        if retry and (self.before_last is None or self.last_info.get("kind") != tab.kind):
            return
        base = self.before_last if retry else self.cur
        p = {"kind": tab.kind, "rows": rows, "denoise": denoise, "seed": seed, "img": base, "plan": plan,
             "model": m, "profile": app.effective_profile(m), "main_specs": list(self.main_specs)}
        tab.last_seed = seed
        self.run_job(self.job, p)

    def set_progress(self, pct, text=""):
        if not self.alive():
            return
        if pct is None:
            self.pg.config(mode="indeterminate")
            self.pg.start(12)
        else:
            self.pg.stop()
            self.pg.config(mode="determinate", value=max(0.0, min(100.0, pct)))
        if text:
            self.lbl_status.config(text=text)

    def _prog(self, pct, text):
        self.app.post(self.set_progress, pct, text)

    def job(self, p):
        app = self.app
        m = p["model"]
        plan = p["plan"]
        if not core.engine_status(app.paths):
            if not plan.get("engine"):
                raise NS.JobFail()
            app._install_engine()
        if not core.is_image_model_installed(app.paths.models, m):
            if not plan.get("model"):
                raise NS.JobFail()
            app._download_image_model(m)
        specs = list(p["main_specs"])
        rows = p["rows"]
        if (specs or any(r["lora"] for r in rows)) and not app._ensure_peft(plan):
            specs = []
            rows = [dict(r, lora=None) for r in rows]
        todo = [r for r in rows if r["on"]]
        app.log(tr("rf_log_start", n=len(todo), what=tr("rf_what_" + p["kind"]), model=m["name"], d=p["denoise"]))
        last = todo[-1]["id"] if todo else ""
        cur = {"k": 0, "n": max(1, len(todo)), "id": ""}

        def pcb(k, n, rid):
            cur.update(k=k, n=max(1, n), id=rid)
            if rid:
                self._prog(k * 100.0 / cur["n"], tr("rf_doing", id=rid, last=last))

        def scb(s, S):
            self._prog((cur["k"] + s / float(max(1, S))) * 100.0 / cur["n"], tr("rf_doing", id=cur["id"], last=last))

        profile = p["profile"]
        while True:
            if app.abort.is_set():
                raise core.AbortedError("user")
            try:
                if app.engine.key != m["key"] or app.engine.profile != profile:
                    self._prog(None, NS.t("status_loading"))
                    app.log(NS.t("log_loading", name=m["name"]))
                    t0 = time.time()
                    app.engine.load(m, core.image_model_dir(app.paths.models, m), profile, app.hw)
                    app.log(NS.t("log_loaded", sec=time.time() - t0))
                else:
                    app.engine.unpark()
                out, seeds = core.refine_regions(app.engine, m, p["img"], rows, p["kind"], specs, p["denoise"], p["seed"],
                                                 progress_cb=pcb, step_cb=scb, abort_event=app.abort)
                break
            except (core.AbortedError, core.EngineBrokenError, core.MemoryGuardError):
                raise
            except Exception as exc:
                if app.abort.is_set() or not core.is_oom_error(exc) or profile == "cpu":
                    raise
                profile = "cpu" if app.hw.backend == "mps" else core.lower_profile(profile)
                app.log(NS.t("log_oom", profile=NS.t("prof_" + profile)))
            app.engine.unload()
        low = [r["id"] for r in todo if core.change_fraction(p["img"], out, box=r["box"], thr=12) < 0.02]
        if low:
            app.log(tr("rf_low_change", ids=", ".join(low)))
        info = {"kind": p["kind"], "denoise": round(p["denoise"], 2), "seeds": seeds, "low": low,
                "regions": [{"id": r["id"], "box": list(r["box"]), "lora": r["lora"][3]["name"] if r["lora"] else "",
                             "w": r["lora"][2] if r["lora"] else 0, "prompt": r["prompt"]} for r in todo]}
        app.post(self.show_result, out, info, p["img"])
        app.status("status_done")

    def show_result(self, img, info, base):
        if not self.alive():
            return
        self.before_last = base
        self.showing_orig = False
        self.cur = img
        self.last_info = info
        txt = tr("rf_done", n=len(info["seeds"]), seeds=", ".join(f"{k}:{v}" for k, v in info["seeds"].items()))
        if info.get("low"):
            txt += "   " + tr("rf_low_change", ids=", ".join(info["low"]))
        self.set_progress(100, txt)
        for t in self.tabs.values():
            t.rebuild_rows()
            t.render()
        self.update_state()

    def update_state(self):
        if not self.alive():
            return
        busy = self.app.running()
        st = ["disabled"] if busy else ["!disabled"]
        for b in (self.b_revert, self.b_save, self.b_cmp):
            b.state(st)
        self.b_stop.config(state="normal" if self.owns_job() else "disabled")
        for t in self.tabs.values():
            t.update_state()

    def close(self):
        if self.owns_job():
            self.app.abort.set()
        try:
            self.w.destroy()
        except Exception:
            pass
        self.app.refine_win = None


PHONE_KEYS = ("rf_ph_title", "rf_ph_face", "rf_ph_hand", "rf_ph_strength", "rf_ph_low", "rf_ph_mid", "rf_ph_high",
              "rf_ph_model", "rf_ph_btn", "rf_ph_hint", "rf_ph_none", "rf_ph_kind")
PHONE_DENOISE = {"face": {"low": 0.30, "mid": 0.42, "high": 0.58}, "hand": {"low": 0.40, "mid": 0.50, "high": 0.62}}


def remote_info(app):
    models = []
    for m in core.IMAGE_MODEL_BY_KEY.values():
        try:
            if not m.get("modular") and core.is_image_model_installed(app.paths.models, m):
                models.append({"key": m["key"], "name": m["name"]})
        except Exception:
            continue
    cur = app.st.get("model")
    keys = [m["key"] for m in models]
    return {"models": models, "default": cur if cur in keys else (keys[0] if keys else ""),
            "detector": bool(core.is_detailer_installed(app.paths))}


def _api_regions(app, img, kind):
    regs = core.find_regions(app.paths.models, img, kind)
    if kind == "hand":
        regs = core.merge_near_regions([r for r in regs if not r.get("false_positive_risk")], kind)
    return regs


def _api_kinds(body, default=("face",)):
    raw = body.get("kinds")
    if raw is None:
        raw = list(default)
    return [k for k in KINDS if k in (raw or [])]


def _api_lora(app, m, spec):
    if not spec:
        return None
    if isinstance(spec, str):
        spec = {"name": spec}
    if not isinstance(spec, dict):
        raise core.ApiError(400, "lora must be a name or {\"name\": ..., \"weight\": ...}")
    nm = str(spec.get("name") or "").strip().lower()
    sha = str(spec.get("sha1") or "").strip().lower()
    if not nm and not sha:
        return None
    try:
        w = max(-2.0, min(2.0, float(spec.get("weight", 1.0))))
    except (TypeError, ValueError):
        w = 1.0
    hit = None
    for it in app.lora_items():
        if it.get("kind") != "lora" or not it.get("path"):
            continue
        names = {str(it.get("name") or "").strip().lower(), str(it.get("tag") or "").strip().lower(),
                 os.path.splitext(os.path.basename(it["path"]))[0].lower()}
        if (sha and str(it.get("sha1") or "").lower() == sha) or (nm and nm in names):
            hit = it
            break
    if hit is None:
        raise core.ApiError(400, "LoRA not found on this PC: " + (spec.get("name") or sha))
    if core.lora_compat(hit.get("base") or "unknown", core.model_family(m)) == "no":
        raise core.ApiError(400, "LoRA %s does not fit the model %s" % (hit["name"], m["name"]))
    return (hit["id"], hit["path"], w, hit)


def _api_denoise(kind, v, default):
    if v is None or v == "":
        return default
    try:
        d = float(v)
    except (TypeError, ValueError):
        raise core.ApiError(400, "denoise must be a number")
    lim = core.REFINE_KINDS[kind]
    return max(lim["dmin"], min(lim["dmax"], d))


def _api_overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    iw = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    ih = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = iw * ih
    return inter / float(max(1, min(aw * ah, bw * bh)))


def _api_face_rows(app, m, img, regs, req, rest, den_default):
    if not isinstance(req, list) or not req:
        raise core.ApiError(400, "faces must be a non-empty list")
    W, H = img.size
    by_id = {r["id"].upper(): r for r in regs}
    rows, used = [], set()
    for i, fr in enumerate(req):
        if not isinstance(fr, dict):
            raise core.ApiError(400, "each face must be an object")
        reg = None
        if fr.get("box") is not None:
            try:
                x, y, w, h = [int(round(float(v))) for v in fr["box"]]
            except (TypeError, ValueError):
                raise core.ApiError(400, "box must be [x, y, width, height]")
            x, y = max(0, x), max(0, y)
            w, h = min(w, W - x), min(h, H - y)
            if w < 8 or h < 8:
                raise core.ApiError(400, "box is outside the picture or too small")
            reg = {"id": str(fr.get("id") or "B%d" % (i + 1)), "box": (x, y, w, h)}
        elif fr.get("id") is not None:
            reg = by_id.get(str(fr["id"]).strip().upper())
            if reg is None:
                raise core.ApiError(400, "face %s not found (found: %s)" % (fr["id"], ", ".join(sorted(by_id)) or "none"))
        elif fr.get("index") is not None:
            try:
                k = int(fr["index"])
            except (TypeError, ValueError):
                raise core.ApiError(400, "index must be a number (1 = leftmost face)")
            if not 1 <= k <= len(regs):
                raise core.ApiError(400, "face index %d not found (%d faces)" % (k, len(regs)))
            reg = regs[k - 1]
        else:
            raise core.ApiError(400, "each face needs id, index or box")
        if reg["id"] in used:
            raise core.ApiError(400, "face %s is listed twice" % reg["id"])
        used.add(reg["id"])
        lora = _api_lora(app, m, fr.get("lora"))
        prompt = str(fr.get("prompt") or "").strip()
        trig = (lora[3].get("trigger") or "").strip() if lora else ""
        if trig and trig.lower() not in prompt.lower():
            prompt = (trig + ", " + prompt).strip().strip(",").strip()
        rows.append({"id": reg["id"], "box": tuple(reg["box"]), "on": True, "lora": lora, "prompt": prompt,
                     "_den": _api_denoise("face", fr.get("denoise"), den_default)})
    if rest:
        for r in regs:
            if r["id"] not in used and all(_api_overlap(r["box"], x["box"]) < 0.5 for x in rows):
                rows.append({"id": r["id"], "box": tuple(r["box"]), "on": True, "lora": None, "prompt": "",
                             "_den": den_default})
    return rows


def _api_seed(body):
    v = body.get("seed")
    if v is None or v == "":
        return None
    try:
        v = int(v)
    except (TypeError, ValueError):
        raise core.ApiError(400, "seed must be a whole number")
    return None if v < 0 else v % (2 ** 31 - 1)


def _api_check(app, body):
    info = remote_info(app)
    key = str(body.get("model") or info["default"])
    if key not in {m["key"] for m in info["models"]}:
        raise core.ApiError(400, NS.t("ph_none_installed"))
    if not info["detector"]:
        raise core.ApiError(400, tr("rf_ph_need_det"))
    return core.IMAGE_MODEL_BY_KEY[key]


def remote_params(app, body, input_path):
    m = _api_check(app, body)
    kinds = _api_kinds(body, ("face",) if body.get("faces") is not None else ())
    if not kinds:
        raise core.ApiError(400, tr("rf_ph_kind"))
    strength = str(body.get("strength") or "mid")
    strength = strength if strength in ("low", "mid", "high") else "mid"
    img = load_image(input_path)
    groups = []
    for kind in kinds:
        regs = _api_regions(app, img, kind)
        den_default = _api_denoise(kind, body.get("denoise"), PHONE_DENOISE[kind][strength])
        if kind == "face" and body.get("faces") is not None:
            rows = _api_face_rows(app, m, img, regs, body.get("faces"), bool(body.get("rest", False)), den_default)
        else:
            rows = [{"id": r["id"], "box": tuple(r["box"]), "on": True, "lora": None, "prompt": "", "_den": den_default}
                    for r in regs]
        for den in sorted({r["_den"] for r in rows}):
            groups.append((kind, [r for r in rows if r["_den"] == den], den))
    if not groups:
        raise core.ApiError(400, tr("rf_ph_none"))
    if any(r["lora"] for _k, rows, _d in groups for r in rows) and not core.peft_installed(app.paths):
        raise core.ApiError(503, "LoRA support is not installed on the PC yet: use any LoRA once on the PC, then retry")
    return {"img": img, "model": m, "jobs": groups, "seed": _api_seed(body), "profile": app.effective_profile(m),
            "outdir": os.path.join(app.v_outdir.get(), "refined")}


def remote_detect_params(app, body, input_path):
    _api_check(app, body)
    kinds = _api_kinds(body) or ["face"]
    img = load_image(input_path)
    found = {}
    for kind in kinds:
        found[kind + "s"] = [{"id": r["id"], "index": i + 1, "box": list(r["box"]),
                              "score": round(float(r.get("score", 1.0)), 3)}
                             for i, r in enumerate(_api_regions(app, img, kind))]
    return {"result": dict(found, width=img.width, height=img.height)}


def _api_result(sink, data):
    setter = getattr(sink, "result", None)
    if callable(setter):
        setter(data)
    elif getattr(sink, "job", None) is not None:
        sink.job.result = data


def remote_detect_job(app, p, sink):
    _api_result(sink, p["result"])


def remote_job(app, p, sink):
    m = p["model"]
    if app.engine.key != m["key"] or app.engine.profile != p["profile"]:
        sink.progress(None, NS.t("status_loading"))
        app.log(NS.t("log_loading", name=m["name"]))
        app.engine.load(m, core.image_model_dir(app.paths.models, m), p["profile"], app.hw)
    else:
        app.engine.unpark()
    ids = [r["id"] for _k, rows, _d in p["jobs"] for r in rows]
    app.log(tr("rf_ph_log", n=len(ids), ids=", ".join(ids)))
    total = max(1, len(ids))
    done = {"n": 0}
    out = p["img"]
    seeds = {}
    for kind, rows, den in p["jobs"]:
        base = done["n"]

        def pcb(k, n, rid, base=base):
            done["n"] = base + k
            sink.progress(done["n"] * 100.0 / total, rid)

        seed = p.get("seed")
        out, sd = core.refine_regions(app.engine, m, out, rows, kind, [], den,
                                      None if seed is None else seed + base, progress_cb=pcb, abort_event=app.abort)
        seeds.update(sd)
        done["n"] = base + len(rows)
    meta = {"app": "%s %s" % (NS.APP_NAME, NS.APP_VERSION), "stage": "refine", "model": m["name"],
            "model_key": m["key"], "seeds": seeds, "regions": ids, "width": out.width, "height": out.height}
    path = save_refined(out, p["outdir"], "phone_" + time.strftime("%Y%m%d_%H%M%S"), meta)
    app.log("💾 " + path)
    regions = [{"id": r["id"], "kind": kind, "box": list(r["box"]), "lora": r["lora"][3]["name"] if r["lora"] else "",
                "weight": r["lora"][2] if r["lora"] else 0, "prompt": r["prompt"], "denoise": den,
                "seed": seeds.get(r["id"])} for kind, rows, den in p["jobs"] for r in rows]
    res = {"width": out.width, "height": out.height, "model": m["key"], "regions": regions}
    _api_result(sink, res)
    sink.add(path, "image")
