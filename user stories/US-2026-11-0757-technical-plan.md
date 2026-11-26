# US-2026-11-0757 — Remove Variation Order taxes

Revised implementation plan. The historical correction will run as a Frappe patch before DocType sync. [User story and acceptance criteria](US-2026-11-0757.md)

The current worktree still has the first implementation. Replace its operator apply command and recurring migration guard with the patch below. Keep the live changes that pass review and fix the discount regression. Update the operator runbook when the new commands exist.

## Phase 1 — Fix the amount calculation boundary

- Keep one tax-free amount calculation for live Variation Orders (VOs) and the patch. Pass copied headers and item rows to Frappe when building a calculation document. Frappe adds `doctype` to child inputs in place.
- For Retroactive Change Rate, use the saved revised quantity and rate. For other supported types, use signed variation values. Exclude Provisional Sum rows. Keep aggregate base rounding for variation-based VOs and per-row FX rounding for Retroactive Change Rate.
- Preserve independent discounts. Follow native percentage precedence when both discount fields are set. Use one discount allocation to derive the header totals and live item net amounts and rates, including base amounts. The patch writes header totals only and preserves historical item amounts.
- Use the stored conversion rate and rounding choice. Derive outstanding from the new grand total and stored advance. Generate amount-in-words fields once in each relevant path. Use one site-language context for patch preview and apply.
- Keep the VO tax fields, mappings, client setup and Aljar tax validation removed in the revised schema and runtime. Keep the Aljar invoiced-item guard and the contract and invoice tax paths. Native Submit and Cancel still recalculate the contract's own deduction.

The checkout supports five VO types in the form. The amount calculation can also use signed values for existing records of other variation-based types. A new VO lifecycle is outside this story.

## Phase 2 — Deliver historical correction as a pre-sync patch

1. Add `fabrica_construction.patches.v0_0_5.correct_variation_order_taxes` under `[pre_model_sync]` in `patches.txt`. Its `execute()` is the only production apply entry point.
2. Keep one administrator-only preview function for `bench --site STAGING_SITE execute`. Have it use the same discovery and calculation as the patch. It writes a private audit file and makes zero database writes. It does not register a Patch Log entry.
3. Select Draft, Submitted and Cancelled VOs in name order. Page the scan by name and load the relevant header, item and tax rows in bounded batches. Check calculated totals even when a VO has no remaining tax rows.
4. Build a proposal from stored values. Keep the database snapshot immutable. Read the existing tax fields before model sync and scope tax rows by `parent`, `parenttype = 'Variation Order'` and `parentfield = 'taxes'`.
5. For each affected VO, save its before and proposed values to the private audit before writing. Recheck its snapshot under lock. Delete the scoped tax rows, clear the retired tax fields and update the allowed totals in one transaction. Preserve document and item modification metadata.
6. Reread the result before commit. Verify that tax values are clear, totals match the proposal, and identity, workflow, status, links and non-tax item values match the baseline. Roll back that VO if any check or write fails. Keep successful VO commits on retry. The patch changes only VO headers, their obsolete item tax fields and their tax rows. It does not run lifecycle hooks.
7. Report every selected name and status plus affected, completed, unchanged and failed counts. Keep compact entries for unchanged VOs. Record completion after each affected VO commits. Reconcile interrupted entries by comparing the stored result with the audit proposal.
8. After examining the candidates, raise if any VO failed. Normal migration then stops before schema sync. Retry with the same patch. Previously completed VOs are unchanged and failed VOs are reconsidered. When all records pass, Frappe records success in Patch Log and proceeds to schema sync.

Per-VO commits intentionally preserve earlier verified corrections if a later VO fails. Frappe owns the final Patch Log commit. Remove the public apply flag and the `before_migrate` scan. Do not add a second completion marker or a custom resume command.

Normal migration runs the patch before syncing the schema. This checkout can proceed to schema sync after a failed patch when an operator uses `--skip-failing`. Use plain `bench --site STAGING_SITE migrate` for this release and verify the successful Patch Log entry before resuming writes. [Frappe migrations](https://docs.frappe.io/framework/user/en/database-migrations) · [Local patch handler](../frappe-bench/apps/frappe/frappe/modules/patch_handler.py#L157)

## Phase 3 — Verify acceptance on disposable staging

Capture complete named VO records and linked contracts, BOQs, later VOs, invoices, payments, allocations and ledgers before the upgrade. Use the captured record names to compare the same records after the patch.

| Criterion | Required evidence |
| --- | --- |
| **1. Create and Save** | Exercise OLD DATA on and off through direct and actual queued creation. Verify the tax fields are absent. Save quantity 2 at rate EGP 100. Reopen and check variation quantity 1 and net and grand totals of EGP 100. |
| **2. Submit and Cancel** | Use the configured approval actions. Check the VO stays at EGP 100. Contract quantity, gross, deduction and final total must move from `1 / 100 / 5 / 95` to `2 / 200 / 10 / 190` and back. |
| **3. Historical correction** | Test EGP 100, −100 and 0 in each of the three statuses. Assert these literal expectations independently of the calculator. Compare persisted amounts to the actual preview audit. Verify base, rounding, outstanding and words fields. Compare VO history and all linked records to the snapshots. Allow each VO only its own planned cleanup and totals change. |
| **4. Recovery and repeatability** | Inject failure after the real tax-row delete and assert that the seam ran. Verify rows and totals roll back together, the failure appears in the report, and schema sync stops. Retry and verify completion, zero proposed changes on a new preview, and no patch replay on the next migration. Keep the separate native Submit fault after the first actual contract-item save and verify the Draft, contract, BOQ and logs roll back. |
| **5. Dependency and amount rules** | Trace the actual direct and background flows and the shared helper boundary used by Aljar. Check the permitted submitted-update hook with its real invoiced-item guard. Verify signed and zero amounts, Retroactive EGP 200 at quantity 2 and rate 100, Provisional Sum exclusion, and discounted live header and item agreement. Confirm invalid blank tax links fail for contracts and invoices, and matching links preserve those rows. |

Use a constructor-aware regression to verify that a proposal leaves its input snapshot intact. Test a first successful migration, a failed patch and retry, and a later migration after changing the session language. The later migration must skip the recorded patch without reading historical totals.

## Phase 4 — Measure and release

- Use the same independent timing script on both revisions. Compare Create and Save at typical and large item counts. Record elapsed time and SQL counts. Measure actual queue wait separately from worker execution. Keep the worksheet or script independent of the new patch modules.
- Measure preview and the first patch on a representative restored copy. Record affected records per second, SQL counts, peak memory, audit size and the longest affected-VO transaction. Confirm unchanged records incur no write transaction or full after snapshot.
- Pause VO writes and drain old workers. Take a backup and review the preview. Run plain migration and verify the patch audit and successful Patch Log entry. Smoke test the synced schema before resuming writes.
