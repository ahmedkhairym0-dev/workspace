# US-2026-11-0826 — Consistent Construction percentage entry

Status: Original patch and approved fuel formula compatibility implemented. Revised AC1–11 coverage added. No migration or deployment has run.

Source: [US-2026-11-0826, revised criteria 1–11](US-2026-11-0826.md).

## Goal

Use one percentage convention across Construction, Consultation, Design, BOQ, and Construction-owned purchasing controls:

| Entered number | Percentage | Result against a base of 1,000 |
| --- | --- | --- |
| `10` | 10% | 100 |
| `2.5` | 2.5% | 25 |
| `0.1` | 0.1% | 1 |

Display a consistent `%` indicator. Preserve the value through inline editing, expanded rows, dialogs, saving, reopening, and spreadsheet transfers.

Keep each field's existing calculation basis, precision, limits, dependencies, and edit permissions. A test value remains subject to that field's existing limits.

## Diagnosis

The inspection found fraction-based behavior in Purchase Order payment schedules and two formula-preview popups.

In [purchase_order.js](../frappe-bench/apps/fabrica_construction/fabrica_construction/public/js/doctype/purchase_order.js), the `Payment Schedule.invoice_portion` handler calculates:

```javascript
const payment = grand_total * portion;
```

This makes `0.1` produce 10% of the total. Entering `10` against 1,000 produces 10,000 before saving.

ERPNext's server already calculates `grand_total * invoice_portion / 100` in `erpnext/controllers/accounts_controller.py`. The custom client calculation disagrees with the server.

The Construction Contract and Contract Addendum **Check Equation** popups also requested a decimal `advance_precent`, such as `0.10` for 10%. This appeared during implementation's popup coverage review.

Both popups accept percentage points through a `Percent` control. They divide `advance_precent` by 100 once in the preview request. Fuel conversion follows the formula's stored convention on the server.

Revised AC6 requires `{cwv} * {fuel_percent}` to turn an input of 10 into 100 against a base of 1,000. This now works for new and edited formulas.

The approved rule preserves existing saved formulas and applies automatic fuel conversion to new or edited formulas. A hidden saved convention distinguishes these cases. No magnitude-based inference or formula rewrite has been added.

The other issue is presentation. Some percentage fields use `Float`, while others use `Percent`. A `Float` definition alone does not prove fraction-based arithmetic.

The installed Frappe source aliases `ControlPercent` to `ControlFloat`. It preserves numeric input without scaling. Its read-only `Percent` formatter appends `%`. Changing metadata alone therefore does not add an indicator inside an editable input.

## Field inventory

Static metadata contains 74 `Percent` fields across 28 app-owned DocTypes. It also contains these 12 pure percentage fields declared as `Float`:

| DocType | Field | Current visibility |
| --- | --- | --- |
| Construction Contract | `additional_discount_percentage` | Visible |
| Construction Invoice | `additional_discount_percentage` | Visible |
| Contract Addendum | `additional_discount_percentage` | Visible |
| Variation Order | `additional_discount_percentage` | Visible |
| Design Contract | `additional_discount_percentage` | Hidden |
| Consultation Contract | `additional_discount_percentage` | Hidden |
| Design Contract Item | `discount_percentage` | Hidden |
| Design Invoice Item | `discount_percentage` | Hidden |
| Consultation Contract Detail | `discount_percentage` | Hidden |
| Consultation Invoice Detail | `discount_percentage` | Hidden |
| Design Contract Term | `percentage` | Visible |
| Construction Milestones | `percent_complete` | Read-only |

Milestone completion has precision 2. Its generator uses `-1` for undefined completion. Preserve this existing behavior.

The following controls have conditional units. Do not permanently convert them to `Percent`:

| Field | Locations | Unit selection |
| --- | --- | --- |
| `margin_rate_or_amount` | Construction Contract Items, Construction Invoice Items, Contract Addendum Item, Variation Order Items, Variation Order Construction Contract Item, BOQ Variation Order Items | `margin_type`: Percentage or Amount |
| `discount` | Construction Contract Terms | `discount_type`: Percentage or Amount |
| Tax-row `rate` | Shared tax tables used by Construction documents | Existing charge type determines whether the value is a percentage |

`Price Variance Child.contract_ratio` directly multiplies quantities. The source treats it as a coefficient. Leave it unchanged unless its business meaning is confirmed as a percentage.

### Existing correct paths

| Path | Inspected behavior | Action |
| --- | --- | --- |
| Construction contract advance | Calculates `net_total * advance_percent / 100` | Preserve arithmetic |
| Construction invoice paid/progress | Divides percentage inputs by 100 | Preserve arithmetic and bases |
| BOQ resource ratios and scrap | Uses percentage points and divides by 100 | Preserve arithmetic |
| Consultation rate increase | Divides the increase by 100 | Preserve arithmetic |
| Material allocation | Calculates `po_total * allocation_percent / 100` | Preserve service and validation |
| Material deduction | Saves the deduction percentage unchanged; its consumer divides by 100 | Preserve stored values |
| Design payment terms | Calculates `total * percentage / 100` | Correct display metadata only |
| Design progress and advance allocations | Divide percentage inputs by 100 | Preserve arithmetic |
| Design spreadsheet transfer | Retains numeric values and updates existing rows by identifier | Add round-trip coverage |
| Construction and Design Cash Advance | Save raw deduction values such as `2.5` | Verify display and persistence |
| Payment Request deduction | Already `Percent`, visible, and read-only in app customization | Verify deployed metadata |
| Design Invoice submission | Updates outstanding amounts without GL posting | Preserve the submission boundary |

No generic below-one scaling was found in the reviewed app paths. The formula-preview coefficient boundary is explicit. These findings do not establish staging customizations' effective metadata or behavior.

## Recommended implementation

### 1. Correct the payment-schedule formula

Change the existing expression in `public/js/doctype/purchase_order.js` to:

```javascript
const payment = grand_total * portion / 100;
```

Preserve the existing total basis and handler structure. Do not modify ERPNext core or rescale saved schedule portions.

### 2. Normalize visible percentage controls

Change the six visible pure-percentage `Float` fields listed above to `Percent` in their app-owned DocType JSON files.

Keep hidden compatibility fields hidden. Check whether existing Construction scripts expose any of them before deciding whether their control metadata also needs adjustment.

Use `(%)` consistently in percentage input labels and grid headers where an indicator is missing. This includes existing `Percent` fields and dialog controls. Use native percentage formatting for read-only values.

Apply the same convention to forms, inline grids, expanded rows, and popups. Preserve field names and all other metadata properties.

For purchasing screens, use the app's existing `doctype_js` extensions and supported form/grid APIs. Keep display changes scoped to the relevant Construction controls.

### 3. Preserve conditional units

Update indicators through the existing mode-change handlers for mixed percentage/amount fields. Show `(%)` only in percentage mode.

Preserve amount inputs, existing values, and calculations when switching modes. Keep percentage and amount modes in the coverage checklist.

### 4. Preserve historical meaning

Do not add a historical multiplication/division patch. The inspected generated deduction, allocation, and Cash Advance values already use percentage points.

Do not infer units from numeric magnitude. In particular, never convert a value below 1 to a larger percentage automatically.

Before staging deployment, record displayed percentages and calculated amounts on representative existing draft and submitted records. Compare the same records after deployment.

If that comparison reveals an actual legacy fraction-valued field, investigate its producer and consumers separately. Define a field-specific correction before changing historical values.

### 5. Preserve existing validation and accounting

Keep allocation deduction limits of greater than 0 and at most 100.

Keep Design payment terms' existing 1–100 limit. A `0.1` input there remains invalid; it must not become 10%.

Do not impose a universal 0–100 limit. Preserve each field's business rules, precision, permissions, and calculation basis.

Keep Design Invoice's existing submission behavior. This story does not add accounting entries.

## Change boundaries

All application changes belong in `fabrica_construction`.

| File or area, relative to the app root | Planned responsibility |
| --- | --- |
| `fabrica_construction/public/js/doctype/purchase_order.js` | Fix schedule arithmetic; normalize relevant purchasing/dialog indicators |
| Six visible percentage DocType JSON definitions | Change `Float` to `Percent`; preserve remaining metadata |
| Existing Construction, Consultation, Design, and BOQ percentage metadata | Add missing percentage indicators to labels and headers |
| Existing Construction and Design Cash Advance dialog definitions | Normalize labels where needed |
| Construction Contract and Contract Addendum Check Equation dialogs | Accept plain advance percentages; convert once to the existing formula coefficient |
| Existing mixed-unit row handlers | Update the indicator according to the selected mode |
| `fabrica_construction/public/js/percentage_fields.js` and existing app CSS | Scope mixed-unit row indicators and purchasing schedule labels without changing numeric values |
| JavaScript `sheet_utils.cleanHeader` and Python `utils.data.clean_header` | Read the final field identifier after labels that contain `(%)`; preserve spreadsheet column identities |
| Existing JavaScript and Python tests | Cover changed behavior and correct paths that must remain correct |
| Field-and-screen coverage checklist | Link every percentage control to its procedure and recorded outcome |

Changes to allocation service arithmetic, spreadsheet conversion, Cash Advance persistence, or Design accounting are not justified by the inspected code.

This plan adds no dependency, per-row database query, document-wide numeric conversion, or global percentage control override. Native saves reuse their existing before-save snapshot. Amendment or explicit recalculation can load one source parent when needed.

### Approved fuel formula compatibility

1. Store hidden read-only `fuel_percent_as_factor` checks on contract and invoice variance rows. Default `0` preserves existing formulas.
2. Compare formula text with its saved row or copied source. New or changed formulas use mode `1`; unchanged formulas retain their saved mode.
3. Convert fuel percentage points to a factor once for mode `1`, in both equation previews and production invoice calculations. Preserve stored inputs.
4. Copy the mode with invoice formula history. Later contract changes must not change the meaning of that saved history.
5. Preserve unchanged formulas copied through Amend or Addendum. Editing and reverting before saving restores the original mode.
6. Ignore the new zero-valued convention field when fingerprinting old Addendum snapshots. Mode `1` remains part of the fingerprint.

The focused Python helper is `services/price_variance_percentages.py`. The matching client helper remembers saved formula text and mode for editor transitions. Existing generic formula evaluation remains unchanged.

## Verification and coverage checklist

Use the story's staging setup and record-reuse rules. The outcomes below are expected results, not recorded passes.

| Coverage | Executable procedure | Expected result | Recorded outcome |
| --- | --- | --- | --- |
| AC1: Advance Percent | On the prepared draft, enter `10`, `2.5`, then `0.1`. Leave the field, save, and reopen after each input. | `10%`, `2.5%`, `0.1%`; amounts `100`, `25`, `1` | Not run |
| AC2: Additional Discount Percentage | Use a separate fresh draft. Select Net Total; enter `10`, `2.5`, `0.1`, saving and reopening each time. | Same percentages; discounts `100`, `25`, `1` against the original 1,000 basis | Not run |
| AC3: Construction Cash Advance | Prepare the story's configured advance and prerequisite invoice. Use fresh records for deduction `10`, `2.5`, `0.1`; request amount `100`. | Read-only saved deductions unchanged; requested amount remains `100`; request creation applies no recovery | Not run |
| AC4: Allocation dialog | Allocate `10` with deduction `2.5`; move between editors and confirm. Repeat allocation `0.1` on a fresh order. | Allocation amounts `100` and `1`; deduction `2.5%`; previous allocation displays correctly | Not run |
| AC5: Payment schedule | On a fresh draft totaling 1,000, enter `10/90`, `2.5/97.5`, `0.1/99.9`. Check immediately and after save/reopen. | Amounts `100/900`, `25/975`, `1/999`; portions total `100%`; amounts total `1,000` | Not run |
| AC6: Equation previews | Test bare `{cwv} * {advance_precent}` and `{cwv} * {fuel_percent}` in both parent popups. Compare legacy formulas separately. | Inputs `10`, `2.5`, `0.1` produce `100`, `25`, `1`; preserve existing formulas | Simulated checks passed; staging not run |
| AC7: Design grid | Map a fresh invoice; Qty `1`, Rate `1,000`, percentage `10`; save and reopen. | Current Progress `10%`; Current Amount `100` | Not run |
| AC8: Design expanded editor | Reuse AC7's draft. Enter `2.5` then `0.1`, switching editors and saving/reopening. | Same percentages in both editors; amounts `25`, `1` | Not run |
| AC9: Design spreadsheet | Reuse AC8's draft; round-trip plain numbers `10`, `2.5`, `0.1`. Also check all existing percentage transfer paths. | Same identities and source references; percentages unchanged; amounts `100`, `25`, `1` | Not run |
| AC10: Historical meaning and full coverage | Compare baseline draft/submitted records and formulas. Execute all remaining checklist rows, including Design Cash Advance. | Existing meanings, amounts, precision, limits, visibility, dependencies and permissions remain intact | Not run |
| AC11: Design native Save and Submit | Reject Save at `101`, reload persisted `0.1`, then submit amount `1`. Separately inject `101` only in memory before native Submit. | Exact upper-bound rejection; valid decimal submission; rejected Submit leaves saved draft `10% / 100` and capacity unchanged after rollback | Not run; native workflow tests authored |
| Other editable percentage controls | Open each recorded screen. Enter `10`, `2.5`, and `0.1` where allowed. Leave the field, switch editors, apply dialogs, save, and reopen. | Same numeric percentage in every editor; calculation matches that field's recorded basis | Not run |
| Read-only percentage controls | Generate each value through its existing business flow. Open parent forms and expanded rows. | Correct percentage indicator; same generated value, precision, and permissions | Not run |
| Mixed-unit controls | Test percentage mode against a known basis. Switch to amount mode and repeat with a known amount. Reopen both cases. | Correct indicator and interpretation for each mode; no unintended rescaling | Not run |
| Existing field-specific limits | Repeat boundary cases for each field, including Design term `0.1` and `101`. | Existing rejection rules remain effective | Not run |

During implementation, expand the grouped coverage into one row per field and screen. Record the DocType, field name, editor, procedure reference, inputs, basis, expected percentage, expected result, and outcome.

Read-only controls must retain their permissions. Hidden controls must retain their visibility. If a hidden field is exposed by existing app behavior, include that screen explicitly.

Extend existing tests instead of creating a new testing framework:

- `fabrica_construction/tests/test_purchase_order_material_allocation.js` for dialog values and validation.
- Existing Python material allocation tests for saved amounts and deduction values.
- `fabrica_construction/tests/test_design_sheets.js` for spreadsheet values and row identity.
- `tests/test_design_billing.cjs` for client progress calculations.
- `fabrica_construction/fabrica_construction/doctype/design_invoice/test_design_invoice_workflow.py` for native save and submission.
- Existing Design advance tests for request persistence and recovery calculations.
- A focused payment-schedule case for immediate amounts and save/submit consistency.

## Current validation status and risks

Implementation is in the app source. The detailed [field-and-screen checklist](../frappe-bench/apps/fabrica_construction/docs/percentage-entry-coverage.md) records staging procedures and outcomes.

Simulated validation passed all 10 focused isolated Node scripts, including 154 named tests. These cover metadata, mixed units, schedule arithmetic, formula previews, Design billing, and spreadsheet identity.

That result records the original patch. Revised checks additionally passed two isolated Node scripts, 12 mocked cash-advance/allocation Python tests, and two isolated Design controller tests. No site or database access was used.

Native Design Save and Submit regression tests are authored but unexecuted. Existing `validate()` already rejects 101% on both native paths, so no duplicate runtime validator was added.

After the fuel compatibility change, all 10 isolated Node scripts passed again. They now include 156 named checks. The new Python compatibility suite passed 12 simulated tests, including preview/production agreement, copied history, Amend, Addendum, and legacy fingerprints.

Broader isolated Python verification passed 63 simulated methods, including the new compatibility suite and existing Addendum, invoice variance, and formula-engine cases. Database calls and site context were mocked; the native Frappe site harness was not run.

The Python header parser passed six isolated assertions without importing Frappe or accessing a site. Changed Python and JavaScript files passed syntax checks. `git diff --check` passed.

Spreadsheet labels now include `(%)` where needed. Both shared header parsers read the final `(fieldname)` instead of the first parentheses group.

Browser, staging, database persistence, asset build, migration, and deployment checks remain pending. No core code or historical values were changed.

Staging customizations may add or expose controls beyond the static inventory. Historical comparisons require a pre-deployment baseline. The Contract Ratio coefficient remains outside the percentage change unless its business unit is confirmed.
