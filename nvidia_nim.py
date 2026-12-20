import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("NVIDIA_API_KEY")

if not API_KEY:
    raise SystemExit("❌ NVIDIA_API_KEY tidak ada di .env")

BASE_URL = "https://integrate.api.nvidia.com/v1"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}

# Model NVIDIA/NIM yang relevan untuk coding / agent
MODELS = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "meta/llama-3.1-8b-instruct",
    "nvidia/llama-3.3-nemotron-super-49b-v1",

    # model coding / reasoning baru
    "deepseek-ai/deepseek-v4-flash",
    "deepseek-ai/deepseek-v4-flash-0731",
    "moonshotai/kimi-k3",
]

print("=" * 80)
print("NVIDIA NIM FREE ENDPOINT AUDIT")
print("=" * 80)

results = []

for model in MODELS:

    payload = {
        "model": model,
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

    print(f"\n▶ {model}")

    start = time.perf_counter()

    try:
        r = requests.post(
            f"{BASE_URL}/chat/completions",
            headers=HEADERS,
            json=payload,
            timeout=30,
        )

        latency = (time.perf_counter() - start) * 1000

        if r.status_code == 200:
            data = r.json()

            message = data["choices"][0]["message"]

            content = (
                message.get("content")
                or message.get("reasoning_content")
                or ""
            )

            print(f"   🟢 AVAILABLE")
            print(f"   ⚡ {latency:.0f} ms")
            print(f"   💬 {content[:150]}")

            results.append({
                "model": model,
                "status": "AVAILABLE",
                "latency": latency,
            })

        elif r.status_code == 429:

            print(f"   🟡 RATE LIMIT")
            print(f"   ⚡ {latency:.0f} ms")
            print(f"   {r.text[:300]}")

            results.append({
                "model": model,
                "status": "RATE_LIMIT",
                "latency": latency,
            })

        else:

            print(f"   🔴 HTTP {r.status_code}")
            print(f"   {r.text[:500]}")

            results.append({
                "model": model,
                "status": f"HTTP_{r.status_code}",
                "latency": latency,
            })

    except requests.Timeout:

        print("   🔴 TIMEOUT")

        results.append({
            "model": model,
            "status": "TIMEOUT",
            "latency": 30000,
        })

    except requests.RequestException as e:

        print(f"   🔴 NETWORK ERROR: {e}")

        results.append({
            "model": model,
            "status": "NETWORK_ERROR",
            "latency": 0,
        })


print("\n")
print("=" * 80)
print("🏆 RANKING")
print("=" * 80)

available = [
    x for x in results
    if x["status"] == "AVAILABLE"
]

available.sort(key=lambda x: x["latency"])

for i, x in enumerate(available, 1):
    print(
        f"{i:2}. "
        f"{x['model']:<55} "
        f"{x['latency']:>7.0f} ms"
    )

print("\n" + "=" * 80)
print("📊 SUMMARY")
print("=" * 80)

print(f"🟢 Available    : {sum(x['status'] == 'AVAILABLE' for x in results)}")
print(f"🟡 Rate limit   : {sum(x['status'] == 'RATE_LIMIT' for x in results)}")
print(f"🔴 Error        : {sum(x['status'] not in ['AVAILABLE', 'RATE_LIMIT'] for x in results)}")
