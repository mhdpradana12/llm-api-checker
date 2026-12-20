import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")

if not API_KEY:
    raise SystemExit("❌ GROQ_API_KEY tidak ditemukan di .env")

BASE_URL = "https://api.groq.com/openai/v1"
MODELS_URL = f"{BASE_URL}/models"
CHAT_URL = f"{BASE_URL}/chat/completions"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}

# Model yang memang tidak perlu / tidak cocok dites sebagai chat model.
SKIP_PATTERNS = [
    "whisper",
    "orpheus",
    "prompt-guard",
    "safeguard",
]

PROMPT = "Reply with exactly: OK"


def get_models():
    """Ambil daftar model aktif dari Groq."""
    try:
        r = requests.get(
            MODELS_URL,
            headers=HEADERS,
            timeout=30,
        )
        r.raise_for_status()
        return r.json().get("data", [])

    except requests.RequestException as e:
        raise SystemExit(f"❌ Gagal mengambil daftar model: {e}")


def should_skip(model_id):
    """Cek apakah model bukan target chat-generation."""
    model_lower = model_id.lower()
    return any(pattern in model_lower for pattern in SKIP_PATTERNS)


def probe_model(model_id):
    """Kirim request kecil ke model dan ukur latency."""
    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "user",
                "content": PROMPT,
            }
        ],
        "max_tokens": 10,
        "temperature": 0,
    }

    start = time.perf_counter()

    try:
        response = requests.post(
            CHAT_URL,
            headers=HEADERS,
            json=payload,
            timeout=30,
        )

        latency = (time.perf_counter() - start) * 1000

        # Berhasil
        if response.status_code == 200:
            try:
                data = response.json()
                text = (
                    data.get("choices", [{}])[0]
                    .get("message", {})
                    .get("content", "")
                )

                return {
                    "status": "AVAILABLE",
                    "code": 200,
                    "latency": latency,
                    "error": "",
                    "response": text.strip(),
                }

            except Exception:
                return {
                    "status": "AVAILABLE",
                    "code": 200,
                    "latency": latency,
                    "error": "Response berhasil tetapi format tidak terbaca",
                    "response": "",
                }

        # Rate limit
        if response.status_code == 429:
            return {
                "status": "RATE_LIMIT",
                "code": 429,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # Authentication
        if response.status_code == 401:
            return {
                "status": "AUTH_ERROR",
                "code": 401,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # Not found
        if response.status_code == 404:
            return {
                "status": "NOT_FOUND",
                "code": 404,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # Bad request
        if response.status_code == 400:
            return {
                "status": "BAD_REQUEST",
                "code": 400,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # Server error
        if response.status_code >= 500:
            return {
                "status": "SERVER_ERROR",
                "code": response.status_code,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # Error lainnya
        return {
            "status": "ERROR",
            "code": response.status_code,
            "latency": latency,
            "error": get_error(response),
            "response": "",
        }

    except requests.Timeout:
        latency = (time.perf_counter() - start) * 1000

        return {
            "status": "TIMEOUT",
            "code": "-",
            "latency": latency,
            "error": "Request timeout (>30 detik)",
            "response": "",
        }

    except requests.RequestException as e:
        latency = (time.perf_counter() - start) * 1000

        return {
            "status": "CONNECTION_ERROR",
            "code": "-",
            "latency": latency,
            "error": str(e),
            "response": "",
        }


def get_error(response):
    """Ambil pesan error dari response Groq."""
    try:
        data = response.json()

        if isinstance(data, dict):
            error = data.get("error")

            if isinstance(error, dict):
                return (
                    error.get("message")
                    or error.get("code")
                    or str(error)
                )

            if error:
                return str(error)

        return response.text[:300]

    except Exception:
        return response.text[:300]


def main():
    print()
    print("=" * 110)
    print("⚡ GROQ API MODEL CHECKER")
    print("=" * 110)
    print()

    models = get_models()

    active_models = [
        model
        for model in models
        if model.get("active", True)
    ]

    active_models.sort(
        key=lambda m: m.get("context_window") or 0,
        reverse=True,
    )

    print(f"Total model aktif : {len(active_models)}")
    print()

    results = []

    for i, model in enumerate(active_models, 1):
        model_id = model.get("id", "?")

        print(f"[{i:02d}/{len(active_models)}] {model_id}")

        # Model non-chat
        if should_skip(model_id):
            result = {
                "status": "SKIPPED",
                "code": "-",
                "latency": 0,
                "error": "Bukan target chat-generation",
                "response": "",
            }

            print("      ⏭️ SKIPPED | bukan chat model")
            print()

            results.append((model_id, result))
            continue

        print("      🔍 probing...", end="", flush=True)

        result = probe_model(model_id)

        print(
            f"\r      {status_icon(result['status'])} "
            f"{result['status']:<16} "
            f"| HTTP {result['code']:<3} "
            f"| {result['latency']:.0f} ms"
        )

        if result["response"]:
            print(f"      Response : {result['response'][:100]}")

        if result["error"]:
            print(f"      Error    : {result['error'][:300]}")

        print()

        results.append((model_id, result))

    # Summary
    print("=" * 110)
    print("📊 SUMMARY")
    print("=" * 110)

    available = [
        (m, r)
        for m, r in results
        if r["status"] == "AVAILABLE"
    ]

    rate_limited = [
        (m, r)
        for m, r in results
        if r["status"] == "RATE_LIMIT"
    ]

    errors = [
        (m, r)
        for m, r in results
        if r["status"] not in [
            "AVAILABLE",
            "RATE_LIMIT",
            "SKIPPED",
        ]
    ]

    skipped = [
        (m, r)
        for m, r in results
        if r["status"] == "SKIPPED"
    ]

    print()
    print(f"🟢 AVAILABLE    : {len(available)}")
    print(f"🟡 RATE LIMIT   : {len(rate_limited)}")
    print(f"🔴 ERROR        : {len(errors)}")
    print(f"⏭️  SKIPPED      : {len(skipped)}")
    print()

    if available:
        print("🟢 MODEL YANG BERHASIL DI-PROBE")
        print("-" * 110)

        available.sort(key=lambda x: x[1]["latency"])

        for model_id, result in available:
            print(
                f"{model_id:<50} "
                f"{result['latency']:>7.0f} ms"
            )

        print()

    if rate_limited:
        print("🟡 RATE LIMITED")
        print("-" * 110)

        for model_id, result in rate_limited:
            print(f"{model_id}")
            print(f"  → {result['error'][:200]}")

        print()

    if errors:
        print("🔴 ERRORS")
        print("-" * 110)

        for model_id, result in errors:
            print(
                f"{model_id} "
                f"[HTTP {result['code']}]"
            )
            print(f"  → {result['error'][:200]}")

        print()

    print("=" * 110)
    print("Verifikasi selesai.")
    print("=" * 110)


def status_icon(status):
    icons = {
        "AVAILABLE": "🟢",
        "RATE_LIMIT": "🟡",
        "AUTH_ERROR": "🔴",
        "NOT_FOUND": "🔴",
        "BAD_REQUEST": "🟠",
        "SERVER_ERROR": "🔴",
        "TIMEOUT": "⏱️",
        "CONNECTION_ERROR": "🔴",
        "ERROR": "🔴",
        "SKIPPED": "⏭️",
    }

    return icons.get(status, "❔")


if __name__ == "__main__":
    main()
