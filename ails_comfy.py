import json
import os
import time
import uuid
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

AUX = "https://github.com/Fannovel16/comfyui_controlnet_aux"
AD = "https://huggingface.co/ByteDance/AnimateDiff-Lightning/tree/main"
CAT = [
    ("DWPose · Vücut, el ve yüz", "DWPreprocessor", AUX),
    ("OpenPose · İskelet", "OpenposePreprocessor", AUX),
    ("Depth Anything V2 · Derinlik", "DepthAnythingV2Preprocessor", AUX),
    ("Canny · Kenarlar", "Canny", "https://github.com/Comfy-Org/ComfyUI"),
    ("Lineart · Çizgiler", "LineArtPreprocessor", AUX),
    ("Normal BAE · Yüzey yönü", "BAE-NormalMapPreprocessor", AUX),
    ("HED · Yumuşak kenarlar", "HEDPreprocessor", AUX),
    ("ControlNet · Poz", "ControlNetLoader", "https://huggingface.co/lllyasviel/control_v11p_sd15_openpose"),
    ("ControlNet · Derinlik", "ControlNetLoader", "https://huggingface.co/lllyasviel/control_v11f1p_sd15_depth"),
    ("ControlNet · Kenar", "ControlNetLoader", "https://huggingface.co/lllyasviel/control_v11p_sd15_canny"),
    ("IP-Adapter · Referans", "IPAdapterAdvanced", "https://github.com/cubiq/ComfyUI_IPAdapter_plus"),
    ("AnimateDiff · Hareket", "ADE_LoadAnimateDiffModel", "https://github.com/Kosinkadink/ComfyUI-AnimateDiff-Evolved"),
    ("Lightning · 4 / 8", "ADE_LoadAnimateDiffModel", AD),
    ("RIFE · Ara kare", "RIFE VFI", "https://github.com/Fannovel16/ComfyUI-Frame-Interpolation"),
    ("Video Helper Suite", "VHS_LoadVideo", "https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite"),
    ("ComfyUI Desktop", "LoadImage", "https://www.comfy.org/download")]
FILTERS = [x[1] for x in CAT[:7]]
TYPES = set(FILTERS) | set("LoadImage LoadVideo GetVideoComponents SaveWEBM SaveImage PreviewImage ImageScale ImageScaleBy CheckpointLoaderSimple CLIPTextEncode KSampler EmptyLatentImage VAEEncode VAEDecode ControlNetLoader ControlNetApplyAdvanced UpscaleModelLoader ImageUpscaleWithModel ImageBatch ImageFromBatch".split())
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm", ".mkv"}


TYPES.update("StudioSD15 StudioFaceHandDetail ADE_StandardUniformContextOptions ADE_AnimateDiffLoaderGen1 RepeatLatentBatch CreateVideo SaveVideo CLIPVisionLoader IPAdapterModelLoader IPAdapterAdvanced".split())
TYPES.add("RIFE VFI")

TYPES.update(("LoraLoader","StudioSDXL"))

def customize(g,size,adapters):
    if size:
        w,h=size
        if not all(128<=x<=2048 and x%8==0 for x in size):
            raise ValueError("Boyutlar 128–2048 arasında ve 8’in katı olmalı.")
        for node in g.values():
            if node["class_type"] in ("EmptyLatentImage","ImageScale"):
                node["inputs"].update(width=w,height=h)
    base=next(k for k,n in g.items() if n["class_type"] in ("StudioSD15","StudioSDXL"))
    last=base
    original=list(g.values())
    for name,power in adapters:
        if not name.lower().endswith(".safetensors") or not -2<=power<=2:
            raise ValueError("LoRA gücü −2 ile 2 arasında olmalı.")
        if not power:
            continue
        key=str(len(g)+1)
        g[key]=dict(class_type="LoraLoader",inputs=dict(model=[last,0],clip=[last,1],lora_name=name,strength_model=power,strength_clip=power))
        last=key
    for node in original:
        for edge in node["inputs"].values():
            if isinstance(edge,list) and edge[0]==base and edge[1] in (0,1):
                edge[0]=last
    return g


def missing_guides(info,selected):
    def found(cls,key,*parts):
        spec=info.get(cls,{}).get("input",{}).get("required",{}).get(key)
        if not spec:
            return False
        names=spec[0] if isinstance(spec[0],list) else spec[1].get("options",[])
        return any(all(part in name.lower() for part in parts) for name in names)
    missing={}
    for key,label in (("openpose","Poz"),("depth","Derinlik"),("canny","Kenar")):
        if key in selected and not found("ControlNetLoader","control_net_name","sd15",key):
            missing[key]=label+" (SD 1.5)"
    if "ip" in selected:
        need=[]
        if not found("IPAdapterModelLoader","ipadapter_file","ip-adapter_sd15."):
            need.append("IP-Adapter SD 1.5")
        if not found("CLIPVisionLoader","clip_name","vit-h"):
            need.append("CLIP ViT-H")
        if need:
            missing["ip"]=" + ".join(need)
    return missing

def motion_graph(prompt,steps=4,frames=16,extras=(),info=None,save=False,width=320,height=576):
    if steps not in (4,8) or not 2<=frames<=32:
        raise ValueError("Adım veya kare sayısı geçersiz.")
    g={}
    def add(cls,**kw):
        k=str(len(g)+1)
        g[k]=dict(class_type=cls,inputs=kw)
        return [k,0]
    def pick(cls,key,parts,default):
        if info is None:
            return default
        spec=info[cls]["input"]["required"][key]
        names=spec[0] if isinstance(spec[0],list) else spec[1]["options"]
        for name in sorted(names,key=lambda x:not x.startswith("animatediff_lightning_")):
            if all(t in name.lower() for t in parts):
                return name
        raise ValueError("Eksik model · "+default+" · Ek seçeneklerden kapatabilirsiniz.")
    file=pick("ADE_AnimateDiffLoaderGen1","model_name",[f"lightning_{steps}step_comfyui"],f"animatediff_lightning_{steps}step_comfyui.safetensors")
    image=add("ImageScale",image=add("LoadImage",image="input.png"),upscale_method="lanczos",width=width,height=height,crop="center")
    model=add("StudioSD15")
    clip,vae=[model[0],1],[model[0],2]
    pos=add("CLIPTextEncode",clip=clip,text=prompt.strip() or "gentle breathing, small head turn, fixed camera")
    neg=add("CLIPTextEncode",clip=clip,text="")
    for key,cls,weight in (("openpose","DWPreprocessor",.65),("depth","DepthAnythingV2Preprocessor",.45),("canny","Canny",.25)):
        if key not in extras:
            continue
        name=pick("ControlNetLoader","control_net_name",["sd15",key],"control_sd15_"+key)
        hint=add(cls,image=image,**({"low_threshold":.4,"high_threshold":.8} if key=="canny" else {"resolution":512}))
        if save:
            add("SaveImage",images=hint,filename_prefix=key)
        ctrl=add("ControlNetLoader",control_net_name=name)
        pos=add("ControlNetApplyAdvanced",positive=pos,negative=neg,control_net=ctrl,image=hint,strength=weight,start_percent=0.,end_percent=.8)
        neg=[pos[0],1]
    if "ip" in extras:
        adapter=add("IPAdapterModelLoader",ipadapter_file=pick("IPAdapterModelLoader","ipadapter_file",["ip-adapter_sd15."],"ip-adapter_sd15.safetensors"))
        vision=add("CLIPVisionLoader",clip_name=pick("CLIPVisionLoader","clip_name",["vit-h"],"CLIP-ViT-H.safetensors"))
        model=add("IPAdapterAdvanced",model=model,ipadapter=adapter,clip_vision=vision,image=image,weight=.75,weight_type="linear",combine_embeds="concat",start_at=0.,end_at=1.,embeds_scaling="V only")
    ctx=add("ADE_StandardUniformContextOptions",context_length=16,context_stride=1,context_overlap=4)
    model=add("ADE_AnimateDiffLoaderGen1",model=model,model_name=file,beta_schedule="autoselect",context_options=ctx)
    latent=add("RepeatLatentBatch",samples=add("VAEEncode",pixels=image,vae=vae),amount=frames)
    result=add("KSampler",model=model,positive=pos,negative=neg,latent_image=latent,seed=uuid.uuid4().int%2**48,steps=steps,cfg=1.,sampler_name="euler",scheduler="sgm_uniform",denoise=.55)
    images=add("VAEDecode",samples=result,vae=vae)
    if "detail" in extras:
        pose=add("DWPreprocessor",image=images,resolution=512)
        images=add("StudioFaceHandDetail",images=images,poses=[pose[0],1])
    fps=8
    if "rife" in extras:
        images=add("RIFE VFI",frames=images,ckpt_name="rife49.pth",multiplier=2,clear_cache_after_n_frames=4,fast_mode=True,ensemble=False,scale_factor=1.,batch_size=1,torch_compile=False)
        fps=16
    add("SaveVideo",video=add("CreateVideo",images=images,fps=float(fps)),filename_prefix="Studio",format="mp4")
    return g


PRESETS=[
 ("Görsel · Stüdyo portresi","portrait of an adult in a navy jacket, soft studio lighting, 85mm lens, neutral background",512,640,22),
 ("Görsel · Ürün fotoğrafı","ceramic coffee cup on a stone pedestal, softbox light, clean product photography",512,512,20),
 ("Görsel · Sinematik manzara","alpine lake at sunrise, golden light, distant mountains, cinematic landscape",704,448,24),
 ("Video · Hafif portre hareketi","natural breathing, subtle blink, slight head turn, static camera, steady background",320,576,4),
 ("Video · Ürün yakınlaşma","slow smooth camera push in, stable product, soft reflections",448,448,4),
 ("Video · Yatay doğa","leaves moving gently in the breeze, slow clouds, stable camera",576,320,8)]

PRESETS.extend([
    ('Görsel · Botanik suluboya', 'botanical watercolor illustration of a flowering orange branch, delicate white blossoms, ripe oranges, soft pigment blooms on ivory cotton paper, fine ink outlines, soft morning light, art print, unlettered', 512, 640, 22),
    ('Görsel · Minyatür atölye', 'isometric miniature pottery workshop, tiny ceramic bowls, spinning wheel, open timber shelves, warm sunlight from a skylight, handcrafted clay diorama, soft shadows, detailed textures', 512, 512, 20),
    ('Görsel · Yağmurlu tramvay', 'red vintage tram at a rainy city crossroads at blue hour, wet cobblestones reflecting warm lanterns, moody film still, deep indigo sky, wide street photography, crisp details', 704, 448, 24),
    ('Video · Kumaş esintisi', 'a soft breeze gently ripples the hanging fabric, subtle folds billow and settle, still background, unchanged textile pattern, locked camera', 320, 576, 4),
    ('Video · Fincan buharı', 'thin translucent steam slowly curls upward from the hot drink and dissipates, stationary cup and tabletop, stable lighting, locked camera', 448, 448, 4),
    ('Video · Sahil dalgaları', 'small waves roll gently onto the beach, white foam recedes slowly, sunlight flickers on the water, level stationary horizon, locked wide shot', 576, 320, 8)
])

PRESETS.extend([
    ("Görsel · LoRA portre testi","studio portrait of an adult woman in a navy jacket, natural expression, looking at camera, soft studio lighting, 85mm lens, light gray background, realistic skin texture, medium shot",512,640,24),
    ("Görsel · Karakter boydan","full body photo of an adult fashion model, black embroidered jacket, hands relaxed, visible shoes, neutral studio background, even lighting",512,896,24),
    ("Video · Sabit portre testi","subtle natural breathing, one soft blink, fixed camera, same face, consistent outfit, uniform gray background",320,576,4),
    ("Video · Hafif dönüş","slow gentle head turn to the left, subtle hair movement, body still, steady lighting, locked camera",320,576,8)
])

def preset_graph(index,text=None,image_model="SD 1.5",video_steps="Otomatik"):
    title,example,w,h,n=PRESETS[index]
    prompt=text or example
    if title.startswith("Video"):
        return motion_graph(prompt,n if video_steps=="Otomatik" else int(video_steps),16,width=w,height=h)
    def node(cls,**inputs):
        return {"class_type":cls,"inputs":inputs}
    return {"1":node("StudioSDXL" if image_model=="SDXL" else "StudioSD15"),
            "2":node("CLIPTextEncode",clip=["1",1],text=prompt),
            "3":node("CLIPTextEncode",clip=["1",1],text="blurry, distorted, watermark, text"),
            "4":node("EmptyLatentImage",width=w,height=h,batch_size=1),
            "5":node("KSampler",model=["1",0],positive=["2",0],negative=["3",0],latent_image=["4",0],seed=uuid.uuid4().int%2**48,steps=n,cfg=6.5,sampler_name="dpmpp_2m",scheduler="karras",denoise=1.),
            "6":node("VAEDecode",samples=["5",0],vae=["1",2]),
            "7":node("SaveImage",images=["6",0],filename_prefix="Studio")}


def graph(video, steps, save):
    nodes = {}
    def add(cls, **inputs):
        key = str(len(nodes) + 1)
        nodes[key] = {"class_type": cls, "inputs": inputs}
        return [key, 0]
    if video:
        link = add("GetVideoComponents", video=add("LoadVideo", file="input.mp4"))
        fps = [link[0], 2]
    else:
        link = add("LoadImage", image="input.png")
    for i, cls in enumerate(steps):
        if cls not in FILTERS:
            raise ValueError(cls)
        opts = {"low_threshold": 0.4, "high_threshold": 0.8} if cls == "Canny" else {"resolution": 512}
        link = add(cls, image=link, **opts)
        if save or i == len(steps)-1:
            prefix = "AILS_" + str(i + 1)
            if video:
                add("SaveWEBM", images=link, fps=fps, filename_prefix=prefix, codec="vp9", crf=16.0)
            else:
                add("SaveImage", images=link, filename_prefix=prefix)
    if not steps:
        raise ValueError("Önce bir işlem ekleyin.")
    return nodes


def check(g, info=None):
    if not isinstance(g, dict) or not g or len(g) > 150 or "nodes" in g:
        raise ValueError("ComfyUI → Export (API) JSON gerekli.")
    sources, done, active = [], set(), set()
    def visit(k):
        if k in active or k not in g:
            raise ValueError("Geçersiz bağlantı · " + str(k))
        if k in done:
            return
        active.add(k)
        node = g[k]
        cls = node["class_type"]
        if cls not in TYPES:
            raise ValueError("Bu sürümde desteklenmeyen düğüm · " + cls)
        if cls in ("LoadImage", "LoadVideo"):
            sources.append(k)
        inputs = node["inputs"]
        if not isinstance(inputs, dict):
            raise ValueError(k)
        if info is not None:
            if cls not in info:
                raise ValueError("ComfyUI'de eksik · " + cls)
            for name, spec in info[cls]["input"].get("required", {}).items():
                if name in inputs:
                    continue
                options = spec[1] if len(spec)>1 and isinstance(spec[1],dict) else {}
                if "default" in options:
                    inputs[name] = options["default"]
                elif isinstance(spec[0], list) and spec[0]:
                    inputs[name] = spec[0][0]
                else:
                    raise ValueError(f"{cls} · {name} eksik")
        for name, value in inputs.items():
            if isinstance(value, list):
                if len(value)!=2 or not isinstance(value[1],int) or value[1]<0:
                    raise ValueError(name)
                visit(value[0])
                if info is not None:
                    outputs=info[g[value[0]]["class_type"]]["output"]
                    spec=info[cls]["input"].get("required",{}).get(name) or info[cls]["input"].get("optional",{}).get(name)
                    if spec and isinstance(spec[0],str) and value[1]<len(outputs) and spec[0] not in ("*","COMBO") and outputs[value[1]] not in ("*",*spec[0].split(",")):
                        raise ValueError(f"{cls} · {name} uyumsuz giriş")
                    if value[1]>=len(outputs):
                        raise ValueError(f"{cls} · {name}")
            elif not isinstance(value,(str,int,float,bool)):
                raise ValueError(name)
            elif isinstance(value,str) and name not in ("text", "filename_prefix") and (".." in value.replace("\\","/").split("/") or ":" in value or value.startswith(("/","\\"))):
                raise ValueError(name)
        active.remove(k)
        done.add(k)
    for key in g:
        visit(key)
    if len(sources)>1 or (not sources and not any(n["class_type"]=="EmptyLatentImage" for n in g.values())) or not any(n["class_type"] in ("SaveImage","SaveWEBM","SaveVideo","PreviewImage") for n in g.values()):
        raise ValueError("Bir görsel veya video girişi ve en az bir kayıt çıkışı gerekli.")
    return sources[0] if sources else None


class Monitor:
    def __init__(self,app):
        self.app=app
        self.text=tk.StringVar(master=app.r,value="Hazır")
        self.elapsed=tk.StringVar(master=app.r,value="")
        self.started=None
        self.bars=[]
        self.buttons=[]
        self.latest=None
        self.files=[]
        self.title=tk.StringVar(master=app.r,value="Henüz çıktı yok")
        self.scan()
    def scan(self):
        folder=Path(self.app.v_outdir.get())/"ComfyUI"
        try:
            sources=[folder]
            if getattr(getattr(self.app,"paths",None),"models",None):
                sources.append(Path(self.app.paths.models).parent/"ComfyUI-Bridge"/"output")
            self.files=sorted({p for directory in sources for p in directory.glob("*") if (directory==folder or not p.name.startswith("AILS_")) and p.suffix.lower() in MEDIA and p.is_file()},key=lambda p:p.stat().st_mtime,reverse=True)
        except OSError:
            self.files=[]
        self.latest=next((p for p in self.files if p.suffix.lower() in (".mp4",".webm",".mov",".mkv")),None)
        self.pictures=[p for p in self.files if p.suffix.lower() in (".png",".jpg",".jpeg",".webp")]
        self.videos=[p for p in self.files if p.suffix.lower() in (".mp4",".webm",".mov",".mkv")]
        self.title.set(f"{len(self.pictures)} görsel · {len(self.videos)} video")
    def tick(self):
        if self.started is not None:
            s=int(time.monotonic()-self.started)
            self.elapsed.set(f"{s//60:02d}:{s%60:02d}")
            self.timer=self.app.r.after(1000,self.tick)
    def lock_buttons(self,locked):
        self.buttons=[b for b in self.buttons if b.winfo_exists()]
        for b in self.buttons:
            b.configure(state="disabled" if locked else "normal",bg="#394540" if locked else "#107561")
    def begin(self):
        self.lock_buttons(True)
        if self.started is not None:
            self.app.r.after_cancel(self.timer)
        self.started=time.monotonic()
        self.tick()
        self.update("Hazırlanıyor")
    def update(self,msg,pct=None):
        self.text.set(str(msg).replace("\n"," ")[:230])
        self.bars=[b for b in self.bars if b.winfo_exists()]
        for bar in self.bars:
            busy=pct is None and self.started is not None
            if busy and str(bar["mode"])!="indeterminate":
                bar.configure(mode="indeterminate")
                bar.start(25)
            elif not busy:
                bar.stop()
                bar.configure(mode="determinate",value=max(0,min(100,pct or 0)))
    def finish(self,msg,pct=0):
        self.lock_buttons(False)
        if self.started is not None:
            self.app.r.after_cancel(self.timer)
        self.started=None
        self.update(msg,pct)
    def bar(self,parent,ns,home=False,video=False):
        board=tk.Frame(parent,bg=ns.FRM)
        board.pack(fill="x",padx=4,pady=4)
        line=tk.Frame(board,bg=ns.FRM)
        line.pack(fill="x")
        tk.Label(line,text="ComfyUI",font=self.app.f.b10,bg=ns.FRM,fg=ns.BLUE).pack(side="left",padx=5)
        tk.Label(line,textvariable=self.elapsed,bg=ns.FRM,fg=ns.TXT).pack(side="right",padx=6)
        tk.Label(line,textvariable=self.text,anchor="w",justify="left",wraplength=460,bg=ns.FRM,fg=ns.TXT).pack(side="left",fill="x",expand=True)
        bar=ttk.Progressbar(board,maximum=100)
        bar.pack(fill="x",pady=3)
        self.bars.append(bar)
        if self.started is not None:
            bar.configure(mode="indeterminate")
            bar.start(25)
        actions=tk.Frame(board,bg=ns.FRM)
        actions.pack(fill="x")
        def play(is_video):
            self.scan()
            items=self.videos if is_video else self.pictures
            if items:
                open_media(str(items[0]))
            else:
                self.history(ns,is_video)
        ttk.Button(actions,text="Tam ComfyUI",command=lambda:full_editor(self.app,ns)).pack(side="left",padx=2)
        if home:
            ttk.Button(actions,text="Görsel üret",command=lambda:self.app.open_comfy(False)).pack(side="left")
            ttk.Button(actions,text="Video üret",command=lambda:self.app.open_comfy(True)).pack(side="left")
        if home or not video:
            ttk.Button(actions,text="Son görseli aç",command=lambda:play(False)).pack(side="left",padx=3)
            ttk.Button(actions,text="Yüz / El düzelt",command=self.refine).pack(side="left",padx=2)
        if home or video:
            ttk.Button(actions,text="Son videoyu aç",command=lambda:play(True)).pack(side="left",padx=3)
        if not home:
            ttk.Button(actions,text="Video geçmişi" if video else "Görsel geçmişi",command=lambda:self.history(ns,video)).pack(side="left")
        tk.Label(actions,textvariable=self.title,bg=ns.FRM,fg=ns.BLUE).pack(side="right",padx=6)
    def refine(self,path=None):
        if path is None:
            self.scan()
            path=self.pictures[0] if self.pictures else None
        if not path or not path.is_file() or path.suffix.lower() not in (".png",".jpg",".jpeg",".webp"):
            messagebox.showinfo("ComfyUI","Önce bir görsel seçin.",parent=self.app.r)
            return
        self.app.open_refine(str(path))
    def history(self,ns,video=False):
        page=self.app.tool_page(False)
        page.title("ComfyUI · "+("Video geçmişi" if video else "Görsel geçmişi"))
        actions=tk.Frame(page,bg=ns.BG)
        actions.pack(fill="x",pady=6)
        tree=ttk.Treeview(page,columns=("date","kind","file"),show="headings",selectmode="browse")
        for k,title,width in (("date","Tarih",155),("kind","Tür",70),("file","Dosya",380)):
            tree.column(k,width=width,minwidth=55)
            tree.heading(k,text=title)
        sb=ttk.Scrollbar(page,command=tree.yview)
        sb.pack(side="right",fill="y")
        tree.configure(yscrollcommand=sb.set)
        tree.pack(fill="both",expand=True)
        paths={}
        def refresh():
            self.scan()
            tree.delete(*tree.get_children())
            paths.clear()
            for p in (self.videos if video else self.pictures):
                try:
                    stamp=time.strftime("%d.%m.%Y %H:%M",time.localtime(p.stat().st_mtime))
                except OSError:
                    continue
                paths[tree.insert("","end",values=(stamp,p.suffix[1:].upper(),p.name))]=p
            if paths:
                tree.selection_set(next(iter(paths)))
        def play(event=None):
            if tree.selection():
                f=paths[tree.selection()[0]]
                if f.is_file():
                    open_media(str(f))
        tree.bind("<Double-1>",play)
        tree.bind("<Return>",play)
        ttk.Button(actions,text="Seçileni aç",command=play).pack(side="left")
        if not video:
            def refine_selected():
                if tree.selection():
                    self.refine(paths[tree.selection()[0]])
                else:
                    messagebox.showinfo("ComfyUI","Listeden bir görsel seçin.",parent=page)
            ttk.Button(actions,text="Yüz / El düzelt",command=refine_selected).pack(side="left",padx=5)
        ttk.Button(actions,text="Yenile",command=refresh).pack(side="left")
        refresh()


def monitor(app):
    if not hasattr(app,"_comfy_monitor"):
        app._comfy_monitor=Monitor(app)
    return app._comfy_monitor


class Local:
    def __init__(self, port):
        import requests
        port=int(port)
        if not 1<=port<=65535:
            raise ValueError("Port")
        self.url=f"http://127.0.0.1:{port}/"
        self.s=requests.Session()
        self.s.trust_env=False

    def call(self, route, **kw):
        r=self.s.request("POST" if "files" in kw or "json" in kw else "GET", self.url+route,
                         timeout=(3,90), allow_redirects=False, **kw)
        if r.status_code!=200:
            raise ValueError(f"ComfyUI {r.status_code} · {r.text[:240]}")
        return r

    def submit(self,g,notify,stop):
        client=uuid.uuid4().hex
        ws=None
        try:
            try:
                import websocket
                ws=websocket.create_connection(self.url.replace("http:","ws:")+"ws?clientId="+client,timeout=3,suppress_origin=True,http_no_proxy=["127.0.0.1"])
                ws.settimeout(.45)
            except Exception:
                ws=None
            pid=str(uuid.UUID(self.call("prompt",json={"prompt":g,"client_id":client}).json()["prompt_id"]))
            notify("Sıraya alındı · "+pid[:8])
            until=time.monotonic()+7200
            poll=0
            active=False
            names={"KSampler":"Görüntü üretiliyor","VAEDecode":"Kareler çözülüyor","VAEEncode":"Girdi hazırlanıyor","RIFE VFI":"Ara kareler","SaveVideo":"Video kaydediliyor","DWPreprocessor":"Poz analizi","IPAdapterAdvanced":"Kimlik hazırlanıyor","StudioSD15":"SD 1.5 yükleniyor","StudioSDXL":"SDXL yükleniyor","CLIPTextEncode":"İstem hazırlanıyor","SaveImage":"Görsel kaydediliyor"}
            while not stop.is_set():
                now=time.monotonic()
                if now>until:
                    raise TimeoutError("Takip süresi doldu · "+pid[:8])
                if now>=poll:
                    poll=now+2
                    rec=self.call("history/"+pid).json().get(pid)
                    if rec:
                        status=rec.get("status",{})
                        if status.get("status_str")=="error":
                            for typ,d in reversed(status.get("messages",[])):
                                if typ=="execution_error":
                                    raise ValueError(str(d.get("node_type",""))+" · "+str(d.get("exception_message",""))[:190])
                            raise ValueError("İş kesildi · "+pid[:8])
                        notify("Çıktı alınıyor")
                        return rec
                    if not active:
                        q=self.call("queue").json()
                        for j,item in enumerate(q.get("queue_pending",[])):
                            if item[1]==pid:
                                notify(f"Sırada · Önünde {j+len(q.get('queue_running',[]))} iş var")
                        if any(item[1]==pid for item in q.get("queue_running",[])):
                            active=True
                            notify("Çalışıyor · "+pid[:8])
                if not ws:
                    stop.wait(.45)
                    continue
                try:
                    raw=ws.recv()
                    if not raw:
                        ws.close()
                        ws=None
                        continue
                    if not isinstance(raw,str):
                        continue
                    event=json.loads(raw)
                except websocket.WebSocketTimeoutException:
                    continue
                except Exception:
                    ws.close()
                    ws=None
                    continue
                d=event.get("data") or {}
                if not isinstance(d,dict) or d.get("prompt_id")!=pid:
                    continue
                typ=event.get("type")
                cls=g.get(str(d.get("node")),{}).get("class_type","")
                label=names.get(cls,cls or "İşleniyor")
                if typ=="executing":
                    active=True
                    if d.get("node") is None:
                        poll=0
                    else:
                        notify(label)
                elif typ=="progress" and d.get("max"):
                    notify(f"{label} · {d['value']}/{d['max']}",100*d["value"]/d["max"])
                elif typ in ("execution_error","execution_success","execution_interrupted"):
                    poll=0
        finally:
            if ws:
                ws.close()

    def run(self,g,path,out,notify,stop):
        notify("Modeller ve bağlantılar kontrol ediliyor")
        key=check(g,self.call("object_info").json())
        tag="AILS_"+uuid.uuid4().hex
        if key is not None:
            video=g[key]["class_type"]=="LoadVideo"
            ext=path.suffix.lower()
            if ext not in MEDIA or video!=(ext in (".mp4",".mov",".webm",".mkv")):
                raise ValueError("Giriş dosyası akış türüne uymuyor.")
            if path.stat().st_size>128*1024**2:
                raise ValueError("Giriş en fazla 128 MB olabilir.")
            notify("Girdi aktarılıyor")
            with path.open("rb") as f:
                filename=self.call("upload/image",files={"image":(tag+ext,f)}).json()["name"]
            g[key]["inputs"]["file" if video else "image"]=filename
        for i,node in enumerate(g.values()):
            if node["class_type"] in ("SaveImage","SaveWEBM","SaveVideo"):
                node["inputs"]["filename_prefix"]=tag+"_"+str(i)
        if stop.is_set():
            return []
        rec=self.submit(g,notify,stop)
        if not rec:
            return []
        result=[]
        out.mkdir(parents=True,exist_ok=True)
        for k,output in rec["outputs"].items():
            for group in ("images","gifs","videos"):
                for item in output.get(group,[]):
                    name=item["filename"]
                    suffix=Path(name).suffix.lower()
                    if Path(name).name!=name or suffix not in MEDIA or item.get("type") not in ("output","temp"):
                        continue
                    dest=out/(tag+"_"+str(len(result)+1)+suffix)
                    tmp=dest.with_suffix(".part")
                    try:
                        with self.call("view",params={x:item.get(x,"") for x in ("filename","subfolder","type")},stream=True) as r,tmp.open("xb") as f:
                            for chunk in r.iter_content(262144):
                                if stop.is_set():
                                    return result
                                f.write(chunk)
                        tmp.replace(dest)
                    finally:
                        tmp.unlink(missing_ok=True)
                    result.append((k,dest))
        if not result:
            raise ValueError("Desteklenen bir görsel veya video dönmedi.")
        return result


def discover_models(app,ns):
    core=ns.core
    video=ns.VIDEO_MOD
    root=app.paths.models
    images={}
    videos={}
    try:
        custom,_=core.refresh_custom_models(app.paths)
    except (OSError,ValueError):
        custom=[]
    for m in list(core.IMAGE_MODELS)+list(custom):
        if not core.is_image_model_installed(root,m):
            continue
        key=m["key"]
        if key in ("sd15","sdxl"):
            images["SDXL" if key=="sdxl" else "SD 1.5"]=("graph",key,key)
        else:
            images["Studio · "+m["name"]+" ["+key+"]"]=("native",key,core.model_family(m))
    directory=Path(root).parent/"ComfyUI-Bridge"/"models"/"checkpoints"
    for p in directory.rglob("*.safetensors"):
        try:
            if p.is_symlink() or not p.resolve().is_relative_to(directory.resolve()):
                continue
            meta,shapes=core.read_safetensors_header(str(p))
            family,_=core.classify_safetensors(meta,shapes)
            if family in ("sd15","sdxl"):
                name=str(p.relative_to(directory))
                images["ComfyUI · "+name]=("checkpoint",name,family)
        except (OSError,ValueError,TypeError,KeyError):
            continue
    motion=directory.parent/"animatediff_models"
    for step in ("4","8"):
        if "SD 1.5" in images and any(motion.glob("*lightning_"+step+"step_comfyui.safetensors")):
            videos["Lightning · "+step+" adım"]=("graph",step,"sd15")
    if video is None:
        return images,videos
    try:
        local=video.local_video_models(root)
    except (OSError,ValueError):
        local={}
    for m in list(video.MODELS)+list(local.values()):
        if video._models_ok(app,m):
            videos["Studio · "+m["name"]+" ["+m["key"]+"]"]=("native",m["key"],"video")
    return images,videos


def compatible_lora(core,path,family):
    try:
        meta,shapes=core.read_safetensors_header(str(path))
        kind,_=core.classify_safetensors(meta,shapes)
        return kind=="lora" and core.lora_compat(core.detect_lora_base(meta,shapes),family)=="yes"
    except (ValueError,OSError,TypeError,KeyError):
        return False


WEBVIEW='import os,sys,ctypes,traceback\nfrom pathlib import Path\nbase=Path.cwd()\nsdk=base/"webview"\nos.environ["PATH"]=str(sdk)+os.pathsep+os.environ["PATH"]\nos.environ["WEBVIEW2_USER_DATA_FOLDER"]=str(base/"editor-profile")\nimport clr\nclr.AddReference("System.Windows.Forms")\nclr.AddReference("System.Drawing")\nfor name in ("Core","WinForms"):\n    clr.AddReference(str(sdk/("Microsoft.Web.WebView2."+name+".dll")))\nfrom System.Windows.Forms import Application,Form,FormBorderStyle,DockStyle,Timer\nfrom System.Threading import Thread,ThreadStart,ApartmentState\nfrom Microsoft.Web.WebView2.WinForms import WebView2\nfrom System import Uri,IntPtr\nfrom Microsoft.Web.WebView2.Core import CoreWebView2Environment\nfrom ctypes import wintypes as wt\nuser=ctypes.windll.user32\nuser.SetParent.argtypes=[wt.HWND,wt.HWND]\nuser.SetParent.restype=wt.HWND\nuser.GetClientRect.argtypes=[wt.HWND,ctypes.POINTER(wt.RECT)]\nuser.IsWindow.argtypes=[wt.HWND]\nparent=int(sys.argv[1])\nurl="http://127.0.0.1:8189/"\ndef main():\n    try:\n        Application.EnableVisualStyles()\n        form=Form()\n        form.FormBorderStyle=getattr(FormBorderStyle,"None")\n        form.ShowInTaskbar=False\n        form.TopLevel=False\n        handle=form.Handle.ToInt64()\n        user.SetParent(handle,parent)\n        browser=WebView2()\n        browser.Dock=DockStyle.Fill\n        form.Controls.Add(browser)\n        def nav(sender,e):\n            if not str(e.Uri).startswith(url):\n                e.Cancel=True\n        def initialized(sender,e):\n            if not e.IsSuccess:\n                print(str(e.InitializationException),flush=True)\n                form.Close()\n                return\n            def intercept(sender,event):\n                from urllib.parse import urlsplit\n                link=urlsplit(str(event.DownloadOperation.Uri))\n                if link.path.lower().endswith(".safetensors") or str(event.ResultFilePath).lower().endswith(".safetensors"):\n                    event.Cancel=True\n                    print("MODEL_DOWNLOAD",flush=True)\n            browser.CoreWebView2.DownloadStarting+=intercept\n            browser.CoreWebView2.NavigationStarting+=nav\n            browser.CoreWebView2.Settings.AreHostObjectsAllowed=False\n        browser.CoreWebView2InitializationCompleted+=initialized\n        def loaded(sender,e):\n            if e.IsSuccess:\n                print("READY",flush=True)\n        browser.NavigationCompleted+=loaded\n        import threading,queue,json\n        pending=queue.Queue()\n        def reader():\n            for line in sys.stdin:\n                pending.put(json.loads(line))\n        threading.Thread(target=reader,daemon=True).start()\n        def receive(sender,e):\n            text=e.TryGetWebMessageAsString()\n            if text.startswith("IMPORT"):\n                print(text,flush=True)\n        browser.WebMessageReceived+=receive\n        timer=Timer()\n        timer.Interval=250\n        def tick(*args):\n            rect=wt.RECT()\n            if not user.IsWindow(parent) or not user.GetClientRect(parent,ctypes.byref(rect)):\n                timer.Stop()\n                Application.ExitThread()\n                return\n            if browser.CoreWebView2 is not None and not pending.empty():\n                payload=pending.get()\n                script="""(async()=>{try{for(let i=0;i<100&&!window.app?.handleFile;i++)await new Promise(r=>setTimeout(r,150));const file=new File([DATA],"studio.json",{type:"application/json"});await window.app.handleFile(file,"file_drop",{newWorkflow:true,initiator:"user"});window.chrome.webview.postMessage("IMPORTED")}catch(e){window.chrome.webview.postMessage("IMPORT_FAILED "+String(e).slice(0,120))}})()"""\n                browser.ExecuteScriptAsync(script.replace("DATA",json.dumps(json.dumps(payload,ensure_ascii=False))))\n            if form.Width!=rect.right or form.Height!=rect.bottom:\n                form.SetBounds(0,0,max(1,rect.right),max(1,rect.bottom))\n        timer.Tick+=tick\n        timer.Start()\n        form.Show()\n        tick()\n        browser.Source=Uri(url)\n        Application.Run()\n    except Exception:\n        traceback.print_exc()\n        os._exit(1)\nif parent:\n    th=Thread(ThreadStart(main))\n    th.SetApartmentState(ApartmentState.STA)\n    th.Start()\n    th.Join()\nelse:\n    print(CoreWebView2Environment.GetAvailableBrowserVersionString())'


def workflow_parts(data):
    if not isinstance(data,dict):
        raise ValueError("ComfyUI JSON gerekli.")
    workflow=data if "nodes" in data else data.get("prompt",data)
    if not isinstance(workflow,dict):
        raise ValueError("Geçersiz iş akışı.")
    slots=[]
    kinds=set()
    if isinstance(workflow.get("nodes"),list):
        groups=workflow.get("definitions",{}).get("subgraphs",[])
        group_ids={str(g.get("id")) for g in groups}
        for group in [workflow,*groups]:
            for node in group["nodes"]:
                kind=node.get("type","")
                if kind not in group_ids and kind not in ("Note","Reroute","PrimitiveNode","MarkdownNote"):
                    kinds.add(kind)
                if kind not in ("LoadImage","LoadImageMask"):
                    continue
                widgets=node.get("widgets_values")
                if not isinstance(widgets,list):
                    widgets=node["widgets_values"]=[]
                if not widgets:
                    widgets.append("")
                slots.append((node.get("title") or kind,widgets,0))
    else:
        for k,node in workflow.items():
            if not isinstance(node,dict) or not isinstance(node.get("class_type"),str):
                raise ValueError("ComfyUI iş akışı veya API JSON seçin.")
            kind=node["class_type"]
            kinds.add(kind)
            if kind in ("LoadImage","LoadImageMask"):
                inputs=node["inputs"]
                if not isinstance(inputs.get("image"),list):
                    slots.append((node.get("_meta",{}).get("title") or kind,inputs,"image"))
    if not kinds:
        raise ValueError("Düğüm bulunamadı.")
    return workflow,slots,kinds


CHARACTER_VIEWS={
    "Yeni sahne":("Sahne",""),
    "Boydan · Arka":("Boydan_Arka","Full body from behind, facing away from camera, arms at sides, shoes visible"),
    "Portre · Arka":("Portre_Arka","Head and shoulders portrait from behind showing hair and back of head"),
    "Portre · Ön":("Portre_On","Straight-on head and shoulders portrait, face centered, looking into the lens"),
    "Sol profil":("Portre_Sol","Turn her head toward the left in a clear profile view. Frame head and shoulders, gaze toward the left edge"),
    "Sağ profil":("Portre_Sag","Turn her head toward the right in a clear profile view. Frame head and shoulders, gaze toward the right edge"),
    "Yakın plan":("Yakin","Close-up portrait"),
    "Boydan":("Boydan_On","Standing front view, arms relaxed down at the sides, full body from head to shoes, shoes visible"),
    "Boydan · Sol":("Boydan_Sol","Standing full body in exact side view facing the left edge of the picture, arms relaxed down, head to shoes visible"),
    "Boydan · Sağ":("Boydan_Sag","Standing full body in exact side view facing the right edge of the picture, arms relaxed down, head to shoes visible"),
    "T pozu · Ön":("T_On","Raise both arms to horizontal. Straight front view, perfectly straight line from wrist through shoulders to opposite wrist, silhouette of the capital letter T for 3D rigging. Rotate both hands to face the camera with open palms, thumbs up, five separated fingers on each hand. Zoom out to show fingertips and shoes with space around them"),
    "T pozu · Arka":("T_Arka","Back view, facing away, back of head visible. Full length T-pose for 3D rigging. Elbows and wrists exactly level with shoulders, both arms form a perfectly horizontal line. Wide framing with both hands and shoes fully visible")
}
CHARACTER_SETS={"4 açı":("Boydan","Sol profil","Sağ profil","Yakın plan"),
                "Karakter seti · 8":("Boydan","Portre · Ön","Sağ profil","Sol profil","Boydan · Sağ","Boydan · Sol","T pozu · Ön","T pozu · Arka")}

def remove_angle_clauses(text):
    import re
    parts=re.split(r"[,;\n]+",text)
    clean=[part.strip() for part in parts if part.strip() and not re.fullmatch(r"(?i)(?:(?:portre|potre|profil|düz|sağ|sol|arka|önden|ön|arkadan|boydan|bütün|tüm|vücut|t|pozu|şeklinde|ve|ile|8|açı|sağdan|soldan|sola|sağa|portrait|profile|front|left|right|back|view|full|body|and|pose|shot|headshot)\b[\s/+·-]*)+",part.strip())]
    return ", ".join(clean) or "One adult subject, consistent hairstyle and clothing, neutral studio background, single photograph"

def prompt_views(text):
    import re
    norm=text.casefold().replace("\u0307","").translate(str.maketrans("ışğçöü","isgcou"))
    if re.search(r"\b(?:8|sekiz|eight)\s*(?:aci|view|angle)|\b(?:tam karakter seti|character turnaround sheet)\b",norm):
        return CHARACTER_SETS["Karakter seti · 8"]
    result=[]
    last=""
    matches=list(re.finditer(r"\b(?:t[ -]?(?:poz\w*|pose\w*|sekl\w*|durus\w*)|boydan|(?:butun|tum|tam)\s+(?:vucut|boy|beden)|full[ -]?(?:body|length)|portre\w*|potre\w*|portrait\w*|profil\w*|yakin (?:plan|cekim)|close[ -]?up|headshot|sag(?:a|dan|danin)?|sol(?:a|dan)?|on(?:den)?|arka(?:dan)?|left|right|front|back|rear)\b",norm))
    def category(token):
        if token.startswith(("t ","t-","tpoz","tsek","tdur")):return "T"
        if token.startswith(("boy","butun","tum","tam","full")):return "body"
        if token.startswith(("por","pot","prof","head")):return "portrait"
        if token.startswith(("close","yakin")):return "close"
    tokens=[m.group() for m in matches]
    default=next((category(x) for x in tokens if category(x)),"")
    if not default and not re.search(r"\b(?:acidan|bakis|kameraya|bakiyor|donuk|view|facing|from|turn|arkadan|onden|sagdan|soldan)\b",norm):
        return ("Yeni sahne",)
    chunks=re.split(r"[,;+\n/]|(?:\s+(?:ve|sonra|and|then)\s+)",norm)
    for chunk in chunks:
        if not re.search(r"\b(?:portrait|portre|profil|boydan|view|acidan|facing|turn|left|right|front|rear|arka|back|sag|sol|on|full|butun|tum|tam|potre|headshot|t[- ]?|close|yakin)",chunk):
            continue
        words=[m.group() for m in re.finditer(matches[0].re,chunk)] if matches else []
        if not words:continue
        kinds=[category(x) for x in words if category(x)]
        kind="T" if "T" in kinds else "body" if "body" in kinds else "close" if "close" in kinds else "portrait" if kinds else last or default or "portrait"
        directions=[]
        for m in re.finditer(matches[0].re,chunk):
            word=m.group()
            if category(word) or re.match(r"\s+(?:el\w*|kol\w*|ayak\w*|omuz\w*|hand|arm|leg|foot|light|side lighting|isik\w*|plan\w*|cebi\w*)\b",chunk[m.end():]):continue
            if word.startswith(("sag","right")):directions.append("R")
            elif word.startswith(("sol","left")):directions.append("L")
            elif word.startswith(("arka","rear","back")):directions.append("B")
            elif word in ("on","onden","front"):directions.append("F")
        if not kinds and not directions:continue
        last=kind
        for d in directions or [""]:
            if kind=="T":key="T pozu · Arka" if d=="B" else "T pozu · Ön"
            elif d=="B":key="Boydan · Arka" if kind=="body" else "Portre · Arka"
            elif kind=="body":key={"L":"Boydan · Sol","R":"Boydan · Sağ"}.get(d,"Boydan")
            else:key={"L":"Sol profil","R":"Sağ profil"}.get(d,"Yakın plan" if kind=="close" else "Portre · Ön")
            if key not in result:result.append(key)
    return tuple(result) or ("Yeni sahne",)

def face_pass(core,engine,model,img,root,specs,weights,seed,callback,abort):
    from PIL import Image
    faces=core.find_regions(root,img,"face")
    if not faces:
        return img,{"reason":"none","face":0}
    f=max(faces,key=lambda item:item["box"][2]*item["box"][3])
    box=f["box"]
    if core.face_too_big(box,*img.size):
        return img,{"reason":"big","px":max(box[2:]),"face":0}
    x,y,w,h=core.square_crop(box,core.REFINE_KINDS["face"]["pad"],*img.size)
    crop=img.crop((x,y,x+w,y+h)).convert("RGB").resize((1024,1024),Image.Resampling.LANCZOS)
    original=[sp[:3] for sp in specs]
    chosen=[(key,path,weights.get(meta["name"],val)) for key,path,val,meta in specs]
    try:
        if chosen!=original:
            applied,err=engine.set_loras(chosen,keep_loaded=True)
            if err or len(applied)!=len(chosen):
                raise ValueError("Yüz LoRA gücü uygulanamadı.")
        detail=engine.generate(model,"Restore natural facial detail and sharp eyes in this exact crop. Keep the original identity, expression, gaze, head angle, framing and lighting.", "",1024,1024,4,1.,seed,callback,abort,reference=crop)
        if abort.is_set():
            raise core.AbortedError("user")
        mask=core.refine_mask((w,h),(box[0]-x,box[1]-y,box[2],box[3]),"face")
        out=img.copy()
        out.paste(detail.convert("RGB").resize((w,h),Image.Resampling.LANCZOS),(x,y),mask)
        return out,{"face":1,"reason":"done","id":f["id"],"px":1024,"weights":weights}
    finally:
        if chosen!=original:
            _,err=engine.set_loras(original,keep_loaded=True)
            if err:
                engine.unload()

def portrait_view(label):
    return label.startswith("Portre_") or label=="Yakin"

def release_idle_bridge(abort):
    import requests
    try:
        with requests.Session() as client:
            client.trust_env=False
            url="http://127.0.0.1:8189/"
            if "StudioSD15" not in client.get(url+"object_info/StudioSD15",timeout=2).json():
                return False
            if client.get(url+"prompt",timeout=2).json()["exec_info"]["queue_remaining"]!=0:
                return False
            client.post(url+"free",json={"unload_models":True,"free_memory":True},timeout=5).raise_for_status()
            return not abort.wait(6)
    except (KeyError,ValueError,OSError,requests.RequestException):
        return False

def reference_root(paths):
    return Path(paths.models).parent/"ComfyUI-Bridge"/"input"/"Studio-References"

PROFILE_TEXT={
    'Karakter profili':('Character profile', 'Charakterprofil', '캐릭터 프로필'),
    'Tek referans':('Single reference', 'Einzelreferenz', '단일 참조'),
    'İki referans':('Two references', 'Zwei Referenzen', '참조 2개'),
    'Sahne şablonu seç':('Choose scene', 'Szene wählen', '장면 선택'),
    'Kafe · Ön portre':('Café · Front portrait', 'Café · Frontalporträt', '카페 · 정면 인물'),
    'Şehir · Sol profil':('City · Left profile', 'Stadt · Linkes Profil', '도시 · 왼쪽 얼굴'),
    'Sahil · Sağ profil':('Beach · Right profile', 'Strand · Rechtes Profil', '해변 · 오른쪽 얼굴'),
    'Sokak · Boydan':('Street · Full body', 'Straße · Ganzkörper', '거리 · 전신'),
    'Podyum · Sol':('Runway · Left', 'Laufsteg · Links', '런웨이 · 왼쪽'),
    'Galeri · Sağ':('Gallery · Right', 'Galerie · Rechts', '갤러리 · 오른쪽'),
    'Modelleme · Ön T':('Modeling · Front T', 'Modell · T vorne', '모델링 · 정면 T자'),
    'Modelleme · Arka T':('Modeling · Rear T', 'Modell · T hinten', '모델링 · 후면 T자'),
    'İstemden otomatik':('From prompt', 'Aus Prompt', '프롬프트에서 자동 선택'),
    '4 açı':('4 views', '4 Ansichten', '4개 각도'),
    'Karakter seti · 8':('Character set · 8', 'Charakterset · 8', '캐릭터 세트 · 8'),
    'Yeni sahne':('New scene', 'Neue Szene', '새 장면'),
    'Boydan · Arka':('Full body · Back', 'Ganzkörper · Hinten', '전신 · 후면'),
    'Portre · Arka':('Portrait · Back', 'Porträt · Hinten', '인물 · 후면'),
    'Portre · Ön':('Portrait · Front', 'Porträt · Vorne', '인물 · 정면'),
    'Sol profil':('Left profile', 'Linkes Profil', '왼쪽 얼굴'),
    'Sağ profil':('Right profile', 'Rechtes Profil', '오른쪽 얼굴'),
    'Yakın plan':('Close-up', 'Nahaufnahme', '클로즈업'),
    'Boydan':('Full body', 'Ganzkörper', '전신'),
    'Boydan · Sol':('Full body · Left', 'Ganzkörper · Links', '전신 · 왼쪽'),
    'Boydan · Sağ':('Full body · Right', 'Ganzkörper · Rechts', '전신 · 오른쪽'),
    'T pozu · Ön':('T-pose · Front', 'T-Pose · Vorne', 'T자 · 정면'),
    'T pozu · Arka':('T-pose · Back', 'T-Pose · Hinten', 'T자 · 후면'),
    'Karakter seç':('Select character', 'Charakter wählen', '캐릭터 선택'),
    'Karakter adı':('Character name', 'Charaktername', '캐릭터 이름'),
    'Arşivden seç':('Browse archive', 'Archiv durchsuchen', '보관함에서 선택'),
    'Referans klasörü':('References', 'Referenzen', '참조 폴더'),
    'Set aç':('Open set', 'Set öffnen', '세트 열기'),
    'Kafe örneği':('Café example', 'Café-Beispiel', '카페 예시'),
    'Temizle':('Clear', 'Leeren', '지우기'),
    'LoRA karşılaştır':('Compare LoRAs', 'LoRAs vergleichen', 'LoRA 비교'),
    'Tam editöre aktar':('Send to full editor', 'Im Editor öffnen', '전체 편집기로 보내기'),
    'FLUX.2 modelleri':('FLUX.2 models', 'FLUX.2-Modelle', 'FLUX.2 모델'),
    'Hazır şablon':('Preset', 'Vorlage', '템플릿'),
    'Görsel istemi':('Image prompt', 'Bildprompt', '이미지 프롬프트'),
    'Karakter referansı':('Character reference', 'Charakterreferenz', '캐릭터 참조'),
    'Üretim sonucu':('Result', 'Ergebnis', '생성 결과'),
    'Referans seç':('Select reference', 'Referenz wählen', '참조 선택'),
    'Referans yok':('No reference', 'Keine Referenz', '참조 없음'),
    'Karakter üret':('Generate character', 'Charakter erstellen', '캐릭터 생성'),
    'Referansla üret':('Use reference', 'Mit Referenz erstellen', '참조로 생성'),
    'Fotoğraf üret':('Generate image', 'Bild erstellen', '이미지 생성'),
    'Referans yap':('Use as reference', 'Als Referenz', '참조로 사용'),
    'Yüz / El düzelt':('Fix face / hands', 'Gesicht / Hände', '얼굴 및 손 보정'),
    'Tam boy':('Full size', 'Vollbild', '전체 크기'),
    'İstem ve LoRA düzenle':('Edit prompt and LoRA', 'Prompt und LoRA bearbeiten', '프롬프트 및 LoRA 편집'),
    'Yeniden üret':('Regenerate', 'Neu erstellen', '다시 생성'),
    'Düzenleyici':('Editor', 'Editor', '편집기'),
    'Genel':('General', 'Allgemein', '기본'),
    'Yüz · Portre gücü':('Face · Portrait strength', 'Gesicht · Porträtstärke', '얼굴 · 인물 강도'),
    'Düzeltme':('Repair', 'Korrektur', '보정'),
    'Uzak çekimde yüz düzelt · 1024 × 1024':('Fix distant faces · 1024 × 1024', 'Ferne Gesichter korrigieren · 1024 × 1024', '멀리 있는 얼굴 보정 · 1024 × 1024'),
    'Bir görsel seçin veya istemden yeni karakter üretin.':('Choose an image or create a character from a prompt.', 'Bild wählen oder Charakter aus Prompt erstellen.', '이미지를 선택하거나 프롬프트로 캐릭터를 만드세요.'),
    'Üretilen çekimler burada görünecek.':('Generated views appear here.', 'Erstellte Ansichten erscheinen hier.', '생성한 이미지가 여기에 표시됩니다.'),
    'İstem':('Prompt', 'Prompt', '프롬프트'),
    'Referans':('Reference', 'Referenz', '참조'),
    'Açı eksik':('Missing view', 'Ansicht fehlt', '각도 누락'),
    '3 portre · 3 boydan · 2 T pozu':('3 portraits · 3 full body · 2 T-poses', '3 Porträts · 3 Ganzkörper · 2 T-Posen', '인물 3장 · 전신 3장 · T자 2장'),
    '{n} açı üret':('Generate {n} views', '{n} Ansichten erstellen', '{n}개 각도 생성'),
    '{n} açı':('{n} views', '{n} Ansichten', '{n}개 각도'),
    'Eksik':('Missing', 'Fehlt', '누락'),
    'Sekiz açı hazır':('All eight views ready', 'Alle acht Ansichten bereit', '8개 각도 준비 완료'),
    'Profil':('Profile', 'Profil', '프로필'),
    'İstem ve açı hazır · ':('Prompt and angle ready · ', 'Prompt und Ansicht bereit · ', '프롬프트와 각도 준비 완료 · '),
    'Profili kontrol edip üretin.':('Review the profile and generate.', 'Profil prüfen und erstellen.', '프로필을 확인하고 생성하세요.'),
    'İsterseniz karakter profili seçin.':('Optionally select a character profile.', 'Optional ein Charakterprofil auswählen.', '필요하면 캐릭터 프로필을 선택하세요.'),
    'Profilde bu çekime uygun açı yok':('No matching profile angle', 'Keine passende Ansicht im Profil', '맞는 참조 각도가 없습니다'),
    'Profil dosyası eksik. Karakter profilini yeniden seçin.':('Missing file. Reselect the character profile.', 'Datei fehlt. Profil erneut auswählen.', '파일이 누락되었습니다. 프로필을 다시 선택하세요.'),
    'Önce en az iki farklı açı üretin veya Set aç ile bir çekim klasörü seçin.':('Generate two views or use Open set to select a folder.', 'Zwei Ansichten erstellen oder mit Set öffnen einen Ordner wählen.', '각도 두 개를 생성하거나 세트 열기로 폴더를 선택하세요.'),
    'İki karakter açısını seçin veya Görsel üretimi ekranında profil seçip Tam editöre aktarın.':('Choose two views or send a profile from Image generation.', 'Zwei Ansichten wählen oder ein Profil aus der Bilderstellung senden.', '두 각도를 선택하거나 이미지 생성에서 프로필을 보내세요.'),
    'İndirilen şablonlar':('Workflow templates', 'Workflow-Vorlagen', '워크플로 템플릿'),
    'Onay bekleniyor':('Waiting for confirmation', 'Bestätigung ausstehend', '승인 대기 중'),
    'Onaylandı · {n} görsel sıraya alındı.':('Confirmed · {n} images queued.', 'Bestätigt · {n} Bilder in der Warteschlange.', '승인 완료 · 이미지 {n}장 대기 중'),
    'İstemden üretim':('From prompt', 'Aus Prompt', '프롬프트에서 생성'),
    'görsel':('images', 'Bilder', '이미지'),
    'Yüz düzeltme · 1024 × 1024 · Arkadan çekimlerde kapalı':('Face repair · 1024 × 1024 · Off for back views', 'Gesichtskorrektur · 1024 × 1024 · Aus für Rückansichten', '얼굴 보정 · 1024 × 1024 · 후면 제외'),
    'Yüksek bellek kullanımı':('High memory usage', 'Hoher Speicherbedarf', '높은 메모리 사용량'),
}

def profile_text(ns,text):
    lang=getattr(getattr(ns,"T",None),"code","tr")
    if lang=="tr" or text not in PROFILE_TEXT:
        return text
    return PROFILE_TEXT[text][{"de":1,"ko":2}.get(lang,0)]

def view_name(ns,path):
    key=Path(path).stem[3:]
    return profile_text(ns,next((title for title,(label,_) in CHARACTER_VIEWS.items() if label==key),key))

PROFILE_SCENES={
    "Kafe · Ön portre":("Portre · Ön","One adult character by a rainy cafe window, warm reflections, gentle smile, natural daylight, fine hair detail",512,640),
    "Şehir · Sol profil":("Sol profil","One adult character at a tram stop looking left, city lights at blue hour, soft rim light, candid photograph",512,640),
    "Sahil · Sağ profil":("Sağ profil","One adult character looking right over the sea at sunrise, hair moving slightly in the breeze, warm side light",512,640),
    "Sokak · Boydan":("Boydan","One adult character standing on a quiet cobblestone street, hands relaxed, realistic proportions, soft morning shadows",576,896),
    "Podyum · Sol":("Boydan · Sol","One adult character walking to the left on a minimal runway, natural stride, softbox lighting, visible shoes",576,896),
    "Galeri · Sağ":("Boydan · Sağ","One adult character facing right in a contemporary art gallery, relaxed posture, diffused daylight, visible shoes",576,896),
    "Modelleme · Ön T":("T pozu · Ön","One adult character on a light gray studio backdrop, orthographic lens, even lighting, no props",896,704),
    "Modelleme · Arka T":("T pozu · Arka","One adult character on a light gray studio backdrop, orthographic lens, even lighting, no props",896,704)
}

def profile_shots(folder):
    labels={label for label,_ in CHARACTER_VIEWS.values()}-{"Sahne"}
    aliases={"Boydan":"Boydan_On","Portre":"Portre_On","Sol":"Portre_Sol","Sag":"Portre_Sag"}
    found={}
    for file in sorted(Path(folder).glob("[0-9][0-9]_*.png")):
        label=file.stem[3:]
        label=aliases.get(label,label)
        if label in labels and file.is_file() and file.resolve().parent==Path(folder).resolve():
            found[label]=file
    return found

def studio_profiles(paths,ns=None):
    root=reference_root(paths)
    profiles={}
    for folder in sorted(root.glob("Karakter_*/*"),key=lambda p:p.name,reverse=True):
        if not folder.is_dir() or not folder.resolve().is_relative_to(root.resolve()):
            continue
        found=profile_shots(folder)
        if len(found)<2:
            continue
        title=folder.parent.name[9:]+" · "+folder.name+" · "+profile_text(ns,"{n} açı").format(n=len(found))
        profiles[title]=found
    return profiles

def profile_inputs(found,view,dual=True,ns=None):
    label=CHARACTER_VIEWS[view][0]
    side=label.rsplit("_",1)[-1]
    if side not in ("Sol","Sag","Arka"):
        side="On"
    if side=="Arka":
        choices=(label,"Boydan_Arka","T_Arka","Portre_Arka","Boydan_On")
    elif portrait_view(label):
        choices=(label,"Portre_On","Yakin","Boydan_"+side,"Boydan_On")
    else:
        choices=(label,"Boydan_"+side,"Boydan_On","T_On")
    first=next((k for k in choices if k in found),None)
    if not first:
        raise ValueError(profile_text(ns,"Profilde bu çekime uygun açı yok")+" · "+profile_text(ns,view))
    result=[found[first]]
    if dual:
        if side=="Arka":
            extra=("Portre_Arka","Boydan_Arka","T_Arka","Boydan_On")
        elif portrait_view(label):
            extra=("Portre_On","Yakin","Boydan_"+side,"Boydan_On")
        else:
            extra=("Portre_"+side,"Portre_On","Yakin","Boydan_On")
        other=next((found[k] for k in extra if k in found and k!=first),None)
        if other:
            result.append(other)
    return [str(path) for path in result]

def profile_prompt():
    return "The references show the same person. Render one person in a single photograph, preserving facial features, hair and outfit unless otherwise requested. "

def reference_group(paths,name):
    import re
    group=re.sub(r'[^\w-]+','_',name.strip())[:48].strip("_") or "Klein"
    return reference_root(paths)/("Karakter_"+group)/(time.strftime("%Y%m%d_%H%M%S_")+uuid.uuid4().hex[:6])

def archive_shot(paths,folder,path,meta,index,angle,reference=""):
    import shutil
    root=reference_root(paths)
    folder=Path(folder)
    if not folder.resolve().is_relative_to(root.resolve()):
        raise ValueError("Referans klasörü geçersiz.")
    folder.mkdir(exist_ok=True,parents=True)
    src=Path(path)
    if index==0 and reference:
        ref=Path(reference)
        if ref.suffix.lower() in (".jpg",".png",".jpeg",".webp") and ref.is_file():
            shutil.copyfile(ref,folder/("00_Referans"+ref.suffix.lower()))
    if angle not in {v[0] for v in CHARACTER_VIEWS.values()} and angle not in ("Boydan","Sol","Sag","Yakin","Sahne","LoRA_Acik","LoRA_Kapali","Portre"):
        angle="Sahne"
    dest=folder/f"{index+1:02d}_{angle}.png"
    shutil.copyfile(src,dest)
    values={k:meta[k] for k in ("prompt","user_text","seed","width","height","model_key","steps","loras","fix","face_weights","repair_weights","profile_views") if k in meta}
    values.update(shot=angle,file=dest.name)
    dest.with_suffix(".json").write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding="utf8")
    return dest

FLUX_FILES=(
 ("diffusion_models","flux-2-klein-4b-fp8.safetensors",4070624520,"97ed34fe0567e436200f2faee3939b88f2b5d99f8af2a4dc16532c4245c0ccb6","black-forest-labs/FLUX.2-klein-4b-fp8/resolve/main/"),
 ("text_encoders","qwen_3_4b.safetensors",8044982048,"6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a","Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/"),
 ("vae","flux2-vae.safetensors",336213556,"d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5","Comfy-Org/flux2-dev/resolve/main/split_files/vae/"))
def open_media(path):
    import subprocess,sys
    if os.name=="nt":
        os.startfile(str(path))
    else:
        subprocess.Popen(["open" if sys.platform=="darwin" else "xdg-open",str(path)])

def flux_download(app,parent,tell,verify=False):
    import threading,hashlib,shutil,requests
    base=Path(app.paths.models).parent/"ComfyUI-Bridge"/"models"
    if getattr(app,"_flux_transfer",False):
        tell("Model kontrolü veya indirme sürüyor.")
        return
    def report(msg):
        if parent.winfo_exists():
            tell(msg)
    def publish(msg):
        app.post(report,msg)
    def start(fetch):
        app._flux_transfer=True
        def worker():
            try:
                base.mkdir(parents=True,exist_ok=True)
                files=[(base/group/name,total,sha,url) for group,name,total,sha,url in FLUX_FILES]
                missing=sum(n for f,n,_,_ in files if not f.exists())
                if fetch and missing and shutil.disk_usage(base).free<missing+512*1024**2:
                    raise ValueError(f"Boş alan yetersiz · {missing/1e9:.2f} GB + 512 MB gerekli.")
                for i,(f,n,sha,url) in enumerate(files,1):
                    if getattr(app,"closing",False):
                        return
                    f.parent.mkdir(parents=True,exist_ok=True)
                    if not f.resolve().is_relative_to(base.resolve()):
                        raise ValueError("Geçersiz hedef klasör.")
                    exists=f.is_file()
                    if not exists and not fetch:
                        continue
                    tmp=f.with_suffix("."+uuid.uuid4().hex+".part")
                    h=hashlib.sha256()
                    pos=0
                    last=0
                    try:
                        def feed(block):
                            nonlocal pos,last
                            pos+=len(block)
                            if pos>n:
                                raise ValueError(f.name+" boyutu beklenenden büyük.")
                            h.update(block)
                            if time.monotonic()-last>.5:
                                last=time.monotonic()
                                publish(f"{i}/3 · "+("Doğrulanıyor" if exists else "İndiriliyor")+f" · {f.name} · %{pos*100//n} · {pos/1e9:.2f}/{n/1e9:.2f} GB")
                            if getattr(app,"closing",False):
                                raise ValueError("İşlem durdu.")
                        if exists:
                            with f.open("rb") as stream:
                                for part in iter(lambda:stream.read(4*1024**2),b""):
                                    feed(part)
                        else:
                            with requests.get("https://huggingface.co/"+url+f.name,stream=True,timeout=(15,60)) as response:
                                response.raise_for_status()
                                with tmp.open("xb") as stream:
                                    for part in response.iter_content(1024**2):
                                        feed(part)
                                        stream.write(part)
                        if pos!=n or h.hexdigest()!=sha:
                            raise ValueError(f.name+" doğrulanamadı. Mevcut dosya korunuyor.")
                        if not exists:
                            if f.exists():
                                raise FileExistsError(f.name)
                            tmp.rename(f)
                    finally:
                        tmp.unlink(missing_ok=True)
                if missing and not fetch:
                    publish(f"Eksik dosyalar · {missing/1e9:.2f} GB. FLUX.2 modelleri düğmesine basın.")
                else:
                    publish(("İndirme tamamlandı" if missing else "Model kontrolü tamamlandı")+" · 3/3 doğrulandı · "+str(base))
            except requests.RequestException as exc:
                publish("İndirme başarısız · "+f.name+" · "+str(getattr(exc.response,"status_code","Bağlantı hatası")))
            except Exception as exc:
                publish("Model işlemi durdu · "+str(exc)[:180])
            finally:
                app._flux_transfer=False
        threading.Thread(target=worker,daemon=True).start()
    missing=[(name,total) for group,name,total,_,_ in FLUX_FILES if not (base/group/name).is_file()]
    if missing and not verify:
        tell(f"{3-len(missing)}/3 bulundu · {len(missing)} eksik")
        msg="\n".join(name for name,n in missing)
        if not messagebox.askokcancel("FLUX.2 · Eksik modeller",f"Hugging Face · {sum(n for _,n in missing)/1e9:.2f} GB\n{msg}\n\n{base}\n\nYayıncıların lisans koşullarını kontrol edin. İndirilsin mi?",parent=parent):
            return
    tell("FLUX.2 · Model dosyaları kontrol ediliyor…")
    start(not verify)

def flux_graph(prompt,adapters=(),reference=False,width=512,height=640,seed=428617):
    g={}
    def add(kind,**values):
        key=str(len(g)+1)
        g[key]={"class_type":kind,"inputs":values}
        return [key,0]
    model=add("UNETLoader",unet_name=FLUX_FILES[0][1],weight_dtype="default")
    clip=add("CLIPLoader",clip_name=FLUX_FILES[1][1],type="flux2",device="default")
    vae=add("VAELoader",vae_name=FLUX_FILES[2][1])
    for name,weight in adapters:
        if not -2<=weight<=2 or not name.lower().endswith(".safetensors"):
            raise ValueError("LoRA değerlerini kontrol edin.")
        model=add("LoraLoaderModelOnly",model=model,lora_name=name,strength_model=weight)
    pos=add("CLIPTextEncode",clip=clip,text=prompt)
    neg=add("ConditioningZeroOut",conditioning=pos)
    refs=reference if isinstance(reference,(tuple,list)) else (["reference.png"] if reference else [])
    for index,path in enumerate(refs):
        image=add("LoadImage",image=Path(path).name)
        g[image[0]]["_meta"]={"title":f"Karakter {index+1} · "+Path(path).stem.replace("_"," ")}
        scaled=add("ImageScaleToTotalPixels",image=image,upscale_method="lanczos",megapixels=max(.1,min(1./len(refs),width*height/1e6)),resolution_steps=16)
        latent=add("VAEEncode",pixels=scaled,vae=vae)
        pos=add("ReferenceLatent",conditioning=pos,latent=latent)
        neg=add("ReferenceLatent",conditioning=neg,latent=latent)
    guider=add("CFGGuider",model=model,positive=pos,negative=neg,cfg=1.)
    empty=add("EmptyFlux2LatentImage",width=width,height=height,batch_size=1)
    out=add("SamplerCustomAdvanced",noise=add("RandomNoise",noise_seed=seed),guider=guider,sampler=add("KSamplerSelect",sampler_name="euler"),sigmas=add("Flux2Scheduler",steps=4,width=width,height=height),latent_image=empty)
    add("SaveImage",images=add("VAEDecode",samples=out,vae=vae),filename_prefix="Studio_Flux2")
    return g


def workflow_fields(g):
    controls=[]
    outputs=[]
    notes=[]
    ui=isinstance(g.get("nodes"),list)
    if ui:
        groups=[g,*g.get("definitions",{}).get("subgraphs",[])]
        nodes=[(n.get("id"),n) for group in groups for n in group.get("nodes",[])]
    else:
        nodes=list(g.items())
    for key,n in nodes:
        kind=n.get("type" if ui else "class_type","")
        title=(n.get("title") or n.get("_meta",{}).get("title") or kind)
        vals=n.get("widgets_values",[]) if ui else n.get("inputs",{})
        def read(field,idx):
            if isinstance(vals,dict):
                return vals.get(field)
            if isinstance(vals,list) and idx<len(vals):
                return vals[idx]
        def field(name,label,idx):
            val=read(name,idx)
            if isinstance(val,(int,float,str)) and not isinstance(val,bool):
                controls.append((str(key)+" · "+label,vals,name if isinstance(vals,dict) else idx,val))
        if kind in ("CLIPTextEncode","PrimitiveStringMultiline"):
            field("text" if kind=="CLIPTextEncode" else "value","İstem · "+title,0)
        elif kind in ("LoraLoaderModelOnly","LoraLoader"):
            field("lora_name","LoRA",0)
            field("strength_model","Model gücü",1)
            if kind=="LoraLoader":
                field("strength_clip","CLIP gücü",2)
        elif kind in ("UNETLoader","VAELoader","CLIPLoader","CheckpointLoaderSimple"):
            notes.append(f"{title} · {read(dict(UNETLoader='unet_name',VAELoader='vae_name',CLIPLoader='clip_name',CheckpointLoaderSimple='ckpt_name')[kind],0)}")
        elif kind in ("SaveImage","SaveVideo","SaveWEBM","VHS_VideoCombine","SaveAnimatedWEBP"):
            prefix=read("filename_prefix",0) if kind!="VHS_VideoCombine" or isinstance(vals,dict) else None
            outputs.append(f"{title} · {prefix or 'Dosya adını editörde kontrol edin'}")
        elif kind.startswith("Preview"):
            outputs.append(title+" · Yalnız önizleme")
        elif any(x in kind.lower() for x in ("save","output","loadvideo","loadaudio","imageinput","loadimagepath","upload","export")):
            notes.append(title+" · Giriş/çıkışı editörde kontrol edin")
        elif isinstance(vals,dict):
            for k in ("prompt","positive_prompt","negative_prompt","text"):
                if isinstance(vals.get(k),str):
                    field(k,title+" · "+k,0)
    return controls,outputs,notes

def full_editor(app,ns,initial=None,reference_path=""):
    import subprocess,threading,requests
    base=Path(app.paths.models).parent/"ComfyUI-Bridge"
    url="http://127.0.0.1:8189/"
    old=getattr(app,"_full_editor",None)
    if old and old.winfo_exists():
        old.shell.place(x=0,y=0,relwidth=1,relheight=1)
        old.lift()
        if initial is not None:
            old.set_workflow(initial,reference_path)
        return
    page=app.tool_page(False)
    if hasattr(page,"shell"):
        app._full_editor=page
        page.leave=page.shell.place_forget
    page.title("Tam ComfyUI")
    tools=tk.Frame(page,bg=ns.FRM)
    tools.pack(fill="x")
    status=tk.StringVar(value="Yerel motor başlatılıyor…")
    tk.Label(page,textvariable=status,bg=ns.FRM,fg=ns.BLUE,anchor="w",wraplength=860).pack(fill="x",padx=5)
    body=tk.Frame(page,bg=ns.BG)
    body.pack(fill="both",expand=True)
    side=tk.Frame(body,bg=ns.FRM)
    host=tk.Frame(body,bg=ns.BG)
    host.pack(fill="both",expand=True)
    cache={"ready":False,"busy":False,"paths":{},"nodes":set()}
    def tell(text):
        if page.winfo_exists():
            status.set(str(text)[:450])
    def task(fn):
        def work():
            try:
                fn()
            except Exception as exc:
                app.post(tell,str(exc)[:350])
        threading.Thread(target=work,daemon=True).start()
    def button(parent,title,command):
        b=ttk.Button(parent,text=title,command=command)
        b.pack(side="left",padx=4,pady=5)
        return b
    def toggle():
        if side.winfo_manager():
            side.pack_forget()
        else:
            side.pack(side="left",fill="y",before=host)
    def details():
        if "graph" not in cache:
            return
        missing=sorted(cache["kinds"]-cache["nodes"]) if cache["nodes"] else []
        msg=f"{len(cache['slots'])} görsel girişi"
        if missing:
            msg+=" · Sunucuda bulunamadı · "+", ".join(missing[:12])
        else:
            msg+=" · Model dosyalarını editörde kontrol edin."
        tell(msg)
    def prepare(data,selected_path=""):
        try:
            g,slots,kinds=workflow_parts(data)
        except Exception as exc:
            tell(exc)
            return
        cache.update(graph=g,slots=slots,kinds=kinds,paths={})
        if selected_path and slots:
            items=selected_path if isinstance(selected_path,(tuple,list)) else [selected_path]
            cache["paths"].update({i:Path(file) for i,file in enumerate(items[:len(slots)]) if file})
        if not side.winfo_manager():
            toggle()
        for child in side.winfo_children():
            child.destroy()
        tk.Label(side,text="Şablon girişleri",bg=ns.FRM,fg=ns.BLUE,font=app.f.b10).pack(pady=8)
        edits=[]
        def send():
            if not cache["ready"] or cache["busy"]:
                tell("Editör hazır olana kadar bekleyin.")
                return
            paths=dict(cache["paths"])
            for widget,dst,key,original in edits:
                value=widget.get("1.0","end-1c") if isinstance(widget,tk.Text) else widget.get()
                if isinstance(original,(int,float)):
                    try:
                        value=float(value.replace(",","."))
                        if not -2<=value<=2:
                            raise ValueError
                    except ValueError:
                        tell("LoRA gücü −2 ile 2 arasında olmalı.")
                        return
                if key=="lora_name" and (not value.lower().endswith(".safetensors") or ".." in Path(value).parts or ":" in value or Path(value).is_absolute()):
                    tell("Geçerli bir LoRA dosya adı girin.")
                    return
                dst[key]=value
            graph=json.loads(json.dumps(cache["graph"]))
            if not messagebox.askokcancel("Akışı editöre al",f"{len(paths)} dosya yerel ComfyUI giriş klasörüne kopyalanacak. Seçilmemiş girişler şablonda kalır. Yalnızca güvendiğiniz iş akışlarını açın.",parent=page):
                return
            cache["busy"]=True
            tell("Girişler hazırlanıyor…")
            def upload():
                client=Local(8189)
                try:
                    _,targets,_=workflow_parts(graph)
                    for i,p in paths.items():
                        with p.open("rb") as stream:
                            name=client.call("upload/image",files={"image":("studio_"+uuid.uuid4().hex+p.suffix.lower(),stream)}).json()["name"]
                        _,dst,key=targets[i]
                        dst[key]=name
                    stream=cache["process"].stdin
                    stream.write(json.dumps(graph)+"\n")
                    stream.flush()
                finally:
                    client.s.close()
                    cache["busy"]=False
            task(upload)
        ttk.Button(side,text="Editöre aktar",command=send).pack(fill="x",padx=8,pady=5)
        sc=tk.Canvas(side,width=250,bg=ns.FRM,highlightthickness=0)
        sb=ttk.Scrollbar(side,command=sc.yview)
        sb.pack(side="right",fill="y")
        sc.pack(fill="both",expand=True)
        sc.configure(yscrollcommand=sb.set)
        inside=tk.Frame(sc,bg=ns.FRM)
        sc.create_window(0,0,window=inside,anchor="nw",width=245)
        inside.bind("<Configure>",lambda e:sc.configure(scrollregion=sc.bbox("all")))
        controls,outputs,notes=workflow_fields(g)
        def info_label(text,fg=ns.TXT):
            tk.Label(inside,text=text,bg=ns.FRM,fg=fg,wraplength=223,justify="left",anchor="w").pack(fill="x",padx=7,pady=3)
        info_label("Çıktı · "+str(base/"output"),ns.BLUE)
        for text in outputs or ["Kayıt düğümü tanınmadı. Hedefi editörde kontrol edin."]:
            info_label(text)
        for i,(title,dst,key) in enumerate(slots):
            tk.Label(inside,text=f"{i+1} · {title}",bg=ns.FRM,fg=ns.TXT,wraplength=230).pack(pady=(9,2))
            var=tk.StringVar(value=cache["paths"][i].name if i in cache["paths"] else str(dst[key])[:80] or "Görsel seç")
            def choose(idx=i,v=var):
                selected=filedialog.askopenfilename(parent=page,filetypes=[("Görsel","*.png *.jpg *.jpeg *.webp")])
                if selected:
                    cache["paths"][idx]=Path(selected)
                    v.set(Path(selected).name)
            ttk.Button(inside,textvariable=var,command=choose).pack(fill="x",padx=5)
        for title,dst,key,value in controls:
            info_label(title,ns.BLUE)
            if isinstance(value,str) and "LoRA" not in title:
                widget=tk.Text(inside,height=5,wrap="word",bg=ns.BG,fg=ns.TXT,insertbackground=ns.TXT)
                widget.insert("1.0",value)
            else:
                widget=ttk.Entry(inside)
                widget.insert(0,str(value))
            widget.pack(fill="x",padx=6)
            edits.append((widget,dst,key,value))
        for note in notes:
            info_label(note)
        details()
    page.set_workflow=prepare
    def browse():
        name=filedialog.askopenfilename(parent=page,filetypes=[("ComfyUI","*.json *.png")])
        if not name:
            return
        def read():
            if name.lower().endswith(".png"):
                from PIL import Image
                with Image.open(name) as image:
                    payload=image.info.get("workflow") or image.info.get("prompt")
                if not payload:
                    raise ValueError("PNG içinde iş akışı bulunamadı.")
            else:
                payload=Path(name).read_text(encoding="utf-8-sig")
            app.post(prepare,json.loads(payload))
        task(read)
    button(tools,"Şablon aç · JSON / PNG",browse)
    library=base/"Studio-Templates"/"Comfy-Org-d10ad275"
    names={"FLUX.2 · Metinden görsel":"image_flux2_klein_text_to_image.json",
           "FLUX.2 · Referanslı düzenleme":"image_flux2_klein_image_edit_4b_distilled.json",
           "Wan 2.2 · Görselden video":"video_wan2_2_5B_ti2v.json",
           "AnimateDiff · Üç görselle döngü":"templates_purz_animatediff_simple_weighted_ipadapters_looping_animation.json"}
    present={label:library/name for label,name in names.items() if (library/name).is_file()}
    personal={"FLUX.2 · Karakter (LoRA)":False,"FLUX.2 · Karakter + referans":True}
    present.update(personal)
    scenes={profile_text(ns,"Profil")+" · "+profile_text(ns,name):entry for name,entry in PROFILE_SCENES.items()}
    present.update(scenes)
    for f in sorted((library.parent/"Studio-Flux2").glob("*.json")):
        present["Studio · "+f.stem]=f
    if present:
        gallery=ttk.Combobox(tools,values=list(present),state="readonly",width=28)
        gallery.set(profile_text(ns,"İndirilen şablonlar"))
        gallery.pack(side="left",padx=3)
        def load_gallery(event):
            try:
                if gallery.get() in scenes:
                    view,scene,ww,hh=scenes[gallery.get()]
                    label,direction=CHARACTER_VIEWS[view]
                    second="Boydan_On" if label in ("Portre_On","T_Arka") else "Portre_On"
                    prepare(flux_graph(profile_prompt()+direction+". "+scene,reference=[label+".png",second+".png"],width=ww,height=hh))
                    tell(profile_text(ns,"İki karakter açısını seçin veya Görsel üretimi ekranında profil seçip Tam editöre aktarın."))
                    return
                if gallery.get() in personal:
                    prepare(flux_graph("Portrait of the same adult character, neutral expression, soft daylight, light gray studio background", [("select_lora.safetensors",1.0)],personal[gallery.get()]))
                    tell("Editöre aktarın ve LoraLoaderModelOnly içinde kendi FLUX.2 Klein 4B LoRA dosyanızı seçin.")
                    return
                data=json.loads(present[gallery.get()].read_text(encoding="utf-8-sig"))
                prepare(data)
                details()
            except (KeyError,ValueError,OSError) as exc:
                tell(str(exc))
        gallery.bind("<<ComboboxSelected>>",load_gallery)
    button(tools,"FLUX.2 modelleri",lambda:flux_download(app,page,tell))
    button(tools,"Girişler",toggle)
    button(tools,"Çıktılar",lambda:open_media(str(base/"output")))
    button(tools,"Tarayıcıda aç",lambda:webbrowser.open(url))
    if initial is not None:
        prepare(initial,reference_path)
    def start(hwnd):
        exe=base/"studio/Scripts/python.exe"
        c=Local(8189)
        try:
            try:
                info=c.call("object_info").json()
            except requests.ConnectionError:
                with (base/"editor-server.log").open("ab") as log:
                    server=subprocess.Popen([str(exe),"-u","server/main.py","--base-directory",".","--listen","127.0.0.1","--port","8189","--disable-auto-launch","--lowvram"],cwd=base,stdout=log,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                for _ in range(90):
                    time.sleep(2)
                    if server.poll()!=None:
                        raise ValueError("Motor açılamadı · editor-server.log")
                    try:
                        info=c.call("object_info").json()
                        break
                    except requests.ConnectionError:
                        continue
                else:
                    raise TimeoutError("Motor başlatılamadı.")
            if "LoadImage" not in info:
                raise ValueError("Yerel ComfyUI bulunamadı.")
            cache["nodes"]=set(info)
        finally:
            c.s.close()
        if os.name!="nt" or not (base/"webview/WebView2Loader.dll").exists():
            app.post(tell,"Motor hazır · Tarayıcıda aç düğmesini kullanın.")
            return
        with (base/"editor-view.log").open("ab") as log:
            proc=subprocess.Popen([str(exe),"-c",WEBVIEW,str(hwnd)],cwd=base,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,encoding="utf8",creationflags=subprocess.CREATE_NO_WINDOW)
            cache["process"]=proc
            for line in proc.stdout:
                if line.strip()=="READY":
                    cache["ready"]=True
                    app.post(tell,"Tam editör hazır · Şablon açın veya dosyayı çalışma alanına sürükleyin.")
                    app.post(details)
                elif line.strip()=="MODEL_DOWNLOAD":
                    app.post(tell,"Model dosyaları için FLUX.2 modelleri düğmesini kullanın. Diğer modelleri yayıncının sayfasından indirin.")
                elif line.strip()=="IMPORTED":
                    app.post(tell,"Şablon aktarıldı. Model ve girişleri kontrol edip editörde çalıştırın.")
                elif line.startswith("IMPORT_FAILED"):
                    app.post(tell,"Aktarım başarısız. Dosyayı editöre sürükleyin.")
            cache["ready"]=False
            app.post(tell,"Gömülü editör kapandı · Tarayıcıda aç düğmesini kullanabilirsiniz.")
    def launch():
        hwnd=host.winfo_id()
        task(lambda:start(hwnd))
    host.after_idle(launch)


class CharacterPanel(tk.Frame):
    def __init__(self,parent,ns,app,tracker,pick,produce):
        super().__init__(parent,bg=ns.BG)
        self.items=[]
        self.index=0
        self.pick=pick
        self.ns,self.app,self.tracker=ns,app,tracker
        self.cards=[]
        self.records={}
        self.summary=tk.StringVar(master=self)
        self.caption=tk.StringVar(master=self,value=profile_text(self.ns,"Üretim sonucu"))
        self.labels=[]
        self.paths=["",""]
        self.cache=[None,None]
        self.timer=None
        tk.Label(self,textvariable=self.summary,anchor="w",bg=ns.FRM,fg=ns.BLUE,font=app.f.b10,padx=10,pady=8).pack(fill="x")
        rack=tk.Frame(self,bg=ns.BG)
        rack.pack(side="bottom",fill="x")
        self.ribbon=tk.Canvas(rack,height=142,bg=ns.BG,highlightthickness=0)
        scroll=ttk.Scrollbar(rack,orient="horizontal",command=self.ribbon.xview)
        scroll.pack(side="bottom",fill="x")
        self.ribbon.configure(xscrollcommand=scroll.set)
        self.ribbon.pack(fill="x")
        self.strip=tk.Frame(self.ribbon,bg=ns.BG)
        self.ribbon.create_window(0,0,window=self.strip,anchor="nw")
        self.strip.bind("<Configure>",lambda e:self.ribbon.configure(scrollregion=self.ribbon.bbox("all")))
        controls=tk.Frame(rack,bg=ns.BG)
        controls.pack(fill="x")
        self.edit_buttons=[]
        for title,fn in [(profile_text(self.ns,"Tam boy"),self.full_view)]+self.options():
            b=ttk.Button(controls,text=title,command=fn,state="disabled")
            b.pack(side="left",padx=2,pady=3)
            self.edit_buttons.append(b)
        board=tk.Frame(self,bg=ns.BG)
        board.pack(fill="both",expand=True)
        for i,title in enumerate((profile_text(self.ns,"Karakter referansı"),profile_text(self.ns,"Üretim sonucu"))):
            board.grid_columnconfigure(i,weight=1,uniform="photos")
            board.grid_rowconfigure(0,weight=1)
            box=tk.Frame(board,bg=ns.FRM)
            box.grid(row=0,column=i,sticky="nsew",padx=3,pady=4)
            head=tk.Label(box,text=title,font=app.f.b10,bg=ns.FRM,fg=ns.TXT,pady=6)
            head.pack(fill="x")
            if i:
                head.configure(textvariable=self.caption)
            bar=tk.Frame(box,bg=ns.FRM)
            bar.pack(side="bottom",pady=5)
            surface=tk.Frame(box,bg="#101213",height=300,width=160)
            surface.pack(fill="both",expand=True,padx=5)
            surface.pack_propagate(False)
            preview=tk.Label(surface,bg="#101213",fg=ns.TXT,justify="center",wraplength=270)
            preview.pack(fill="both",expand=True)
            self.labels.append(preview)
            surface.bind("<Configure>",lambda e:self.schedule())
            if not i:
                preview.configure(cursor="hand2")
                preview.bind("<Button-1>",lambda e:pick())
                ttk.Button(bar,text=profile_text(self.ns,"Referans seç"),command=pick).pack(side="left",padx=2)
                self.create=tk.Button(bar,text=profile_text(self.ns,"Karakter üret"),command=produce,bg="#107561",fg="white",font=app.f.b10,relief="flat",padx=12,pady=5)
                self.create.pack(side="left",padx=3)
                tracker.buttons.append(self.create)
            else:
                preview.configure(cursor="hand2")
                preview.bind("<Button-1>",lambda e:self.full_view())
                self.actions=[]
                for text,fn in (("‹",lambda:self.show(self.index-1)),("›",lambda:self.show(self.index+1)),(profile_text(self.ns,"Referans yap"),lambda:pick(self.paths[1])),(profile_text(self.ns,"Yüz / El düzelt"),lambda:tracker.refine(Path(self.paths[1])))):
                    button=ttk.Button(bar,text=text,command=fn,width=3 if len(text)==1 else 14,state="disabled")
                    button.pack(side="left",padx=1)
                    self.actions.append(button)
        self.bind("<Destroy>",self.cancel)
        self.schedule()
    def cancel(self,event=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer=None
    def schedule(self):
        self.cancel()
        self.timer=self.after(95,self.paint)
    def paint(self):
        from PIL import Image,ImageOps,ImageTk
        self.timer=None
        for i,label in enumerate(self.labels):
            p=self.paths[i]
            bounds=(max(1,min(900,label.winfo_width()-6)),max(1,min(900,label.winfo_height()-6)))
            if bounds[0]<4 or bounds[1]<4 or (p,bounds)==self.cache[i]:
                continue
            self.cache[i]=(p,bounds)
            label.image=None
            label.configure(image="",text=(profile_text(self.ns,"Bir görsel seçin veya istemden yeni karakter üretin.") if not i else profile_text(self.ns,"Üretilen çekimler burada görünecek.")))
            if not p:
                continue
            try:
                with Image.open(p) as src:
                    src.draft("RGB",bounds)
                    img=ImageOps.exif_transpose(src)
                    img.thumbnail(bounds,Image.Resampling.LANCZOS)
                    label.image=ImageTk.PhotoImage(img,master=label)
                    label.configure(image=label.image,text="")
            except (OSError,ValueError,Image.DecompressionBombError):
                label.configure(text="Görsel okunamadı.")
    def show(self,index):
        if not self.items:
            return
        if self.cards:
            self.cards[self.index].configure(bg=self.ns.FRM)
        self.index=index%len(self.items)
        self.cards[self.index].configure(bg="#25554a")
        for b in self.edit_buttons:
            b.configure(state="normal")
        self.paths[1]=self.items[self.index]
        suffix=Path(self.paths[1]).stem
        title="A · LoRA kapalı" if suffix.endswith("_A_base") else "B · LoRA açık" if suffix.endswith("_B_LoRA") else profile_text(self.ns,"Üretim sonucu")
        if title==profile_text(self.ns,"Üretim sonucu"):
            title=next((name for name,(label,_) in CHARACTER_VIEWS.items() if suffix.endswith("_"+label)),title)
        self.caption.set(f"{profile_text(self.ns,title)}  ·  {self.index+1} / {len(self.items)}")
        for j,button in enumerate(self.actions):
            button.configure(state="disabled" if j<2 and len(self.items)==1 else "normal")
        self.schedule()
    def full_view(self):
        if not self.paths[1]:
            return
        from PIL import Image,ImageTk
        selected=self.paths[1]
        page=self.app.tool_page(False)
        page.title("Tam boy · "+Path(selected).name)
        line=tk.Frame(page,bg=self.ns.FRM)
        line.pack(fill="x")
        for label,fn in self.options():
            ttk.Button(line,text=label,command=lambda f=fn:(page.leave(),f())).pack(side="left",padx=3,pady=4)
        view=tk.Label(page,bg="#101213")
        view.pack(fill="both",expand=True)
        with Image.open(selected) as file:
            original=file.convert("RGB")
        def resize(e):
            pic=original.copy()
            pic.thumbnail((max(1,e.width-6),max(1,e.height-6)),Image.Resampling.LANCZOS)
            view.image=ImageTk.PhotoImage(pic,master=view)
            view.configure(image=view.image)
        view.bind("<Configure>",resize)
    def options(self):
        actions=[(profile_text(self.ns,"İstem ve LoRA düzenle"),lambda:self.restore(self.paths[1],False)),(profile_text(self.ns,"Yeniden üret"),lambda:self.restore(self.paths[1],True))]
        if getattr(self.ns,"EDITOR",None):
            actions.append((profile_text(self.ns,"Düzenleyici"),lambda:self.ns.EDITOR.open_editor(self.app,self.paths[1])))
        actions.append((profile_text(self.ns,"Yüz / El düzelt"),lambda:self.tracker.refine(Path(self.paths[1]))))
        return actions
    def select(self,index):
        self.show(index)
        self.full_view()
    def receive(self,path,index,meta=None):
        from PIL import Image,ImageTk
        path=str(path)
        if path in self.items:
            self.show(self.items.index(path))
            return
        meta=meta or {}
        with Image.open(path) as raw:
            if not meta:
                try:
                    meta=json.loads(raw.info.get("ails","{}"))
                except (ValueError,TypeError):
                    meta={}
            pic=raw.convert("RGB")
            wh=pic.size
            pic.thumbnail((118,91),Image.Resampling.LANCZOS)
        n=len(self.items)
        self.items.append(path)
        self.records[path]=meta
        label=next((k for k,(v,_) in CHARACTER_VIEWS.items() if Path(path).stem.endswith("_"+v)),meta.get("shot","Görsel"))
        thumb=ImageTk.PhotoImage(pic,master=self)
        button=tk.Button(self.strip,image=thumb,text=f"{profile_text(self.ns,label)}\n{wh[0]} × {wh[1]} · {len(meta.get('loras',[]))} LoRA",compound="bottom",bg=self.ns.FRM,fg=self.ns.TXT,activebackground="#25554a",activeforeground="white",relief="flat",cursor="hand2",command=lambda:self.select(n))
        button.image=thumb
        button.pack(side="left",padx=3,pady=2)
        self.cards.append(button)
        self.show(n)
        self.after_idle(lambda:self.ribbon.xview_moveto(1.))


def open_center(app,ns,video=False,path="",tr_folder=None,parent=None):
    import threading
    tracker=monitor(app)
    def loc(text):
        return profile_text(ns,text)
    page_key="_comfy_video_page" if video else "_comfy_page"
    cached=getattr(app,page_key,None)
    if parent is None and cached is not None and cached.winfo_exists():
        cached.shell.place(x=0,y=0,relwidth=1,relheight=1)
        cached.lift()
        return
    w=parent if parent is not None else app.tool_page()
    if parent is None and hasattr(w,"shell"):
        setattr(app,page_key,w)
        w.leave=w.shell.place_forget
    tracker.bar(w,ns,video=video)
    if parent is None:
        w.title("ComfyUI · "+("Video üretimi" if video else "Görsel üretimi"))
    status=tk.StringVar(value="Yerel ComfyUI bağlantısı henüz kontrol edilmedi.")
    port=tk.StringVar(value="8189")
    source=tk.StringVar(value=str(path or ""))
    mode=tk.StringVar(value="Video" if video else "Görsel")
    save=tk.BooleanVar(value=True)
    result=tk.StringVar()
    steps=[]
    state={"info":{}, "import":None, "files":[]}
    def row(parent=w):
        r=tk.Frame(parent,bg=ns.BG)
        r.pack(fill="x",padx=10,pady=4)
        return r
    def btn(r,title,fn):
        b=ttk.Button(r,text=title,command=fn)
        b.pack(side="left",padx=3)
        return b
    def label(r,text):
        tk.Label(r,text=text,bg=ns.BG,fg=ns.TXT,font=app.f.b10).pack(side="left",padx=4)
    def tell(text):
        if w.winfo_exists():
            status.set(str(text)[:500])
    def guard(fn):
        try:
            return fn()
        except Exception as exc:
            tell(exc)
            note.set(str(exc)[:200])
    def live(msg,pct=None):
        app.post(tracker.update,("Video · " if video else "Görsel · ")+msg,pct)
    def job(fn,production=True):
        def work():
            state["worker"]=threading.current_thread()
            try:
                fn()
                if production and app.abort.is_set():
                    app.post(tracker.finish,"Takip durdu · Sunucu çalışmaya devam edebilir.")
                    app.post(report,"Takip durdu · Sunucu çalışmaya devam edebilir.")
            except Exception as e:
                if production:
                    app.post(tracker.finish,"Hata · "+str(e))
                    app.post(report,"Hata · "+str(e))
                app.post(tell,"ComfyUI bağlantısı kurulamadı. Sunucuyu ve portu kontrol edin." if "HTTPConnectionPool" in str(e) else str(e))
                raise ns.JobFail() from e
        accepted=app.start_job("comfy",work)
        if production:
            if accepted:
                tracker.begin()
                tracker.update(("Video" if video else "Görsel")+" · Onaylandı · Hazırlanıyor")
                report("Onaylandı · İşlem sürüyor.")
            else:
                report("İş başlatılamadı.")
    def refresh(info):
        if not w.winfo_exists():
            return
        state["info"]=info
        if chosen and not any(read()!=initial for read,initial,*_ in controls.values()):
            inspect_node()
        node_type.configure(values=sorted(TYPES.intersection(info)))
        for i,(_,name,_) in enumerate(CAT):
            option={"ControlNet · Poz":"openpose","ControlNet · Derinlik":"depth","ControlNet · Kenar":"canny","IP-Adapter · Referans":"ip"}.get(CAT[i][0])
            status_text="Düğüm var" if name in info else "Düğüm eksik"
            if option and name in info:
                status_text="Model eksik" if missing_guides(info,[option]) else "Model bulundu"
            tree.set(str(i),"state",status_text)
        tell(f"Bağlı · {len(info)} düğüm. Model ağırlıkları ayrıca gerekebilir.")
    def connect():
        p=port.get()
        def work():
            with_session=Local(p)
            try:
                info=with_session.call("object_info").json()
                if not isinstance(info,dict) or "LoadImage" not in info:
                    raise ValueError("ComfyUI yanıtı alınamadı.")
                app.post(refresh,info)
            finally:
                with_session.s.close()
        job(work,False)
    quick=tk.Frame(w,bg=ns.BG)
    quick.pack(fill="x",pady=5)
    motion=tk.StringVar(value="gentle breathing, slight head turn, fixed camera")
    photo=tk.StringVar(value=str(path) if Path(path or "").suffix.lower() in (".jpg",".jpeg",".png",".webp") else "")
    speed=tk.StringVar(value="Otomatik")
    count=tk.StringVar(value="16")
    qstatus=tk.StringVar(value="Bir fotoğraf seç ve hareketi yaz. Başlangıç ayarı 2 saniye, 8 kare/sn.")
    w.studio_status=qstatus
    flags={}
    def choose_photo():
        name=filedialog.askopenfilename(parent=w,filetypes=[("Fotoğraf","*.png *.jpg *.jpeg *.webp")])
        if name:
            photo.set(name)
    image_choice=tk.StringVar(value="")
    catalog={}
    indices=[]
    r=row(quick)
    label(r,"Üretim modeli")
    model_select=ttk.Combobox(r,textvariable=image_choice,state="readonly",width=50)
    model_select.pack(side="left",fill="x",expand=True)
    def current():
        if image_choice.get() not in catalog:
            raise ValueError("Kurulu ve uyumlu model bulunamadı.")
        return catalog[image_choice.get()]
    def active_index():
        if presets.current()<0:
            raise ValueError("Şablon seçin.")
        return indices[presets.current()]
    def is_flux():
        return image_choice.get() in catalog and current()[0:2]==(False,"native") and current()[3]=="flux2_klein_4b"
    def show_character():
        tools.pack_forget()
        panel_view.pack(fill="both",expand=True,padx=10,pady=5)
        panel_view.schedule()
    def change_model(event=None):
        panel_view.pack_forget()
        archive_row.pack_forget()
        profile_row.pack_forget()
        slots.pack_forget()
        character.pack_forget()
        adapters.clear()
        lora.set("")
        chips()
        if state.get("preset") and not state.get("edited"):
            reset()
        play.configure(state="disabled")
        if not catalog:
            generate_button.configure(state="disabled")
            graph_button.configure(state="disabled")
            video_controls.pack_forget()
            presets.configure(values=[])
            presets.set("")
            report("Kurulu model bulunamadı.")
            return
        generate_button.configure(state="disabled" if tracker.started is not None else "normal")
        isvideo,route,key,family=current()
        character.pack_forget()
        combo.configure(values=(*sizes[:-1],"1440 × 2560","2560 × 1440","2048 × 2048","Özel") if is_flux() else sizes)
        if not isvideo and route=="native" and family=="flux2_klein_4b":
            slots.pack(fill="x",before=preset_row,padx=10)
            character.pack(fill="x",before=preset_row)
            archive_row.pack(fill="x",before=preset_row)
            profile_row.pack(fill="x",before=preset_row)
            show_character()
        speed.set(key if isvideo and route=="graph" else "Otomatik")
        before=presets.get()
        indices[:]=[i for i,p in enumerate(PRESETS) if p[0].startswith("Video")==isvideo]
        names=[PRESETS[i][0] for i in indices]
        presets.configure(values=names)
        if before in names:
            presets.current(names.index(before))
            update_hint()
        else:
            presets.current(0)
            preset_changed()
        if isvideo and not video_controls.winfo_manager():
            video_controls.pack(fill="x",before=status_label)
        if not isvideo:
            video_controls.pack_forget()
        graph_button.configure(text="Karakter alanı" if is_flux() else "Şemayı göster",state="disabled" if route=="native" and not is_flux() else "normal")
        generate_button.configure(text=("Video ayarlarına aktar" if route=="native" else "Video üret") if isvideo else loc("Fotoğraf üret"))
        if isvideo and route=="native":
            video_controls.pack_forget()
            report("Fotoğraf ve istem Studio video menüsüne aktarılır. LoRA ve kaliteyi orada seçin.")
        else:
            report("İstemden karakter üretin veya referans seçip çekim açısını değiştirin." if is_flux() else "Studio görsel kuyruğu" if route=="native" else "ComfyUI · "+family)
            refresh_character()
        for panel in (dimsrow,lrow,selected):
            if family=="video" or (is_flux() and panel in (lrow,selected)):
                panel.pack_forget()
            elif not panel.winfo_manager():
                panel.pack(fill="x",before=preset_row)
    def reload_models():
        im,vd=discover_models(app,ns)
        old=image_choice.get()
        catalog.clear()
        for flag,models in ((video,vd if video else im),):
            catalog.update({("Video · " if flag else "Görsel · ")+name:(flag,*values) for name,values in models.items()})
        model_select.configure(values=list(catalog))
        preferred=next((name for name,value in catalog.items() if value[0]==video),next(iter(catalog),""))
        image_choice.set(old if old in catalog else preferred)
        change_model()
    model_select.bind("<<ComboboxSelected>>",lambda e:safe(change_model))
    btn(r,"Yenile",lambda:safe(reload_models))
    sizes=("Otomatik","320 × 576","576 × 320","448 × 448","512 × 512","512 × 640","640 × 512","704 × 448","512 × 896","896 × 512","768 × 768","Özel")
    size=tk.StringVar(value=sizes[0])
    pixel_w=tk.StringVar(value="320")
    pixel_h=tk.StringVar(value="576")
    def resize_fields(event=None):
        if " × " in size.get():
            a,b=size.get().split(" × ")
            pixel_w.set(a)
            pixel_h.set(b)
        elif size.get()==sizes[0]:
            pixel_w.set("")
            pixel_h.set("")
    def dimensions():
        if size.get()==sizes[0]:
            return None
        try:
            return int(pixel_w.get()),int(pixel_h.get())
        except ValueError:
            raise ValueError("En ve boy için piksel girin.")
    def flip():
        a,b=pixel_w.get(),pixel_h.get()
        if a and b:
            pixel_w.set(b)
            pixel_h.set(a)
            size.set("Özel")
    dimsrow=row(quick)
    label(dimsrow,"Çözünürlük")
    combo=ttk.Combobox(dimsrow,textvariable=size,values=sizes,width=14,state="readonly")
    combo.pack(side="left")
    combo.bind("<<ComboboxSelected>>",resize_fields)
    for title,var in (("En",pixel_w),("Boy",pixel_h)):
        label(dimsrow,title)
        field=ttk.Entry(dimsrow,textvariable=var,width=6)
        field.pack(side="left")
        field.bind("<KeyRelease>",lambda e:size.set("Özel"))
    btn(dimsrow,"⇄",flip)
    label(dimsrow,"Otomatik · Şablon boyutu veya fotoğraf yönü")
    resize_fields()
    lrow=row(quick)
    label(lrow,"LoRA")
    lora=tk.StringVar()
    power=tk.StringVar(value="1.0")
    adapters={}
    def folder():
        return Path(app.paths.models).parent/"ComfyUI-Bridge"/"models"/"loras"
    def refresh_loras():
        root=folder()
        names=sorted(str(p.relative_to(root)) for p in root.rglob("*.safetensors") if p.is_file() and compatible_lora(ns.core,p,current()[3]))
        choices.configure(values=names)
        if not names:
            report("LoRA bulunamadı. Dosya ekle ile uyumlu LoRA seçin.")
    choices=ttk.Combobox(lrow,textvariable=lora,state="readonly",postcommand=refresh_loras,width=32)
    choices.pack(side="left",fill="x",expand=True)
    label(lrow,"Güç")
    ttk.Spinbox(lrow,from_=-2,to=2,increment=.05,textvariable=power,width=6).pack(side="left")
    selected=row(quick)
    slots=tk.Frame(quick,bg=ns.BG)
    face_slots=[]
    repair_values=[]
    face_fix=tk.BooleanVar(master=w,value=False)
    def slot_values(portrait=False):
        pairs={}
        for name,general,face,close in face_slots:
            if not name.get():
                continue
            if name.get() in pairs:
                raise ValueError("Aynı LoRA'yı yalnızca bir kez seçin.")
            try:
                value=float((close if portrait and face.get() else general).get().replace(",","."))
                if not -2<=value<=2:
                    raise ValueError
            except ValueError:
                raise ValueError("LoRA gücü −2 ile 2 arasında olmalı.")
            pairs[name.get()]=value
        return list(pairs.items())
    def fill_slot(box):
        refresh_loras()
        box.configure(values=choices["values"])
    for ix in range(3):
        line=tk.Frame(slots,bg=ns.BG)
        line.pack(fill="x",pady=1)
        label(line,"LoRA "+str(ix+1))
        slot_name=tk.StringVar(master=w)
        slot_base=tk.StringVar(master=w,value="1.0")
        slot_face=tk.BooleanVar(master=w)
        slot_close=tk.StringVar(master=w,value="0.65")
        face_slots.append((slot_name,slot_base,slot_face,slot_close))
        box=ttk.Combobox(line,textvariable=slot_name,state="readonly",width=17)
        box.configure(postcommand=lambda b=box:safe(lambda:fill_slot(b)))
        box.pack(side="left",fill="x",expand=True)
        label(line,loc("Genel"))
        ttk.Spinbox(line,from_=-2,to=2,increment=.05,textvariable=slot_base,width=5).pack(side="left")
        chk=ttk.Checkbutton(line,text=loc("Yüz · Portre gücü"),variable=slot_face)
        chk.pack(side="left",padx=4)
        pp=ttk.Spinbox(line,from_=-2,to=2,increment=.05,textvariable=slot_close,width=5,state="disabled")
        pp.pack(side="left")
        label(line,loc("Düzeltme"))
        repair=tk.StringVar(master=w,value="0.85")
        repair_values.append(repair)
        rp=ttk.Spinbox(line,from_=0,to=2,increment=.05,textvariable=repair,width=5,state="disabled")
        rp.pack(side="left")
        chk.configure(command=lambda b=pp,r=rp,f=slot_face:[item.configure(state="normal" if f.get() else "disabled") for item in (b,r)])
        btn(line,"Dosya",lambda v=slot_name:safe(lambda:pick_lora(v)))
        ttk.Button(line,text="×",width=3,command=lambda v=slot_name:v.set("")).pack(side="left",padx=2)
        slot_name.trace_add("write",lambda *a:refresh_character())
    ttk.Checkbutton(slots,text=loc("Uzak çekimde yüz düzelt · 1024 × 1024"),variable=face_fix).pack(anchor="w")
    def chips():
        refresh_character()
        for child in selected.winfo_children():
            child.destroy()
        for name,val in adapters.items():
            btn(selected,f"{Path(name).stem[:24]} · {val:g}  ×",lambda n=name:remove_lora(n))
    def remove_lora(name):
        adapters.pop(name,None)
        if lora.get()==name:
            lora.set("")
        chips()
    def add_lora():
        if not lora.get():
            raise ValueError("Önce bir uyumlu LoRA seçin.")
        if not compatible_lora(ns.core,folder()/lora.get(),current()[3]):
            raise ValueError("LoRA uyumsuz veya model ailesi doğrulanamadı.")
        val=float(power.get().replace(",","."))
        if not -2<=val<=2:
            raise ValueError("Güç −2 ile 2 arasında olmalı.")
        adapters[lora.get()]=val
        chips()
    def pick_lora(slot=None):
        import shutil
        name=filedialog.askopenfilename(parent=w,filetypes=[("uyumlu LoRA","*.safetensors")])
        if not name:
            return
        root=folder()
        root.mkdir(parents=True,exist_ok=True)
        src=Path(name)
        if not compatible_lora(ns.core,src,current()[3]):
            raise ValueError("Bu LoRA seçilen modelle uyumlu görünmüyor.")
        if src.resolve().is_relative_to(root.resolve()):
            target=src.resolve()
        else:
            target=root/src.name
            if target.exists():
                raise ValueError("Aynı ad mevcut. Listeden seçin veya dosyayı yeniden adlandırın.")
            if not messagebox.askokcancel("LoRA",f"{src.name} ComfyUI LoRA klasörüne kopyalansın mı?",parent=w):
                return
            tmp=target.with_suffix("."+uuid.uuid4().hex+".part")
            try:
                shutil.copyfile(src,tmp)
                tmp.rename(target)
            finally:
                tmp.unlink(missing_ok=True)
        if slot is not None:
            slot.set(str(target.relative_to(root.resolve())))
            return
        lora.set(str(target.relative_to(root.resolve())))
        add_lora()
    def safe(fn):
        try:
            return fn()
        except Exception as exc:
            report(str(exc))
    btn(lrow,"Ekle / Güncelle",lambda:safe(add_lora))
    btn(lrow,"Dosya ekle",lambda:safe(pick_lora))
    def character_size():
        default=(896,704) if is_flux() and any(k.startswith("T pozu") for k in views()) else PRESETS[active_index()][2:4]
        return ns.core.explicit_size(*(dimensions() or default))
    def settings():
        if is_flux():
            return character_size(),slot_values()
        if lora.get():
            add_lora()
        if current()[1]=="native" and not video:
            return character_size(),list(adapters.items())
        dim=dimensions()
        if dim and not all(128<=x<=2048 and x%8==0 for x in dim):
            raise ValueError("En ve boy 128–2048 arasında ve 8’in katı olmalı.")
        return dim,list(adapters.items())
    def select_lora(event):
        power.set(str(adapters.get(lora.get(),1.0)))
    choices.bind("<<ComboboxSelected>>",select_lora)
    preset_row=row(quick)
    character=tk.Frame(quick,bg=ns.BG)
    refpath=tk.StringVar(master=w)
    refname=tk.StringVar(master=w,value=loc("Referans yok"))
    shots={name:prompt for name,(_,prompt) in CHARACTER_VIEWS.items()}
    def views():
        selected=shot_keys[max(0,shot.current())]
        if selected=="İstemden otomatik":
            return prompt_views(prompt_var.get())
        return CHARACTER_SETS.get(selected,(selected,))
    def refresh_character(*args):
        if not is_flux() or presets.current()<0:
            return
        source=""
        if active_profile:
            try:
                paths=profile_inputs(active_profile,views()[0],dual.get(),ns)
                refpath.set(paths[0])
                refname.set(view_name(ns,paths[0]))
                source=" + ".join(view_name(ns,p) for p in paths)
            except ValueError as exc:
                refpath.set("")
                refname.set(loc("Açı eksik"))
                source=str(exc)
        many=len(views())>1
        title=loc("{n} açı üret").format(n=len(views())) if many else loc("Referansla üret") if refpath.get() else loc("Karakter üret")
        panel_view.create.configure(text=title)
        panel_view.paths[0]=refpath.get()
        panel_view.schedule()
        try:
            x,y=character_size()
            dim=f"{x} × {y} px"+(" · "+loc("Yüksek bellek kullanımı") if x*y>2400000 else "")
        except ValueError as exc:
            dim=str(exc)
        origin=source or (loc("Referans") if refpath.get() else loc("İstem"))
        target=loc("3 portre · 3 boydan · 2 T pozu") if views()==CHARACTER_SETS["Karakter seti · 8"] else " → ".join(map(loc,views()))
        panel_view.summary.set(f"{origin}   →   FLUX.2 Klein 4B   ·   {sum(bool(x[0].get()) for x in face_slots)}/3 LoRA   →   {target}   ·   {dim}")
    def pick_character(path=None):
        if path is None:
            path=filedialog.askopenfilename(parent=w,filetypes=[("Karakter","*.png *.jpg *.jpeg *.webp")])
            if not path:
                return
        if path and (not Path(path).is_file() or Path(path).suffix.lower() not in (".jpg",".jpeg",".webp",".png")):
            report("Geçerli bir karakter görseli seçin.")
            return
        if active_profile:
            archive_name.set("")
        active_profile.clear()
        profile_box.set(loc("Tek referans"))
        refpath.set(str(path))
        panel_view.cache[0]=None
        refresh_character()
        refname.set(Path(path).name if path else loc("Referans yok"))
    btn(character,loc("Karakter seç"),pick_character)
    shot_keys=["İstemden otomatik"]+list(CHARACTER_SETS)+list(shots)
    shot=ttk.Combobox(character,state="readonly",width=18,values=[loc(k) for k in shot_keys])
    shot.current(0)
    archive_name=tk.StringVar(master=w)
    archive_row=row(quick)
    archive_row.pack_forget()
    label(archive_row,loc("Karakter adı"))
    ttk.Entry(archive_row,textvariable=archive_name,width=22).pack(side="left",padx=4)
    def library(pick=False):
        root=reference_root(app.paths)
        root.mkdir(parents=True,exist_ok=True)
        if pick:
            name=filedialog.askopenfilename(parent=w,initialdir=str(root),filetypes=[(loc("Referans"),"*.png *.jpg *.jpeg *.webp")])
            if name:
                pick_character(name)
                try:
                    group=Path(name).relative_to(root).parts[0]
                    if group.startswith("Karakter_"):
                        archive_name.set(group[9:])
                except ValueError:
                    pass
        else:
            open_media(root)
    btn(archive_row,loc("Arşivden seç"),lambda:safe(lambda:library(True)))
    btn(archive_row,loc("Referans klasörü"),lambda:safe(library))
    def load_set():
        folder=filedialog.askdirectory(parent=w,initialdir=str(reference_root(app.paths)))
        if folder:
            found=profile_shots(folder)
            if len(found)>=2:
                profile_box.set(Path(folder).name)
                use_profile(found)
                return
            pick_character("")
            for p in sorted(Path(folder).glob("*.png")):
                if p.with_suffix(".json").is_file():
                    panel_view.receive(p,0,json.loads(p.with_suffix(".json").read_text(encoding="utf8")))
    btn(archive_row,loc("Set aç"),lambda:safe(load_set))
    profile_row=row(quick)
    profile_row.pack_forget()
    active_profile={}
    profiles={}
    dual=tk.BooleanVar(master=w,value=True)
    label(profile_row,loc("Karakter profili"))
    def scan_profiles():
        profiles.clear()
        profiles.update(studio_profiles(app.paths,ns))
        profile_box.configure(values=[loc("Tek referans"),*profiles])
        if not profiles:
            report(loc("Önce en az iki farklı açı üretin veya Set aç ile bir çekim klasörü seçin."))
    profile_box=ttk.Combobox(profile_row,width=39,state="readonly",postcommand=lambda:safe(scan_profiles))
    profile_box.set(loc("Tek referans"))
    profile_box.pack(side="left",fill="x",expand=True)
    def use_profile(found):
        if not found:
            pick_character("")
            return
        active_profile.clear()
        active_profile.update(found)
        first=next(iter(found.values()))
        archive_name.set(first.parent.parent.name.removeprefix("Karakter_"))
        show_character()
        refresh_character()
        for i,file in enumerate(found.values()):
            try:
                data=file.with_suffix(".json")
                meta=json.loads(data.read_text(encoding="utf-8-sig")) if data.is_file() else {}
                panel_view.receive(file,i,meta if isinstance(meta,dict) else {})
            except (ValueError,OSError,TypeError):
                report("Açı okunamadı · "+file.name)
        if refpath.get() in panel_view.items:
            panel_view.show(panel_view.items.index(refpath.get()))
            first_index=panel_view.items.index(str(first)) if str(first) in panel_view.items else 0
            panel_view.after_idle(lambda:panel_view.ribbon.xview_moveto(first_index/max(1,len(panel_view.items))))
        missing=[k for k in CHARACTER_SETS["Karakter seti · 8"] if CHARACTER_VIEWS[k][0] not in found]
        report(loc("Profil")+" · "+loc("{n} açı").format(n=len(found))+(" · "+loc("Eksik")+" · "+", ".join(map(loc,missing)) if missing else " · "+loc("Sekiz açı hazır")))
    profile_box.bind("<<ComboboxSelected>>",lambda event:safe(lambda:use_profile(profiles.get(profile_box.get()))))
    ttk.Checkbutton(profile_row,text=loc("İki referans"),variable=dual,command=refresh_character).pack(side="left",padx=6)
    scene_box=ttk.Combobox(profile_row,width=23,values=[loc(k) for k in PROFILE_SCENES],state="readonly")
    scene_box.set(loc("Sahne şablonu seç"))
    scene_box.pack(side="left",padx=4)
    def scene_changed(event):
        view,text,ww,hh=list(PROFILE_SCENES.values())[scene_box.current()]
        shot.set(loc(view))
        prompt_var.set(text)
        size.set("Özel")
        pixel_w.set(str(ww))
        pixel_h.set(str(hh))
        show_character()
        refresh_character()
        report(loc("İstem ve açı hazır · ")+(loc("Profili kontrol edip üretin.") if active_profile else loc("İsterseniz karakter profili seçin.")))
    scene_box.bind("<<ComboboxSelected>>",scene_changed)
    def profile_plan():
        if not active_profile:
            return []
        plan=[profile_inputs(active_profile,view,dual.get(),ns) for view in views()]
        if not all(Path(path).is_file() for group in plan for path in group):
            raise ValueError(loc("Profil dosyası eksik. Karakter profilini yeniden seçin."))
        return plan
    def restore_template():
        data=json.loads((Path(app.paths.models).parent/"ComfyUI-Bridge/Studio-Templates/Studio-Flux2/01_Karakter_Kafe.json").read_text(encoding="utf8"))
        root=Path(app.paths.models).parent/"ComfyUI-Bridge/input"
        refs=[n["inputs"]["image"] for n in data.values() if n["class_type"]=="LoadImage"]
        if not refs or not (root/refs[0]).resolve().is_relative_to(root.resolve()):
            raise ValueError("Geçerli bir yerel referans gerekli.")
        adapters=[n["inputs"] for n in data.values() if n["class_type"]=="LoraLoaderModelOnly"]
        prompt=next(n["inputs"]["text"] for n in data.values() if n["class_type"]=="CLIPTextEncode")
        pick_character(str(root/refs[0]))
        for j,(name,base_weight,face,close) in enumerate(face_slots):
            item=adapters[j] if j<len(adapters) else {}
            value=item.get("lora_name","")
            if value and (Path(value).name!=value or ":" in value or not value.lower().endswith(".safetensors")):
                raise ValueError("LoRA dosyasını elle seçin.")
            name.set(value)
            base_weight.set(str(item.get("strength_model",1.0)))
            face.set(j==1)
            close.set("0.65")
            for spin in slots.winfo_children()[j].winfo_children():
                if isinstance(spin,ttk.Spinbox) and str(spin.cget("textvariable"))!=str(base_weight):
                    spin.configure(state="normal" if face.get() else "disabled")
        size.set("512 × 640")
        resize_fields()
        shot.set(loc("Yeni sahne"))
        archive_name.set("Kafe")
        prompt_var.set(prompt)
        show_character()
        report("Kafe hazır · İstemi ve güçleri değiştirip üretebilirsiniz.")
    if getattr(getattr(app,"paths",None),"models",None) and (Path(app.paths.models).parent/"ComfyUI-Bridge/Studio-Templates/Studio-Flux2/01_Karakter_Kafe.json").is_file():
        btn(archive_row,loc("Kafe örneği"),lambda:safe(restore_template))

    def change_shot(event):
        scene_box.set(loc("Sahne şablonu seç"))
        if len(views())==8 and prompt_var.get() in [p[1] for p in PRESETS]:
            prompt_var.set("One adult model in a navy jacket, dark trousers and black shoes, plain gray studio backdrop, even lighting, realistic detail, single person in a single photograph")
        refresh_character()
    shot.bind("<<ComboboxSelected>>",change_shot)
    shot.pack(side="left")
    btn(character,loc("Temizle"),lambda:pick_character(""))
    ttk.Label(character,textvariable=refname,width=18).pack(side="left",padx=4)
    btn(character,loc("LoRA karşılaştır"),lambda:safe(lambda:apply_studio(True,True)))
    def send_character():
        dims,pairs=settings()
        angle=views()[0]
        pairs=slot_values(portrait_view(CHARACTER_VIEWS[angle][0]))
        if len(views())>1:
            raise ValueError("Çoklu çekim için açı üret düğmesini kullanın. Editöre tek açı aktarılır.")
        prompt=prompt_var.get().strip() or PRESETS[active_index()][1]
        plan=profile_plan()
        if plan:
            prompt=profile_prompt()+prompt
        elif refpath.get():
            prompt="Preserve the identity of the reference person. Keep hair and clothing unless the prompt specifies changes. "+prompt
        if angle!="Yeni sahne":
            prompt=shots[angle]+". "+prompt
        sources=plan[0] if plan else refpath.get()
        graph=flux_graph(prompt,pairs,plan[0] if plan else bool(sources),*dims)
        full_editor(app,ns,graph,sources)
    btn(archive_row,loc("Tam editöre aktar"),lambda:safe(send_character))
    btn(archive_row,loc("FLUX.2 modelleri"),lambda:flux_download(app,w,report))
    label(preset_row,loc("Hazır şablon"))
    presets=ttk.Combobox(preset_row,values=[p[0] for p in PRESETS],state="readonly",width=34)
    presets.pack(side="left")
    hint=tk.StringVar()
    def update_hint():
        title,_,ww,hh,n=PRESETS[active_index()]
        is_video=title.startswith("Video")
        model=current()[3]
        if current()[1]=="native":
            hint.set("Studio · "+model)
            refresh_character()
            return
        if is_video and speed.get()!="Otomatik":
            n=int(speed.get())
        hint.set(f"{model} · {ww} × {hh} · {n} adım")
    def preset_changed(event=None):
        if event is not None:
            scene_box.set(loc("Sahne şablonu seç"))
        idx=active_index()
        title,example,ww,hh,n=PRESETS[idx]
        prompt_var.set(example)
        update_hint()
    def apply_studio(start,compare=False):
        idx=active_index()
        isvideo,route,key,family=current()
        txt=prompt_var.get().strip() or PRESETS[idx][1]
        if route=="native":
            if not start:
                raise ValueError("Studio modeli kendi üretim motorunu kullanır.")
            if isvideo:
                if app.running():
                    raise ValueError("Önce çalışmakta olan işin bitmesini bekleyin.")
                if not Path(photo.get()).is_file():
                    choose_photo()
                if not Path(photo.get()).is_file():
                    raise ValueError("Fotoğraf seçin.")
                report("Video ayarlarına aktarıldı · Üretim henüz başlamadı.")
                panel=ns.VIDEO_MOD.open_window(app,photo.get())
                panel._refresh_local()
                panel.v_model.set(key)
                panel.kc_model.refresh()
                panel.txt.delete("1.0","end")
                panel.txt.insert("1.0",txt)
                panel.v_seconds.set("2")
                panel._settings_changed()
                panel.w.lift()
                return
            dim,pairs=settings()
            specs=[]
            for name,power_value in pairs:
                path_to_file=folder()/name
                if not compatible_lora(ns.core,path_to_file,family):
                    raise ValueError("Uyumsuz LoRA · "+name)
                specs.append(("bridge:"+name,str(path_to_file),power_value,{"name":name,"origin":"own","kind":"lora","trigger":""}))
            char=None
            plan=[]
            if is_flux():
                plan=profile_plan()
                show_character()
                if refpath.get() and not Path(refpath.get()).is_file():
                    raise ValueError("Karakter dosyası bulunamadı. Tekrar seçin.")
                angles=[shots[k] for k in views()]
                char=(refpath.get(),angles)
            if compare:
                if not char or len(angles)!=1:
                    raise ValueError("Karşılaştırma için tek çekim açısı seçin.")
                if not specs or any(not sp[2] for sp in specs):
                    raise ValueError("Gücü sıfırdan farklı en az bir LoRA seçin.")
                char=(char[0],angles*2)
                plan=plan*2
            amount=len(char[1]) if char else 1
            msg=f"{image_choice.get()}\n{dim[0]} × {dim[1]} px · {amount} {loc('görsel')} · {len(specs)} LoRA"
            if char:
                msg+="\n"+" → ".join(map(loc,views()))+" · "+(refname.get() if char[0] else loc("İstemden üretim"))
                if compare:
                    msg+="\nA · LoRA kapalı    B · LoRA açık\nAynı istem ve seed · Yüz düzeltme ve istem asistanı kapalı."
                elif amount>1 and not char[0]:
                    msg+="\nİlk çekim diğer açılar için referans olacak."
            if plan:
                msg+="\n"+"\n".join(loc(view)+" → "+" + ".join(view_name(ns,p) for p in inputs) for view,inputs in zip(views(),plan))
            if dim[0]*dim[1]>2400000:
                msg+="\nYüksek bellek kullanımı. Üretim yavaşlayabilir veya bellek yetmeyebilir."
            fix=bool(char and face_fix.get() and not compare)
            repair_weights={}
            if char:
                for (name,_,face,_),value in zip(face_slots,repair_values):
                    if face.get() and name.get():
                        strength=float(value.get().replace(",","."))
                        if not 0<=strength<=2:
                            raise ValueError("Yüz düzeltme gücü 0–2 arasında olmalı.")
                        repair_weights[name.get()]=strength
            if fix:
                msg+="\n"+loc("Yüz düzeltme · 1024 × 1024 · Arkadan çekimlerde kapalı")
            if char and any(portrait_view(CHARACTER_VIEWS[k][0]) for k in views()):
                slot_values(True)
            if char and len(views())>1:
                txt=remove_angle_clauses(txt)
            if not approve(loc("Fotoğraf üret"),msg):
                return
            names=["LoRA_Kapali","LoRA_Acik"] if compare else [CHARACTER_VIEWS[k][0] for k in views()]
            group=archive_name.get().strip() or "_".join(Path(name).stem for name,_ in pairs) or Path(refpath.get()).stem or "Klein"
            close_weights=dict(slot_values(True)) if is_flux() else {}
            if app.enqueue_generation(studio={"face1024":fix,"repair_weights":repair_weights,"portrait_weights":close_weights,"portrait_flags":[portrait_view(CHARACTER_VIEWS[v][0]) for v in views()]*(2 if compare else 1) if is_flux() else [],"profile_plan":plan,"archive_name":group,"angles":names,"compare":compare,"character":char,"panel":str(panel_view),"text":txt,"model":key,"size":dim,"specs":specs}):
                report(loc("Onaylandı · {n} görsel sıraya alındı.").format(n=amount))
                if not app.running():
                    tracker.update("Görsel · Studio kuyruğunda bekliyor",0)
            else:
                report("Başlatılmadı · İş sıraya eklenmedi.")
    def apply_preset(start=False):
        if is_flux() and not start:
            show_character()
            return
        if current()[1]=="native":
            return apply_studio(start)
        if state.get("import") and not commit():
            return
        if state.get("edited") and state.get("import"):
            if not messagebox.askyesno("Şablon","Düzenlemelerin yerine hazır şablon kullanılsın mı? Düzenlediğiniz akışı kullanmak için Hayır seçip Akışı çalıştır düğmesine basın.",parent=w):
                report("Düzenlemeler korundu · Üretim başlamadı.")
                return
        state["edited"]=False
        idx=active_index()
        if PRESETS[idx][0].startswith("Video") and not Path(photo.get()).is_file():
            if start:
                choose_photo()
                if not Path(photo.get()).is_file():
                    report("Fotoğraf seçilmedi · İş başlatılmadı.")
                    return
        isvideo,route,key,family=current()
        txt=prompt_var.get().strip() or PRESETS[idx][1]
        if isvideo and start and route=="graph":
            quick_run()
            return
        g=preset_graph(idx,txt,"SDXL" if family=="sdxl" else "SD 1.5",speed.get())
        state["import"]=customize(g,*settings())
        if route=="checkpoint":
            g["1"]={"class_type":"CheckpointLoaderSimple","inputs":{"ckpt_name":key}}
        state["preset"]=True
        source.set(photo.get() if PRESETS[idx][0].startswith("Video") else "")
        mode.set("Görsel")
        steps.clear()
        draw()
        if not start and not tools.winfo_manager():
            open_tools()
        if start:
            report("Şablon seçildi · "+PRESETS[idx][0])
            run()
        else:
            tell("Şablon hazır. Kaydet ile API JSON olarak saklayabilirsiniz.")
    graph_button=btn(preset_row,"Şemayı göster",lambda:safe(lambda:apply_preset(False)))
    def produce():
        if app.running():
            report("Başlatılmadı · Başka bir işlem sürüyor.")
            return
        safe(lambda:apply_preset(True))
    generate_button=tk.Button(preset_row,text="Video üret" if video else loc("Fotoğraf üret"),command=produce,bg="#107561",fg="white",activebackground="#168873",activeforeground="white",relief="flat",font=app.f.b10,padx=18,pady=6,cursor="hand2")
    generate_button.pack(side="left",padx=5)
    tracker.buttons.append(generate_button)
    preset_line=row(quick)
    prompt_var=tk.StringVar()
    prompt_var.trace_add("write",refresh_character)
    label(preset_line,"Hareket" if video else loc("Görsel istemi"))
    prompt_input=ttk.Entry(preset_line,textvariable=prompt_var)
    prompt_input.pack(side="left",fill="x",expand=True)
    tk.Label(preset_line,textvariable=hint,bg=ns.BG,fg=ns.BLUE).pack(side="left")
    presets.bind("<<ComboboxSelected>>",preset_changed)
    r=row(quick)
    if not video:
        r.pack_forget()
    label(r,"Video kaynağı")
    btn(r,"1 · Fotoğraf seç",choose_photo)
    ttk.Entry(r,textvariable=photo).pack(side="left",fill="x",expand=True)
    video_controls=tk.Frame(quick,bg=ns.BG)
    motion=prompt_var
    advanced=tk.Frame(video_controls,bg=ns.BG)
    r=row(advanced)
    label(r,"Kare")
    ttk.Combobox(r,textvariable=count,values=("8","16","24","32"),state="readonly",width=4).pack(side="left")
    for j,(key,title) in enumerate([("openpose","Poz"),("depth","Derinlik"),("canny","Kenar"),("ip","Kimlik"),("detail","Yüz ve el netliği"),("rife","RIFE 2×")]):
        if j==3:
            r=row(advanced)
        flags[key]=tk.BooleanVar(value=False)
        ttk.Checkbutton(r,text=title,variable=flags[key]).pack(side="left",padx=4)
    def report(msg):
        if quick.winfo_exists():
            qstatus.set(str(msg)[:250])
    def approve(title,msg):
        if app.running():
            report("Başlatılmadı · Başka bir işlem sürüyor.")
            return False
        report(loc("Onay bekleniyor"))
        w.update_idletasks()
        if not messagebox.askokcancel(title,msg,parent=w):
            tracker.finish("İptal edildi · Üretim başlamadı.")
            report("İptal edildi · Üretim başlamadı.")
            return False
        report("Onaylandı · Başlatılıyor…")
        return True
    def ensure_video(c,base,say):
        import subprocess, requests
        try:
            info=c.call("object_info").json()
        except requests.ConnectionError:
            exe=base/"studio/Scripts/python.exe"
            if not exe.is_file() or not (base/"server/main.py").is_file():
                raise ValueError("Yerel video motoru bulunamadı.")
            say("Video motoru başlatılıyor…")
            with (base/"motion-start.log").open("ab") as log:
                proc=subprocess.Popen([str(exe),"-u","server/main.py","--base-directory",".","--listen","127.0.0.1","--port","8189","--disable-auto-launch","--lowvram"],cwd=base,stdout=log,stderr=log,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            for _ in range(90):
                if app.abort.wait(2):
                    raise ValueError("Başlatma durduruldu.")
                if proc.poll() is not None:
                    raise ValueError("Motor açılamadı. motion-start.log dosyasını kontrol edin.")
                try:
                    info=c.call("object_info").json()
                    break
                except requests.ConnectionError:
                    continue
            else:
                raise ValueError("Motor zamanında başlamadı.")
        return info
    def quick_run():
        from PIL import Image
        f=Path(photo.get())
        if not f.is_file() or f.suffix.lower() not in (".png",".jpeg",".jpg",".webp"):
            report("Önce bir fotoğraf seçin.")
            return
        with Image.open(f) as im:
            dims=(576,320) if im.width>im.height else ((448,448) if im.width==im.height else (320,576))
        dim,chosen_loras=settings()
        dims=dim or dims
        opts=[k for k,v in flags.items() if v.get()]
        txt=motion.get()
        n=int(count.get())
        pref=speed.get()
        dest=Path(app.v_outdir.get())/"ComfyUI"
        base=Path(app.paths.models).parent/"ComfyUI-Bridge"
        if app.running():
            report("Başka bir işlem çalışıyor.")
            return
        if not approve("Fotoğraftan video",f"{f.name} yerel video motoruna gönderilecek. Görüntü merkeze göre kırpılabilir. Ek araçlar ilk kullanımda model indirebilir."):
            return
        def show_graph(g):
            if quick.winfo_exists():
                state["import"]=clone(g)
                state["preset"]=True
                steps.clear()
                source.set(str(f))
                mode.set("Görsel")
                draw()
        def work():
            import subprocess,requests
            c=Local(8189)
            def say(msg):
                live(msg)
                app.post(report,msg)
            try:
                say("Video motoru kontrol ediliyor…")
                info=ensure_video(c,base,say)
                if "StudioSD15" not in info:
                    raise ValueError("8189 portunda Studio video düğümleri bulunamadı.")
                app.post(refresh,info)
                missing=missing_guides(info,opts)
                if missing:
                    raise ValueError("Eksik modeller · "+", ".join(missing.values())+". Ek ayarlardan ilgili seçenekleri kapatabilirsiniz.")
                choices=(4,8) if pref=="Otomatik" else (int(pref),)
                for st in choices:
                    try:
                        g=customize(motion_graph(txt,st,n,opts,info,False,*dims),dims,chosen_loras)
                        break
                    except ValueError as exc:
                        if st==choices[-1] or "lightning_" not in str(exc):
                            raise
                check(g,info)
                app.post(show_graph,g)
                app.engine.unload()
                if ns.VIDEO_MOD:
                    ns.VIDEO_MOD.ENGINE.unload()
                say(f"Lightning · {st} adım · {n} kare üretiliyor…")
                files=c.run(g,f,dest,lambda msg,pct=None:live(f"Lightning · {n} kare · "+msg,pct),app.abort)
                app.post(received,files)
                if files:
                    app.post(set_result,files[-1][1])
                else:
                    say("Takip durdu. Sunucudaki iş devam edebilir.")
            except Exception as e:
                say(str(e))
                raise
            finally:
                c.s.close()
        job(work)
    def set_result(f):
        if quick.winfo_exists():
            report("Video hazır · "+f.name)
            play.configure(state="normal",command=lambda:open_media(str(f)))
    r=row(video_controls)

    play=btn(r,"Videoyu aç",lambda:None)
    play.configure(state="disabled")
    btn(r,"Ek ayarlar",lambda:advanced.pack_forget() if advanced.winfo_manager() else advanced.pack(fill="x"))
    def stop_generation():
        request=getattr(app,"active_request",None)
        if app.running() and (app.job is state.get("worker") or (not video and request and request[1].get("studio_image"))):
            app.abort.set()
            report("Durdurma istendi.")
    btn(preset_line,"Durdur" if not video else "Takibi durdur",stop_generation)
    status_label=tk.Label(quick,font=app.f.b10,textvariable=qstatus,bg=ns.BG,fg=ns.BLUE,anchor="w",wraplength=700)
    status_label.pack(fill="x",padx=14)
    panel_view=CharacterPanel(w,ns,app,tracker,pick_character,produce)
    def restore_image(filename,run_now):
        meta=panel_view.records[filename]
        if not meta.get("user_text"):
            report("İstem bilgisi bulunamadı. Görseli referans yapabilirsiniz.")
            return
        source_angle=meta.get("shot","")
        choice=next((k for k,(v,_) in CHARACTER_VIEWS.items() if v==source_angle),"Yeni sahne")
        shot.set(loc(choice))
        prompt_var.set(meta["user_text"])
        size.set("Özel")
        pixel_w.set(str(meta["width"]))
        pixel_h.set(str(meta["height"]))
        pick_character(filename)
        for j,(name,general,face,close) in enumerate(face_slots):
            values=meta.get("loras",[])
            item=values[j] if j<len(values) else {}
            key=item.get("name","")
            if key and (Path(key).is_absolute() or ".." in Path(key).parts or ":" in key or not key.lower().endswith(".safetensors")):
                key=""
            name.set(key)
            general.set(str(item.get("w",1.)))
            face.set(key in meta.get("face_weights",{}))
            close.set(str(meta.get("face_weights",{}).get(key,.65)))
            repair_values[j].set(str(meta.get("repair_weights",{}).get(key,.85)))
            for spin in slots.winfo_children()[j].winfo_children():
                if isinstance(spin,ttk.Spinbox) and str(spin.cget("textvariable"))!=str(general):
                    spin.configure(state="normal" if face.get() else "disabled")
        if run_now:
            produce()
        else:
            prompt_input.focus_set()
            prompt_input.selection_range(0,"end")
            report("Seçili çekim referans oldu. İstemi ve LoRA güçlerini düzenleyip Referansla üret düğmesine basın.")
    panel_view.restore=restore_image
    for var in (size,pixel_w,pixel_h):
        var.trace_add("write",refresh_character)
    tools=tk.Frame(w,bg=ns.BG)
    def open_tools():
        panel_view.pack_forget()
        tools.pack(fill="both",expand=True)
        if not state["info"] and not app.running():
            connect()
    def toggle_tools():
        if not tools.winfo_manager():
            open_tools()
        elif is_flux():
            show_character()
        else:
            tools.pack_forget()
    btn(preset_line,"Akış araçları",toggle_tools)
    def row(parent=tools):
        r=tk.Frame(parent,bg=ns.BG)
        r.pack(fill="x",padx=10,pady=4)
        return r

    r=row()
    label(r,"127.0.0.1")
    ttk.Entry(r,textvariable=port,width=6).pack(side="left")
    btn(r,"Bağlantıyı kontrol et",connect)
    if tr_folder:
        btn(r,"Model klasörü",tr_folder)
    tk.Label(tools,textvariable=status,bg=ns.BG,fg=ns.BLUE,anchor="w",justify="left",wraplength=680).pack(fill="x",padx=14)
    r=row()
    bar=ttk.Scrollbar(r)
    bar.pack(side="right",fill="y")
    tree=ttk.Treeview(r,columns=("component","node","state"),show="headings",height=7,selectmode="browse",yscrollcommand=bar.set)
    bar.config(command=tree.yview)
    tree.pack(fill="x",expand=True)
    for key,title,width in (("component","Modül / İndirme",235),("node","ComfyUI düğümü",210),("state","Yerel durum",115)):
        tree.column(key,width=width,minwidth=65)
        tree.heading(key,text=title)
    for i,(name,cls,_) in enumerate(CAT):
        tree.insert("","end",iid=str(i),values=(name,cls,"Kontrol edilmedi"))
    tree.selection_set("0")
    def index():
        return int(tree.selection()[0])
    def add():
        i=index()
        if i>=len(FILTERS):
            tell("Bu satır kurulum ve durum kontrolü içindir. Düğüm listesinden uyumlu işlemi seçin.")
            return
        insert_node(FILTERS[i])
    r=row()
    btn(r,"Akışa ekle",lambda:guard(add))
    btn(r,"İndir / Resmî sayfa",lambda:guard(lambda:webbrowser.open(CAT[index()][2])))
    tree.bind("<Double-1>",lambda e:guard(add))
    tk.Label(tools,text="İndirmeden önce bileşenin lisansını kontrol edin. Düğüm durumu, ağırlıkların kurulu olduğunu göstermez.",
             bg=ns.BG,fg=ns.TXT,wraplength=670,anchor="w",justify="left").pack(fill="x",padx=14)
    r=row()
    select=ttk.Combobox(r,textvariable=mode,values=("Görsel","Video"),state="readonly",width=9)
    select.pack(side="left")
    def browse():
        name=filedialog.askopenfilename(parent=w,filetypes=[("Medya","*.png *.jpg *.jpeg *.webp *.mp4 *.webm *.mov *.mkv")])
        if name:
            source.set(name)
            if is_flux() and Path(name).suffix.lower() in (".jpg",".jpeg",".png",".webp"):
                pick_character(name)
                report("Görsel karakter referansına da eklendi.")
            if not state["import"]:
                mode.set("Video" if Path(name).suffix.lower() in (".mp4",".webm",".mov",".mkv") else "Görsel")
                draw()
    btn(r,"Dosya seç",browse)
    if not video:
        btn(r,"Karaktere aktar",lambda:pick_character(source.get()) if is_flux() and source.get() else report("FLUX.2 ve bir görsel seçin."))
    ttk.Entry(r,textvariable=source).pack(side="left",fill="x",expand=True,padx=5)
    r=row()
    def get():
        return state["import"] or graph(mode.get()=="Video",steps,save.get())
    def reset():
        state["edited"]=False
        state["import"]=None
        state["preset"]=False
        mode.set("Video" if video else "Görsel")
        steps.clear()
        draw()
    layout={}
    drag={}
    zoom=1.0
    chosen=None
    signature=None
    def arrange():
        nonlocal zoom
        layout.clear()
        zoom=1.0
        draw()
        cv.xview_moveto(0)
        cv.yview_moveto(0)
    def scale_by(f):
        nonlocal zoom
        zoom=max(.6,min(2,zoom*f))
        draw()
    auto=tk.BooleanVar(value=False)
    controls={}
    editing={}
    undo=[]
    note=tk.StringVar(value="Bir düğüm seçin. Girişleri ve ayarları sağdan değiştirin.")
    names={"image":"Görsel","images":"Kareler","model":"Model","width":"Genişlik","height":"Yükseklik","steps":"Adım","cfg":"CFG","seed":"Seed","denoise":"Gürültü giderme","sampler_name":"Örnekleyici","scheduler":"Zamanlayıcı","resolution":"Çözünürlük","context_length":"Bağlam uzunluğu","context_overlap":"Örtüşme","strength":"Güç","strength_model":"Model gücü","strength_clip":"CLIP gücü","weight":"Ağırlık","text":loc("İstem"),"amount":"Tekrar","positive":"Pozitif","negative":"Negatif","fps":"FPS","batch_size":"Grup boyutu","samples":"Örnekler","pixels":"Pikseller","low_threshold":"Alt eşik","high_threshold":"Üst eşik","start_percent":"Başlangıç","end_percent":"Bitiş","crop":"Kırpma"}
    def clone(x):
        return json.loads(json.dumps(x))
    def remember(g):
        undo.append((clone(g),dict(layout)))
        del undo[:-20]
    def replace_graph(g,key=None):
        nonlocal chosen,signature
        state["edited"]=True
        state["import"]=g or None
        steps.clear()
        signature=((),mode.get(),save.get(),id(state["import"]))
        chosen=key
        draw()
        inspect_node()
    def undo_edit():
        if steps and not state["import"]:
            steps.pop()
            draw()
            return
        if undo:
            g,coords=undo.pop()
            layout.clear()
            layout.update(coords)
            replace_graph(g)
            note.set("Son değişiklik geri alındı.")
    def spec_parts(spec):
        return (spec[0],spec[1] if len(spec)>1 and isinstance(spec[1],dict) else {})
    def node_info(n):
        return state["info"].get(n["class_type"],{})
    def ports(g,k,kind):
        def depends(t):
            if t not in seen:
                seen.add(t)
                return t==k or any(depends(v[0]) for v in g[t]["inputs"].values() if isinstance(v,list))
            return False
        options={"— Bağlantı yok —":None}
        for t,n in g.items():
            seen=set()
            if depends(t):
                continue
            for j,typ in enumerate(node_info(n).get("output",[])):
                if typ==kind or kind=="*" or (isinstance(kind,str) and typ in kind.split(",")):
                    options[f"{t} · {n['class_type']} [{j}]"]=[t,j]
        return options
    def inspect_node():
        controls.clear()
        editing.clear()
        for child in fields.winfo_children():
            child.destroy()
        inspector.yview_moveto(0)
        if not chosen:
            heading.set("Düğüm ayarları")
            note.set("Kutuyu seçin · Giriş menüsünden bağlantı değiştirin.")
            return
        g=get()
        n=g[chosen]
        cls=n["class_type"]
        heading.set(chosen+" · "+cls)
        editing.update(key=chosen,graph=g)
        meta=node_info(n).get("input",{})
        req=meta.get("required",{})
        opts=meta.get("optional",{})
        values=n["inputs"]
        lab=lambda text:tk.Label(fields,text=text,anchor="w",bg=ns.FRM,fg=ns.BLUE,font=app.f.b10).pack(fill="x",padx=9,pady=(7,1))
        for name in dict.fromkeys([*values,*req,*opts]):
            if name=="filename_prefix" or (cls in ("LoadImage","LoadVideo") and name in ("file","image","upload")):
                continue
            typ,opt=spec_parts(req.get(name,opts.get(name,[None])))
            choices=typ if isinstance(typ,list) else opt.get("options",[])
            choices=choices if isinstance(choices,list) else []
            val=values.get(name,opt.get("default"))
            links=None
            if isinstance(val,list) or (val is None and not choices and typ not in (None,"INT","FLOAT","BOOLEAN","STRING","COMBO")):
                links=ports(g,chosen,typ)
                if isinstance(val,list) and val not in links.values():
                    links[f"{val[0]} · [{val[1]}]"]=val
                if len(links)==1 and name not in req:
                    continue
                choices=list(links)
                val=next((label for label,v in links.items() if v==val),choices[0])
            elif val is None and name not in req:
                continue
            elif val is None and choices:
                val=""
            if name not in values and typ is None:
                continue
            lab(names.get(name,name)+(" · giriş" if links else ""))
            if isinstance(val,bool) or typ=="BOOLEAN":
                var=tk.BooleanVar(value=bool(val))
                widget=ttk.Checkbutton(fields,text="Etkin",variable=var)
                read=var.get
            elif choices and all(isinstance(c,(str,int,float)) for c in choices):
                widget=ttk.Combobox(fields,values=choices,state="readonly",width=22)
                widget.set(str(val))
                read=widget.get
            elif name=="text" or opt.get("multiline"):
                widget=tk.Text(fields,height=4,width=22,wrap="word",bg=ns.BG,fg=ns.TXT,insertbackground=ns.TXT)
                widget.insert("1.0",str(val or ""))
                read=lambda w=widget:w.get("1.0","end-1c")
            else:
                widget=ttk.Entry(fields,width=22)
                widget.insert(0,"" if val is None else str(val))
                read=widget.get
            widget.pack(fill="x",padx=9,pady=(0,3))
            controls[name]=(read,read(),typ,opt,links,val)
        if not controls:
            lab("Dosya seç ile girdi değişir." if cls.startswith("Load") else "Bu düğümde ek ayar yok.")
        note.set("Değerleri değiştirip Uygula’ya basın." if meta else "Tüm girişler için Bağlantıyı kontrol et’e basın.")
    def commit():
        if not editing:
            return True
        import math
        try:
            g=editing["graph"]
            key=editing["key"]
            before=g[key]["inputs"]
            changed=dict(before)
            for name,(read,initial,typ,opt,links,val) in controls.items():
                raw=read()
                if raw==initial:
                    continue
                if links:
                    raw=links[raw]
                    if raw is None:
                        changed.pop(name,None)
                        continue
                elif isinstance(raw,bool):
                    pass
                elif typ=="INT" or type(val) is int:
                    raw=int(raw)
                elif typ=="FLOAT" or type(val) is float:
                    raw=float(raw.replace(",","."))
                if type(raw) in (int,float) and (not math.isfinite(raw) or raw<opt.get("min",-math.inf) or raw>opt.get("max",math.inf)):
                    raise ValueError("İzin verilen aralığın dışında")
                changed[name]=raw
            if changed!=before:
                remember(g)
                g[key]["inputs"]=changed
                replace_graph(g,key)
                note.set("Değişiklikler akışa uygulandı.")
            return True
        except (ValueError,TypeError,OverflowError,KeyError) as exc:
            note.set(f"{names.get(name,name)} · Geçersiz değer · {exc}")
            return False
    def insert_node(cls):
        if not commit():
            return
        g=get() if steps or state["import"] else {}
        if auto.get() and cls in FILTERS and not state["import"]:
            steps.append(cls)
            draw()
            return
        if len(g)>=150:
            raise ValueError("En çok 150 düğüm.")
        k=str(max([int(t) for t in g if t.isdecimal()]+[0])+1)
        meta=state["info"].get(cls,{}).get("input",{}).get("required",{})
        if cls not in state["info"] and not meta and cls not in FILTERS and cls not in ("LoadImage","SaveImage","StudioSD15","StudioSDXL","LoadVideo"):
            raise ValueError("Önce bağlantıyı kontrol edin.")
        vals={"LoadImage":{"image":"input.png"},"LoadVideo":{"file":"input.mp4"},"SaveImage":{"filename_prefix":"Studio"},"Canny":{"low_threshold":.4,"high_threshold":.8}}.get(cls,{})
        for name,spec in meta.items():
            typ,opt=spec_parts(spec)
            choices=typ if isinstance(typ,list) else opt.get("options",[])
            if name in vals or name=="lora_name":
                continue
            if "default" in opt and opt["default"] is not None:
                vals[name]=opt["default"]
            elif choices and isinstance(choices[0],(str,int,float)):
                vals[name]=choices[0]
            elif typ=="STRING":
                vals[name]=""
        remember(g)
        g[k]={"class_type":cls,"inputs":vals}
        if auto.get():
            for name,spec in meta.items():
                if name in vals:
                    continue
                matches=[v for v in ports(g,k,spec[0]).values() if v]
                preferred=[v for v in matches if v[0]==chosen]
                if len(preferred or matches)==1:
                    vals[name]=(preferred or matches)[0]
        replace_graph(g,k)
        reveal(k)
    def reveal(k):
        x,y=layout[k]
        box=cv.bbox("all")
        cv.xview_moveto(max(0,x*zoom-40)/max(1,box[2]+120))
        cv.yview_moveto(max(0,y*zoom-40)/max(1,box[3]+120))
    def remove_step():
        if not chosen:
            note.set("Önce bir düğüm seçin.")
            return
        g=get()
        remember(g)
        del g[chosen]
        layout.pop(chosen,None)
        for n in g.values():
            n["inputs"]={a:v for a,v in n["inputs"].items() if not isinstance(v,list) or v[0]!=chosen}
        replace_graph(g)
        note.set("Düğüm kaldırıldı. Boş kalan girişleri yeniden bağlayın.")
    def press(e):
        nonlocal chosen
        item=cv.find_withtag("current")
        clicked=hits.get(item[0]) if item else None
        if not commit():
            return
        cv.focus_set()
        drag.clear()
        chosen=clicked
        if chosen:
            x,y=layout[chosen]
            drag.update(x=e.x,y=e.y,a=x,b=y)
        else:
            cv.scan_mark(e.x,e.y)
        draw()
        inspect_node()
    def move(e):
        if not drag:
            cv.scan_dragto(e.x,e.y,gain=1)
        elif chosen:
            layout[chosen]=(max(8,drag["a"]+(e.x-drag["x"])/zoom),max(8,drag["b"]+(e.y-drag["y"])/zoom))
            draw()
    hits={}
    def draw():
        nonlocal chosen,signature
        hits.clear()
        imported=bool(state["import"])
        select.config(state="disabled" if imported else "readonly")
        keep.config(state="disabled" if imported else "normal")
        cv.delete("all")
        g=get() if imported or steps else {}
        sig=(tuple(steps),mode.get(),save.get(),id(state["import"]))
        if sig!=signature:
            signature=sig
            undo.clear()
            chosen=None
            inspect_node()
            layout.clear()
        levels={}
        def level(k):
            if k not in levels:
                levels[k]=max([level(v[0])+1 for v in g[k]["inputs"].values() if isinstance(v,list)]+[0])
            return levels[k]
        columns={}
        for k in g:
            i=level(k)
            layout.setdefault(k,(34+304*i,60+150*columns.get(i,0)))
            columns[i]=columns.get(i,0)+1
        z=zoom
        for k,n in g.items():
            x,y=layout[k]
            for edge in n["inputs"].values():
                if isinstance(edge,list):
                    a,b=layout[edge[0]]
                    pts=[a+232,b+42,x,y+42]
                    if x-a>340 or x-a<255:
                        h=max(y,b)+108
                        pts=[a+232,b+42,a+252,b+42,a+252,h,x-18,h,x-18,y+42,x,y+42]
                    cv.create_line(*[p*z for p in pts],fill=ns.BLUE if chosen in (None,k,edge[0]) else "#465256",arrow="last",width=2)
        for k,n in g.items():
            x,y=layout[k]
            name=n["class_type"]
            title=next((t for t,c,_ in CAT[:7] if c==name),{"LoadImage":"Görsel yükle","LoadVideo":"Video yükle","SaveWEBM":"Videoyu kaydet","SaveImage":"Görseli kaydet","GetVideoComponents":"Karelere ayır"}.get(name,name))
            hits[cv.create_rectangle(x*z,y*z,(x+232)*z,(y+84)*z,fill="#15443f" if chosen==k else ns.FRM,outline=ns.BLUE,width=3 if chosen==k else 1)]=k
            detail="  ·  ".join(f"{names.get(a,a)} {v}" for a,v in n["inputs"].items() if not isinstance(v,list) and a not in ("filename_prefix","image","file"))[:36]
            for dy,txt,color,size in [(24,k+" · "+title,ns.TXT,10),(61,detail or name,ns.BLUE,9)]:
                hits[cv.create_text((x+116)*z,(y+dy)*z,text=txt,width=222*z,fill=color,font=("Segoe UI",max(7,int(size*z))))]=k
        if not g:
            cv.create_text(20,50,text="Bir şablon açın veya düğüm ekleyin.",width=250,anchor="w",fill=ns.TXT,font=app.f.b10)
        box=cv.bbox("all")
        cv.configure(scrollregion=(0,0,max(cv.winfo_width(),box[2]+120),max(cv.winfo_height(),box[3]+120)))
    def export():
        if not commit():
            return
        g=get()
        check(clone(g),state["info"] or None)
        name=filedialog.asksaveasfilename(parent=w,defaultextension=".json",filetypes=[("API JSON","*.json")])
        if name:
            Path(name).write_text(json.dumps(g,ensure_ascii=False,indent=2),encoding="utf8")
            tell("Akış kaydedildi.")
    def load():
        name=filedialog.askopenfilename(parent=w,filetypes=[("ComfyUI API JSON","*.json")])
        if not name:
            return
        data=json.loads(Path(name).read_text(encoding="utf-8-sig"))
        g,slots,kinds=workflow_parts(data)
        if "nodes" in g or len(g)>150 or len(slots)>1 or kinds-TYPES:
            full_editor(app,ns,g)
            return
        key=check(g)
        if state.get("edited") and not messagebox.askyesno("JSON aç","Mevcut düzenlemeler değiştirilsin mi?",parent=w):
            return
        mode.set("Video" if key and g[key]["class_type"]=="LoadVideo" else "Görsel")
        state["import"]=g
        state["edited"]=True
        state["preset"]=False
        steps.clear()
        draw()
        tell("API akışı açıldı. Giriş dosyasını kontrol edin.")
    btn(r,"Yeni akış",lambda:reset() if not state.get("edited") or messagebox.askyesno("Yeni akış","Mevcut düzenlemeler temizlensin mi?",parent=w) else None)
    btn(r,"Geri al",undo_edit)
    btn(r,"JSON aç",lambda:guard(load))
    btn(r,"Kaydet",lambda:guard(export))
    keep=ttk.Checkbutton(r,text="Ara çıktıları kaydet",variable=save,command=draw)
    keep.pack(side="left",padx=5)
    select.bind("<<ComboboxSelected>>",lambda e:draw())
    def toggle():
        if pane.winfo_manager():
            pane.pack_forget()
        else:
            pane.pack(fill="x",padx=10,pady=4,before=actions)
    btn(r,"Şema aç/kapat",toggle)
    r=row()
    btn(r,"−",lambda:scale_by(.85))
    btn(r,"+",lambda:scale_by(1.18))
    btn(r,"Hizala",arrange)
    btn(r,"Seçili işlemi sil",remove_step)
    ttk.Checkbutton(r,text="Otomatik bağla",variable=auto).pack(side="left",padx=5)
    r=row()
    node_type=ttk.Combobox(r,values=sorted(TYPES),state="readonly",width=26)
    node_type.set("LoadImage")
    node_type.pack(side="left")
    btn(r,"Düğüm ekle",lambda:guard(lambda:insert_node(node_type.get())))
    tk.Button(r,text="Akışı çalıştır",command=lambda:guard(run),bg="#107561",fg="white",font=app.f.b10,relief="flat",padx=14,pady=5).pack(side="left",padx=6)
    btn(r,"Ayarları yenile",connect)
    pane=r=row()
    panel=tk.Frame(pane,bg=ns.FRM,width=300)
    panel.pack(side="right",fill="y",padx=(8,0))
    panel.pack_propagate(False)
    heading=tk.StringVar(value="Düğüm ayarları")
    tk.Label(panel,textvariable=heading,font=app.f.b10,anchor="w",bg=ns.FRM,fg=ns.BLUE).pack(fill="x",padx=9,pady=8)
    footer=tk.Frame(panel,bg=ns.FRM)
    footer.pack(side="bottom",fill="x",padx=6,pady=8)
    btn(footer,"Uygula",commit)
    btn(footer,"Vazgeç",inspect_node)
    tk.Label(panel,textvariable=note,wraplength=248,justify="left",anchor="w",bg=ns.FRM,fg=ns.TXT).pack(side="bottom",fill="x",padx=8,pady=4)
    inspector=tk.Canvas(panel,width=240,bg=ns.FRM,highlightthickness=0)
    scroller=ttk.Scrollbar(panel,command=inspector.yview)
    scroller.pack(side="right",fill="y")
    inspector.configure(yscrollcommand=scroller.set)
    inspector.pack(fill="both",expand=True)
    fields=tk.Frame(inspector,bg=ns.FRM)
    holder=inspector.create_window(0,0,window=fields,anchor="nw")
    fields.bind("<Configure>",lambda e:inspector.configure(scrollregion=inspector.bbox("all")))
    inspector.bind("<Configure>",lambda e:inspector.itemconfigure(holder,width=e.width))
    pane.bind("<Configure>",lambda e:panel.configure(width=max(190,min(355,int(e.width*.31)))))
    cv=tk.Canvas(r,bg=ns.CANVAS_BG,height=200,highlightthickness=0)
    hor=ttk.Scrollbar(r,orient="horizontal",command=cv.xview)
    ver=ttk.Scrollbar(r,command=cv.yview)
    cv.config(xscrollcommand=hor.set,yscrollcommand=ver.set)
    hor.pack(side="bottom",fill="x")
    ver.pack(side="right",fill="y")
    cv.pack(fill="both",expand=True)
    cv.bind("<ButtonPress-1>",press)
    cv.bind("<B1-Motion>",move)
    cv.bind("<Delete>",lambda e:remove_step())
    cv.bind("<Control-MouseWheel>",lambda e:(scale_by(1.12 if e.delta>0 else .89),"break")[1])
    def resize(e=None):
        size=max(425,int(app.r.winfo_height()*.59))
        if int(cv.cget("height"))!=size:
            cv.configure(height=size)
    w.bind("<Configure>",resize,add="+")
    cv.bind("<Configure>",lambda e:draw(),add="+")
    resize()
    draw()
    def received(files):
        if files:
            tracker.scan()
            tracker.finish(("Video hazır · " if files[-1][1].suffix.lower() in (".mp4",".webm",".mov",".mkv") else "Görsel hazır · ")+files[-1][1].name,100)
        else:
            tracker.finish("Takip durdu · Sunucu çalışmaya devam edebilir.")
        for k,f in files:
            if f.suffix.lower() in (".png",".jpg",".jpeg",".webp"):
                app.add_to_gallery(str(f),{"model":"ComfyUI"})
        if not w.winfo_exists():
            return
        state["files"]=files
        if files:
            report("Çıktı hazır · "+files[-1][1].name)
        results.config(values=[str(k)+" · "+f.name for k,f in files])
        if files:
            results.current(len(files)-1)
        tell(f"{len(files)} çıktı kaydedildi." if files else "Takip durdu. ComfyUI işi arka planda devam edebilir.")
    def run():
        if not commit():
            return
        g=clone(get())
        key=check(clone(g),state["info"] or None)
        path=Path(source.get())
        if key and not path.is_file():
            raise ValueError("Bir medya dosyası seçin.")
        p=port.get()
        out=Path(app.v_outdir.get())/"ComfyUI"
        if not approve("ComfyUI",(f"{path.name} yerel ComfyUI sunucusuna gönderilecek." if key else "Metinden görsel üretilecek.")+" Düğümler ilk çalışmada model indirebilir. Yalnızca güvendiğiniz akışları çalıştırın."):
            return
        def work():
            client=Local(p)
            try:
                if str(p)=="8189" and any(n["class_type"] in ("StudioSD15","StudioSDXL") for n in g.values()):
                    ensure_video(client,Path(app.paths.models).parent/"ComfyUI-Bridge",lambda msg:app.post(report,msg))
                app.engine.unload()
                if ns.VIDEO_MOD:
                    ns.VIDEO_MOD.ENGINE.unload()
                files=client.run(g,path,out,live,app.abort)
                app.post(received,files)
                if files and files[-1][1].suffix.lower()==".mp4":
                    app.post(set_result,files[-1][1])
            finally:
                client.s.close()
        job(work)
    actions=r=row()
    label(r,"Çıktılar")
    btn(r,"Takibi durdur",lambda:app.abort.set() if app.job is state.get("worker") and app.running() else None)
    results=ttk.Combobox(r,state="readonly",textvariable=result,width=18)
    results.pack(side="left",fill="x",expand=True)
    def output(reuse):
        if results.current()<0:
            return
        f=state["files"][results.current()][1]
        if reuse:
            reset()
            source.set(str(f))
            mode.set("Video" if f.suffix.lower() in (".mp4",".webm",".mov",".mkv") else "Görsel")
        else:
            open_media(str(f))
    if not video:
        btn(r,"Yüz / El düzelt",lambda:tracker.refine(state["files"][results.current()][1]) if results.current()>=0 else tell("Bir görsel seçin."))
    btn(r,"Önizle",lambda:guard(lambda:output(False)))
    btn(r,"Girdi olarak kullan",lambda:guard(lambda:output(True)))
    safe(reload_models)
    if is_flux() and photo.get():
        pick_character(photo.get())
