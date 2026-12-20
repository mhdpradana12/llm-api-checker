import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENROUTER_API_KEY")

if not API_KEY:
    raise SystemExit("❌ OPENROUTER_API_KEY tidak ditemukan di .env")

BASE_URL = "https://openrouter.ai/api/v1"

MODELS_URL = f"{BASE_URL}/models"
CHAT_URL = f"{BASE_URL}/chat/completions"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}

PROMPT = "Reply with exactly: OK"


def get_models():
    try:
        response = requests.get(
            MODELS_URL,
            headers=HEADERS,
            timeout=30,
        )

        response.raise_for_status()

        return response.json().get("data", [])

    except requests.RequestException as e:
        raise SystemExit(
            f"❌ Gagal mengambil daftar model OpenRouter: {e}"
        )


def is_free(model):
    """
    Model dianggap free hanya jika:
    prompt = 0
    completion = 0
    """

    pricing = model.get("pricing", {})

    prompt = pricing.get("prompt")
    completion = pricing.get("completion")

    try:
        return (
            float(prompt or 1) == 0
            and float(completion or 1) == 0
        )
    except (ValueError, TypeError):
        return False


def supports_text_output(model):
    """
    Pastikan model menghasilkan text.
    """

    architecture = model.get("architecture", {})

    output_modalities = architecture.get(
        "output_modalities",
        []
    )

    # Kalau metadata tidak menyediakan modalities,
    # tetap izinkan karena beberapa model OpenRouter
    # tidak mengisi field ini secara konsisten.
    if not output_modalities:
        return True

    return "text" in output_modalities


def probe_model(model_id):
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

        # SUCCESS
        if response.status_code == 200:

            try:
                data = response.json()

                text = (
                    data
                    .get("choices", [{}])[0]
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

            except Exception as e:

                return {
                    "status": "AVAILABLE",
                    "code": 200,
                    "latency": latency,
                    "error": f"Response parsing error: {e}",
                    "response": "",
                }

        # RATE LIMIT
        if response.status_code == 429:

            return {
                "status": "RATE_LIMIT",
                "code": 429,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # AUTH
        if response.status_code == 401:

            return {
                "status": "AUTH_ERROR",
                "code": 401,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # NOT FOUND
        if response.status_code == 404:

            return {
                "status": "NOT_FOUND",
                "code": 404,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # BAD REQUEST
        if response.status_code == 400:

            return {
                "status": "BAD_REQUEST",
                "code": 400,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # SERVER ERROR
        if response.status_code >= 500:

            return {
                "status": "SERVER_ERROR",
                "code": response.status_code,
                "latency": latency,
                "error": get_error(response),
                "response": "",
            }

        # OTHER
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
    }

    return icons.get(status, "❔")


def main():

    print()
    print("=" * 110)
    print("🆓 OPENROUTER LIST AVAILABLE MODEL")
    print("=" * 110)
    print()

    models = get_models()

    # Filter FREE
    free_models = [
        model
        for model in models
        if is_free(model)
        and supports_text_output(model)
    ]

    # Urutkan berdasarkan context window
    free_models.sort(
        key=lambda m: m.get("context_length") or 0,
        reverse=True,
    )

    print(f"Total Model : {len(free_models)}")
    print()

    results = []

    for i, model in enumerate(free_models, 1):

        model_id = model.get("id", "?")
        name = model.get("name", model_id)
        context = model.get("context_length", 0)

        print(
            f"[{i:02d}/{len(free_models)}] "
            f"{model_id}"
        )

        print(
            f"      Name    : {name}"
        )

        print(
            f"      Context : "
            f"{context:,}"
            if isinstance(context, int)
            else
            f"      Context : {context}"
        )

        print(
            "      🔍 probing...",
            end="",
            flush=True,
        )

        result = probe_model(model_id)

        print(
            f"\r      {status_icon(result['status'])} "
            f"{result['status']:<16} "
            f"| HTTP {result['code']:<3} "
            f"| {result['latency']:.0f} ms"
        )

        if result["response"]:
            response_preview = result["response"]

            # Biar output terminal tidak jadi novel
            if len(response_preview) > 150:
                response_preview = response_preview[:150] + "..."

            print(
                f"      Response : "
                f"{response_preview}"
            )

        if result["error"]:
            print(
                f"      Error    : "
                f"{result['error'][:300]}"
            )

        print()

        results.append(
            (model, result)
        )

    # SUMMARY

    print("=" * 110)
    print("📊 SUMMARY")
    print("=" * 110)
    print()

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
        ]
    ]

    print(
        f"🟢 AVAILABLE    : "
        f"{len(available)}"
    )

    print(
        f"🟡 RATE LIMIT   : "
        f"{len(rate_limited)}"
    )

    print(
        f"🔴 ERROR        : "
        f"{len(errors)}"
    )

    print()

    # AVAILABLE

    if available:

        print("🟢 MODEL YANG BERHASIL DI-PROBE")
        print("-" * 110)

        available.sort(
            key=lambda x: x[1]["latency"]
        )

        for model, result in available:

            model_id = model.get("id", "?")

            print(
                f"{model_id:<55} "
                f"{result['latency']:>7.0f} ms"
            )

        print()

    # RATE LIMIT

    if rate_limited:

        print("🟡 MODEL RATE LIMITED")
        print("-" * 110)

        for model, result in rate_limited:

            print(
                model.get("id", "?")
            )

            print(
                f"  → {result['error'][:250]}"
            )

        print()

    # ERRORS

    if errors:

        print("🔴 ERRORS")
        print("-" * 110)

        for model, result in errors:

            print(
                f"{model.get('id', '?')} "
                f"[HTTP {result['code']}]"
            )

            print(
                f"  → {result['error'][:250]}"
            )

        print()

    print("=" * 110)
    print("Openrouter Checker Selesai.")
    print("=" * 110)


if __name__ == "__main__":
    main()
