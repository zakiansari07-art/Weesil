# Project Status

## 2026-12-28 — Text-first extraction, PII/prompt-guard screening, and PO deletion

### Completed

- Added text-first document extraction before AI processing:
  - `finguard/extraction/text.py` extracts embedded PDF text layers with `pypdf`, then falls back to the configured OCR provider for scanned PDFs and images.
  - Supports OCR.space locally (`OCR_PROVIDER=ocr_space`), AWS Textract (`OCR_PROVIDER=textract`), and deterministic mock fixtures (`OCR_PROVIDER=mock`).
  - Normalizes OCR lines and table rows into plain text without duplicating OCR.space markdown tables.
- Refactored LLM extraction to consume only redacted extracted text:
  - `ExtractionProvider.extract(text, document_type)` no longer reads private S3 objects or sends PDFs/images to OpenAI.
  - Removed multimodal file/image payloads and base64 encoding from the extraction provider.
- Strengthened Presidio redaction for document text before any external AI:
  - `anonymize_text(..., protect_business_fields=True)` protects GSTIN, document/PO/GRN numbers, currency and labelled amounts, dates, comma-formatted numbers and decimal amounts while still redacting PAN, Aadhaar, bank accounts, phone numbers, emails and addresses.
- Added fail-closed prompt-injection screening:
  - `finguard/security/prompt_guard.py` defines a provider boundary with `GroqPromptGuardProvider` (default model `meta-llama/llama-prompt-guard-2-86m`, chunking, threshold, timeout) and deterministic `MockPromptGuardProvider`.
  - Missing API key, timeout, HTTP error, non-200 response, invalid score and detected injection all produce typed failures; blocked/unavailable screening never calls the LLM.
  - Worker pipeline order is now: extract text → Presidio redaction → Prompt Guard screening → LLM extraction.
  - Added typed failure codes `document_text_extraction_failed`, `pii_redaction_failed`, `prompt_injection_detected`, `prompt_guard_unavailable`, `prompt_guard_timeout`, `prompt_guard_invalid_response`, `prompt_guard_api_key_missing`, plus frontend failure messages.
- Persisted screening metadata on `AnonymizedDocumentContent` (`prompt_guard_provider`, `prompt_guard_model`, `prompt_guard_score`, `prompt_guard_decision`, `prompt_guard_checked_at`) with Alembic migration `0017_document_screening`.
- Added purchase-order deletion safeguards and auditability:
  - `DELETE /api/v1/tenants/{tenant_id}/purchase-orders/{order_id}` rejects deletion with 409 when referenced by goods receipts or reconciliation runs; cascades unreferenced PO lines.
  - Added append-only `ProcurementAuditEvent` (`0018_procurement_audit`) recording the actor, PO snapshot and deletion details; included procurement events in workspace audit activity.
  - Improved duplicate PO/GRN conflict messages to name the existing record, supplier/date and required resolution.
  - Added a tenant PO list with delete actions in the invoice review procurement block and refresh after deletion.
- Wired configuration and deployment:
  - Added Prompt Guard settings to `config.py`, `.env.example`, `docker-compose.yml`, Terraform worker environment/secrets/IAM/outputs, and `scripts/aws-demo.sh` secret setup.
  - Updated README architecture diagram, stack, setup, provider settings and testing notes.

### Changed files

- `packages/backend/src/finguard/extraction/text.py` (new)
- `packages/backend/src/finguard/security/__init__.py` (new)
- `packages/backend/src/finguard/security/prompt_guard.py` (new)
- `packages/backend/src/finguard/extraction/provider.py`
- `packages/backend/src/finguard/pii/redaction.py`
- `packages/backend/src/finguard/worker/main.py`
- `packages/backend/src/finguard/config.py`
- `packages/backend/src/finguard/models/__init__.py`
- `packages/backend/src/finguard/models/audit.py`
- `packages/backend/src/finguard/models/privacy_policy.py`
- `packages/backend/src/finguard/schemas/privacy.py`
- `packages/backend/src/finguard/schemas/reviews.py`
- `packages/backend/src/finguard/api/reconciliation.py`
- `packages/backend/src/finguard/api/reviews.py`
- `packages/backend/migrations/versions/0017_document_screening.py` (new)
- `packages/backend/migrations/versions/0018_procurement_audit.py` (new)
- `apps/web/src/app/workbench.tsx`
- `apps/web/src/app/globals.css`
- `tests/test_text_extraction.py` (new)
- `tests/test_prompt_guard.py` (new)
- `tests/test_extraction.py`
- `tests/test_worker.py`
- `tests/test_pii.py`
- `tests/test_config.py`
- `tests/test_reconciliation_api.py`
- `.env.example`
- `docker-compose.yml`
- `infra/terraform/compute.tf`
- `infra/terraform/variables.tf`
- `infra/terraform/security.tf`
- `infra/terraform/outputs.tf`
- `scripts/aws-demo.sh`
- `README.md`

### Checks and results

- Fresh local venv provisioned with project dev dependencies (Docker initially stopped; local Postgres container started for database tests).
- Fresh temporary database `weesil_test_pg` created in local `weesil-db-1` container:
  - `alembic upgrade head` — passed through `0018_procurement_audit`.
  - `pytest -q` with mock providers — `140 passed, 1 skipped`.
- `.venv/bin/ruff format --check .` — passed (114 files formatted).
- `.venv/bin/ruff check .` — passed.
- `.venv/bin/mypy packages/backend/src services/api` — passed, no issues in 62 source files.
- Frontend in `apps/web`:
  - `npm run lint` — passed.
  - `npm run typecheck` — passed.
- `docker compose config -q` — passed.
- `terraform fmt -check` on changed Terraform files — passed.
- `bash -n scripts/aws-demo.sh` — passed.
- `git diff --check` — passed.

### Decisions

- Web PDFs with an embedded text layer bypass OCR.space to reduce external calls and avoid OCR.space's 1 MB / 3-page limits; scanned PDFs and images fall back to the configured OCR provider.
- Production Terraform defaults `prompt_guard_provider` to `groq` (fail-closed); local Docker defaults to the deterministic mock provider.
- Redaction protects business validation fields (GSTIN, document numbers, dates, amounts) using explicit pre-LLM spans, while personal identifiers are still redacted by Presidio.
- PO deletion is allowed only when no goods receipt or reconciliation history references the order; deletion is recorded as an append-only procurement audit event.
- Workspace PO list shows all tenant POs (with supplier names) so stale/conflicting POs can be removed, while invoice matching remains supplier-filtered.

### Limitations and notes

- No live Groq Prompt Guard, OCR.space, Textract, or OpenAI calls were executed in this verification; provider contracts are covered by mocked tests and HTTP stubs.
- No browser automation was available for visual verification of the new PO list/delete UI; lint and typecheck passed.
- Mixed PDFs containing both an embedded text layer and scanned pages are treated as text-layer documents when the text layer has meaningful content; per-page OCR fallback is not implemented.
- The Presidio business-field protection uses configured regex patterns and should be reviewed against additional real invoice layouts; it is not a claim of complete PII removal.
- The repository has no `docs/ROADMAP.md` despite `AGENTS.md` referencing it.
- `test_documents.py` requires a fresh database because it asserts an empty `documents` table; checks used the temporary database and should drop it after verification.

### Next action

- User review/approval of the text-first extraction, Presidio/Prompt Guard pipeline, PO deletion safeguards and UI. Stop before the next milestone.

## 2026-12-26 — Multimodal document extraction with strict schemas

### Completed

- Added `finguard/extraction/` with strict Pydantic extraction schemas, form mapping, and provider adapters:
  - Shared base fields (`document_type`, `document_number`, `document_date`, `vendor_name`, `vendor_gstin`) plus type-specific models:
    - `InvoiceExtraction`: PO reference, currency, subtotal, tax/CGST/SGST/IGST/cess, total, line items.
    - `PurchaseOrderExtraction`: line items (item code, description, quantity, unit price, amount).
    - `GoodsReceiptExtraction`: PO reference and received line items.
  - Unknown fields forbidden (`extra="forbid"`), whitespace/blank strings normalized to `None`, GSTIN/currency uppercased, nullable missing/unreadable values, and every line row preserved in order.
  - `ExtractedDocument` uses a `document_type` discriminator; `ExtractionResponse` uses a typed nested union that produces OpenAI-compatible strict JSON schema (`anyOf`, no `oneOf`).
- Added provider-independent multimodal extraction layer:
  - `OpenAIExtractionProvider` reads the private document, detects PDF/JPEG/PNG signatures, sends the document as a base64 data-URL image or PDF `file` part to `chat.completions.parse` with a strict Pydantic response schema, treats document content/type hint as untrusted, and returns typed failures.
  - `MockExtractionProvider` provides deterministic invoice, PO, GRN, partial, and failure fixtures; PO/GRN uploads select their fixtures automatically in the worker.
- Switched `worker/main.py` to the new extraction pipeline: maps typed extraction results into existing form fields, persists raw structured output in the existing `raw_ocr` JSON column for compatibility, preserves line items, redacts mapped data through Presidio, and records typed failure codes.
- Updated retry API provider naming to `openai`/`mock` via `extraction_provider_name`, while keeping legacy `finguard/ocr/` modules intact.
- Added `MOCK_EXTRACTION_FIXTURE` and `EXTRACTION_TIMEOUT_SECONDS` settings (with legacy `MOCK_TEXTRACT_FIXTURE` fallback) and wired them through `.env.example`, `docker-compose.yml`, and Terraform worker environment/secret configuration.
- Updated frontend review UI:
  - Line-item item code is parsed, editable, persisted in corrections, and sent to PO/invoice endpoints.
  - Failure messages cover missing OpenAI key, invalid/failed multimodal extraction, document read/empty/signature errors, and mock failures.
  - Worker/API copy now says document extraction rather than OCR; line-row grids accommodate item code.
- Updated README provider, local/AWS configuration, and testing notes; updated Terraform variable descriptions.

### Changed files

- `packages/backend/src/finguard/extraction/schemas.py` (new)
- `packages/backend/src/finguard/extraction/normalize.py` (new)
- `packages/backend/src/finguard/extraction/provider.py` (new)
- `packages/backend/src/finguard/extraction/__init__.py` (new)
- `packages/backend/src/finguard/worker/main.py`
- `packages/backend/src/finguard/api/extractions.py`
- `packages/backend/src/finguard/config.py`
- `tests/test_extraction.py` (new)
- `tests/test_worker.py`
- `tests/test_extractions.py`
- `tests/test_config.py`
- `apps/web/src/app/workbench.tsx`
- `apps/web/src/app/globals.css`
- `.env.example`
- `docker-compose.yml`
- `infra/terraform/compute.tf`
- `infra/terraform/variables.tf`
- `README.md`

### Checks and results

- Backend checks in Docker `api` container against a fresh temporary database (`finguard_test_extraction`) with `LLM_PROVIDER=mock`, `OCR_PROVIDER=mock`, `EMBEDDING_PROVIDER=mock`, `OPENAI_API_KEY=`:
  - `alembic upgrade head` — passed.
  - `ruff check packages/backend tests` — passed.
  - `mypy packages/backend/src` — passed, no issues in 57 source files.
  - `pytest -q` — `117 passed, 1 skipped`.
- Frontend checks in Docker `web` container:
  - `npm run lint` — passed.
  - `npm run typecheck` — passed.
- `docker compose build api worker` — passed (installed `openai 2.54.0`).
- OpenAI SDK smoke test inside the built worker image with a mocked HTTP transport (no live network call):
  - `chat.completions.parse` accepted `ExtractionResponse` as strict JSON schema (`json_schema`, `strict: true`, `anyOf`, no `oneOf`).
  - PDF upload serialized as a base64 `file` part and the response was parsed into `InvoiceExtraction` with line items.
- Live OpenAI multimodal smoke test through the rebuilt worker image using local `.env` (`LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`) against the repository sample PDFs (no AWS services involved):
  - `test_assets/Tax Invoice INV-VOS-2026-4418.pdf` → `InvoiceExtraction`, invoice `INV-VOS-2026-4418`, total `466100.00`, 4 line items.
  - `test_assets/Purchase Order PO-2026-0842.pdf` → `PurchaseOrderExtraction`, PO `PO-2026-0842`, 3 line items with item codes/prices/amounts.
  - `test_assets/Goods Receipt Note GRN-2026-1109.pdf` → `GoodsReceiptExtraction`, GRN `GRN-2026-1109`, PO reference `PO-2026-0842`, 3 received line items.
- `git diff --check` — passed.

### Decisions

- Preserved the legacy `finguard/ocr` adapters and tests; the worker extraction path now exclusively uses the multimodal provider selected by `LLM_PROVIDER` (`openai` or `mock`) to avoid unnecessary module churn.
- Kept raw structured model output in the existing `ExtractionRun.raw_ocr` column and kept the existing normalized `effective_data` form contract so validation, reconciliation, and corrections continue to work without a migration.
- Amount/quantity normalization accepts currency symbols/commas and converts non-numeric or non-finite values to `None` rather than letting unreadable values into deterministic checks.
- Document type is inferred from the document; the uploader type is passed only as a weak hint to the model. Human verification and approval remain separate backend operations.

### Limitations and notes

- The live OpenAI smoke test invoked the extraction provider directly against sample PDFs; a full upload → SQS → worker → browser E2E run with live OpenAI was not executed. Queue/UI persistence paths are covered by the automated mock-provider workflow tests.
- No browser automation was available for visual verification of the updated line-item grid; frontend lint/typecheck passed.
- The repository has no `docs/ROADMAP.md` file despite `AGENTS.md` referencing it, so this work followed the existing branch and README scope.
- The local persistent database already contains documents, so `test_documents.py` (which asserts an empty `documents` table) only passes against a fresh test database; checks above used a temporary database and dropped it afterward.

### Next action

- User review/approval (including optional browser verification of the review UI and a full local upload-to-extraction run using the rebuilt worker). Stop before the next milestone.


- Follow-up: extraction rows use status `processing` (not only `queued`/`running`). The first polling fix stopped as soon as the document became `stored` while extraction was still `processing`, so the form stayed empty until refresh. Polling and the processing-card/stage checks now treat `processing` as active too.

**Checks after follow-up:** frontend lint and typecheck passed; `web` responds 200.

### Invoice line removal

- Added a per-line Remove button to the invoice line editor so OCR-misread invoice lines can be deleted. Line numbers renumber after removal; removed/edited lines persist via Save corrections. Reconciliation is disabled when no invoice lines remain, with an inline hint. Responsive grid updated in `apps/web/src/app/globals.css`.

**Checks:** frontend lint and typecheck passed; `git diff --check` passed.

### Frontend rebrand to Weesil

- Replaced user-visible "FinGuard" branding in the web app with "Weesil": browser title, splash/login/sidebar brand names, sign-in copy, footer, decision note, and API-unavailable error message; brand mark letter changed from F to W. Internal module/package names and the session-storage key were left unchanged.

**Checks:** frontend lint and typecheck passed.

### Preserve invoice corrections when rerunning checks

- Rerunning reconciliation (or validation) now silently saves pending extraction/line corrections first, then refreshes the detail panel from the updated extraction, so edited or removed invoice lines are no longer reset by the follow-up reload.

**Checks:** frontend lint and typecheck passed; `git diff --check` passed.

### Goods receipt PO matching dropdown fix

- GRN review now resolves the matching purchase order from the edited/extracted PO number with case-insensitive, trimmed matching (also considering live field edits). This keeps the "Match PO line" dropdown populated immediately after OCR polling without a full page refresh.

**Checks:** frontend lint and typecheck passed.

### Even UI blocks across cases and review pages

- Cases page top grid now uses two equal-width columns with stretched cards; the Upload panel stretches to match the Cases panel height.
- Invoice review uses equal-width main/aside columns; non-invoice (PO/GRN) review uses a single full-width column so the evidence card no longer leaves an empty strip on the right.
- Admin panels stretch to equal height. Grids collapse to one column at tablet/mobile widths.

**Checks:** frontend lint and typecheck passed; `git diff --check` passed.
