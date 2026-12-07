# S&T-FIRST Proposal Evaluation Intelligence Engine

## 1. Project Overview
The **S&T-FIRST Proposal Evaluation Intelligence Engine** is an advanced, AI-driven platform designed to automate and enhance the review process for R&D proposals in the coal and energy sector. It specifically targets the **CMPDI FORM-I** format, transforming static PDF documents into actionable intelligence.

Unlike simple wrapper applications, this system employs a **multi-agent architecture** where specialized AI agents collaborate to evaluate proposals on distinct criteria: **Novelty, Technical Feasibility, Commercialization Potential, Team Capability, and Financial Compliance**.

The system is built to be **audit-ready**, providing not just scores but detailed, evidence-backed reasoning for every decision, citing specific sections of the submitted documents and external web sources.

---

## 2. Technology Stack & Architecture

### Core Infrastructure
-   **Backend Framework**: **FastAPI** (Python) - chosen for its high performance and native support for asynchronous operations, essential for handling multiple concurrent AI agent workflows.
-   **Containerization**: **Docker** & **Docker Compose** - Ensures consistent deployment environments across development and production. The entire stack (API, Database, Vector Store, UI) is containerized.
-   **Task Orchestration**: **LangGraph** - A stateful orchestration framework that manages the flow of data between different AI agents. It allows for complex, cyclic workflows (e.g., "if novelty is low, double-check with web search") rather than just linear chains.

### AI & Machine Learning Layer
-   **Primary Reasoning Engine**: **Google Gemini Pro (via Vertex AI)** - Used for complex analytical tasks, logical reasoning, and compliance checking due to its large context window and strong reasoning capabilities.
-   **Web Research Agent**: **OpenAI (GPT-4o)** - specifically utilized for its robust function-calling and web search summarization capabilities, powering the "Novelty Check" against the live internet.
-   **Vector Database**: **Qdrant** - A high-performance vector search engine. It stores semantic embeddings of:
    -   Past proposals (to detect duplicates).
    -   Scientific guidelines and policy documents.
    -   The current proposal's content (for retrieval-augmented generation).
-   **Embeddings**: **Google Vertex AI Embeddings** - Converts text into high-dimensional vectors for semantic search.

### Data & Storage
-   **Primary Database**: **MongoDB** - A NoSQL database chosen for its flexibility in storing unstructured JSON output from the parser and complex nested evaluation reports.
-   **File Storage**: Local secure filesystem (mapped to Docker volumes) for handling sensitive PDF documents.

### Frontend
-   **Dashboard**: HTMX + TailwindCSS (initially served statically) for a responsive, modern, and lightweight user interface that connects directly to the FastAPI endpoints.

---

## 3. The "Hybrid" Document Parsing Pipeline
One of the system's core innovations is its **Hybrid Parsing Engine**, which combines rule-based precision with AI-powered flexibility.

### Phase 1: Structural Analysis (Rule-Based)
For standard digital PDFs, the system uses `PyMuPDF` and `pdfplumber`.
1.  **Regex Scanning**: The parser strictly enforces the **CMPDI FORM-I** structure. It scans line-by-line for section headers (e.g., `^8\.0\s+WORK PLAN`).
2.  **Table Extraction**: Specialized algorithms detect table boundaries. Unlike generic extractors, it uses spatial analysis to **merge tables** that span across multiple pages (e.g., a long budget table in Section 9), reconstructing them into a single coherent data structure.
3.  **Image Extraction**: It intelligently extracts charts and diagrams (e.g., PERT charts from Section 8.3) for later analysis by Vision AI models.

### Phase 2: LlamaParse & OCR (AI-Based)
For scanned documents, complex layouts, or files where rule-based parsing fails, the system triggers the **LlamaParse Adapter** (`llamaparse_converter.py`).
1.  **Vision-Language Parsing**: LlamaParse reads the document visually, effectively performing **OCR (Optical Character Recognition)** and layout analysis simultaneously.
2.  **Normalization**: The raw output from LlamaParse is often unstructured. The adapter contains logic to map this raw text back into the strict **CMPDI Section ID** format, ensuring that downstream agents always receive standardized data regardless of the input format.

---

## 4. Intelligent Ingestion & Indexing
Once parsed, the document is not just "read"; it is **indexed** for semantic understanding.

1.  **Chunking**: The text is split into overlapping chunks (using `RecursiveCharacterTextSplitter`) to preserve context.
2.  **Metadata Extraction**: Key attributes (Principal Investigator, Duration, Budget) are extracted and tagged to the document.
3.  **Vectorization**: Each chunk is converted into update `vector embeddings` and stored in **Qdrant**.
    -   *Why?* This allows the "Novelty Agent" to ask questions like "Has anyone else proposed using 'biomass gasification'?" and get answers based on *meaning*, not just keyword matches.

---

## 5. The Multi-Agent Evaluation Ecosystem
The core intelligence resides in the **LangGraph** workflow (`services/evaluation/graph.py`). Each "Node" in the graph is an autonomous agent with specific tools and goals.

### Agent 1: The Novelty & Plagiarism Detective
*Goal: Prevent funding of duplicate or non-innovative ideas.*
-   **Inputs**: Section 1 (Title), Section 4 (Objectives), Section 5 (Methodology).
-   **Process**:
    1.  **Internal Sweep**: Queries **Qdrant** to find the top 11 most semantically similar past proposals. It calculates a "Similarity Score" (0-100%).
    2.  **External Audit**: Uses **OpenAI** to browse the web. It searches for existing patents, academic papers, and similar commercial products.
    3.  **Cross-Examination**: It compares the proposal's "Unique Selling Points" (USPs) against the retrieved external and internal data.
-   **Output**: A Novelty Score (0.0-1.0) and a list of identified prior art.

### Agent 2: The Technical Expert
*Goal: Assess scientific rigor and feasibility.*
-   **Inputs**: Section 8 (Work Plan), Section 16 (CVs), Section 17 (Experience).
-   **Process**:
    -   Validates the **Methodology**: Is it scientifically sound?
    -   Checks the **Timeline**: uses the extracted PERT/Gantt chart data to see if the milestones are realistic.
    -   Analyzes **Risk**: Identifies potential technical bottlenecks.

### Agent 3: The Financial Compliance Officer
*Goal: Ensure every rupee is accounted for and compliant.*
-   **Inputs**: Section 9 (Budget), Section 10-15 (Justifications).
-   **Process (Hybrid approach)**:
    1.  **Rule Engine**: A deterministic engine checks hard mathematical rules (e.g., "Contingency cannot exceed 5% of total budget").
    2.  **Policy Lookup**: Queries the **Policy Knowledge Base** to check dynamic guidelines (e.g., "Current allowable T.A. rates").
    3.  **LLM Reasoning**: Reads the *text justification* for equipment. If a user asks for a laptop but justifies it as "lab equipment," the LLM flags this mismatch.
-   **Output**: A list of "Red Flags" (High/Medium Severity) and a "Budget Reasonableness" score.

### Agent 4: The Commercialization Strategist
*Goal: Ensure the research leads to real-world impact.*
-   **Process**:
    -   Evaluates the "Go-to-Market" strategy.
    -   Checks for industry partners (Section 3).
    -   Assesses the implementation potential in Coal India Limited (CIL) mines.

---

## 6. End-to-End Workflow: A Day in the Life of a Proposal

1.  **Submission**: A user deploys the app and uploads `proposal_v1.pdf` via the Dashboard.
2.  **Trigger**: The API (`upload.py`) receives the file, saves it, and initiates the background job.
3.  **Parsing**: The **Hybrid Parser** kicks in. It decides to use PyMuPDF. It successfully extracts 18 sections and merges a split budget table.
4.  **Ingestion**: The document is chunked and embedded into Qdrant.
5.  **Evaluation Graph**:
    -   *Novelty Agent* finds a 40% match with a 2019 proposal but determines the *methodology* is distinct enough. Score: 0.85 (High Novelty).
    -   *Technical Agent* approves the methodology but flags that the timeline (Section 8.3) is too aggressive (6 months for field trials). Score: 0.70.
    -   *Financial Agent* detects a calculation error in Section 9 (Total doesn't match sum of parts) and flags that "Overheads" exceed the 20% cap. Score: 0.40 (Non-Compliant).
6.  **Reporting**: The Results are aggregated. The Dashboard displays a "Needs Revision" status with specific actionable feedback: *"Fix budget calculation in Table 9.2"*.

---

## 7. Extensions & Future Scalability
-   **Vision-Language Models (VLM)**: The architecture is ready to plug in Gemini Pro Vision to "see" the charts in full detail, validating drawing technical accuracy.
-   **Feedback Loop**: Reviewer corrections can be fed back into the Qdrant database, making the system "smarter" over time as it learns from human decisions.
