# Wolf-Pak Intake Agent

A working demo of an **AI Automation Sprint**: one fixed-scope build that takes a single messy inbox and turns it into a reviewed queue.

Wolf-Pak Innovations LLC (Michigan) built this for prospect conversations. The sample tenant is **Lakeshore Comfort HVAC** in Grand Rapids. Thirty-three realistic messages — customer emails, website forms, and supplier invoices — are already loaded. An agent classifies each one, pulls out the fields a coordinator would copy into a system, routes it, and drafts the next step. **Nothing is sent until a person approves it.**

It runs with no API key. Set a provider when you want a live model in the same pipeline.

![Dashboard with the hours-saved panel](docs/screenshots/dashboard.png)

![Review queue for the Ada no-heat email](docs/screenshots/review-queue.png)

## What a prospect sees

1. A dashboard with items processed, the mix of work, agent handling time, and an editable **hours saved / labor cost avoided** panel.
2. An inbox. Run the agent on a no-heat emergency and watch ingest → classify → extract → route → draft.
3. A review queue. Edit the draft, approve it, and see a simulated send. Reject is one click, and that sends nothing either.
4. An audit log of every model-or-rules decision and every human decision, with the reason written down.

Hours saved are a planning estimate: assumed minutes a person would spend on each category, minus a short review of the draft. The default rate is $75/hour. Change it live to the prospect's loaded cost. Say that out loud — buyers trust a number they can edit.

## Architecture

```mermaid
flowchart LR
  subgraph sources [Sample inbox]
    Email[Customer email]
    Form[Web form]
    PDF[Invoice PDF or text]
  end

  sources --> API[FastAPI]
  API --> DB[(SQLite)]
  API --> Graph[LangGraph]

  subgraph Graph [Pipeline]
    direction TB
    Ingest --> Classify --> Extract --> Route --> Draft
  end

  Classify --> Provider{LLM provider}
  Provider --> OpenAI
  Provider --> Azure[Azure OpenAI]
  Provider --> Anthropic
  Provider --> Ollama
  Provider --> Rules[Deterministic rules]

  Draft --> Queue[Review queue]
  Queue --> Human[Approve, edit, or reject]
  Human --> Log[Simulated send + audit log]
  DB --> ROI[ROI dashboard]
```

Routing is a fixed business rule (`new lead → Sales`, `support → Service desk`, `invoice → Billing`, `scheduling → Scheduling`, `spam → Quarantine`). A model can suggest a category and a draft. It cannot move a bill or a gas-odor call onto a different queue, and a gas-odor or carbon-monoxide message always leads with “leave and call 911.” Spam never gets a customer reply.

If the configured model errors, times out, or returns a category the queue map does not know, that item falls back to the rules and the audit line says so. The demo does not break in front of a room.

## How to run

Requirements for the local path: Python 3.11+ and Node 20+. Docker is the other path, and it does not need either installed on the host.

```bash
make demo
```

That creates a virtualenv, installs Python and npm dependencies if they are missing, and starts both processes.

- App: http://127.0.0.1:5173
- API docs: http://127.0.0.1:8000/docs

No `.env` file is required. The agent is the on-device rules engine until you point it at a model.

Docker:

```bash
docker compose up --build
```

- App: http://localhost:8080
- API: http://localhost:8000/docs

The SQLite file lives in a Docker volume. `Reset sample inbox` in the sidebar rebuilds the 33 messages and keeps the hourly rate you typed.

Tests:

```bash
make test
```

## How to plug in a real LLM

Copy `.env.example` to `.env` in the repo root. The API reads it on startup. `make demo` also honors variables you exported in the shell. If the provider is misconfigured (unknown name, or a cloud key is blank), the app stays on the rules engine and `GET /api/health` explains why. A key is never returned by the API.

OpenAI:

```bash
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini
# OPENAI_BASE_URL=https://api.openai.com/v1
```

Azure OpenAI:

```bash
LLM_PROVIDER=azure
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_ENDPOINT=https://YOUR_RESOURCE.openai.azure.com
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini
AZURE_OPENAI_API_VERSION=2024-08-01-preview
```

Anthropic:

```bash
LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=...
ANTHROPIC_MODEL=claude-3-5-haiku-latest
```

Ollama on the same machine:

```bash
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
```

From Docker, the compose file points Ollama at `http://host.docker.internal:11434` so the container can reach a model on the host.

The model is asked once per message for a JSON object (category, urgency, fields, draft, reasons). Temperature is 0. The graph still runs all five steps and writes an audit event for each.

## How to adapt it to a client's workflow

The sprint is “one workflow,” not a platform. For a real shop, change four places and leave the approval gate where it is.

| Client system | Where it plugs in |
| --- | --- |
| Outlook or Gmail | A poller or webhook inserts rows shaped like the samples in `backend/app/seed.py` (`source`, `subject`, `body`, sender, received time). Microsoft Graph or the Gmail API stays outside the graph. |
| Web form | POST the same shape into a new route that creates an `Item` and, if you want, calls `process_item`. |
| QuickBooks or the client's books | Do this in `backend/app/delivery.py`, and only after `review_item` records an approval. A vendor bill can become a bill to pay. A customer “did my payment post?” stays a drafted email. |
| Their categories and queues | Edit the signal list and `QUEUE_BY_CATEGORY` in `backend/app/agent/rules.py`, and the instructions in `backend/app/agent/prompts.py`. Routing stays code, so a model cannot invent a queue. |
| Their voice | The draft templates in `rules.py` are Lakeshore's. Replace the sign-off, the phone number, and the promises. Do not let the draft quote a price. |

`deliver_approved_reply` is the only send hook, and today it returns a receipt string. Swap the body of that function for Graph, Gmail, or the help desk. Keep the call behind the approve button.

Safety policies that should survive a model swap live in the graph, not in the prompt: quarantine never sends, and gas / CO language is prepended if the draft forgot it.

The ROI assumptions (minutes per category, seconds to approve, hourly rate) are stored in SQLite and edited in the dashboard. Set them with the client during kickoff so the number on the screen is theirs.

## Demo script

Three minutes, in this order. The app opens on the dashboard with most of the inbox already processed, so the ROI panel is not empty. Eight messages are still unread.

1. Leave the browser on **Dashboard**. Point at **hours saved** and **labor cost avoided**. Click the **Loaded hourly rate** field, change `75` to their number (try `95`), and click away. The dollar figure updates. If they say “a lead takes me 20 minutes,” change the **Lead** assumption and click away.
2. Click **Inbox**. Select **No heat in Ada — house is 58 and dropping** (it is tagged **Walkthrough**). Click **Process with agent**. Five steps run, then the reason for each step is on the page.
3. Click **Open in review queue**. Show the extracted name, phone, and address, the **Critical** urgency, and the drafted reply. Change one sentence. Optionally type a note such as “Called Derek first.” Click **Approve edited reply**. Read the toast: it names the recipient and says the send was simulated.
4. Click **Audit log**. The box is already filtered to `LC-3124`. Open the classify line and the human review line.
5. Close with one sentence: this is one workflow, a person still approves every send, and an Automation Sprint is the work of connecting their real inbox and their books to this shape.

If you need a clean room again, use **Reset sample inbox** in the sidebar. The rate stays.

## Tests

`make test` covers:

- Every seeded message lands on the category and urgency it was written for, including PDF invoices.
- Extraction of name, email, phone, company, amount, due date, service, and city.
- The gas-odor draft leads with 911, and spam cannot be turned into a friendly reply.
- The LangGraph order is ingest → classify → extract → route → draft.
- A model timeout or an unknown category falls back to rules and the audit log says so.
- A valid model draft still passes through the queue map and the safety preamble.
- Approve logs a simulated send, a second process is rejected, reject sends nothing, and the ROI math matches the dashboard.

## Layout

```
backend/app/agent/graph.py     LangGraph pipeline
backend/app/agent/rules.py     deterministic classifier, extractor, drafts
backend/app/agent/prompts.py   shared model prompt
backend/app/llm/providers.py   OpenAI, Azure, Anthropic, Ollama
backend/app/delivery.py        the only send hook
backend/app/seed.py            Lakeshore's 33 messages
backend/app/metrics.py         hours and dollars
frontend/src                   review UI
```

Wolf-Pak Innovations LLC · Michigan
