# Weesil

### Every invoice checked against the evidence behind it.

**Weesil is building a better way for Indian businesses to review, verify, and manage accounts payable.**

Finance teams work with invoices, purchase orders, goods-receipt notes, and company policies to determine whether a payment is ready for approval. Much of this verification still involves manual checks, disconnected documents, and repetitive reconciliation.

We're building Weesil to bring that process into one place.

The product combines document intelligence, deterministic financial controls, and policy-grounded explanations to help finance teams identify discrepancies and understand the evidence behind them.

The goal is simple: make invoice verification easier to review, easier to understand, and easier to audit.

**Financial decisions stay with people. Weesil helps them make those decisions with better evidence.**

[Website](https://weesil.com) · [GitHub](https://github.com/zakiansari07-art/Weesil)

---

## The product

Weesil brings the accounts payable review process into a unified workspace.

Instead of checking invoices against separate documents and manually tracing discrepancies, reviewers can work with the relevant financial records, validation results, and supporting policy context together.

### Product preview

<!-- Add actual product screenshots here when available. -->

<!--
![Weesil Dashboard](docs/assets/dashboard.png)
-->

### What we're building

**Document intelligence**

Upload invoices, purchase orders, and goods-receipt notes. Weesil reads embedded PDF text (falling back to OCR for scans and images), redacts personal data, screens for prompt injection, and extracts structured fields from redacted text only. Extracted information and line items can be reviewed and corrected before they are used in financial checks.

**Three-way matching**

Compare invoice information against purchase orders and goods-receipt records to identify discrepancies in quantities, prices, and received goods.

**Financial verification**

Run deterministic checks covering invoice arithmetic, GSTIN structure, tax calculations, duplicate invoices, and cumulative goods-receipt reconciliation.

**Policy-aware explanations**

Retrieve relevant company policy excerpts to give reviewers additional context when investigating discrepancies.

**Human-controlled approvals**

Give authorised reviewers the information needed to record approval decisions and supporting reasons. Weesil does not independently approve invoices or execute payments.

**Traceability**

Keep a record of extracted information, corrections, validation results, policy versions, analysis runs, approval outcomes, and procurement changes such as purchase-order deletions.

**Procurement safeguards**

Purchase orders can be removed only when no goods receipt or reconciliation history references them. Blocked deletions explain the dependency, and successful deletions are written to an append-only procurement audit trail.

---

## How it works

The review workflow is built around the relationship between three financial records.

1. **Upload documents** — Add an invoice, its purchase order, and associated goods-receipt notes.
2. **Review extracted information** — Inspect and correct extracted fields and line items.
3. **Run financial checks** — Reconcile quantities, prices, tax calculations, and supporting records using deterministic rules.
4. **Retrieve policy context** — Find relevant approved company policies that help explain identified discrepancies.
5. **Review findings** — Understand what failed, why it matters, and which records support the finding.
6. **Record a decision** — An authorised person reviews the evidence and records the outcome.

The system assists the review process. Final financial authority remains with the business.

---

## System Architecture

### Application Architecture

Weesil follows a modular monolith architecture with dedicated background workers for asynchronous document processing. Financial validation, document intelligence, policy retrieval, and approval workflows remain separate responsibilities.

```mermaid
flowchart TB
    USER["Finance Team / Reviewer"]

    subgraph FRONTEND["Frontend · Next.js"]
        UI["React · TypeScript · Tailwind CSS"]
        DASH["Dashboard"]
        REVIEW_UI["Invoice Review Workspace"]
        UI --> DASH
        UI --> REVIEW_UI
    end

    subgraph API["Backend · FastAPI"]
        AUTH["Authentication & Tenant RBAC"]
        DOC["Document Management"]
        AP["Accounts Payable Workflow"]
        APPROVAL["Approval & Audit"]
    end

    subgraph PROCESSING["Document Processing"]
        QUEUE["Amazon SQS"]
        WORKER["Background Worker"]
        TEXT["Text Extraction (PDF text layer / OCR)"]
        PRIVACY["PII Detection & Redaction"]
        GUARD["Prompt Guard 2 Screening"]
        EXTRACT["Structured LLM Extraction"]
        QUEUE --> WORKER --> TEXT --> PRIVACY --> GUARD --> EXTRACT
    end

    subgraph INTELLIGENCE["AI & Retrieval"]
        GRAPH["LangGraph Orchestration"]
        LLM["LLM Provider"]
        RAG["Policy Retrieval"]
        EMBED["Embedding Provider"]
        GRAPH --> LLM
        GRAPH --> RAG
        RAG --> EMBED
    end

    subgraph CONTROLS["Deterministic Financial Engine"]
        MATCH["Three-way Matching"]
        VALIDATE["Invoice & GST Validation"]
        GRN["Cumulative GRN Reconciliation"]
        DUP["Duplicate Detection"]
    end

    subgraph STORAGE["Persistence Layer"]
        DB[("PostgreSQL")]
        VECTOR[("pgvector")]
        S3[("Amazon S3")]
    end

    USER --> UI
    DASH --> AUTH
    REVIEW_UI --> AUTH

    AUTH --> DOC
    AUTH --> AP
    AP --> APPROVAL

    DOC --> S3
    DOC --> QUEUE
    S3 --> TEXT
    PRIVACY --> DB
    GUARD --> DB

    AP --> MATCH
    MATCH --> VALIDATE
    MATCH --> GRN
    MATCH --> DUP

    AP --> GRAPH
    RAG --> VECTOR

    DOC --> DB
    MATCH --> DB
    GRAPH --> DB
    APPROVAL --> DB

    APPROVAL --> REVIEW_UI
```

___ 

### Architecture principles

- **Deterministic financial controls:** Reconciliation and validation use explicit business rules rather than LLM-generated decisions.
- **Asynchronous document processing:** SQS and background workers handle document-processing tasks outside the main request cycle.
- **Policy-grounded intelligence:** LangGraph orchestrates AI workflows, while policy retrieval provides relevant context for explanations.
- **Tenant isolation:** Authentication and role-based access controls protect tenant-specific financial records and documents.
- **Privacy first:** Original documents remain unchanged in private storage. Only redacted text is sent to the LLM, and prompt-injection screening fails closed before extraction.
- **Human-controlled approvals:** AI assists with analysis and explanations; authorised reviewers retain final decision-making authority.

 ---

## Product principles

Weesil is being developed around a few core principles.

**1. Evidence over guesswork**

A financial finding should be traceable to the underlying documents and relevant business rules.

**2. Deterministic controls over AI decisions**

Financial validation and reconciliation are handled by explicit business rules, not LLM-generated decisions.

**3. Policy-grounded explanations**

AI-generated explanations use relevant, approved policy context without overriding financial validation results.

**4. Human authority**

Only authorised people can record approval decisions. The product does not independently authorise payments.

**5. Privacy and isolation**

Financial records, documents, and policies are protected through tenant-scoped access controls and data-handling safeguards.

---

## Current product scope

Weesil is under active development. The current implementation focuses on establishing the core accounts payable review workflow.

| Area | Current scope |
|---|---|
| Geography | India-focused invoice verification |
| Currency and tax | INR and GST-related validation |
| Documents | Invoices, purchase orders, and GRNs with PDF text-layer/OCR extraction and human review |
| Reconciliation | Invoice-to-PO matching with associated GRN evidence |
| Procurement safeguards | Reference checks before PO deletion and append-only procurement audit events |
| Policy | Tenant-scoped policy retrieval |
| Approval | Human-controlled, single-stage approval |
| AI | Configurable OCR, Prompt Guard, extraction, LLM, and embedding providers |

ERP integrations and automated payment execution are outside the current scope.

### Development priorities

As development progresses, the focus is on:

- Improving document extraction and correction workflows.
- Expanding financial validation and reconciliation coverage.
- Refining the invoice exception review experience.
- Improving evidence navigation and audit traceability.
- Expanding automated tests and deployment readiness.

The product and its architecture will continue to evolve as these workflows are refined.

---

## Engineering and architecture

Weesil uses a modular monolith architecture with a separate background worker for document processing.

The application separates financial validation, document processing, policy retrieval, and approval workflows so that each responsibility can be developed and tested independently.

### Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend | Python 3.12+, FastAPI, Pydantic |
| Database | PostgreSQL, pgvector |
| ORM and migrations | SQLAlchemy 2, Alembic |
| AI orchestration | LangGraph, LangChain |
| LLM and embeddings | OpenAI, configurable provider interfaces |
| Document processing | PDF text layer / OCR text extraction, Presidio redaction, Prompt Guard 2 screening, structured LLM extraction |
| Privacy | Microsoft Presidio |
| Authentication | Amazon Cognito, JWT, tenant-based RBAC |
| Storage | Amazon S3, LocalStack |
| Background processing | Amazon SQS, Python worker |
| Infrastructure | Terraform, AWS ECS Fargate, ECR, ALB, RDS |
| Monitoring and security | CloudWatch, KMS, Secrets Manager |
| Testing and quality | Pytest, Ruff, mypy, ESLint, TypeScript |

### Architecture decisions

**Deterministic financial validation**

Reconciliation and financial checks are implemented using explicit business rules. The LLM does not determine whether an invoice passes financial validation.

**Policy-grounded retrieval**

Policy retrieval is restricted to approved and effective versions belonging to the current tenant. Retrieved content provides context for explanations without overriding validation results.

**Controlled AI processing**

LangGraph orchestrates analysis workflows, while LangChain integrates LLM and retrieval capabilities. Structured findings and relevant policy excerpts are used to generate explanations.

**Data protection and prompt-injection screening**

The worker extracts document text first, keeps original files unchanged in private storage, and runs Microsoft Presidio before any LLM call. Business-critical fields such as GSTIN, document numbers, dates and amounts are protected during redaction. Redacted text is screened by Llama Prompt Guard 2 through a configurable provider; screening fails closed when the provider is unavailable, so blocked or unscreened content never reaches the LLM.

**Tenant isolation**

Authentication and role-based authorisation protect tenant-specific financial records, documents, and policies.

**Configurable providers**

OCR, Prompt Guard screening, document extraction, LLM, and embedding integrations use configurable provider interfaces. Local mock implementations and external services use the same application interfaces.

---

## Getting started

The repository includes a Docker Compose setup for running Weesil locally.

### Prerequisites

- Git
- Docker Desktop or Docker Engine
- Docker Compose

### 1. Clone the repository

```bash
git clone https://github.com/zakiansari07-art/Weesil.git
cd Weesil
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

The default configuration uses local deterministic mock providers for OCR, Prompt Guard screening, extraction, embeddings, LLM analysis, and report generation. PDFs with an embedded text layer are read directly without an external OCR call.

Configure external provider credentials in `.env` when required.

| Setting | Local default | External option |
|---|---|---|
| `OCR_PROVIDER` | `mock` | `ocr_space` or `textract` |
| `LLM_PROVIDER` | `mock` | `openai` |
| `EMBEDDING_PROVIDER` | `mock` | `openai` |
| `PROMPT_GUARD_PROVIDER` | `mock` | `groq` |

Never commit API keys or secrets.

### 3. Start the application

```bash
docker compose up --build -d
```

### 4. Run database migrations

```bash
docker compose exec api alembic upgrade head
```

### 5. Access the application

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Health check | http://localhost:8000/health |
| Readiness check | http://localhost:8000/ready |

### 6. Set up local authentication

For local development, seed a demo tenant and administrator after running migrations:

```bash
docker compose exec -T db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
INSERT INTO tenants (id, name, slug)
VALUES ('00000000-0000-4000-8000-000000000001', 'Demo tenant', 'demo-tenant')
ON CONFLICT (id) DO NOTHING;

INSERT INTO users (id, email, display_name)
VALUES ('00000000-0000-4000-8000-000000000002', 'demo@example.test', 'Demo admin')
ON CONFLICT (id) DO NOTHING;

INSERT INTO memberships (tenant_id, user_id, role)
VALUES ('00000000-0000-4000-8000-000000000001', '00000000-0000-4000-8000-000000000002', 'admin')
ON CONFLICT (tenant_id, user_id) DO NOTHING;
SQL
```

When `NEXT_PUBLIC_COGNITO_CLIENT_ID` is empty, the web application provides a local sign-in form that accepts these UUIDs.

| Field | Value |
|---|---|
| Tenant ID | `00000000-0000-4000-8000-000000000001` |
| User ID | `00000000-0000-4000-8000-000000000002` |

The local authentication token is accepted only when `APP_ENV=local`.

### Using external AI providers

The default local setup uses mock providers and does not require external services.

To use OpenAI for structured extraction, LLM processing, and embeddings, configure the following in `.env`:

```env
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=<your-openai-api-key>

EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

For text extraction, choose the embedded PDF text layer (used automatically when present) with OCR fallback:

```env
OCR_PROVIDER=ocr_space
OCR_SPACE_API_KEY=<your-ocr-space-api-key>
# or OCR_PROVIDER=textract for AWS Textract
```

For prompt-injection screening, configure Groq's Llama Prompt Guard 2 model (recommended outside local mock mode and the Terraform default):

```env
PROMPT_GUARD_PROVIDER=groq
PROMPT_GUARD_MODEL=meta-llama/llama-prompt-guard-2-86m
PROMPT_GUARD_THRESHOLD=0.5
PROMPT_GUARD_TIMEOUT_SECONDS=10
PROMPT_GUARD_MAX_CHARS=1500
GROQ_API_KEY=<your-groq-api-key>
GROQ_API_BASE_URL=https://api.groq.com/openai/v1
```

Screening is fail-closed: missing keys, timeouts, HTTP errors and invalid scores block extraction with a typed failure code (`prompt_guard_unavailable`, `prompt_guard_timeout`, `prompt_guard_invalid_response`, `prompt_guard_api_key_missing`) instead of sending unscreened text to the LLM. Detected prompt injection fails with `prompt_injection_detected` and is recorded on the extraction run.

Restart the services:

```bash
docker compose up -d
```

Additional notes:

- Mock extraction and mock screening use deterministic fixtures; the local default is `PROMPT_GUARD_PROVIDER=mock`.
- PDFs with an embedded text layer are read with pypdf; scanned PDFs and images use the configured OCR provider (`ocr_space` locally, `textract` on AWS). OCR.space's free endpoint limits files to 1 MB and 3 PDF pages.
- The document pipeline runs in strict order: extract text → Presidio redaction → Prompt Guard screening → structured LLM extraction. Original PDFs or images are never sent to the LLM; only redacted extracted text is sent.
- Presidio protects business-critical fields needed for validation (GSTIN, document numbers, dates, currency and amounts) while redacting PAN, Aadhaar, bank accounts, phone numbers, emails, and addresses. This field protection is pattern-based and should be reviewed against real invoice layouts.
- Screening metadata (provider, model, score, decision, timestamp) and the redacted text are stored on `AnonymizedDocumentContent`; original files remain unchanged in private storage.
- Policy embeddings must use compatible dimensions and provider settings for retrieval to work correctly.
- Sending documents to an external provider transmits the content required for processing. Review your data-handling requirements before using real financial documents.
- Keep API keys in `.env` only. In AWS deployments, configure secrets through Secrets Manager (the deploy script prompts for required keys).

### Stop the application

```bash
docker compose down
```

Inspect application logs:

```bash
docker compose logs
```

---

## Testing and quality

Automated tests cover the main financial and application workflows.

### Backend

```bash
ruff check .
mypy packages/backend/src
pytest
```

### Frontend

```bash
docker compose run --rm --no-deps web sh -c 'npm run lint && npm run typecheck && npm run build'
```

Test coverage includes:

- Tenant authorisation.
- PDF text-layer extraction with OCR fallback, OCR normalization, Presidio redaction with business-field protection, fail-closed Prompt Guard screening (blocked, unavailable, timeout, invalid response), and extraction schemas.
- Worker pipeline ordering and screening metadata persistence.
- Financial validation and reconciliation, including duplicate PO/GRN conflict details and purchase-order deletion safeguards with procurement audit events.
- Policy retrieval and evidence verification.
- Human approval workflows.

External extraction, LLM, OCR, Prompt Guard, and AWS calls are mocked in automated tests. Some backend tests expect an empty database, so run the full suite against a fresh temporary database after applying migrations.

---

## AWS deployment

The repository includes an optional Terraform configuration for deploying a development/demo environment on AWS.

The infrastructure configuration includes:

- VPC and networking.
- ECS Fargate and ECR.
- Application Load Balancer.
- RDS PostgreSQL.
- S3 and SQS.
- Cognito authentication.
- KMS and Secrets Manager.
- CloudWatch monitoring.

### Prerequisites

- Terraform 1.9+
- AWS CLI configured with an appropriate profile.
- Docker, `jq`, and Python 3.
- An ACM certificate and HTTPS origin for the web application.

### Configure and validate

```bash
cd infra/terraform

cp demo.tfvars.example demo.auto.tfvars

terraform init
terraform fmt -check -recursive
terraform validate
```

Edit non-secret settings in `demo.auto.tfvars`.

### Deploy

From the repository root:

```bash
./scripts/aws-demo.sh deploy
```

The script checks the AWS account and region, presents Terraform plans, and requires confirmation before provisioning resources. It prompts for required provider API keys (OpenAI, OCR.space when selected, and Groq for Prompt Guard) and stores them in AWS Secrets Manager rather than in code or state.

Review the deployment plan and expected AWS costs before proceeding.

### Destroy the demo environment

```bash
./scripts/aws-demo.sh destroy
```

The teardown process requires explicit confirmation.

**Important:** AWS resources created by this configuration are billable. This setup is intended for evaluation and development, not production capacity. Teardown permanently deletes uploaded S3 document versions, and the demo RDS configuration skips a final snapshot by default.

Do not commit Terraform state, `.tfvars` files, credentials, or API keys.

See the Terraform AWS deployment guide in the repository for additional configuration and teardown details.

---

## Project structure

```text
Weesil/
├── apps/
│   └── web/                 # Frontend application
├── packages/
│   └── backend/             # Backend application
├── services/                # Background processing services
├── infra/
│   └── terraform/           # AWS infrastructure
├── scripts/                 # Development and deployment scripts
├── tests/                   # Automated tests
├── test_assets/             # Test documents and fixtures
├── docs/                    # Project documentation
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

---

## What's next

We're continuing to develop Weesil around the needs of finance teams reviewing business payments.

Our near-term priorities include:

- Making document extraction more reliable across different document formats.
- Improving the reviewer experience for identifying and resolving discrepancies.
- Expanding financial validation scenarios.
- Making evidence and policy context easier to navigate.
- Strengthening application reliability, testing, and deployment processes.

This is an evolving product, and the roadmap will change as the implementation develops.

---

## About Weesil

Weesil is an early-stage product focused on improving accounts payable verification for Indian businesses.

We're interested in making financial workflows more transparent, traceable, and easier for people to review.

**Have questions or want to learn more?**

Visit [weesil.com](https://weesil.com).

---

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE) for details.

---

<sub>Built with a focus on evidence, accountability, and human-controlled financial decisions.</sub>