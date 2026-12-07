# MediCare AI: Multilingual AI Medical Chatbot

A complete Django web application that answers health questions with **Google Gemini**, in English, Hindi,
Spanish, French, Arabic and 15 more languages (automatic detection or manual choice).

> **Medical disclaimer:** MediCare AI shares general health information only. It is not a doctor and cannot
> diagnose or treat. In an emergency call your local emergency number (India 112, US/Canada 911, UK 999).

## Features

| Area | What you get |
|---|---|
| Accounts | Register, log in (username **or** email), log out, forgot/reset password by email, profile editing, change password |
| AI chat | Gemini via the official `google-genai` SDK, conversation context, medical system prompt, safety handling, retry on transient errors |
| Languages | 20 languages; script-aware + `langdetect` auto-detection; per-conversation manual override; RTL text support (`dir="auto"`) |
| Chat management | New chat, history sidebar and search, rename, delete, timestamps, copy response, export (.txt / .md / .json) |
| Dashboard | Stats, recent conversations, default-language selector, suggested questions |
| UI | Bootstrap 5.3 (vendored, works offline), healthcare theme, animations, responsive, dark mode (saved per user) |
| Safety | Emergency keyword detection (EN/HI/ES/FR/AR) shows urgent guidance first, even if Gemini is down; self-harm handling; disclaimers on every page |
| Feedback | Thumbs up/down with optional comment on every answer |
| Security | CSRF everywhere (incl. JSON API), user-scoped queries (404 for other users' chats), UUID chat ids, per-user rate limit, XSS-safe markdown renderer, secrets from environment, secure-cookie settings |

## Project structure

```
medical_chatbot_project/
├── manage.py
├── requirements.txt
├── .env.example
├── config/                  # settings, urls, wsgi/asgi
├── apps/
│   ├── accounts/            # Profile model, auth views/forms, email-or-username backend
│   ├── conversations/       # Conversation, Message, Feedback models; history + export
│   ├── chatbot/             # Gemini client, language detection, emergency rules, prompts, chat flow
│   │   └── services/
│   ├── core/                # Home, dashboard, disclaimer, emergency pages, language list
│   └── api/                 # JSON API used by the chat UI
├── templates/
└── static/                  # css/, js/, vendor/ (Bootstrap 5.3.3 + Icons 1.11.3)
```

## Quick start

Requires Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
# edit .env: set GEMINI_API_KEY (https://aistudio.google.com/app/apikey) and a SECRET_KEY

python manage.py migrate
python manage.py createsuperuser     # optional, for /admin/
python manage.py runserver
```

Open <http://127.0.0.1:8000>, create an account and start chatting.
Password-reset emails print to the terminal by default; configure `EMAIL_*` in `.env` for real SMTP.

Generate a secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"
```

## Configuration (`.env`)

| Variable | Default | Notes |
|---|---|---|
| `SECRET_KEY` | none | Required. Must not start with `django-insecure` when `DEBUG=False` |
| `DEBUG` | `False` | Use `True` for local development |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma separated |
| `GEMINI_API_KEY` | empty | Without it the chat returns a friendly "not configured" error |
| `GEMINI_MODEL` | `gemini-2.5-pro` | Any Gemini model your key can access, e.g. `gemini-2.5-flash` for higher free-tier limits |
| `GEMINI_TEMPERATURE`, `GEMINI_MAX_OUTPUT_TOKENS`, `GEMINI_TIMEOUT_SECONDS` | 0.4 / 2048 / 60 | |
| `CHAT_HISTORY_LIMIT` | 12 | Past messages sent to Gemini as context |
| `MAX_MESSAGE_LENGTH` | 2000 | Characters per user message |
| `CHAT_RATE_LIMIT` / `CHAT_RATE_WINDOW_SECONDS` | 20 / 60 | Messages per user per window |
| `DB_ENGINE` | `sqlite` | `sqlite` or `postgresql` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | | PostgreSQL settings |
| `EMAIL_*`, `DEFAULT_FROM_EMAIL` | console backend | SMTP for password reset |
| `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS` | off | Turn on behind HTTPS |

### Using PostgreSQL

```bash
createdb medical_chatbot
# .env
DB_ENGINE=postgresql
DB_NAME=medical_chatbot
DB_USER=postgres
DB_PASSWORD=yourpassword
DB_HOST=localhost
python manage.py migrate
```

The code uses only portable ORM features. The test suite was run on SQLite; run `python manage.py test`
with `DB_ENGINE=postgresql` against your own server to confirm in your environment.

## Running the tests

```bash
python manage.py test
```

91 tests cover registration/login/logout/password reset/profile, user isolation, the JSON API, chat flow with a
mocked Gemini (history, language detection and override, emergency handling, rate limiting, rollback on failure),
the Gemini wrapper (request building, error translation, retries), exports, and language/emergency detection.
Tests never call the real Gemini API.

## JSON API (session + CSRF authenticated, prefix `/api/v1/`)

| Method | Path | Purpose |
|---|---|---|
| GET | `health/`, `languages/` | Public |
| POST | `chat/` | `{message, conversation_id?, language?}`, creates a chat when no id is given |
| GET/POST | `conversations/` | List (`?q=`) / create |
| GET/PATCH/DELETE | `conversations/<uuid>/` | Messages / rename or set language / delete |
| POST | `messages/<id>/feedback/` | `{rating: 1 \| -1 \| 0, comment?}` |
| POST | `detect-language/` | `{text}` |
| GET | `suggestions/?lang=hi`, `emergency/?lang=es` | |
| GET/PATCH | `preferences/` | Theme and preferred language |

Exports: `/history/<uuid>/export/?format=txt|md|json`.

## Production notes

```bash
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

Static files are served by WhiteNoise. Set `DEBUG=False`, a real `SECRET_KEY`, `ALLOWED_HOSTS`,
`CSRF_TRUSTED_ORIGINS`, the `SECURE_*`/cookie options, and `USE_X_FORWARDED_PROTO=True` behind a TLS proxy.
The rate limiter uses Django's cache (local memory by default); use Redis or Memcached when running several
workers. Messages are sent to Google's Gemini API, so review Google's data terms and your privacy obligations
before handling real patient data.

## Known limitations

* The interface text itself is English; only chat replies and suggestions are multilingual.
* Emergency detection is keyword-based (5 languages). The AI is also instructed to flag emergencies in all languages.
* AI answers can be wrong; the app is an information aid, not a clinical tool.
