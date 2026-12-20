# LLM API Model Checker

Kumpulan skrip Python untuk mengecek model apa saja yang benar-benar bisa dipakai di beberapa penyedia API LLM. Tiap skrip mengambil daftar model (atau memakai daftar yang sudah ditentukan), mengirim request kecil ke setiap model, lalu menampilkan status dan latency-nya.

Request uji yang dikirim sama di semua skrip:

- Prompt: `Reply with exactly: OK`
- `max_tokens`: 10
- `temperature`: 0
- Timeout: 30 detik

> **Catatan:** setiap model yang diprobe memakai satu request sungguhan ke API, jadi ikut menghabiskan kuota/rate limit akunmu.

## Daftar Skrip

| Skrip | Penyedia | API key (`.env`) | Cara kerja |
|---|---|---|---|
| `groq.py` | Groq | `GROQ_API_KEY` | Ambil daftar model dari `/models`, hanya yang aktif, urut context window terbesar. Model `whisper`, `orpheus`, `prompt-guard`, dan `safeguard` di-skip. |
| `huggingface.py` | Hugging Face Inference Providers | `HF_TOKEN` | Ambil katalog dari `router.huggingface.co`, filter family `qwen`, `gemma`, `llama`, `gpt-oss`, `muse`, `deepseek`, `glm`, `granite`. Hanya provider dengan harga input dan output `0` yang diprobe (format `model:provider`). |
| `openrouter.py` | OpenRouter | `OPENROUTER_API_KEY` | Ambil daftar model, filter yang harga prompt dan completion-nya `0` dan outputnya text, urut context length terbesar. |
| `gemini.py` | Google AI Studio (Gemini API) | `GEMINI_API_KEY` | Ambil model yang mendukung `generateContent`, hanya `gemini` dan `gemma`. Model embedding, aqa, tts, image, audio, live, robotics, dan computer-use di-skip. |
| `nvidia_nim.py` | NVIDIA NIM | `NVIDIA_API_KEY` | Tidak mengambil katalog. Memprobe daftar model yang ditulis manual di variabel `MODELS` di dalam skrip. |

## Status Hasil

`groq.py` dan `openrouter.py` membedakan status secara detail:

| Status | Arti |
|---|---|
| `AVAILABLE` | HTTP 200, model merespons |
| `RATE_LIMIT` | HTTP 429 |
| `AUTH_ERROR` | HTTP 401 |
| `NOT_FOUND` | HTTP 404 |
| `BAD_REQUEST` | HTTP 400 |
| `SERVER_ERROR` | HTTP 5xx |
| `TIMEOUT` | Tidak ada respons dalam 30 detik |
| `CONNECTION_ERROR` | Gagal koneksi |
| `SKIPPED` | Di-skip karena bukan chat model (hanya `groq.py`) |

`huggingface.py`, `gemini.py`, dan `nvidia_nim.py` memakai pengelompokan lebih sederhana: `AVAILABLE`, `RATE_LIMIT`, `TIMEOUT`, atau kode HTTP lainnya (misalnya `HTTP_404`). `gemini.py` juga membedakan `PERMISSION_401/403` dan `NOT_FOUND`.

Di akhir tiap skrip ada ringkasan jumlah model per status, dan ranking model `AVAILABLE` berdasarkan latency terendah.

## Instalasi

```bash
pip install requests python-dotenv
```

## Konfigurasi

Buat file `.env` di folder yang sama dengan skrip, isi key untuk penyedia yang mau dicek:

```env
GROQ_API_KEY=...
HF_TOKEN=...
OPENROUTER_API_KEY=...
GEMINI_API_KEY=...
NVIDIA_API_KEY=...
```

Kamu tidak perlu mengisi semuanya, cukup key milik skrip yang akan dijalankan. Kalau key tidak ditemukan, skrip langsung berhenti dengan pesan error. Pastikan `.env` masuk `.gitignore` supaya key tidak ikut ter-commit.

## Cara Pakai

Tiap skrip berdiri sendiri dan dijalankan tanpa argumen:

```bash
python groq.py
python huggingface.py
python openrouter.py
python gemini.py
python nvidia_nim.py
```

Hasilnya hanya dicetak ke terminal, tidak disimpan ke file.

## Kustomisasi

- **`nvidia_nim.py`**: ubah list `MODELS` untuk menambah atau mengurangi model yang dites.
- **`huggingface.py`**: ubah list `FAMILIES` untuk memilih family model.
- **`groq.py`**: ubah list `SKIP_PATTERNS` untuk menentukan model yang dilewati.
- **`gemini.py`**: ubah `TARGET_WORDS` dan `SKIP_WORDS`.
