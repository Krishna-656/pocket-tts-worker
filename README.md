# pocket-tts-worker

Zero-leak, 100% free GitHub Actions worker for **Telugu TTS** using [`Thanushttk/pocket-tts-multilingual`](https://huggingface.co/Thanushttk/pocket-tts-multilingual) on `ubuntu-latest` CPU runners.

- **No plaintext in logs or inputs:** Scripts are Fernet-encrypted before dispatch and decrypted only in memory.
- **No public artifacts:** Voice references are fetched from a private vault repo and generated `.wav` files are uploaded directly to a private GitHub Release in that vault.
- **Plug & play multi-channel:** Add `voices/v3.wav`, `voices/v4.wav`, etc. to your private vault and pass `voice_id`—no worker code changes required.

## 1. Private Vault Setup

In your private vault repository (e.g. `<owner>/tts-vault`):

1. Add a 5–10 second, 24 kHz mono `.wav` voice sample for each channel:
   - `voices/v1.wav`
   - `voices/v2.wav`
2. Create a Fine-Grained Personal Access Token (`VAULT_PAT`) scoped **only** to your private vault repo with:
   - **Contents:** Read and write (needed to read `voices/*.wav` and upload to `tts-outputs` Release)
   - **Metadata:** Read-only

## 2. Worker Repository Secrets

In **Settings → Secrets and variables → Actions** of `pocket-tts-worker`, add:

| Secret | Value |
| --- | --- |
| `VAULT_REPO` | `owner/tts-vault` |
| `VAULT_PAT` | Fine-grained PAT for the private vault |
| `TTS_SECRET_KEY` | Fernet key (see below) |

Generate `TTS_SECRET_KEY`:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## 3. Encrypt & Test via `workflow_dispatch`

Encrypt your Telugu text locally:

```bash
python -c "import os; from cryptography.fernet import Fernet; print(Fernet(os.environ['TTS_SECRET_KEY'].encode()).encrypt('నమస్కారం, ఇది తెలుగు టెస్ట్.'.encode()).decode())"
```

Then run **Actions → Telugu TTS Worker → Run workflow** with:
- `job_id`: e.g. `test-001`
- `voice_id`: `v1`
- `text_enc`: the encrypted string from above

The output `test-001.wav` (24 kHz PCM) will appear in your private vault's **`tts-outputs`** Release.

## 4. Automated Trigger via `repository_dispatch`

```json
POST https://api.github.com/repos/<owner>/pocket-tts-worker/dispatches
{
  "event_type": "generate-tts",
  "client_payload": {
    "job_id": "20261219-001",
    "voice_id": "v1",
    "text_enc": "<fernet-encrypted-telugu-text>"
  }
}
```
