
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
