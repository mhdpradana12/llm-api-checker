import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise SystemExit("❌ GEMINI_API_KEY tidak ditemukan di .env")

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

# ============================================================
# MODEL YANG MAU KITA AUDIT
# ============================================================

TARGET_WORDS = [
    "gemini",
    "gemma",
]

SKIP_WORDS = [
    "embedding",
    "aqa",
    "tts",
    "image",
    "audio",
    "live",
    "robotics",
    "computer-use",
    "computer_use",
]

print("=" * 90)
print("🔵 GOOGLE AI STUDIO / GEMINI API AUDIT")
print("=" * 90)


# ============================================================
# 1. AMBIL MODEL YANG TERSEDIA UNTUK API KEY
# ============================================================

print("\n📦 Mengambil model dari Google Gemini API...\n")

try:
    r = requests.get(
        f"{BASE_URL}/models",
        params={"key": API_KEY},
        timeout=20,
    )

except requests.RequestException as e:
    raise SystemExit(f"❌ Network error: {e}")

if r.status_code != 200:
    print(f"HTTP {r.status_code}")
    print(r.text[:2000])
    raise SystemExit("❌ Gagal mengambil model")

data = r.json()

models = data.get("models", [])

print(f"📊 Total model API: {len(models)}")


# ============================================================
# 2. FILTER MODEL TEXT GENERATION
# ============================================================

candidates = []

for model in models:

    name = model.get("name", "")
    display_name = model.get("displayName", "")
    methods = model.get("supportedGenerationMethods", [])

    model_id = name.replace("models/", "")

    lower = model_id.lower()

    # Harus mendukung generateContent
    if "generateContent" not in methods:
        continue

    # skip model non-text
    if any(x in lower for x in SKIP_WORDS):
        continue

    # hanya Gemini / Gemma
    if not any(x in lower for x in TARGET_WORDS):
        continue

    candidates.append({
        "id": model_id,
        "display": display_name,
        "methods": methods,
        "input_limit": model.get("inputTokenLimit"),
        "output_limit": model.get("outputTokenLimit"),
    })


# ============================================================
# 3. TAMPILKAN KATALOG
# ============================================================

print("\n")
print("=" * 90)
print("📚 CANDIDATE MODELS")
print("=" * 90)

for m in candidates:

    print(
        f'{m["id"]:<45} '
        f'input={str(m["input_limit"]):<10} '
        f'output={str(m["output_limit"]):<10} '
        f'{m["display"]}'
    )


# ============================================================
# 4. PROBE
# ============================================================

print("\n")
print("=" * 90)
print("🧪 REAL AVAILABILITY TEST")
print("=" * 90)

results = []

for m in candidates:

    model = m["id"]

    url = (
        f"{BASE_URL}/models/"
        f"{model}:generateContent"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": "Reply with exactly: OK"
                    }
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 10,
        },
    }

    print(f"\n▶ {model}")

    start = time.perf_counter()

    try:

        r = requests.post(
            url,
            params={"key": API_KEY},
            json=payload,
            timeout=30,
        )

        latency = (
            time.perf_counter() - start
        ) * 1000

        # ----------------------------------------------------
        # SUCCESS
        # ----------------------------------------------------

        if r.status_code == 200:

            body = r.json()

            text = ""

            try:
                text = (
                    body["candidates"][0]
                    ["content"]["parts"][0]
                    ["text"]
                )
            except Exception:
                text = "(response tidak punya text)"

            print(
                f"   🟢 AVAILABLE "
                f"{latency:.0f} ms"
            )

            print(
                f"   💬 {text[:150]}"
            )

            results.append({
                "model": model,
                "status": "AVAILABLE",
                "latency": latency,
            })

        # ----------------------------------------------------
        # RATE LIMIT
        # ----------------------------------------------------

        elif r.status_code == 429:

            print(
                f"   🟡 RATE LIMIT "
                f"{latency:.0f} ms"
            )

            print(r.text[:500])

            results.append({
                "model": model,
                "status": "RATE_LIMIT",
                "latency": latency,
            })

        # ----------------------------------------------------
        # AUTH / PERMISSION
        # ----------------------------------------------------

        elif r.status_code in (401, 403):

            print(
                f"   🔴 PERMISSION "
                f"[{r.status_code}]"
            )

            print(r.text[:500])

            results.append({
                "model": model,
                "status": f"PERMISSION_{r.status_code}",
                "latency": latency,
            })

        # ----------------------------------------------------
        # NOT FOUND
        # ----------------------------------------------------

        elif r.status_code == 404:

            print(
                f"   🔴 NOT_FOUND "
                f"{latency:.0f} ms"
            )

            print(r.text[:300])

            results.append({
                "model": model,
                "status": "NOT_FOUND",
                "latency": latency,
            })

        # ----------------------------------------------------
        # OTHER
        # ----------------------------------------------------

        else:

            print(
                f"   🔴 HTTP {r.status_code}"
            )

            print(r.text[:500])

            results.append({
                "model": model,
                "status": f"HTTP_{r.status_code}",
                "latency": latency,
            })

    except requests.Timeout:

        print("   🔴 TIMEOUT (>30s)")

        results.append({
            "model": model,
            "status": "TIMEOUT",
            "latency": 30000,
        })

    except requests.RequestException as e:

        print(
            f"   🔴 NETWORK ERROR: {e}"
        )


# ============================================================
# 5. RANKING
# ============================================================

print("\n")
print("=" * 90)
print("🏆 AVAILABLE RANKING")
print("=" * 90)

available = [
    x for x in results
    if x["status"] == "AVAILABLE"
]

available.sort(
    key=lambda x: x["latency"]
)

for i, x in enumerate(available, 1):

    print(
        f'{i:2}. '
        f'{x["model"]:<55} '
        f'{x["latency"]:>7.0f} ms'
    )


# ============================================================
# 6. SUMMARY
# ============================================================

print("\n")
print("=" * 90)
print("📊 SUMMARY")
print("=" * 90)

print(f"Candidates      : {len(candidates)}")
print(f"🟢 Available     : {sum(x['status'] == 'AVAILABLE' for x in results)}")
print(f"🟡 Rate limit    : {sum(x['status'] == 'RATE_LIMIT' for x in results)}")
print(f"🔴 Permission    : {sum(x['status'].startswith('PERMISSION') for x in results)}")
print(f"🔴 Not found     : {sum(x['status'] == 'NOT_FOUND' for x in results)}")
print(f"🔴 Other errors  : {sum(x['status'] not in ['AVAILABLE', 'RATE_LIMIT', 'NOT_FOUND'] and not x['status'].startswith('PERMISSION') for x in results)}")

print("\n🏁 Audit selesai.")
