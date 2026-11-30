# Alqamzi zero-quantity promotion plan

Run these four phases in separate execution rounds. Review the result of each phase before starting the next.

## Verified source history

The `fabrica_construction` pipeline maps Alqamzi Stage to `develop-no-acc`. The local source and remote-tracking references both point to `86cc6fac`. The locally available target references are `upstream/develop` at `0c6bb6f1` and `upstream/master` at `d29a75ed`. Local `develop` at `13f730d7` is two commits behind its remote-tracking reference. The server and the deployed Stage revision still need verification before execution.

All 21 listed commits are reachable from `develop-no-acc`. Their supplied order matches the source history. The dates below show when each MR entered the source branch. Commits inside each row appear oldest first.

| Date in 2026 | Story | Source MR and merge | Supplied commits in order | Business change |
| --- | --- | --- | --- | --- |
| Nov 2 | US-2026-08-0274 and US-2026-08-0287 | !1957 · `6b1690d7` | `db9dac5f`, `ab2e5490`, `353b45ba`, `9c3294bc`, `21bec096`, `21c77f1f`, `f27b8bc1`, `492986e8`, `0f5801f2` | Introduce separate BOQ and Contract zero-quantity tables. Add VO activation, cancellation, and follow-up fixes. |
| Nov 10 | US-2026-08-0274 | !2025 · `b075f749` | `5f50aea2` | Map zero-quantity Contract rows into invoices and support billing. |
| Nov 10 | US-2026-08-0274 | !2037 · `7a50bf2b` | `c7fbb9a3` | Apply saved BOQ and Contract settings, mapping, and sorting. |
| Nov 16 | US-2026-11-0406 | !2099 · `a031bc66` | `b3347260`, `fab27ac1`, `491c59dd` | Move to the standard item tables and remove the separate tables and special VO flow. |
| Nov 16 | US-2026-11-0406 | !2100 · `6017b0b2` | `01ab9a57` | Correct quantity validation for reversal items. |
| Nov 17 | US-2026-11-0406 | !2107 · `5d9e4db6` | `0533d973` | Correct item mapping and shared allowance validation. |
| Nov 23 | US-2026-11-0685 | !2124 · `49d4863f` | `f0d701c1`, `cf262587`, `aef897d8` | Allow eligible unchanged zero-quantity rows in standard Contract VOs. |
| Nov 26 | US-2026-11-0812 | !2144 · `bf57c65f` | `134752a4`, `d94de01c` | Preserve cumulative billing. `d94de01c` is the feature branch’s merge from `develop-no-acc`. |

US-2026-08-0287 has no separate MR in the supplied list. !1957 implements its BOQ and Contract VO scope. The history also shows !2007 (`84e412d5`, merged Nov 8 as `cb3c5850`) on a branch named for both August stories.

Review these additional source changes in Phase 1. Record whether each surviving business rule is already present, needs a port, or belongs to an unapproved dependency.

| Date in 2026 | History found | What to check |
| --- | --- | --- |
| Nov 4 | `d1e4266d` | Legacy form display and row controls for `items_with_zero_qty`. |
| Nov 8 | !2007 · `84e412d5` | Legacy Contract form controls that followed !1957. |
| Nov 16 | `c240ee43` | Deduct previous overbilling in cumulative invoices. `develop` contains `52b759ac`. |
| Nov 17 | `0cf5bf7a` | Validate BOQ scope during Contract upload. `develop` contains `11e8e98d`. |
| Nov 22 | `d96ebffb` | Restore billed quantities, amounts, and percentages after cumulative cancellation. Compare with the target’s billing history. |
| Nov 22 | !2123 · `f4b594d7`, merged as `803f13f0` | Allow unchanged billed zero rows in Addendum uploads. Confirm scope and dependencies before bringing over this rule. |

## Phase 1 — Port the changes for `develop`

1. Refresh the three source and target references. Record full commit IDs and compare the deployed Stage revision if available.
2. Create an isolated branch from the refreshed `upstream/develop`. Use it as the `develop` candidate for Phase 2.
3. Build a disposition list for all 21 supplied commits and the related history above. Record the target evidence for each disposition.
4. Compare the current source behavior with the `develop` implementations already merged through !2098 (`6ccc5df3`), !2125 (`87140927`), and !2145 (`8322c910`). Check their final code because later merges can change prior behavior.
5. Port missing business changes in dependency order. Keep `develop`’s `services/boq/` structure, Accounting hooks, and target calculations. Review upload and mapping, VO validation, invoice history, shared allowance, GL, and cancellation at their existing entry points.
6. Compare `d94de01c` against its second parent, which is the merged `develop-no-acc` base. Use the eight-MR history and the final !2144 diff to trace the intended changes. The first-parent diff spans 44 files and includes unrelated Stage work.
7. Review the candidate diff against its base. Check that it preserves target-specific tax, advance, payment, Cost Plus, and billing behavior where the zero-quantity work overlaps.

**Phase result.** Produce a `develop` candidate, or identify the base itself if it already meets the requirements. Record the base, candidate, source-to-target commit mapping, conflicts resolved, and any scope decisions. Review before moving to Phase 2.

## Phase 2 — Verify the `develop` candidate

1. Use an isolated test site matching the `develop` dependency and configuration set, including `fabrica_accounting`. Record the candidate commit, app revisions, and test configuration.
2. Run the migration check and the full verification checklist below. Compare any failure against the pinned `develop` baseline to identify its origin.
3. Check the Git diff for unresolved paths, conflict markers, whitespace errors, and unrelated changes. Review accounting, tax, advance, and billing regressions where the port overlaps existing code.
4. Record all results and obtain approval for the validated `develop` revision. If Phase 1 produced a delta, submit it for `develop` integration after review. Pin the approved `develop` revision for Phase 3.

**Phase result.** Every applicable criterion passes. Report suite totals, skips or blockers, expected validation rejections, and evidence for each story. Recheck the affected suite if integration changes the verified code.

## Phase 3 — Port from `develop` for `master`

1. Create a source branch from the approved `develop` revision and a target branch from the refreshed `upstream/master`. Record both bases.
2. Use the Phase 1 disposition list to identify all approved zero-quantity changes on the `develop` source branch. Include behavior already in `develop` before Phase 1.
3. Compare those changes with `master`. The local `master` reference lacks the single-table cleanup patch and related zero-quantity test files. Master-specific versions of the changes in !2124 and !2144 exist on feature branches. Compare their patches with the validated behavior, current target, and dependencies before reuse.
4. Carry over only the missing zero-quantity changes. Keep the target branch based on `master`. Preserve its retroactive rate changes, prior billing history, and scope-change and overbilling corrections, including `f3cebff7`, `1744b91b`, and `84c3ff3d` where they overlap.
5. Review the complete target diff and record the source-to-target mapping, resolved conflicts, and patch dependencies. Keep the candidate ready for a later Merge Request to `master`.

**Phase result.** Produce a `master`-based candidate with the approved business behavior from `develop`. Review before moving to Phase 4.

## Phase 4 — Verify the `master` candidate

1. Use an isolated test site matching the `master` dependency and configuration set. Start from the `master` schema and verify the migration on an isolated copy.
2. Repeat the full verification checklist against the `master` candidate. Compare failures against the pinned `master` baseline.
3. Repeat the Git checks. Compare the acceptance results with Phase 2 and verify the target’s specific billing and accounting paths.
4. Record the final branch, base, candidate commit, test evidence, and any remaining blockers. Review the results before opening the later Merge Requests.

**Phase result.** Every applicable criterion passes and the candidate diff contains the approved scope. Return the MR-ready branch details and evidence.

## Verification checklist for Phases 2 and 4

Run the full Construction Python suite, including site-backed integration tests, and all repository JavaScript test files. Run applicable CI checks for the target. Exercise Desk, the background worker, migration, and accounting with the story fixtures. Record passed, failed, skipped, and blocked cases and their evidence. Report expected validation errors as passes when the rejection and unchanged state match the criterion.

Test both a clean schema and an upgrade copy. The cleanup patch drops `tabBOQ Zero Qty Item` and `tabConstruction Contract Zero Qty Item` without copying their rows. Check legacy row counts and source links before migration. If either table has rows, resolve and verify how to preserve them before running the drop. After migration, verify the active rows and links, patch registration, and removal of stale runtime references. Review worker, application, and migration logs for unexpected errors.

Use each story below as the full checklist. Record one result per criterion and negative variant on each target. For each superseded criterion, record the replacement rule and its test result. Use the source history to trace the old behavior.

| Story | Acceptance coverage to record |
| --- | --- |
| [US-2026-08-0274](user%20stories/US-2026-08-0274.md) | Test setting on and off, zero and negative validation, mixed and all-zero BOQs, Contract mapping and upload, duplicate source references, totals, and positive-row regression. Record the old label, separate tables, row movement, and read-only legacy controls as superseded by US-2026-11-0406. |
| [US-2026-08-0287](user%20stories/US-2026-08-0287.md) | Test standard BOQ and Contract VO updates, source identity, duplicate avoidance, remaining quantities, totals, and cancellation. Record the special VO types, restricted movement forms, zero-row removal prompt, and movement reversal criteria as superseded by US-2026-11-0406. Verify eligible unchanged zero rows under US-2026-11-0685. |
| [US-2026-11-0406](user%20stories/US-2026-11-0406.md#test-setup--validation-matrix) | Run the full single-table lifecycle. Verify the saved setting, BOQ-to-Contract-to-Invoice mapping, legacy schema cleanup, zero contribution to Contract totals and taxes, positive billed amounts, shared allowance, balanced GL, and cancellation. Cover reversal rules and immediate and background creation. Apply the later US-2026-11-0812 requirements to cumulative invoice rows. |
| [US-2026-11-0685](user%20stories/US-2026-11-0685.md) | Test Save and Submit with and without prior billing. Test each rejection variant independently with the saved setting off, a nonzero VO row, a nonzero Contract row, and a nonzero BOQ row. Verify linked quantities, posted invoices, and billed balances. |
| [US-2026-11-0812](user%20stories/US-2026-11-0812.md#acceptance-criteria) | Run all eight criteria, including first billing, unchanged history, quantity increases, paid and progress changes, cancellation order, reversal, worker and browser parity, non-cumulative billing, and Save and Submit allowance boundaries. Verify the story’s GL, outstanding balance, and quantity and amount checkpoints. |

Also test cancellation balance restoration and BOQ scope validation found in the history review. If the Addendum rule is in the approved scope, test round-trip upload of unchanged billed zero rows and the rejection of invalid edits.

## Round 1 execution record

The Git server confirmed the three branch tips below. The running Stage revision remains unverified.

| Reference | Verified commit |
| --- | --- |
| `develop-no-acc` | `35191cdfc53bf61eaf45e5d23fdfd9d90ec3e8b9` |
| `develop` | `0c6bb6f15579bda534eb618f85c5e10970f60158` |
| `master` | `d29a75ed9a4df64bc674ec43b3f1d9c4cdb194b4` |

The candidate is the uncommitted patch on `port/alqamzi-zero-qty-develop` in `frappe-bench/worktrees/alqamzi-zero-qty-develop`. Its base is the verified `develop` tip. The shared branches and the active `develop-no-acc` checkout remain untouched.

| Supplied commits | Candidate disposition |
| --- | --- |
| `db9dac5f`, `ab2e5490` | !2098 (`6ccc5df3`) supplies settings, BOQ validation, and mapping in the standard tables. |
| `353b45ba`, `9c3294bc`, `21bec096` | !2098 superseded the special VO activation and reversal flows. !2125 (`87140927`) supplies the eligible standard VO path. |
| `21c77f1f`, `f27b8bc1`, `492986e8` | Historical metadata and controls for the replaced item tables. The candidate uses the active-table settings and links. |
| `0f5801f2` | Ported the surviving empty VO log JSON guard in `services/contract_item_allowance.py`. |
| `5f50aea2` | Kept the target’s standard Contract mapping and shared value validator. Restored the invoice row marker, BOQ shared usage field, and billing writes to active rows. |
| `c7fbb9a3` | Existing Contract sorting and upload source behavior in `773c3dcc`, !2098, and `11e8e98d`. |
| `b3347260`, `491c59dd` | !2098 supplies the single-table design and existing cleanup patch. Completed the active-table invoice paths and removed the remaining legacy VO fields and query. |
| `fab27ac1` | Historical metadata timestamps. Refreshed the timestamps of metadata changed in this candidate. |
| `01ab9a57` | Applied the zero-quantity submit exception to cumulative zero-origin rows alongside other billed rows. Kept `develop`’s zero-amount checks for ordinary and split rows and verified zero-quantity source links on Submit. |
| `0533d973` | Kept the existing source-aware mapping. Ported the grand-total warning threshold and the entered paid and progress percentages. |
| `f0d701c1`, `cf262587`, `aef897d8` | !2125 (`87140927`) supplies the standard VO exception, guards, and saved-setting lookup. |
| `134752a4`, `d94de01c` | !2145 (`8322c910`, including `c0247837`) supplies cumulative mapping and calculation. The `d94de01c` second-parent diff matches the !2144 merge delta. The candidate corrects reversal history reads and complements !2145 with the cancellation update below. |

Additional history reviewed during this round:

- `d1e4266d` and !2007 (`84e412d5`) apply to legacy forms superseded by !2098.
- `c240ee43` and `0cf5bf7a` have target equivalents in `52b759ac` and `11e8e98d`.
- `d96ebffb` is adapted to use the target’s submitted billing history and restore signed amounts, cumulative quantity snapshots, and percentages after cancellation.
- !2123 (`f4b594d7`) depends on Contract Addendum, which is absent from `develop`. Its dependency is outside the five approved stories.
- `35191cdf` is a Stage-specific quantity display and rounding change. Its commit explicitly excludes promotion to Aljar.

Python and JavaScript syntax, DocType metadata, whitespace, and Git conflict checks passed. The checks found legacy table names only in the existing cleanup patch. Round 2 still needs runtime tests, accounting and acceptance evidence, and the legacy row-count check on an isolated upgrade copy.

### Round 1 recheck on the published candidate

GitLab confirmed `develop-no-acc` at `35191cdf`, `develop` at `075e2aa3`, and `master` at `d29a75ed`. The clean local candidate and MR !2155 both point to `ceff27f0`. GitLab’s generated merge commit `9e48f36b` has the expected source and target parents. Its tree matches the candidate and the local merge check.

- Verified all 21 supplied commits in source order, all eight MR commit ranges, and the five story links. The !2144 merge delta still matches the second-parent comparison for `d94de01c`.
- Reviewed all 19 changed app files, including the approved billing follow-up. Syntax, schema, whitespace, and conflict checks passed. The diff preserves the target’s Accounting hooks, BOQ services, patch registration, and advance reconciliation methods.
- Passed all 23 focused Python tests and all 10 invoice zero-row JavaScript tests. The isolated BOQ repro again recorded `100` for one Contract linked by two matching rows. The Python recheck used Accounting `6bdea0f5` and the existing synthetic site. Logs use the `round1-recheck-` prefix in `/tmp/fabrica-r2-zSgLtx/logs`.

The published candidate passes the Round 1 checkpoint. The deployed Stage revision remains unverified. The full-suite and acceptance gaps in the Round 2 record still apply.

## Round 2 execution record

**Status: blocked.** GitLab confirmed MR !2155 at `79c367fb` and its `develop` target at `075e2aa3`. GitLab’s merge tree `01ebb3d3` matches the candidate tree. Git whitespace and conflict checks passed.

The two isolated sites used synthetic data with Frappe `af3c358d`, ERPNext `916511ef`, ERP Fabrica `b9b9e957`, HRMS `a765e2a0`, Lending `7ec2bba1`, and Fabrica Accounting `99844795`. The sites used private MariaDB and Redis sockets. Test output is in `/tmp/fabrica-r2-zSgLtx/logs` and JavaScript output is in `/tmp/fabrica-r2-js-kculxw1s`.

| Check | MR `79c367fb` | `develop` `075e2aa3` |
| --- | --- | --- |
| All repository JavaScript test files | 25 passed, 3 failed. The new zero-quantity case passed. | 25 passed, with the same three failures. |
| Standalone Python tests | 26 passed. | 26 passed. |
| Exact Frappe Python app suite | Stopped during collection on the missing Accounting import. | Same import failure. |
| Diagnostic Python app suite | 1,681 ran. 56 failures, 453 errors, 6 skipped, 1 expected failure. | 1,679 ran. 57 failures, 453 errors, 6 skipped, 1 expected failure. |
| 12 targeted Python modules in separate processes | Same failing case names as the baseline. The native cumulative integration module reported 20 errors across 10 tests and subtests. | Same targeted failures and errors. |
| Legacy cleanup patch | Passed on a synthetic upgrade copy. Both recreated tables had zero rows before cleanup. The patch removed both tables and their DocTypes. | The baseline supplied the synthetic upgrade copy. |

The three shared JavaScript failures were in `test_contract_price_variance_form.js`, `test_export_item_code.js`, and `test_price_variance_allocations.js`. The diagnostic Python runs used synthetic records, skipped automatic fixture generation, and used an in-memory import shim that raises when called. The diagnostic collector also recorded a shared import error in `utils/test_design_invoice_advances.py` and continued with the other modules. Shared test-state errors limit what the diagnostic counts show.

### Initial Round 2 findings

1. **BOQ allowance usage duplicates a Contract.** The live database corrected the Round 1 review finding about the missing parent column. Frappe resolves the filter to a child-table join. Two matching Contract Items returned the same Contract twice. The MR wrote `200` where the single Contract contributed `100`. The lookup needs to count each submitted Contract once per BOQ.
2. **Non-cumulative cancellation changes prior amounts and percentages.** A calculation probe using the MR method restored an amount of `50` instead of `100` when the cancelled invoice used a different exchange rate. It restored paid and progress changes of `25%` and `30%` as the previous percentages. The surviving invoice had paid and progress of `75%` and `80%`.
3. **The exact app suite cannot import Construction Invoice.** Target commit `075e2aa3` imports `get_reconciled_invoice_allocations`. The published Fabrica Accounting `develop` tip (`99844795`) lacks that helper. The exact failure occurs on both revisions.

### Acceptance status

| Story | Evidence and open checks |
| --- | --- |
| US-2026-08-0274 | BOQ mapping and Contract upload checks passed. The BOQ validation module had the same two failures on both revisions. Desk validation and upload are pending. |
| US-2026-08-0287 | Targeted Contract VO quantity checks passed. BOQ reconciliation had the same error on both revisions. Native VO lifecycle checks are pending. |
| US-2026-11-0406 | Synthetic legacy cleanup passed. The real BOQ rollup probe confirmed the duplicate allowance usage. Invoice and GL lifecycle checks, and a populated target upgrade, are pending. |
| US-2026-11-0685 | All six mocked validation cases passed their assertions. The runner reported a teardown error on both revisions. The split module had the same three failures. Native Save and Submit checks are pending. |
| US-2026-11-0812 | The new JavaScript case passed. The native cumulative suite hit the same fixture validation errors on both revisions. After setting the story’s 25% allowance, the boundary test still stopped at the missing item Cost Center mapping on both sites. The cancellation probe confirmed the amount and percentage regressions. Desk, worker, GL, and end-to-end acceptance are pending. |

### Approved local fixes and retest

The worktree for `port/alqamzi-zero-qty-develop` contains the uncommitted fixes, based on MR head `79c367fb`. The BOQ update now reads distinct submitted Contract and BOQ pairs in one query. Zero-quantity validation and cancellation history use batched reads. Non-cumulative billing uses the Contract exchange rate, and cancellation restores the last posted paid and progress percentages.

Fabrica Accounting `develop` at `6bdea0f5` now supplies the missing helper. The retest used that revision and synthetic Cost Center mappings in the temporary sites. It used the actual Accounting helper throughout.

| Retest | Result |
| --- | --- |
| Focused Python tests | 23 passed, covering the fixes, retroactive billing history, and reconciled advances. |
| BOQ database repro | Passed. The two matching items now produce `100` in shared allowance usage for the single Contract. |
| Native cumulative invoice module | The fixed candidate passed 6 of 10 tests. The pinned `develop` baseline passed 4 of 10. The candidate’s two additional passes cover immediate and background invoice creation and the shared allowance submit boundary. The other four cases failed on both revisions. The background test calls the worker path with dispatch mocked. |
| Exact Frappe Python app suite | Both revisions stopped during fixture setup because `_Test Payable USD - _TC` was missing. |
| Available Python suite with synthetic records | The candidate ran 1,683 tests with 56 failures, 479 errors, 6 skipped, and 1 expected failure. The baseline ran 1,679 tests with 57 failures, 479 errors, 6 skipped, and 1 expected failure. The candidate introduced no new failing case names in this diagnostic run. The Design advance test module still failed to import on both revisions. |

Retest logs are under `/tmp/fabrica-r2-zSgLtx/logs` with the `compatible-` prefix. Round 2 remains open for full acceptance, including live Desk and worker checks and verification on a populated target upgrade. Phase 3 remains at the review checkpoint.

### Phase 2 rerun on published MR !2155

**Review checkpoint blocked.** GitLab confirmed the source and MR head at `ceff27f0`, the target at `075e2aa3`, and the generated merge at `9e48f36b`. The merge tree matches the candidate. Syntax, JSON parsing, whitespace, and conflict checks passed across the 19 changed files. GitLab’s pipeline API returned HTTP 404 for the available request, so the pipeline result is unverified.

Both isolated sites used synthetic records, private MariaDB and Redis sockets, and Fabrica Accounting `6bdea0f5`. Other dependencies were Frappe `af3c358d`, ERPNext `916511ef`, ERP Fabrica `b9b9e957`, HRMS `a765e2a0`, and Lending `7ec2bba1`. The diagnostic suite skipped automatic fixture creation. It used the actual Accounting helper.

| Check | MR `ceff27f0` | `develop` `075e2aa3` |
| --- | --- | --- |
| All 28 JavaScript test files | 25 passed, 3 failed. Zero-quantity invoice test passed. | Same 3 failed files. |
| Standalone Python tests | 26 passed. | 26 passed. |
| Exact Frappe Python app suite | Stopped during fixture setup. The Supplier fixture requires `_Test Payable USD - _TC`. | Same error. Running the ERPNext Account fixture directly also hit this error. |
| Diagnostic Python app suite | 1,683 ran, with 56 failures, 479 errors, 6 skipped, and 1 expected failure. | 1,679 ran, with 57 failures, 479 errors, 6 skipped, and 1 expected failure. |
| Native cumulative invoice tests | 6 of 10 passed. Both zero-original-quantity tests passed. | 4 of 10 passed. The two additional failures access the retired zero-quantity Contract table. |
| BOQ allowance usage | Two matching rows from one submitted Contract resulted in one contribution of 100. | The original duplicate contribution was reproduced before the fix. |
| Synthetic upgrade | Full migration ran and registered the cleanup patch. The two empty legacy tables and their metadata were removed. Active BOQ and Contract row identities, parent links, and quantities matched the preflight. | The isolated baseline site supplied the synthetic copy. |

The diagnostic runs reported the same error case names. The baseline had one additional failed case, `test_recalculate_boq_zero_qty_items`. Both runs also recorded an import error for `normalize_legacy_advance_display` in the Design Invoice advance tests. The shared JavaScript failures were in `test_contract_price_variance_form.js`, `test_export_item_code.js`, and `test_price_variance_allocations.js`.

| Story | Published candidate evidence and open checks |
| --- | --- |
| US-2026-08-0274 | Automated mapping and upload coverage plus a submitted mixed BOQ and Contract retained both source rows, including the zero row. Two BOQ validation failures reproduced on both revisions. The full setting-off, all-zero, negative and duplicate matrix needs a clean rerun. |
| US-2026-08-0287 | The existing VO quantity checks passed. An unchanged zero row with no active prior invoice survived native Save, reopen, Submit, and Cancel. The full positive-quantity BOQ/Contract VO lifecycle remains open. Legacy table movement is superseded by US-2026-11-0406. |
| US-2026-11-0406 | Verified mixed single-table records, invoice posting, reversal and cancellation, outstanding amounts, BOQ allowance aggregation, and synthetic upgrade. Actual target legacy row counts, a populated target upgrade, and the dedicated Contract tax variant remain open. |
| US-2026-11-0685 | Native Save and Submit passed with no active prior billing. With prior billing, an unchanged zero row saved, then Submit was rejected by Provisional Sum reconciliation. Both app revisions reproduced that rejection against the same synthetic records. Turning off the saved setting or changing the VO, Contract, or BOQ quantity each caused the expected rejection on Save and Submit, with no persisted changes. With automatic item-tax templates enabled, the VO controller also hits missing `taxes_and_charges` metadata on both revisions. The zero-quantity probes ran with that optional setting disabled in a rolled-back transaction. |
| US-2026-11-0812 | See the criterion results below. The real worker created a draft with the same carried state as the immediate route. The browser rendered the posted invoice and its expected totals. Desk reported two uncaught errors in the workspace startup script, which is identical on both branches. |

The worker probe enabled background creation at a one-row threshold. The queue processed the creation job successfully. It also logged two stale synthetic jobs. The invoice then posted through synchronous Save and Submit. A direct Python call to queued Save on the candidate hit a missing `_original_modified` attribute in the queue path. Queued Save and Submit via Desk remain unverified.

#### US-2026-11-0812 criterion results

| Criterion | Evidence |
| --- | --- |
| 1. First billing | Native first posting established five billed units and 500 per row. The zero row retained its original Contract quantity of zero. Supplier credit and outstanding were both 1,000. The pre-entry Desk check remains open. |
| 2. Unchanged history | Immediate creation and the real worker both retained five units and 500 of prior billing with zero current charges. The browser edit from 100 to 99 and back remains open. |
| 3. Increased quantities | Native Save and Submit posted 200 per row at seven units. Balanced GL, supplier credit, and outstanding were 400. Desk rendered the posted amounts. The next invoice began at seven units and 700 of prior billing with zero current charge. |
| 4. Paid and progress changes | Both native Save, reopen, and Submit variants passed. Each row charged 125 and retained five units and 375 of cumulative billing. |
| 5. Cancellation | Cancellation reversed the GL by account and restored five units and 500 per row. The replacement charged zero. An existing later draft or submitted invoice blocked earlier cancellation. |
| 6. Intentional reversal | The zero row reversed 500 and the positive row billed another 1,000. The invoice posted balanced GL with net supplier credit and outstanding of 500. Cancellation restored both rows to five units and 500. |
| 7. Creation routes and non-cumulative billing | The actual worker-created draft matched immediate creation across eight row fields. The non-cumulative draft saved and reopened at two units and 200 per row, with a 400 total. Realtime routing and browser-side editing remain open. |
| 8. Shared allowance | Save at 260 rejected the change and preserved the draft, billing, and GL. Save at 250 produced a 24,500 current charge. Native Submit rejected an unsaved change from 250 to 260 and preserved the saved draft and billing. |

Detailed evidence is in `/tmp/fabrica-phase2-published-2JGCQ9U9`. The candidate app worktree is clean. Target legacy row counts and migration on a representative target copy are still pending. Phase 3 stays at the review checkpoint.

### Phase 2 recheck after both Variation Order fixes

**Review checkpoint blocked.** GitLab confirmed [MR !2155](https://git.fabrica-dev.com/frappe_erp/fabrica_construction/-/merge_requests/2155) at `3ca484c3`, targeting `develop` at `075e2aa3`. GitLab’s merge `867ff7ef` has those parents and matches the local merge tree. The updated MR includes the Variation Order tax-template fix `9929e623` and the Provisional Sum allocation fix `3ca484c3`, ported from `develop-no-acc` commit `f78a524d`.

Syntax, DocType JSON, whitespace, and conflict checks passed across 23 changed files. The only non-test references to the two retired DocTypes are in their cleanup patch. GitLab’s pipeline API returned HTTP 404, so the pipeline result remains unverified. Both isolated sites used synthetic records and the same pinned dependencies as the previous run, including Fabrica Accounting `6bdea0f5`.

| Check | MR `3ca484c3` | `develop` `075e2aa3` |
| --- | --- | --- |
| All 28 JavaScript files | 25 passed, 3 failed. | The same three files failed. |
| Standalone Python | 26 passed. | 26 passed. |
| Exact Frappe Python app suite | Fixture setup stopped because `_Test Payable USD - _TC` was missing. | Same error. |
| Diagnostic Python app suite | 1,686 ran, with 56 failures, 476 errors, 6 skips, and 1 expected failure. | 1,679 ran, with 57 failures, 479 errors, 6 skips, and 1 expected failure. |
| Native cumulative invoice suite | 6 of 10 passed. Both zero-original-quantity cases passed. | 4 of 10 passed. Both zero-original-quantity cases failed on retired-table access. |

The diagnostic runner skipped automatic fixture creation and recorded a shared import failure in the Design Invoice advance module. The candidate introduced no new failing case names. One failed case and three error cases appeared only on the baseline. The JavaScript failures were in `test_contract_price_variance_form.js`, `test_export_item_code.js`, and `test_price_variance_allocations.js`.

All 39 focused Python checks passed across the Variation Order tax and Provisional Sum fixes, zero-quantity invoices, Contract item references, retroactive billing history, and reconciled advances. The BOQ database probe produced a single allowance contribution of 100 from two matching rows of the same Contract.

The native US-2026-11-0685 cases passed with automatic item-tax templates enabled. The unchanged zero row saved and submitted both with and without prior billing. Contract and BOQ quantities and billing, the posted invoice, and GL entries were preserved. The four invalid-input variants each rejected Save and Submit without persisted changes. Immediate and real-worker VO creation both produced tax-free drafts.

The real invoice worker matched immediate creation across eight row fields. The next invoice posted 400 with balanced GL and 400 outstanding. Desk rendered those values, preserved zero current charge after the 100 → 99 → 100 progress edit, and retained 200 per row and 400 total after the non-cumulative quantity edit, Save, and reopen. The cancellation, replacement history, reversal, paid and progress variants, and 250/260 allowance probes passed. The browser continued to log errors from the unchanged workspace startup script. The invoice worker also processed two stale diagnostic jobs that failed on a synthetic Contract identifier. The actual invoice and VO job IDs completed successfully.

Native BOQ submission and mapping passed for mixed, all-zero, and positive-only BOQs. Tests confirmed that the saved setting persisted, that zero was rejected when it was off, and that negatives were rejected in either state. The mapper kept quantities, source links, unique rows, and totals. The mixed Contract had a net total of 1,000 and a 10% tax of 100. The zero row contributed zero. The upload hierarchy and BOQ mapping modules passed. Two BOQ validation assertions, one BOQ VO service assertion, and four Contract billing site cases failed on both revisions.

The standard positive-quantity BOQ and Contract VO lifecycle hit the same BOQ amounts issue on both revisions. The mapped drafts supplied zero rates, so the probe explicitly entered the original rate of 100 on both lines and supplied the recalculated draft amounts. BOQ VO submission changed the first row quantity from 200 to 250 and set remaining quantity to 50. The stored amount stayed at 20,000 when the recalculated value was 25,000. The Contract VO then allocated 20 units, preserved the posted billing and source links, and recalculated the BOQ amount to 25,000. Both cancellations restored the original quantities and source row identities. The stored amount stayed at 25,000 after the first row returned to 200 units. The baseline ran the Contract VO step with automatic item-tax templates disabled temporarily to get past its known creation crash.

The native migration rehearsal first passed on the empty synthetic schema. A second copy contained four linked active BOQ rows and four Contract items. Both historical tables had zero rows before migration. Migration removed those tables and their metadata, recorded the patch, and preserved all eight active rows and their identifiers, quantities, and links. The target site's historical row counts and its populated migration are still unverified.

The exact suite, GitLab CI, the shared BOQ amount discrepancy, and the target migration remain open. Remaining Desk coverage includes the pre-entry first invoice, browser upload, and realtime routing and queued Save/Submit. Phase 3 stays at the review checkpoint. Rerun logs are in `/tmp/fabrica-phase2-3ca484c3-gll92mvy`.

## Round 3 execution record

Round 3 started on explicit request. The Round 2 issues above remain open. GitLab still reports `develop` at `075e2aa3ba67e514e596a971b06cd6276e4b85a0` and MR !2155 at `3ca484c36c69fdc912481c6e5c3eed1b6518ce84`. The source branch `port/alqamzi-zero-qty-master-source` starts from that `develop` base and contains the published MR head. The MR changes are still awaiting integration into `develop`.

The target branch `port/alqamzi-zero-qty-master` starts at the verified `master` revision `d29a75ed9a4df64bc674ec43b3f1d9c4cdb194b4`. The candidate worktree is `frappe-bench/worktrees/alqamzi-zero-qty-master`. The target base includes the three Master billing changes `f3cebff7`, `1744b91b`, and `84c3ff3d`.

| Source behavior | Master port |
| --- | --- |
| US-2026-08-0274 and US-2026-08-0287, including !1957 and !2037 | Ported the saved setting, BOQ quantity validation, active-table BOQ-to-Contract mapping, and Contract sheet upload and export order. Master already lacks the superseded special BOQ VO types. Standard BOQ VO paths remain in use. |
| US-2026-11-0406, including !2099, !2100, and !2107 | Ported the single-table cleanup patch, invoice row marker, signed billing and reversal rules for zero scope, and shared allowance validation and BOQ rollup. Master keeps its BOQ controller and existing Accounting paths. |
| US-2026-11-0685, including !2124 | Applied the Master equivalents `66d7fe9b`, `6f1e44fe`, and `51d88ea8`. Eligible unchanged billed zero rows use the Contract's saved setting and the zero BOQ source check. Ported the `3ca484c3` reconciliation floor in Master's existing allocation service. Master retains its existing VO tax fields and template loading. |
| US-2026-11-0812, including !2144 | Adapted Master’s `6c797813` mapping and calculation changes and the verified follow-ups in `3ca484c3`. The candidate carries cumulative quantity and billed value, preserves prior positive-row excess billing on mixed Contracts, supports signed corrections in the zero-scope path, and restores billing history on cancellation. Master retains its ordinary and direct-invoice calculations and its guard against entirely zero-value submissions. |
| Supplemental source history | Ported the Contract upload scope check from `11e8e98d`. Master already contains the empty VO log guard corresponding to `0f5801f2`. Stage-specific display changes and Addendum are outside the approved Phase 1 scope. |

The port uses the Master-specific changes where their paths and behavior match. Source branch calculations were adapted where Master retains different accounting or BOQ behavior. The cleanup patch is registered after model sync. Before any target run, check both retired tables for rows and verify how to preserve any legacy data.

Git whitespace and conflict checks passed. Python and JavaScript syntax and DocType metadata passed across the 36-file patch. Focused mocked checks passed for the zero-quantity invoice and VO paths, BOQ and upload validation, shared allowance, previous invoice mapping, and retroactive billing history. JavaScript checks passed for Contract upload and export ordering, signed invoice totals, and existing withholding and export behavior. The broader mocked Invoice and VO module comparisons reproduced the baseline's existing failures and harness errors.

**Review checkpoint.** The Master-based patch is uncommitted in the isolated worktree. The original candidate checkout is clean. Native Master verification, the actual target migration, and deployment remain for later review. The Round 3 smoke logs are in `/tmp/fabrica-round3-IW93jwjg`.

### Round 3 recheck on the published candidate

**Review checkpoint blocked.** GitLab confirmed `port/alqamzi-zero-qty-master` at `9a7ebc37313a42dcbb956cea2ddaedfc24d566ea`. It is a single commit on `master` at `d29a75ed`. The generated local merge tree matches the candidate, the protected Master billing commits are ancestors, and the worktree is clean. The develop-based source remains `3ca484c3`.

Git, Python and JavaScript syntax, DocType metadata, and patch registration checks passed across all 36 changed files. All 83 focused mocked Python checks passed. The Contract upload and export, withholding, and signed-total JavaScript checks passed. The broader Invoice and billing runs had the same nine harness errors on the candidate and Master across 118 and 111 tests. Both 105-test VO runs had the same two failures and 13 harness errors.

#### Standards findings

- The new Contract upload response can return BOQ-derived data before checking write permission on the Contract and read permission on source BOQs. The Master endpoint did not return normalized data.
- New upload and BOQ allowance code can issue database reads for each resource or linked Contract. This can increase work on large spreadsheets and invoice submit or cancel.
- Shared allowance validation and posting still use separate steps without a common Contract lock. Master’s aggregate allowance has the same pattern. The new per-item allowance also needs native concurrency coverage.
- Filtering zero rows and resetting the index shifts later row numbers in some upload errors. Keep the spreadsheet row numbers through validation.

#### Spec findings

- Upload now requires a persisted Contract even though the editable new Contract form can open the uploader. The server tries to load the unsaved name before the upload callback applies the rows and saves. On saved drafts, a sparse upload can erase a field the sheet left blank. The recheck reproduced a blank Cost Center being serialized as null and overwriting the existing value.
- The non-cumulative invoice Submit quantity validator accepts an entered quantity of zero on a zero-origin row. US-2026-11-0406 requires a positive entered quantity. The later cumulative exception applies to cumulative rows.
- The BOQ mapping change also includes accepted zero rows when mapping to a Construction Quotation or Tendering Request. These routes are outside the approved zero-quantity lifecycle. A mapped Construction Quotation still rejects such rows on Submit.

The application code and Git refs were left unchanged during the recheck. Round 4 remains at the review checkpoint. Logs and targeted probe output are in `/tmp/fabrica-round3-9a7ebc37-1htxzCgX`.

## Round 4 targeted VO investigation

An Aljar draft reported a Provisional Sum allocation error while both VO items had `rated_only = 0`. Standard VO submission calls the BOQ reconciliation service. An in-memory check used an ordinary BOQ row with quantity zero, 100 historically invoiced units, and zero current Contract allocation. Master `d29a75ed` raised the reported error. The port `9a7ebc37` cleared the false rejection, but changed the zero row's `rated_only` from 0 to 1. The zero-total redistribution can select the opposite portion when both totals are zero.

The draft also changes the billed zero row's rate from 1 to 2. That follows the rate-change path, so the earlier unchanged-row acceptance run does not cover this draft. The deployed revision, traceback location, and linked BOQ rows and allocations are unverified. The native Round 4 suite and target migration remain pending.

## Round 4 execution record

**Review checkpoint blocked.** GitLab confirmed `port/alqamzi-zero-qty-master` at `eeae2d879e96089539efe234789f3d966311966f` and `master` at `d29a75ed9a4df64bc674ec43b3f1d9c4cdb194b4`. The candidate adds the VO tax follow-up `eeae2d87` after the port reviewed in Round 3. The Git merge tree matches the candidate tree. The protected Master billing commits `f3cebff7`, `1744b91b`, and `84c3ff3d` remain in the candidate history. Whitespace, Python and JavaScript syntax, and DocType JSON checks passed across 36 changed paths.

The tests used disposable MariaDB and Redis instances with synthetic data, Frappe `af3c358d` and ERPNext `916511ef` at 15.64.0, ERP Fabrica `b9b9e957`, HRMS `a765e2a0`, Lending `7ec2bba1`, and Fabrica Accounting `6bdea0f5`. The candidate and baseline each passed migration and schema checks. On a separate Master upgrade copy, both legacy zero-quantity tables contained zero rows before migration. The candidate removed both tables and their DocTypes, registered the cleanup patch, and preserved the identities, quantities, and source links of four active BOQ rows and four Contract rows. Migration on a site with populated legacy tables remains unverified.

| Check | Result |
| --- | --- |
| Frappe Python suite | Candidate ran 1,112 tests with 24 failures and 370 errors. Master ran 1,070 tests with the same 24 failures and 366 matching errors. The candidate added four suite errors across two cumulative test cases after the shared test context failed. The targeted allowance test passed in isolation. The three standalone pytest cases passed on both revisions. |
| JavaScript | 12 of 13 candidate files and 11 of 12 Master files passed. Both revisions failed the same seven consultation invoice cases with the same missing form mock. Withholding passed on both after supplying the ERPNext tax calculator. |
| CI | GitLab's pipeline API returned HTTP 404 for the candidate. The pipeline result remains unverified. |
| Aljar BOQ-to-Contract mapper | The synthetic site reproduced the missing split-item controller with the mismatched field. Reloading the candidate's Contract DocType restored the link to Construction Invoice Items and saved a draft with all four BOQ source rows. This check used the Aljar override with synthetic data. |
| Desk | Chrome opened a cumulative successor with seven units and 700 of prior billing per row. The 100 → 99 → 100 progress edits, Save, and reload preserved both rows and a zero current charge. This run used the available bench bundles. Desk logged one browser runtime error and the disposable server had no Socket.IO route. |

### Acceptance results

| Story | Round 4 evidence |
| --- | --- |
| US-2026-08-0274 | Native BOQ Submit and Contract mapping passed for positive-only, mixed, and all-zero cases. Setting-off zero and negative quantities were rejected. The mixed Contract retained unique source links, a 1,000 net total, and 100 tax. An unsaved Contract upload returned Does Not Exist before row validation. A sparse upload with a blank Cost Center serialized as null overwrote the saved value in the client updater. |
| US-2026-08-0287 | Standard BOQ and Contract VOs preserved source identity and prior billing and restored quantities on cancellation. The BOQ amount remained stale after the quantity increase and still showed 25,000 after cancellation restored the 200-unit quantity and its expected 20,000 amount. The comparable Master fixture stopped at Contract submission. The Round 2 BOQ amount discrepancy remains open. |
| US-2026-11-0406 | The single-table mapping, synthetic legacy cleanup, zero contribution to Contract totals and taxes, positive first billing, signed reversal, balanced GL, shared allowance, and cancellation passed in the applicable probes. The earlier non-cumulative zero-input validation finding remains open. |
| US-2026-11-0685 | Native zero-quantity VO Save, Submit, and Cancel passed without prior billing. Save and Submit with prior billing preserved source quantities, billed amounts, the posted invoice, and GL. Each of the four invalid variants rejected both Save and Submit and left those records unchanged. The separate tax refresh path raised a missing-module error on the candidate and passed on Master. |
| US-2026-11-0812 | Criteria 1–6 passed the targeted server checks for first billing, unchanged history, increases, percentage changes, cancellation order, and reversal. The worker matched immediate creation across eight row fields and posted an increase of 400 with balanced GL and 400 outstanding. The non-cumulative Save step in criterion 7 rejected two-unit entries with an Over Billing Allowance error. Criterion 8 passed Save at 250, rejected Save and Submit at 260, and preserved posted balances and ledger state. |

### Open findings

- `VariationOrder.set_taxes()` in `eeae2d87` imports the missing `calculate_vo_totals` module. The existing ERPNext tax refresh method reproduced this on a native candidate VO and ran successfully on Master.
- The Contract upload permission and shared-allowance concurrency findings from Round 3 remain open. This run also confirmed the unsaved and sparse Contract upload failures.
- The tested invoice background job finished. The worker also reported stale synthetic jobs left by the broad test suite. End-to-end queued Save and Submit remain unverified.

The application and Git refs were untouched. Round 4 evidence is under `/tmp/fabrica-round4-3B9HmYVP/logs`. The staging deployment and review before the Master Merge Request remain open.
