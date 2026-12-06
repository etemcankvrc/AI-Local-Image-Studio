# 📱 AI Local Image Studio — Phone App

> 🇹🇷 Türkçe: **[TELEFON_BENIOKU.md](TELEFON_BENIOKU.md)**

Use the program on your PC from your phone, **anywhere** (home Wi-Fi is not required — mobile data works too).
The menus mirror the PC: **Generate · Edit · Video · Upscale · Results**. The work runs on the PC and the result
comes to your phone, where **Save / Share** drops it into your gallery. A picture you pick from the gallery goes
straight to the editor or to image→video.

| Feature | Free | PRO |
|---|---|---|
| Generate (model, LoRA, aspect ratio, count, quality, creativity, 5th step) | ✅ | ✅ |
| Picture × 2 upscale (Real-ESRGAN) | ✅ | ✅ |
| Editor from the gallery | — | ✅ |
| Image → video | — | ✅ |
| Video upscale (from the gallery or the PC's last video) | — | ✅ |

## Setup (one time, about 5 minutes, free)

Your phone finds your PC through your own small Cloudflare worker. The worker only stores "which address the PC can
be reached at right now"; pictures never pass through it. Everyone runs their own worker — nobody uses anyone else's.

1. Create a free account at cloudflare.com.
2. **Workers & Pages → Create → Worker** → give it a name (e.g. `ails-phone`) → **Deploy**.
3. In the program, open the **Network server** window → **💾 Save worker code**. In Cloudflare: **Edit code** →
   replace everything with the content of the saved file → **Deploy**.
4. **Storage & Databases → KV → Create namespace** → name: `AILS_PHONE`.
5. Your worker → **Settings → Bindings → Add → KV namespace** → *Variable name*: **`AILS_PHONE`** → choose the namespace → **Save**.
6. Paste the worker address (`https://ails-phone.<your-name>.workers.dev`) into the **Phone server** field in the program →
   **Test** → tick **📱 Phone access from anywhere** → **Apply**.
   The first time, *cloudflared* (Cloudflare's free tunnel program, ~60 MB, Apache-2.0) is downloaded.
7. Scan the **QR code** with your phone, then add the page to your home screen:
   - Android / Chrome: ⋮ → **Add to Home screen**
   - iPhone / Safari: Share → **Add to Home Screen**

After this, as long as the PC is on and the program is running, the app connects from anywhere. The connection keeps
using the **same key** unless you change it; if you generate a **New key** on the PC, the phone asks for the new key.

Security: every request is protected by the key — nothing works without it. Pictures and videos travel directly
between the phone and the PC (inside the Cloudflare tunnel, over https). The worker never knows the key itself; it only
keeps the PC's current address under an identifier derived from the key.

## If the tunnel will not open

- **Stuck at "opening the tunnel":** Check the Network log. If it says `cloudflared could not be downloaded` or
  `the tunnel is not getting an address`, the reason is right there (usually a security program / firewall, or a UDP block).
- **The cloudflared download keeps stalling:** The download now resumes where it stopped and retries a few times. If it
  still will not download, grab `cloudflared-windows-amd64.exe` by hand (GitHub: cloudflare/cloudflared releases), rename
  it to **`cloudflared.exe`**, and place it under **`models\_tools\`** in your data folder; the program will use it.
- **Security program (e.g. Kaspersky):** It may block an unsigned install from downloading and launching another
  executable (cloudflared.exe). Add an exclusion for the install folder, the data folder, and `cloudflared.exe`.

## Limits

- If the PC is off or the program is not running, the app says "the PC cannot be reached" and retries every 15 s.
- A file sent from the phone is at most 70 MB (Cloudflare's free request limit).
- Brush masking in the editor is not on the phone; the automatic "change only the relevant area" region is used instead.
- The video LoRA cannot be chosen from the phone (the PC's default settings are used).
- Results are also saved on the PC to the usual folders and gallery.
