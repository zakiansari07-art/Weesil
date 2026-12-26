# Project Status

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
