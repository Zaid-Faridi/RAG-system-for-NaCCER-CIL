# S&T-FIRST Proposal Evaluation Intelligence Engine (NaCCER / CIL)

An AI-powered document parsing, RAG, and multi-agent evaluation system built for **NaCCER / Coal India Limited (CIL)** R&D grant proposals (**CMPDI FORM-I**). It combines hybrid PDF parsing (rule-based `PyMuPDF`/`pdfplumber` + `LlamaParse`), semantic indexing in **Qdrant**, storage in **MongoDB**, and a **LangGraph** multi-agent evaluation pipeline with web UI dashboards and an integrated chatbot (**CURIE**).

---

## Key Features

- **Hybrid Document Parsing (`services/document_parser/`)**
  - Rule-based extraction via `PyMuPDF` and `pdfplumber` tailored to **CMPDI FORM-I** section headers, multi-page merged tables, and embedded figures/diagrams.
  - AI/OCR fallback and standalone converter via **LlamaParse** (`llamaparse_converter.py`, `pdf_to_json_llamaparse.py`).
- **RAG & Semantic Indexing (`services/ingestion/`, `services/vectorstore/`)**
  - Section-aware chunking (`RecursiveCharacterTextSplitter`), metadata extraction, and vector embeddings stored in **Qdrant** for duplicate/similarity detection and policy lookup.
- **Multi-Agent Evaluation Pipeline (`services/evaluation/graph.py`)**
  - **Full Reviewer Graph (`create_evaluation_graph`)** orchestrated with **LangGraph** across S&T-FIRST criteria + financial compliance:
    - **Novelty** (15% weight) — internal similarity search in Qdrant + external web search (`OpenAI` / `Gemini`)
    - **Technical Feasibility** (15% weight) — methodology, work plan, timelines, and technical risk review
    - **Potential Impact** (15% weight) — sector and research impact evaluation
    - **Commercialization Strategy** (40% weight) — go-to-market and CIL implementation viability
    - **Team** (15% weight) — PI/team credentials and track record
    - **Financial Compliance** — deterministic rule checks (`services/evaluation/rules/financial_rules.py`), policy knowledge base checks, and LLM budget-justification analysis
  - **Applicant Pre-Check Graph (`create_applicant_evaluation_graph`)** — runs Novelty and Financial checks for applicant self-review.
- **Web Dashboards & Chatbot (`static/`, `api/`)**
  - FastAPI gateway serving the upload/parse interface, approval flow, applicant dashboard, reviewer dashboard, evaluation summary views, and the **CURIE** chatbot (`/static/chatbot/index.html`).

---

## Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic
- **Agent Orchestration & LLM:** LangGraph, LangChain, Google Gemini (`langchain-google-genai` / Vertex AI), OpenAI (`gpt-4o-mini` / search)
- **Document Parsing:** PyMuPDF (`pymupdf`), `pdfplumber`, `pypdf`, `llama-cloud-services`
- **Vector Store & Database:** Qdrant (`qdrant-client`), MongoDB (`pymongo`)
- **Frontend:** Static HTML/CSS/JavaScript served by FastAPI
- **Infrastructure:** Docker & Docker Compose

---

## Project Structure

```text
.
├── api/                        # FastAPI gateway & route modules
│   ├── api_server.py           # FastAPI app, CORS, router registration, static serving
│   ├── middleware/             # Auth middleware
│   └── routes/                 # upload, evaluation, dashboard, approval, reviewer
├── config/                     # Settings, thresholds, GCP configuration
├── models/                     # Pydantic models (proposal, metadata, evaluation_result)
├── services/
│   ├── database/               # MongoDB client
│   ├── document_parser/        # Hybrid & LlamaParse PDF parsers
│   ├── evaluation/             # LangGraph state, graphs, nodes, rules, utils
│   ├── ingestion/              # PDF loader, cleaner, section extractor, chunker
│   ├── knowledge/              # Policy knowledge base
│   ├── llm/                    # Gemini / Vertex AI LLM wrappers
│   ├── scoring/                # Score aggregator, decision engine, explainer
│   ├── vectorstore/            # Embeddings & Qdrant client/manager
│   └── web_search/             # OpenAI web search integration
├── static/                     # Web UI dashboards, JS clients, and CURIE chatbot
├── test/                       # Node, pipeline, and parser test scripts
├── outputs/                    # Sample parser JSON outputs
├── docker-compose.yml          # Qdrant, MongoDB, Mongo Express, and app services
├── Dockerfile                  # Python 3.11 container image
├── pdf_to_json_llamaparse.py   # Standalone LlamaParse PDF-to-section JSON script
├── requirements.txt            # Python dependencies
└── run_api.py                  # Local API server entrypoint (port 8000)
```

---

## Getting Started

### Prerequisites

- Python 3.11+
- Docker & Docker Compose (for Qdrant and MongoDB, or external instances)
- API keys for Google Gemini (`GOOGLE_API_KEY`) and OpenAI (`OPENAI_API_KEY`), plus `LLAMA_CLOUD_API_KEY` if using LlamaParse

### 1. Clone the Repository

```bash
git clone https://github.com/Zaid-Faridi/RAG-system-for-NaCCER-CIL.git
cd RAG-system-for-NaCCER-CIL
```

### 2. Set Up Python Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_google_api_key
OPENAI_API_KEY=your_openai_api_key
LLAMA_CLOUD_API_KEY=your_llama_cloud_api_key

# MongoDB
MONGODB_URI=mongodb://localhost:27017/proposal_evaluation
MONGODB_DB=proposal_evaluation

# Qdrant
QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION=proposals

# Optional model/GCP overrides
LLM_MODEL=gemini-2.5-flash-lite
EMBEDDING_MODEL=models/embedding-001
OPENAI_SEARCH_MODEL=gpt-4o-mini
GEMINI_WEB_SEARCH_ENABLED=true
```

> **Note for the CURIE Chatbot (`static/chatbot/app.js`):** Supply a Gemini key in the browser via `window.GEMINI_API_KEY` or `localStorage.setItem("GEMINI_API_KEY", "<your_key>")`.

### 4. Start Backing Services (Qdrant & MongoDB)

```bash
docker compose up -d qdrant mongodb mongo-express
```

- **Qdrant:** `http://localhost:6333`
- **MongoDB:** `mongodb://localhost:27017`
- **Mongo Express:** `http://localhost:8081` (default basic auth `admin` / `admin`)

### 5. Run the API Server

```bash
python run_api.py
```

Once running:
- **Web UI:** `http://localhost:8000`
- **API Base:** `http://localhost:8000/api/v1`
- **Swagger / OpenAPI Docs:** `http://localhost:8000/docs`
- **Health Check:** `http://localhost:8000/health`

---

## API Endpoints Overview

| Prefix | Module | Purpose |
| --- | --- | --- |
| `/api/v1/proposals` | `api/routes/upload.py` | Upload PDFs, inspect parsed documents, download PDFs, submit proposals |
| `/api/v1/proposals` | `api/routes/evaluation.py` | Trigger proposal evaluation and fetch evaluation results |
| `/api/v1/dashboard` | `api/routes/dashboard.py` | Dashboard summary statistics |
| `/api/v1/approvals` | `api/routes/approval.py` | View parser output, approve parsed data, check approval status |
| `/api/v1/reviewer` | `api/routes/reviewer.py` | List/delete proposals, update review status, export & evaluate |

### Web UI Pages

- `/` or `/index.html` — Main upload & test portal
- `/parse.html` — Document parser viewer
- `/approve.html` — Parser output approval workflow
- `/applicant-dashboard.html` — Applicant dashboard
- `/reviewer-dashboard.html` — Reviewer dashboard
- `/overview-dashboard.html` — Overview analytics dashboard
- `/view-evaluation.html` — Detailed evaluation results viewer
- `/static/chatbot/index.html` — CURIE AI assistant

---

## Standalone & Test Scripts

- **Parse a PDF with LlamaParse:**
  ```bash
  export LLAMA_CLOUD_API_KEY=your_llama_cloud_api_key
  python pdf_to_json_llamaparse.py
  ```
- **Test Qdrant search:**
  ```bash
  python test_qdrant_search.py
  ```
- **Evaluation node & pipeline tests:** See scripts under `test/` (e.g., `test/test_novelty_end_to_end.py`, `test/test_financial_node.py`, `test/test_technical_node.py`, `test/test_reviewer_dashboard.py`).

---

## Further Documentation

For a deeper architectural breakdown of the hybrid parser, ingestion flow, and S&T-FIRST multi-agent reasoning pipeline, see [PROJECT_EXPLANATION.md](PROJECT_EXPLANATION.md).
