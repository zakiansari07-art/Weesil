# Weesil

### Evidence-Linked Accounts Payable Controls for Indian Businesses

Weesil is an AI-powered accounts payable platform designed to streamline invoice reconciliation and financial verification.

It brings invoices, purchase orders and goods-receipt notes into a unified review workflow, combining deterministic financial controls, document intelligence, policy-aware RAG and LLM-powered explanations.

The platform helps finance teams identify discrepancies, understand supporting evidence and make informed approval decisions while keeping financial authority with authorized humans.

---

## Product Overview

### Weesil Dashboard

![Weesil Dashboard](docs/assets/dashboard.png)

### Invoice Review Workspace

![Weesil Workflow](docs/assets/workflow.png)

## Core Capabilities

### 1. Document Processing and Extraction

- Upload invoices, purchase orders and goods-receipt notes.
- Extract structured fields and multi-row line items.
- Review and correct extracted information before processing.
- Multimodal LLM extraction for PDF and image uploads with strict structured output schemas (mock fixtures locally; legacy OCR.space/Textract adapters remain configurable).

### 2. Three-Way Matching and Financial Verification

Reconcile invoices against purchase orders and goods-receipt notes using deterministic business rules.

Validation includes:

- GSTIN structure validation.
- Invoice arithmetic and tax calculations.
- Duplicate invoice detection.
- Invoice-to-PO price and quantity matching.
- Cumulative goods-receipt reconciliation.

### 3. Policy-Aware RAG

- Ingest company policies in DOCX and searchable PDF formats.
- Extract and review policy content.
- Approve policy versions before retrieval.
- Retrieve relevant, effective and tenant-scoped policy excerpts.
- Provide policy context for explaining financial discrepancies.

### 4. LLM-Powered Explanations

LangGraph orchestrates the analysis workflow, while LangChain integrates LLM and retrieval capabilities.

The LLM receives structured findings and relevant policy excerpts to generate explanations.

Financial validation and reconciliation remain deterministic. The LLM does not independently determine whether an invoice should be approved.

### 5. Human-in-the-Loop Approval

- Authorized approvers review financial findings.
- Decisions require human input and supporting reasons.
- Approval outcomes are recorded for traceability.
- No automatic payment execution.

### 6. Auditability and Data Protection

- Traceable document extraction and corrections.
- Validation and reconciliation snapshots.
- Analysis runs and policy versions.
- User membership and approval records.
- Tenant-scoped authorization.
- PII detection and redaction using Microsoft Presidio.

---

## System Architecture

Weesil follows a modular monolith architecture with a separate background document-processing worker.

![Weesil Architecture](docs/assets/architecture.png)

### Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS |
| Backend | Python 3.12+, FastAPI, Pydantic |
| Database | PostgreSQL, pgvector |
| ORM and Migrations | SQLAlchemy 2, Alembic |
| AI Orchestration | LangGraph, LangChain |
| LLM and Embeddings | OpenAI, configurable provider interfaces |
| Document Processing | Multimodal OpenAI extraction (strict Pydantic schemas); legacy OCR.space/Amazon Textract adapters |
| Privacy | Microsoft Presidio |
| Authentication | Amazon Cognito, JWT, tenant-based RBAC |
| Storage | Amazon S3, LocalStack |
| Background Processing | Amazon SQS, Python worker |
| Infrastructure | Terraform, AWS ECS Fargate, ECR, ALB, RDS |
| Monitoring and Security | CloudWatch, KMS, Secrets Manager |
| Testing | Pytest, Ruff, mypy, ESLint, TypeScript |

---

## Engineering Design

**Deterministic financial controls**

Financial validation and reconciliation are implemented using business rules rather than LLM-generated decisions.

**Policy-grounded explanations**

RAG retrieves approved and effective policy versions belonging to the current tenant. Retrieved policy content provides context without overriding deterministic findings.

**PII protection**

Microsoft Presidio detects and redacts relevant sensitive information before it is sent to the LLM.

**Human-controlled decisions**

Only authorized users can record approval decisions. The platform does not execute payments.

**Provider-independent integrations**

Document extraction, LLM and embedding providers are configurable, allowing local mock implementations and external services to use the same application interfaces.

**Tenant isolation**

API-level authentication and role-based authorization protect tenant-specific documents, policies and financial records.

---

## Run Locally

### Prerequisites

- Git
- Docker Desktop or Docker Engine
- Docker Compose

### 1. Clone the repository

```bash
git clone <repository-url>
cd Weesil
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

The default configuration uses local mock providers for document extraction, embeddings and report generation.

Configure external provider credentials in `.env` when required.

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
| Frontend | [http://localhost:3000](http://localhost:3000) |
| Backend API | [http://localhost:8000](http://localhost:8000) |
| Health Check | [http://localhost:8000/health](http://localhost:8000/health) |
| Readiness Check | [http://localhost:8000/ready](http://localhost:8000/ready) |

For local authentication, seed a demo tenant and admin after running migrations:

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

When `NEXT_PUBLIC_COGNITO_CLIENT_ID` is empty, the web app shows a local sign-in form that accepts these UUIDs and sends `Authorization: Bearer local:<user-id>` to the API (accepted only when `APP_ENV=local`):

| Field | Value |
|---|---|
| Tenant ID | `00000000-0000-4000-8000-000000000001` |
| User ID | `00000000-0000-4000-8000-000000000002` |

Verify the session with:

```bash
curl -H "Authorization: Bearer local:00000000-0000-4000-8000-000000000002" \
  http://localhost:8000/api/v1/tenants/00000000-0000-4000-8000-000000000001/vendors
```

#### Using external extraction / LLM / embedding providers without AWS

The default `.env.example` uses mock providers and needs no external services. To exercise real providers locally, set these in `.env` and restart with `docker compose up -d`:

```bash
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
OPENAI_API_KEY=<openai api key>
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

- **Document extraction** uses `LLM_PROVIDER`: `mock` uses deterministic fixtures, while `openai` sends the uploaded PDF/image directly to the multimodal model with a strict Pydantic schema. Set `LLM_PROVIDER=openai`, `OPENAI_API_KEY` and a vision/PDF-capable `LLM_MODEL` (default `gpt-4o-mini`). The worker container receives these settings from `.env`. For mock extraction, `MOCK_EXTRACTION_FIXTURE` selects the invoice fixture (for example `invoice`, `incomplete`, or `failure`); PO and GRN uploads select their type fixtures automatically.
- The older `OCR_PROVIDER` adapters (`ocr_space` and `textract`) remain configurable for compatibility, but the extraction workflow now uses the multimodal provider instead of OCR-only parsing. `ocr_space` calls an external API and is limited to 1 MB files, 3 PDF pages and its free quota; use synthetic documents only.
- **OpenAI** also powers report generation and policy embeddings; `EMBEDDING_DIMENSIONS` must stay `1536`. Policies embedded with a different `EMBEDDING_PROVIDER` are not retrieved until re-uploaded or the database is reset.
- Sending a document to a multimodal model transmits the document content needed for extraction; uploaded originals remain unchanged in private storage and stored downstream excerpts are still passed through Presidio redaction.
- Keep API keys in `.env` only (it is gitignored); never commit them to `.env.example`.

### 6. Stop the application

```bash
docker compose down
```

Inspect application logs:

```bash
docker compose logs
```

---

## Testing

Backend checks:

```bash
ruff check .
mypy packages/backend/src
pytest
```

Frontend checks:

```bash
docker compose run --rm --no-deps web sh -c 'npm run lint && npm run typecheck && npm run build'
```

Tests cover tenant authorization, document processing, multimodal extraction schemas and mapping, financial validation, reconciliation, policy retrieval, evidence verification and human approval.

External extraction, LLM, OCR and AWS calls are mocked in automated tests.

---

## AWS Deployment

Weesil includes an optional Terraform setup for AWS: VPC, ECS Fargate, ECR, ALB, RDS PostgreSQL, S3, SQS, Cognito, KMS, Secrets Manager and CloudWatch.

### Prerequisites

- Terraform 1.9+
- AWS CLI configured with a profile for a disposable development account
- Docker, `jq` and Python 3
- An issued ACM certificate and the HTTPS origin for the web app

### Configure and validate

```bash
cd infra/terraform
cp demo.tfvars.example demo.auto.tfvars
# Edit non-secret settings in demo.auto.tfvars
terraform init
terraform fmt -check -recursive
terraform validate
```

Do not commit Terraform state, `*.tfvars`, credentials or API keys. Configure AWS credentials through your local AWS CLI profile. Use a remote, encrypted state backend before team or production use.

### Deploy

From the repository root:

```bash
./scripts/aws-demo.sh deploy
```

The script checks the AWS account and region, displays Terraform plans and requires confirmation before provisioning. It builds and pushes the application images, configures provider secrets in AWS Secrets Manager when needed, enables the services and runs database migrations.

Review each plan and expected AWS costs before confirming. Document extraction and reports use `llm_provider`/`llm_model` (`openai` requires an OpenAI API key in Secrets Manager; `mock` uses deterministic fixtures). The legacy OCR.space/Textract settings remain available for compatibility but are no longer used by the worker extraction path; OCR.space was intended for synthetic demo documents only.

### Destroy the demo environment

```bash
./scripts/aws-demo.sh destroy
```

The script requires you to type the exact deletion confirmation. Teardown permanently deletes uploaded S3 document versions; the demo RDS configuration skips a final snapshot by default. Export anything you need first, then verify that no billable resources or retained snapshots remain in AWS.

**Cost warning:** AWS resources created by this setup are billable. The deployment is intended for evaluation, not production capacity. Never put secret values in Terraform variables, `.tfvars` files or command-line arguments.

See the [Terraform AWS deployment guide](infra/terraform/README.md) for configuration details, provider options, outputs, IAM requirements and manual teardown instructions.

---

## Current Scope

- India-focused INR and GST invoice verification.
- One invoice matched against one purchase order with associated GRN evidence.
- Tenant-scoped policy retrieval.
- One human approval stage.
- Configurable document extraction, LLM and embedding providers.

ERP integrations and automated payment execution are outside the current scope.

---

## Author

**Zaki Ansari**

- [GitHub](https://github.com/zakiansari07-art)

## License

This project is licensed under the Apache License 2.0.

Copyright 2026 Zaki Ansari.

See the [LICENSE](LICENSE) file for the full license text.
