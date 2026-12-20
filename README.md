# AURA

**A personal voice assistant for English, हिन्दी and తెలుగు.** Speak or type, revisit earlier questions, build an editable profile, search your own files and turn a time budget into a plan. AURA shows where each answer came from and asks before saving suggestions.

[Read the engineering guide](docs/Engineering-Guide.md) · [Start on Windows](#windows-quick-start) · [Connect a model](#open-ended-answers) · [Tests](#testing)

## Windows quick start

Install Python 3.11 or 3.12 with the Python launcher. Download and extract the repository, then double-click **start.bat**. The first run needs internet access for packages. Open [127.0.0.1:8000](http://127.0.0.1:8000), create a local account and keep the terminal open. Press Ctrl+C to stop.

Alternatively, run these commands in PowerShell. No activation script is required.

~~~powershell
git clone https://github.com/codeWithSV7/AURA.git
cd AURA
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn aura.main:app --host 127.0.0.1 --port 8000
~~~

On macOS or Linux use `python3 -m venv .venv`, then use `.venv/bin/python` in place of the Windows interpreter path.

## Two-minute demo

1. Enter **My goal is to learn Python**. Click the proposed memory. Open Memory and check the current value.
2. Start a new chat. Ask **నా లక్ష్యం ఏమిటి?** or **मेरा लक्ष्य क्या है?**. AURA retrieves the saved value. Values stay in the language in which you saved them.
3. Enter **Plan my next 45 minutes**. With one goal, AURA suggests 41 minutes of work and 4 minutes of review. Accept the task if useful.
4. Enter **Remind me in 10 minutes to stretch**. Check the time and accept. Leave AURA open for in-page reminders.
5. Attach a text PDF, TXT or Markdown document. Ask about a distinctive term and check its page reference. Detach it to return to general chat.

Tap the orb or microphone to dictate. Choose a speech language first. Auto uses Indian English for browser dictation and detects script for replies. Enable spoken replies with the speaker. Browser recognition may send audio to the browser vendor. Device support and installed voices vary. You can always type.

| Local command | Result |
| --- | --- |
| `/recent` or `What did we discuss?` | Last three user messages across chats |
| `/recall recursion` | Earlier questions matching the topic |
| `Remember Project: AURA` | Review a new fact or revision |
| `/memory` | Current saved facts |
| `/goal Finish chapter 2` | Review a new planner goal |
| `/task Study graphs` | Review a new task |
| `/tasks` | Open items |
| `/plan 90 minutes` | Allocate a time budget locally |
| `/brief` | Priorities plus a short plan |
| `/wiki Machine learning` | Explicit Wikipedia lookup if AURA_WIKI=1 |

## Open-ended answers

Local tools work without a paid key. Free-form conversation, summaries and more flexible code-switching require an instruction-following model. AURA supports an OpenAI-compatible chat completions endpoint. For a local example, install Ollama, run `ollama pull qwen2.5:7b` and ensure the model server is running. Choose a smaller model if necessary.

Copy `.env.example` to `.env` once. Set the existing keys in that file, restart AURA, then turn on **Settings → AI answers**.

~~~dotenv
AURA_BASE_URL=http://127.0.0.1:11434/v1
AURA_MODEL=qwen2.5:7b
AURA_API_KEY=
~~~

For hosted inference, use your provider's HTTPS base URL, exact model ID and server-side key. Enabling AI sends the current request and relevant context to that provider. For a selected file, only the question and file excerpts enter the model request. Check provider data practices, cost and language quality before sending private content.

## Optional components

| Capability | Setup |
| --- | --- |
| LangGraph | Install `requirements-graph.txt` and set `AURA_GRAPH=1`. The default Python pipeline runs the same three nodes. |
| Multilingual retrieval | Install `requirements-search.txt` and set `AURA_EMBEDDING` to a compatible local Sentence Transformers model or model ID. Weights may download on first use. |
| Server audio | Set `AURA_AUDIO_URL`, `AURA_AUDIO_KEY`, `AURA_STT_MODEL` and/or `AURA_TTS_MODEL`, plus an accepted `AURA_VOICE`. Enable Server audio in Settings. |
| Wikipedia | Set `AURA_WIKI=1`. Only explicit /wiki queries call this service. |
| Docker | Run `docker build -t aura .` then `docker run --rm -p 127.0.0.1:8000:8000 -v aura-data:/app/data aura`. Pass `--env-file .env` before the image name if needed. The default image includes core packages only. |

## How a turn works

~~~mermaid
flowchart TD
  A[Speech or text] --> B[Authenticated FastAPI request]
  B --> C[Recall profile, history and tasks]
  C --> D[Route intent]
  D --> E[Local tools]
  D --> F[Document or Wikipedia excerpts]
  D --> G[Optional language model]
  F --> G
  E --> H[Save conversation]
  F --> H
  G --> H
  H --> I[Display or read reply]
  I --> J{Accept a suggestion?}
  J -->|Yes| K[Validate and save fact or task]
  J -->|No| L[Leave profile and planner unchanged]
~~~

## Testing

Run from the repository root with your virtual environment's Python.

~~~sh
python -m unittest discover -s tests -v
python tests/smoke.py
node --test tests/voice.test.mjs
~~~

The Node tests require Node 22.12+ and simulate speech APIs. For the optional browser walkthrough, install Playwright and its Chromium binary, then run `python tests/smoke.py --browser`. The smoke script uses a temporary database and port.

## Boundaries

This is a local prototype. Use trusted files and a loopback address. SQLite stores chat and extracted content as readable text. Deleting a fact or file leaves any earlier chat copies in their own threads. Delete those separately. Notifications depend on the open page. AURA cannot send emails, submit applications, access your existing ChatGPT account, control a desktop or listen for a wake word. Model outputs can be wrong. Review all suggestions and citations.
