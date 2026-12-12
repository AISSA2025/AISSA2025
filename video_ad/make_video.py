#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
مولّد فيديو إشهاري عمودي 9:16 (1080x1920 @30fps) — دعامة إبهام القدم الطبية
------------------------------------------------------------------------
التشغيل:
    python3 make_video.py            # ينتج output.mp4
    python3 make_video.py --preview  # يستخرج لقطات PNG للتأكد من النصوص

المتطلبات: Python 3.8+  و  FFmpeg (ffmpeg / ffprobe في PATH).
المكتبات (Pillow, arabic-reshaper, python-bidi) تُثبَّت تلقائياً عند أول تشغيل،
والخط العربي (Cairo) يُحمَّل تلقائياً إذا لم يوجد خط عربي في النظام.
"""

# ============================ الإعدادات (عدّل هنا) ============================

# --- الصور (بالترتيب). كل صورة تأخذ حصة متساوية من مدة الفيديو ---
IMAGES = [
    "product1.jpg",
    # "product2.jpg",   # ← ألغِ التعليق لإضافتها. تنبيه: هذه الصورة فيها نص مدمج
    #                      "خصم 00%" (خطأ) سيتداخل مع نصوصك، الأفضل استعمال نسخة نظيفة.
]

# --- الفيديو ---
WIDTH, HEIGHT, FPS = 1080, 1920, 30
DURATION   = 14.0     # مدة الفيديو بالثواني (تُستبدل بمدة voiceover إن وُجد، انظر أسفله)
XFADE      = 0.8      # مدة الانتقال بين الصور (إن كانت أكثر من صورة)
ZOOM_MAX   = 1.18     # أقصى تكبير (1.0 = بدون حركة). الحركة تتبدّل: صورة تكبير، صورة تصغير
OUTPUT     = "output.mp4"

# --- الصوت ---
VOICEOVER            = "voiceover.mp3"   # إن لم يوجد يُخرَج الفيديو صامتاً
FIT_TO_VOICEOVER     = True   # True: مدة الفيديو = مدة الصوت + VOICE_TAIL وتتمدّد أوقات النصوص بالتناسب
VOICE_TAIL           = 0.6

# --- النصوص: (النص, البداية بالثواني, النهاية بالثواني, لون الخلفية RGBA) ---
# الأوقات مكتوبة بالنسبة إلى DURATION الأصلية (14 ثانية) وتُمدَّد تلقائياً مع الصوت.
BASE_DURATION = 14.0
DARK  = (15, 23, 42, 215)
RED   = (200, 20, 40, 235)
GREEN = (10, 120, 70, 230)
TEXTS = [
    ("يعواج لك الصبع الكبير ويوجعك؟",          0.4,  3.7, DARK),
    ("5 مستويات تعديل على حساب راحتك",         3.9,  7.2, DARK),
    ("تتلبس مع أي سباط بلا ما تزلق",           7.4, 10.5, GREEN),
    ("خصم 50% وتوصيل 58 ولاية",               10.7, 14.0, RED),
]

# --- تنسيق النص ---
TEXT_Y        = 230          # موضع مركز مربع النص عمودياً (بالبكسل من الأعلى). 1500 للأسفل
TEXT_MAX_W    = 900          # أقصى عرض للسطر قبل الالتفاف
FONT_SIZE     = 76
TEXT_COLOR    = (255, 255, 255, 255)
PAD_X, PAD_Y  = 48, 30
RADIUS        = 46
LINE_GAP      = 14
TEXT_FADE     = 0.35         # مدة ظهور/اختفاء النص
ARABIC_FONTS  = []           # ضع مسار خط عربي خاص بك هنا (اختياري)

# ============================================================================

import os, sys, shutil, subprocess, importlib, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)


def ensure_deps():
    need = {"PIL": "Pillow", "arabic_reshaper": "arabic-reshaper", "bidi": "python-bidi"}
    missing = []
    for mod, pkg in need.items():
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        print("تثبيت:", ", ".join(missing))
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", *missing]
        r = subprocess.run(cmd)
        if r.returncode != 0:  # بعض الأنظمة تمنع pip العام
            subprocess.check_call(cmd + ["--break-system-packages"])
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"'{tool}' غير موجود. ثبّته:  sudo apt install ffmpeg  |  brew install ffmpeg")


ensure_deps()
from PIL import Image, ImageDraw, ImageFont, features  # noqa: E402
import arabic_reshaper                        # noqa: E402
from bidi.algorithm import get_display        # noqa: E402

FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/cairo/Cairo%5Bslnt%2Cwght%5D.ttf"
FONT_CANDIDATES = [
    "Cairo.ttf", "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf",
    "/usr/share/fonts/truetype/kacst/KacstOne.ttf",
    "/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/GeezaPro.ttc",
    "C:/Windows/Fonts/tahomabd.ttf", "C:/Windows/Fonts/arialbd.ttf",
]


def get_font():
    for p in list(ARABIC_FONTS) + FONT_CANDIDATES:
        if os.path.isfile(p):
            return load_font(p)
    print("تحميل خط Cairo العربي ...")
    urllib.request.urlretrieve(FONT_URL, "Cairo.ttf")
    return load_font("Cairo.ttf")


def load_font(path):
    f = ImageFont.truetype(path, FONT_SIZE, layout_engine=(ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC))
    try:  # الخط المتغيّر: نختار Bold
        f.set_variation_by_name("Bold")
    except Exception:
        pass
    return f


RAQM = features.check("raqm")   # محرك تشكيل أصلي (الأفضل). وإلا نستعمل arabic-reshaper + bidi
KW = {"direction": "rtl", "language": "ar"} if RAQM else {}


def shape(s):
    return s if RAQM else get_display(arabic_reshaper.reshape(s))


def wrap(draw, text, font):
    """التفاف منطقي للكلمات (قبل التشكيل) ثم تشكيل كل سطر على حدة."""
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(shape(t), font=font, **KW) <= TEXT_MAX_W or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render_text_png(text, color, path, font):
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    lines = wrap(probe, text, font)
    shaped = [shape(l) for l in lines]
    asc, desc = font.getmetrics()
    lh = asc + desc
    w = max(int(probe.textlength(s, font=font, **KW)) for s in shaped) + 2 * PAD_X
    h = lh * len(shaped) + LINE_GAP * (len(shaped) - 1) + 2 * PAD_Y
    img = Image.new("RGBA", (WIDTH, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = (WIDTH - w) // 2
    d.rounded_rectangle([x0, 0, x0 + w, h], RADIUS, fill=color)
    y = PAD_Y
    for s in shaped:
        tw = d.textlength(s, font=font, **KW)
        d.text(((WIDTH - tw) / 2, y), s, font=font, fill=TEXT_COLOR, **KW)
        y += lh + LINE_GAP
    img.save(path)
    return img.size[1]


def probe_duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "default=nw=1:nk=1", path], text=True)
    return float(out.strip())


def main():
    preview = "--preview" in sys.argv
    for im in IMAGES:
        if not os.path.isfile(im):
            sys.exit(f"الصورة غير موجودة: {im}")

    has_voice = os.path.isfile(VOICEOVER)
    duration, scale = DURATION, 1.0
    if has_voice and FIT_TO_VOICEOVER:
        duration = probe_duration(VOICEOVER) + VOICE_TAIL
        scale = duration / BASE_DURATION
    print(f"الصوت: {'نعم' if has_voice else 'لا (فيديو صامت)'} | المدة: {duration:.1f}s")

    font = get_font()
    tmp = tempfile.mkdtemp(prefix="adtxt_")
    text_items = []
    for i, (t, a, b, col) in enumerate(TEXTS):
        p = os.path.join(tmp, f"t{i}.png")
        h = render_text_png(t, col, p, font)
        text_items.append((p, h, a * scale, min(b * scale, duration)))

    n = len(IMAGES)
    seg = (duration + (n - 1) * XFADE) / n          # مدة كل مقطع صورة
    frames = int(round(seg * FPS))

    inputs, fc = [], []
    # --- مقاطع الصور بحركة zoompan ---
    for i, im in enumerate(IMAGES):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{seg:.3f}", "-i", im]
        zoom_in = (i % 2 == 0)
        step = (ZOOM_MAX - 1) / max(frames - 1, 1)
        z = f"1+{step:.7f}*on" if zoom_in else f"{ZOOM_MAX}-{step:.7f}*on"
        # تكبير مسبق (تغطية الإطار 9:16) ثم zoompan على دقة أعلى لحركة ناعمة بلا ارتجاج
        fc.append(
            f"[{i}:v]scale={WIDTH*2}:{HEIGHT*2}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH*2}:{HEIGHT*2},setsar=1,"
            f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={WIDTH}x{HEIGHT}:fps={FPS},"
            f"format=yuv420p[s{i}]"
        )
    # --- الانتقال بين الصور ---
    last = "s0"
    for i in range(1, n):
        off = i * (seg - XFADE)
        fc.append(f"[{last}][s{i}]xfade=transition=fade:duration={XFADE}:offset={off:.3f}[x{i}]")
        last = f"x{i}"
    base = last

    # --- النصوص (PNG مع fade in/out) ---
    k = n
    for j, (p, h, a, b) in enumerate(text_items):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{duration:.3f}", "-i", p]
        fo = max(b - TEXT_FADE, a)
        fc.append(
            f"[{k}:v]format=rgba,fade=t=in:st={a:.3f}:d={TEXT_FADE}:alpha=1,"
            f"fade=t=out:st={fo:.3f}:d={TEXT_FADE}:alpha=1[tx{j}]"
        )
        out = f"o{j}"
        y = int(TEXT_Y - h / 2)
        fc.append(f"[{base}][tx{j}]overlay=x=0:y={y}:format=auto[{out}]")
        base = out
        k += 1
    fc.append(f"[{base}]trim=duration={duration:.3f},setpts=PTS-STARTPTS[v]")

    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-stats", *inputs]
    if has_voice:
        cmd += ["-i", VOICEOVER]
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]"]
    if has_voice:
        cmd += ["-map", f"{k}:a", "-af", f"apad,atrim=duration={duration:.3f}",
                "-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-an"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-r", str(FPS), "-movflags", "+faststart", "-t", f"{duration:.3f}", OUTPUT]
    subprocess.check_call(cmd)
    print("تم ->", os.path.abspath(OUTPUT))

    if preview:  # لقطة منتصف كل نص
        os.makedirs("preview", exist_ok=True)
        for j, (_, _, a, b) in enumerate(text_items):
            subprocess.check_call(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{(a+b)/2:.2f}",
                                   "-i", OUTPUT, "-frames:v", "1", f"preview/text{j+1}.png"])
        print("اللقطات في مجلد preview/")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
