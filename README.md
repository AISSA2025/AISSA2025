# Telegram Product Finder

ابحث بصورة منتج عن قنوات تيليجرام (بالجملة) التي نشرت نفس المنتج أو منتجاً شبيهاً جداً.
مجاني 100%: Telethon + open_clip (CLIP) + FAISS + Streamlit.

## التشغيل

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # ضع API_ID و API_HASH من https://my.telegram.org و CHANNELS
python main.py login        # مرة واحدة: رقم الهاتف + الكود -> انسخ SESSION_STRING إلى .env
python main.py update       # سحب الصور + حساب الـ embeddings (تزايدي: يضيف الجديد فقط)
python main.py app          # الواجهة على http://localhost:8501
```

بحث من سطر الأوامر: `python main.py search product.jpg --threshold 0.85`

## الأوامر

| الأمر | الوظيفة |
|---|---|
| `login` | إنشاء SESSION_STRING |
| `scrape [--limit N] [--channels a,b]` | تحميل آخر N صورة من كل قناة إلى `data/images/<channel>/` |
| `index [--rebuild]` | حساب CLIP embeddings وحفظها في `data/index.faiss` |
| `update` | scrape + index |
| `search IMAGE [--top-k K] [--threshold T] [--all]` | أقرب النتائج (افتراضياً أفضل نتيجة لكل قناة) |
| `app` | واجهة Streamlit |

## نسبة التشابه
تشابه cosine بين embeddings الصور: عادةً **90%+ نفس المنتج**، و80–90% منتج شبيه جداً.
العتبة الافتراضية 0.80 (`SIMILARITY_THRESHOLD`)، ويمكن تغييرها من الواجهة.
لدقة أعلى (أبطأ): `CLIP_MODEL=ViT-L-14` و `CLIP_PRETRAINED=laion2b_s32b_b82k` ثم `python main.py index --rebuild`.
