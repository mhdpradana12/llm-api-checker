import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

HF_TOKEN = os.getenv("HF_TOKEN")

if not HF_TOKEN:
    raise SystemExit("❌ HF_TOKEN tidak ditemukan di .env")

BASE_URL = "https://router.huggingface.co/v1"

HEADERS = {
    "Authorization": f"Bearer {HF_TOKEN}",
    "Content-Type": "application/json",
}

# ============================================================
# TARGET MODEL FAMILIES
# ============================================================

FAMILIES = [
    "qwen",
    "gemma",
    "llama",
    "gpt-oss",
    "muse",
    "deepseek",
    "glm",
    "granite",
]

# ============================================================
# GET MODEL CATALOG
# ============================================================

print("=" * 90)
print("🤗 HUGGING FACE INFERENCE PROVIDERS AUDIT")
print("=" * 90)

print("\n📦 Mengambil katalog model...\n")

try:
    r = requests.get(
        f"{BASE_URL}/models",
        headers=HEADERS,
        timeout=30,
    )

except requests.RequestException as e:
    raise SystemExit(f"❌ Network error: {e}")

if r.status_code != 200:
    print(f"HTTP {r.status_code}")
    print(r.text[:2000])
    raise SystemExit("❌ Gagal mengambil katalog HF")

data = r.json()
models = data.get("data", [])

print(f"📊 Total model dari router: {len(models)}")


# ============================================================
# FILTER TARGET FAMILIES
# ============================================================

candidates = []

for model in models:

    model_id = model.get("id", "")
    model_lower = model_id.lower()

    family = None

    for f in FAMILIES:
        if f in model_lower:
            family = f.upper()
            break

    if not family:
        continue

    providers = model.get("providers", [])

    if not providers:
        continue

    candidates.append({
        "id": model_id,
        "family": family,
        "providers": providers,
    })


# ============================================================
# SORT
# ============================================================

candidates.sort(
    key=lambda x: (
        FAMILIES.index(x["family"].lower()),
        x["id"].lower(),
    )
)


# ============================================================
# DISPLAY CATALOG
# ============================================================

print("\n")
print("=" * 90)
print("📚 MODEL TARGET + PROVIDER")
print("=" * 90)

for item in candidates:

    print(f"\n🧠 {item['id']}")
    print(f"   FAMILY: {item['family']}")

    for p in item["providers"]:

        provider = p.get("provider", "?")
        status = p.get("status", "?")

        pricing = p.get("pricing", {})

        input_price = pricing.get("input")
        output_price = pricing.get("output")

        context = p.get("context_length")
        latency = p.get("first_token_latency_ms")
        throughput = p.get("throughput")

        print(
            f"   └─ {provider:<18} "
            f"status={status:<8} "
            f"in=${input_price} "
            f"out=${output_price} "
            f"context={context}"
        )

        if latency:
            print(
                f"      ⚡ first_token={latency:.0f}ms",
                end=""
            )

        if throughput:
            print(
                f" | throughput={throughput:.1f} tok/s",
                end=""
            )

        print()


# ============================================================
# FIND PROVIDERS WITH ZERO PRICING
# ============================================================

free_candidates = []

for item in candidates:

    for p in item["providers"]:

        pricing = p.get("pricing", {})

        input_price = pricing.get("input")
        output_price = pricing.get("output")

        # HF provider metadata biasanya berupa angka USD/token.
        if input_price == 0 and output_price == 0:

            free_candidates.append({
                "model": item["id"],
                "family": item["family"],
                "provider": p.get("provider"),
                "context": p.get("context_length"),
                "latency": p.get("first_token_latency_ms"),
                "throughput": p.get("throughput"),
            })


# ============================================================
# FREE CANDIDATES
# ============================================================

print("\n")
print("=" * 90)
print("🟢 PROVIDER DENGAN PRICING $0")
print("=" * 90)

if not free_candidates:

    print("Tidak ditemukan provider dengan input=0 dan output=0.")

else:

    free_candidates.sort(
        key=lambda x: (
            x["latency"]
            if x["latency"] is not None
            else 999999
        )
    )

    for i, x in enumerate(free_candidates, 1):

        latency = (
            f"{x['latency']:.0f} ms"
            if x["latency"] is not None
            else "N/A"
        )

        throughput = (
            f"{x['throughput']:.1f} tok/s"
            if x["throughput"] is not None
            else "N/A"
        )

        print(
            f"{i:2}. "
            f"{x['model']:<50} "
            f"{x['provider']:<15} "
            f"{latency:>10} "
            f"{throughput:>12}"
        )


# ============================================================
# OPTIONAL REAL PROBE
# ============================================================

print("\n")
print("=" * 90)
print("🧪 REAL PROBE")
print("=" * 90)

print(
    """
Probe hanya dilakukan untuk provider yang tercatat
input=0 + output=0.

Tujuannya memastikan metadata bukan sekadar katalog.
"""
)

probe_results = []

for x in free_candidates:

    model = x["model"]
    provider = x["provider"]

    # provider-specific routing
    routed_model = f"{model}:{provider}"

    payload = {
        "model": routed_model,
        "messages": [
            {
                "role": "user",
                "content": "Reply with exactly: OK"
            }
        ],
        "max_tokens": 10,
        "temperature": 0,
        "stream": False,
    }

    print(f"\n▶ {routed_model}")

    start = time.perf_counter()

    try:

        response = requests.post(
            f"{BASE_URL}/chat/completions",
            headers=HEADERS,
            json=payload,
            timeout=30,
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        if response.status_code == 200:

            try:
                body = response.json()

                content = (
                    body
                    .get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )

            except Exception:

                content = response.text[:200]

            print(
                f"   🟢 AVAILABLE "
                f"{elapsed:.0f} ms"
            )

            print(
                f"   💬 {content[:150]}"
            )

            probe_results.append({
                "model": model,
                "provider": provider,
                "status": "AVAILABLE",
                "latency": elapsed,
            })

        elif response.status_code == 429:

            print(
                f"   🟡 RATE LIMIT "
                f"{elapsed:.0f} ms"
            )

            print(response.text[:300])

            probe_results.append({
                "model": model,
                "provider": provider,
                "status": "RATE_LIMIT",
                "latency": elapsed,
            })

        else:

            print(
                f"   🔴 HTTP "
                f"{response.status_code}"
            )

            print(response.text[:500])

            probe_results.append({
                "model": model,
                "provider": provider,
                "status": f"HTTP_{response.status_code}",
                "latency": elapsed,
            })

    except requests.Timeout:

        print("   🔴 TIMEOUT")

        probe_results.append({
            "model": model,
            "provider": provider,
            "status": "TIMEOUT",
            "latency": 30000,
        })

    except requests.RequestException as e:

        print(f"   🔴 NETWORK ERROR: {e}")


# ============================================================
# FINAL RANKING
# ============================================================

print("\n")
print("=" * 90)
print("🏆 FINAL HF FREE RANKING")
print("=" * 90)

available = [
    x for x in probe_results
    if x["status"] == "AVAILABLE"
]

available.sort(
    key=lambda x: x["latency"]
)

if not available:

    print("Tidak ada free provider yang berhasil diprobe.")

else:

    for i, x in enumerate(available, 1):

        print(
            f"{i:2}. "
            f"{x['model']:<50} "
            f"{x['provider']:<15} "
            f"{x['latency']:>7.0f} ms"
        )


print("\n")
print("=" * 90)
print("📊 SUMMARY")
print("=" * 90)

print(f"Target models       : {len(candidates)}")
print(f"Free providers      : {len(free_candidates)}")
print(f"🟢 Available         : {len(available)}")
print(
    f"🟡 Rate limited      : "
    f"{sum(x['status'] == 'RATE_LIMIT' for x in probe_results)}"
)
print(
    f"🔴 Other errors      : "
    f"{sum(x['status'] not in ['AVAILABLE', 'RATE_LIMIT'] for x in probe_results)}"
)

print("\n🏁 Audit selesai.")
