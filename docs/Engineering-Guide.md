# AURA engineering guide

A developer's walkthrough of the multilingual voice assistant. Follow a spoken request from the microphone to a saved plan, then change one module and test the result.

## 01. What you can build on

AURA stands for Adaptive Universal Reasoning Assistant. Its starting point is a practical question. If I tell an assistant about a goal today, can it use that information next week, even if I switch languages? In this version, the user can review a fact, revise it, ask for it in another chat and use it to plan a work session.

### Choose the right mode

| Capability | How the current implementation handles it |
| Local tools | Rules recognize a small set of commands. SQLite provides history, current facts, planner items and text passages. No chat API key is needed. |
| AI answers | A configured language model receives selected context. It can answer open questions, switch languages, draft a plan or propose a fact. |
| Browser voice | The browser recognizes speech and reads text with its available voices. You can edit a transcript or enable automatic sending. |
| Server audio | Configure compatible transcription or speech endpoints. The microphone recording and reply can go to a separate provider. |
| Optional search | A local encoder can compare meanings across languages. A separate /wiki command can look up Wikipedia articles. |

### What counts as memory

An earlier question is a conversation record. A fact is a label and value the user chose to save. An upcoming task is a separate planner record. This distinction matters when corrections or deletions occur. A past chat may contain an old goal even when the current profile has changed.

### Where to start reading

Begin with the Windows setup and demo. Then read the architecture and the example turn. Keep the file map open while exploring the source. The final chapters cover tests, troubleshooting, deployment and the limits of this version.

> AURA starts with an empty database. It does not import your ChatGPT conversations, GitHub history or personal information. Use an invented profile for your first demo.

## 02. Set up on Windows

Use Python 3.11 or 3.12. For the simplest setup, download the GitHub ZIP, extract it and double-click start.bat. The launcher creates a virtual environment if needed, checks the core packages and starts a local Uvicorn process. The first installation needs internet access.

### Reproducible PowerShell setup

~~~
git clone https://github.com/codeWithSV7/AURA.git
cd AURA
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn aura.main:app --port 8000
~~~

If you extracted a ZIP, open PowerShell in the folder containing requirements.txt and start with the third command. Replace -3.12 with -3.11 if appropriate. These commands use the environment's interpreter directly and require no PowerShell activation script.

### First sign-in

Open http://127.0.0.1:8000 in your browser. Create a local account with a unique username and a password of at least eight characters. Keep the terminal open. A new database appears under data. You can close the server with Ctrl+C and restart later using the last command.

| Term | What it means here |
| Virtual environment | A private set of Python packages for this project. Recreate it from requirements.txt if the environment breaks. |
| Uvicorn | The web server that listens for requests and hands them to the FastAPI app. |
| aura.main:app | Load the app variable from the main.py module inside the aura package. |
| Loopback | The address 127.0.0.1 points to this computer. Open the app on the machine that is running the server. |

> Keep the same host and port when testing. Browser storage is tied to the site address. A different address can make a saved preference appear to have disappeared.

## 03. Run a five-minute demo

Start with local tools. This makes it easy to tell whether a problem comes from your code, the microphone or an external provider. The examples use an invented goal and do not require a model.

| Action | What you should see |
| 1. Type “My goal is to learn Python”. | AURA offers a memory labeled Goal. Look in Memory before accepting it. The profile should still be empty. |
| 2. Choose Remember. | The Goal value appears in Memory. Open a new chat. Ask “What is my goal?” to see the saved value. |
| 3. Try a second language. | Ask the Telugu or Hindi question in the README. The lookup recognizes the same label. The stored English value stays unchanged. |
| 4. Enter /plan 45 minutes. | With one goal and no open tasks, AURA proposes 41 minutes of work and reserves 4 minutes for review. Save the work block. |
| 5. Enter /brief. | The briefing shows the saved goal, open item count, up to three priorities and a 30-minute suggestion. |
| 6. Enter /recall Python. | You see matching questions from previous chats. The search is scoped to your account. |
| 7. Upload a text file. | Put “The demo starts at 2 PM” in a TXT file. Use Library, Ask, then search for “demo”. Verify the excerpt and page number. |

### Verify that memory changes over time

In Memory, edit Goal and replace the value with “Prepare for a backend interview”. Open Earlier versions to see the previous value. Start another chat and use /memory. Only the new value should appear in the current profile.

### Confirm the boundary

Send a general question about recursion with AI answers switched off and no relevant documents. AURA explains its local capabilities. Connect a language model to obtain a free-form explanation. This is a useful control when demonstrating the project to an interviewer.

## 04. Architecture and data flow

AURA is a single FastAPI application. The browser handles the interface and device features. The server owns the authenticated session, data access, orchestration and external API requests. One process can run the core application on a laptop.

### A request from input to action

1. The browser turns speech into a draft or accepts typed text. It submits the request, thread ID, language, time zone and any chosen document.
2. The API checks the session and ownership. Pydantic validates the request and rejects unsupported fields.
3. The workflow gathers context, picks a route and builds a response. Local rules can finish the request without a model.
4. The server stores the two messages together and returns an answer with a route label, source references and optional proposals.
5. The browser displays or reads the answer. A click on a proposal makes a separate, validated write to the profile or planner.

### Why this structure fits a student laptop

SQLite keeps the data in one local database. Plain JavaScript avoids a build server. A language model can run in a separate process or on a provider. Optional semantic search uses the CPU and loads only when needed.

> The assistant has a fixed set of tools. The orchestration code controls which tool runs. A model cannot directly execute a terminal command, access a file path or submit an application.

## 05. Read the Python files

Start in aura/main.py and follow the imports. The package keeps HTTP handling separate from storage, language routing, retrieval and external services. That separation makes the individual components easier to test.

| Path inside aura/ | Responsibility and suggested reading order |
| __init__.py | Marks the directory as the AURA package. There is no startup work here. |
| main.py | create_app constructs the API. Read lifespan, user, owned and chat first. Then follow the routes for facts, tasks, files and audio. |
| config.py | Settings reads server configuration and checks provider URLs. public returns capability flags and host names while omitting API keys. |
| models.py | Declares accepted input shapes. Query describes a turn. Fact and Task validate direct writes and model proposals. Zoned validates time zones. |
| orchestrator.py | Turn carries the state. recall, route and respond implement the decision process. workflow selects the execution engine. |
| db.py | Opens SQLite connections, enables foreign keys, hashes passwords, checks credentials and saves fact revisions. |
| schema.sql | Defines eight tables, ownership links, indexes and the rule that allows only one active value per label per account. |
| planner.py | Converts a time budget to work blocks and computes the next local due time for recurring items. |
| knowledge.py | Extracts text, creates overlapping passages, splits text into search terms and ranks lexical matches. |
| semantic.py | Loads an optional local encoder and merges semantic and keyword search results. |
| providers.py | Encapsulates chat, audio and Wikipedia requests. Validates proposed actions and limits which fields are accepted. |

### An easy way to trace the code

Search the source for the string /brief. Notice how the route reads a profile, formats local due times and calls make_plan. Follow that function into planner.py. Then find test_budget_and_brief in the tests folder to see what the program promises.

## 06. Browser files and project setup

The client is served directly by FastAPI. Open the browser developer tools and inspect the Network tab while sending a message. Each action maps to a route described later in this guide.

| Path inside aura/static/ | Role in the application |
| index.html | Declares account forms, sidebar, message log, canvas, composer, panels, upload control and live status region. |
| app.js | Maintains the current thread, selected document and view. Calls the API, renders messages, handles approvals and checks due items. |
| voice.js | Controls dictation, recording, transcription, playback and cancellation. It returns a transcript to the caller. |
| orb.js | Animates a canvas using parametric curves. The animation reacts to listening state. It does not measure audio amplitude. |
| icons.js and mark.svg | Provide inline SVG interface icons and the AURA logo. No icon CDN is required. |
| style.css | Defines layout, dark theme, keyboard focus styles and the mobile sidebar. |

### Root files and test entry points

| File | Why it exists |
| README.md and docs/Engineering-Guide.md | Quick start, command reference and this developer walkthrough in Markdown. |
| start.bat and .env.example | Windows launcher and configuration template. Create your own local .env only when needed. |
| requirements.txt | Core server, validation, uploads, HTTP, PDF, environment and time zone packages. |
| requirements-graph.txt and requirements-search.txt | Optional LangGraph and Sentence Transformers installations. Each also includes core requirements. |
| Dockerfile and .dockerignore | Build a core Python container and exclude unrelated workstation files from its context. |
| .gitignore | Keeps databases, virtual environments, caches and private settings out of normal Git staging. |
| tests/ | test_aura.py checks components and API routes. smoke.py starts a real server. voice.test.mjs simulates browser speech. |

## 07. How orchestration works

Orchestration means deciding what runs, what data it receives and what happens next. AURA has one supervisor workflow with three named steps. Each step receives the same State dictionary containing a Turn object.

### Step 1   recall

The workflow chooses a language from the request or script. It reads up to 400 recent messages and prefers the latest 10 messages in the active thread. If there are none, it takes six recent messages across chats. It ranks other user messages for topical relevance and includes up to three related questions.

The context also includes local time, time zone, up to 40 current facts and up to 40 open planner items. This bounded context keeps each turn manageable. The complete chat remains available when you reopen its thread.

### Step 2   route

The router checks for a daily briefing, explicit Wikipedia lookup, chosen file, profile query, recent history, recall search, proposed fact, task, reminder or plan. A recognized tool can set an answer immediately. A general question instead collects relevant passages and proceeds to the response step.

### Step 3   respond

When there is a local answer, the node returns it. Otherwise, if the user enabled a configured model, it sends the selected context to providers.ask. On failure, AURA displays a warning and falls back to excerpts or local guidance. The final database write occurs in the chat route after the workflow returns.

~~~
run = workflow(cfg.graph)
turn = run({"turn": Turn(data, uid, db, cfg)})["turn"]
~~~

### Two execution engines

By default, a short Python loop calls the nodes in order. Set AURA_GRAPH=1 after installing requirements-graph.txt to compile a LangGraph StateGraph with START and END edges. Both engines use the same functions. Branch decisions occur inside route. This graph has no autonomous loop, agent swarm or persistent LangGraph checkpointer.

> To add a tool, first define the smallest valid input. Write a local handler and test it. Then add the intent to route and display any proposed change in the browser.

## 08. Follow one request through the code

Suppose the current profile contains Goal = Learn Python and there are no open tasks. The user asks for a 45-minute plan. This example isolates the difference between generating a suggestion and saving it.

### Request from the browser

~~~
POST /api/chat
X-Aura: 1
{"text": "/plan 45 minutes", "lang": "auto",
 "zone": "Asia/Kolkata", "use_model": false}
~~~

The browser also sends the session cookie. The server identifies the user from that cookie. A caller cannot provide a different user ID in the JSON object.

| Stage | Value to inspect |
| Input | Query contains text, language, zone and model preference. Missing thread and doc fields default to null. |
| Context | The active Goal value enters the profile. The open task list is empty. |
| Route | The /plan command calls make_plan. It checks the requested duration and falls back to the saved goal for the topic. |
| Calculation | Integer division gives 45 divided by 10 rounded down, or 4 review minutes. The remaining 41 minutes go to the one topic. |
| Response | The text includes a review step. The proposals list contains one work task. The response route is planner. |
| Persistence | The server writes a user message and an assistant message. The task table is still unchanged. |
| Approval | Clicking Add task sends a separate POST to /api/tasks. Task validates the fields before SQLite inserts the new row. |

### Debugging exercise

Change the duration to 90 minutes and add two open tasks. The review takes 9 minutes. The two blocks receive 41 and 40 minutes. This ensures the total stays at 90 even when the division has a remainder.

## 09. Voice and language selection

There are three independent choices. The speech recognizer needs an input language. The assistant chooses a reply language. The speech synthesizer needs a compatible voice. Setting one does not guarantee that the other two are available on the device.

### Browser path

The mic button calls listen in voice.js. It looks for SpeechRecognition or webkitSpeechRecognition. For browser dictation, Auto uses en-IN. Choose Hindi or Telugu first to use hi-IN or te-IN. Browser speech may require permission and an internet connection. A browser vendor may process audio.

The onresult callback copies the recognized text into the composer. When Send dictation immediately is enabled, the client submits it automatically. Suggested changes still require a click. The speaker control enables spoken replies. Individual answers also offer replay and stop controls.

### Server audio path

When enabled, MediaRecorder collects WebM, Ogg or MP4 audio and stops after at most 60 seconds. The API reads up to 8 MB and sends the clip to the configured transcription endpoint. In Auto, the request omits the language hint. The provider determines which languages it can recognize.

For speech synthesis, the client sends at most 3,000 characters to the server. It requests an MP3 using the configured voice. Starting another voice interaction cancels current playback. AURA does not persist the raw clip in its database.

| Input | How the automatic reply mode behaves |
| Telugu characters | The script detector picks Telugu even if English terms are present. |
| Devanagari characters | With no Telugu script present, the detector selects Hindi. |
| Latin characters | The default is English. Select the intended reply language for romanized Telugu or Hindi. |

> This is turn-based speech. It does not continuously listen for a wake word. Recognition quality, mixed-language accuracy and available speech voices depend on the device and provider.

## 10. Memory, revisions and storage

AURA stores data in eight SQLite tables. Each request opens a connection with foreign keys enabled. The schema enables write-ahead logging. Fact replacement and paired chat messages use transactions so related writes are committed together.

| Table | Main fields and relationships |
| users | One account ID, a unique username and a salted scrypt password hash. |
| sessions | The digest of a random cookie token, its owner and an expiry time. Sessions last seven days unless the user signs out. |
| threads | A conversation ID, owner, title from the opening request and last update time. |
| messages | A thread and owner, role, text, language, time, rating and a JSON trace. The trace records route, warnings, sources and proposals. |
| facts | Label, value, account, creation time and active flag. A partial unique index permits one active value per owner and label. |
| tasks | Title, kind, due time, time zone, repeat rule and completion state for a task, goal or reminder. |
| documents | Owner, file name and upload time. Deleting a document also deletes its passages. |
| passages | Extracted text segments with document IDs and page numbers. Ownership comes through the parent document. |

### Update a long-term fact

save_fact marks the existing label inactive, then inserts the new value. The current profile only selects active facts. Earlier versions remain visible until deleted. An old chat can still refer to a prior value. Model instructions give the active profile priority, but the model may make mistakes.

### What deletion covers

Deleting a current fact removes every revision of that label. Deleting one inactive revision removes only that row. A deleted thread takes its messages with it. Removing a document or a fact does not erase sentences already copied into chats or data processed by another provider.

> SQLite stores application content as readable text. Use a trusted computer, protect backups and avoid saving passwords, API keys or sensitive identifiers as memories.

## 11. Search and document answers

Retrieval tells AURA which evidence might be relevant. Generation turns that evidence into a response when a model is enabled. In local mode, the user can inspect the retrieved text directly.

### From upload to passage

AURA accepts UTF-8 text, Markdown and text PDFs up to 5 MB. pypdf extracts up to 80 pages. The extractor normalizes whitespace and limits extracted content to 350,000 characters. A scanned PDF with no extractable text needs OCR elsewhere before upload.

Each passage holds up to 820 characters. The next passage starts 700 characters later on the same page. The 120-character overlap helps preserve a sentence near a split. A page reference always points back to the source page. Plain text has one logical page.

### Keyword ranking

The tokenizer keeps Unicode letters, numbers and combining marks together. It removes short tokens and common English words. The ranking function rewards matched terms, weights rarer terms more heavily and discounts long passages. It returns up to three matches.

Choosing Ask in Library limits the search to one document. If there is no keyword match in a selected file, AURA supplies up to its first two passages. These are opening excerpts and may not answer the question. Always check the cited page.

### Optional multilingual ranking

With AURA_EMBEDDING set, semantic.py loads a Sentence Transformers encoder on the CPU. It takes the first 180 candidates in retrieval order, encodes the query and excerpts, and compares normalized vectors using a dot product. The implementation discards dense scores below 0.38.

For each hit in the top 12 per list, reciprocal rank fusion adds 1 divided by 60 plus the rank, with the sum in the denominator. A hit present in both lists gets both contributions. The score is a ranking aid, not a confidence probability.

> The model object is cached. Candidate vectors are recomputed on demand. For a large collection, precompute embeddings and benchmark a persistent vector index before changing the architecture.

## 12. Plans, reminders and feedback

The planner combines two sources. A profile goal supplies a fallback topic. A planner goal is a trackable item that can have a deadline and a completion state. The daily briefing reads both.

### Allocate a time budget

1. Parse a duration in minutes or hours. The default is 60 minutes. The local planner accepts 5 to 480 minutes.
2. Use open items in due-date order, then undated items. If there are none, look for Goal, Career, Focus or Project in the active profile.
3. Pick up to three topics depending on the time available. Keep about 10 percent for review, rounded down with a minimum of one minute.
4. Divide the remaining time equally. Extra minutes go to the earliest items. Offer each work block as a separate task proposal.

### Recurring reminders

The Planner form accepts a local date, time and daily or weekly repeat rule. The client converts the date to Unix seconds and supplies a time zone. Completing a recurring item advances it to the next future occurrence using local calendar arithmetic. A one-time item can instead be marked done and reopened.

The page checks its current list every 15 seconds. Due chips appear above the composer. Desktop notifications require permission and an open page. A browser may delay background timers. Refresh to see changes from another device. Closing AURA stops these checks.

### How the assistant uses feedback

The thumbs controls set a message score of 1, 0 or -1. Recent scores can travel with context when AI answers are enabled. The model can use that context when responding. No model weights are changed, and there is no background training process.

> A practical demo is to add a deadline for tomorrow, an undated reading goal and a recurring review. Ask for /brief and explain why dated tasks appear first.

## 13. Connect a language model

Start with a model server that implements the chat completions interface. For a local example, install Ollama, download a suitable instruction model and keep its service running. Hardware use, accuracy and language coverage depend on the chosen model.

~~~
ollama pull qwen2.5:7b
Copy-Item .env.example .env
~~~

Run the copy command only when creating the file. Edit the existing lines in .env. Set AURA_BASE_URL to http://127.0.0.1:11434/v1 and AURA_MODEL to qwen2.5:7b. A local server may need no API key. Restart AURA and turn on AI answers in Settings. Try “Explain the goal I saved and suggest two next steps.”

### What a model request contains

providers.ask sends a system instruction and a JSON context object. For a regular chat, context can contain local time, profile facts, open tasks, recent messages, feedback, related questions and file excerpts. A selected document narrows the request to the user's question, the selected-file flag and retrieved passages.

### How AURA handles model actions

The system instruction asks for a JSON answer and optional proposals. The parser checks up to six entries. Only memory and task objects matching the accepted Pydantic models become buttons. A model response alone never writes to the facts or tasks table.

~~~
{
  "answer": "Would you like to schedule a short review?",
  "proposals": [
    {"type": "task", "kind": "task", "title": "Review sorting"}
  ]
}
~~~

A plain text response becomes an answer without actions. A failed request or invalid JSON object triggers a warning and a local fallback. Model text is displayed as text. Treat quoted instructions from retrieved documents as untrusted and verify suggested actions before approving them.

## 14. Configuration and dependencies

The server reads environment variables through python-dotenv at startup. Restart after changing .env. The browser's Settings panel controls per-user preferences on that device. Server capability and user opt-in are separate checks.

| Setting | Purpose |
| AURA_DB | SQLite path. The default is data/aura.sqlite3. Use a writable location outside shared folders. |
| AURA_BASE_URL, AURA_MODEL | Chat provider base URL and exact model identifier. The adapter appends /chat/completions. |
| AURA_API_KEY | Optional bearer key for the chat endpoint. Keep it in .env on the server. |
| AURA_AUDIO_URL, AURA_AUDIO_KEY | Separate provider base and key for audio. The server appends /audio/transcriptions or /audio/speech. |
| AURA_STT_MODEL, AURA_TTS_MODEL, AURA_VOICE | Provider-specific recognition model, speech model and voice ID. Enable either direction separately. |
| AURA_GRAPH | Set to 1 after installing requirements-graph.txt to use LangGraph. Default is 0. |
| AURA_EMBEDDING | Local encoder path or model ID. Install requirements-search.txt first. Blank selects keyword search. |
| AURA_WIKI | Set to 1 to enable the explicit /wiki search. The topic goes to the Wikipedia site for the selected language. |
| AURA_SECURE | Set to 1 behind HTTPS for secure cookies. Leave at 0 for the default local HTTP demo. |

### How the packages fit together

FastAPI handles routes. Uvicorn serves them. Pydantic checks incoming data. python-multipart reads uploads. HTTPX makes provider calls. pypdf extracts text. tzdata provides time zone information on systems that lack it. Python includes SQLite, hashing, date arithmetic and the unit test runner.

> Optional encoder example: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2. The first use may download weights. Check Telugu, Hindi and code-switched examples yourself before making quality claims.

## 15. API reference

All application endpoints below start with /api. The browser sends the X-Aura header with value 1 on writes. Signed-in requests include an HTTP-only session cookie. The server derives ownership from it and checks the requested record before reading or updating it.

| Method and path | Request and result |
| POST /auth/join | Send name and password. Creates an account and issues a session cookie. |
| POST /auth/login | Checks the credentials and issues a new session. |
| POST /logout | Removes this session and clears the cookie. |
| GET /state | Returns name, public configuration, planner, fact history, file metadata and chat list. |
| GET /threads/{id} | Reads one conversation with decoded response traces and ratings. |
| POST /chat | Takes text plus optional thread, doc, lang, zone and use_model. Returns the thread ID, reply and trace fields. |
| POST /rate/{id} | Sets the score for an assistant message belonging to this account. |
| POST /facts | Accepts label and value. Creates a current fact or saves a revision. |
| POST /tasks | Takes title, kind, optional due time, repeat and zone. Returns a new item ID. |
| PATCH /tasks/{id} | Accepts a done flag. For a completed recurring item, returns its advanced date. |
| POST /documents | Multipart field file. Returns the document ID and indexed passage count. |
| POST /transcribe | Multipart audio field file and optional lang query parameter. Returns text. |
| POST /speech | Accepts text and returns MP3 bytes when server speech is configured. |
| DELETE /{group}/{id} | Removes an owned item from facts, documents, tasks or threads. |

### Interpret common responses

401 means sign-in is required or credentials were rejected. 403 indicates a request-origin or header problem. 404 means the record is unavailable to this account. 409 indicates a conflict or disabled audio capability. 413 and 422 indicate input problems. A 502 audio response means the provider call failed.

## 16. Verify the implementation

Use a terminal in the project root. Substitute the virtual environment's interpreter for python if it is not activated. The default tests use temporary data, generated fixtures and simulated provider responses.

~~~
python -m unittest discover -s tests -v
python tests/smoke.py
node --test tests/voice.test.mjs
~~~

| Check | What the evidence establishes |
| 18 Python tests | Exercise session handling, account boundaries, multilingual fact lookup, revisions, search, file handling, planning, recurring dates, feedback and mocked provider contracts. |
| Live server smoke test | Starts Uvicorn on a temporary loopback port. Creates a disposable user, stores a goal, retrieves it across languages, checks a plan and briefing, then verifies logout. |
| 3 Node tests | Simulate Telugu recognition, unsupported speech APIs and Hindi voice selection and stopping. Use Node 22.12 or newer. |
| Optional browser test | Drives account creation, a chat, a saved memory, planner, upload, mobile navigation and sign-out in Chromium. Run the commands below. |

~~~
python -m pip install playwright
python -m playwright install chromium
python tests/smoke.py --browser
~~~

### What still needs a device or provider

The Python suite, live HTTP check and Node speech simulations passed during preparation. The browser walkthrough was included but could not run in the build workspace. Verify the visual layout, microphone permissions and actual spoken responses on your machine.

Live model and speech endpoints, Wikipedia calls, downloaded embedding weights, LangGraph execution, Docker and the Windows launcher were not exercised in that environment. Provider mocks check request handling and failure behavior, not answer quality.

## 17. Troubleshooting and deployment

| Symptom | Check first |
| The launcher closes or py is missing | Install Python with the Windows launcher. Run py -0p to see installed versions. Use the explicit interpreter commands in the setup chapter. |
| Port 8000 is occupied | Start Uvicorn with --port 8010 and open http://127.0.0.1:8010 instead. |
| AURA responds with local guidance | Check Settings, server configuration, the exact model ID and provider availability. Restart after editing .env. |
| Telugu speech sounds incorrect | Select Telugu before dictating. Check the recognized draft and device voices. Try a provider that supports your target language. |
| No text found in a PDF | Confirm that you can select its text. Convert scans with OCR before uploading. Remove password protection only from files you are authorized to open. |
| Reminders do not appear | Check the local time zone, due time, open page and notification permission. Refresh after making changes on a second device. |
| Semantic search is slow | It recomputes vectors on CPU. Disable AURA_EMBEDDING for quick lexical search. A first model download may take time. |

### Optional Docker setup

~~~
docker build -t aura .
docker run --rm -p 127.0.0.1:8000:8000 -v aura-data:/app/data aura
~~~

The image installs core dependencies and runs as a non-root user. The named volume keeps the database after the container exits. For optional hosted services, insert --env-file .env before the final image name. Inside a container, 127.0.0.1 points to that container.

### Backups and hosting

Stop all server processes before copying the entire data folder. Protect the backup like the original. Restore into a separate directory first. For public hosting, address HTTPS, registration controls, rate limits, file-processing isolation, secrets management, monitoring and retention before exposing the application.

## 18. Explain AURA in an interview

### A concise project introduction

“I built a multilingual voice assistant with a FastAPI backend. A user can speak or type, save a personal goal and ask about it in another chat. My workflow retrieves context, routes the request and builds a response. Local tools handle profiles, files and planning. A language model can handle open-ended questions. The user reviews suggested actions before they change stored data.”

### Questions worth practicing

| Question | A technically accurate answer |
| Does it learn from every message? | It retains chat history, explicit facts and ratings. It can use them in later requests. No model retraining takes place. |
| Why use a separate facts table? | It lets the user see which value is current, revise it and remove earlier versions without making the whole conversation the source of truth. |
| Is this a multi-agent system? | It is one routed workflow with specialized tools. The optional LangGraph runner executes the same three nodes as the Python runner. |
| How do you measure retrieval? | Prepare questions with known source pages. Count how often a correct page appears in the top three. Compare keyword and hybrid modes on the same questions. |
| How do you measure voice quality? | Collect consented test utterances by language. Compare transcripts to references and measure turn time separately from response quality. |
| What can go wrong? | A script detector can misread romanized speech. A keyword match can miss a paraphrase. A model can make an unsupported claim. Inspect transcripts, cited pages and saved actions. |

### Future extensions

A useful next experiment is a benchmark of English, Telugu, Hindi and mixed-language questions with held-out answers. Other extensions include a background reminder worker, a persistent vector index, an explicit entity graph and scoped integrations such as calendar events. Wake-word listening, desktop control, email and job applications remain outside this release.

> Before a demo, use a fresh account and a short sample file. Show a memory correction, a follow-up in another language, a cited file passage and one approved action. These are observable outcomes you can explain from the source.
