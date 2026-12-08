# US-2026-11-0641 — Separate construction resources

Implementation plan for [US-2026-11-0641](US-2026-11-0641.md). The split changes which master owns a resource. The main implementation task is to update each usage according to the role it expects.

## 0. Verify usage before editing

Use the field inventory below as the starting point. The app-wide search found 29 fixed Links in `fabrica_construction` and additional runtime references. The supplied site snapshot listed 32 field options across installed metadata. Reconcile both sources with the effective metadata on the disposable legacy copy.

- Tag each usage `work-item` or `resource-item` based on its writer, reader, and source row. Record both usages for a shared field. Mark unconfirmed historical meanings for preflight.
- For each retargeted field, trace its schema, selectors, queries, fetches, writers, mapping callbacks, scripts, imports, and readers. Include Aljar's active hooks and overrides. Track the results in the same inventory so each field has a cutover and verification rule.
- Capture source row IDs, quantities, rates, accounts, postings, report filters, and saved results on the legacy copy. Include submitted and cancelled documents and at least one submitted contract that can still be cancelled.

| Consequence | Rule for the separation |
| --- | --- |
| A saved name can point to a different DocType after the split. Reports, scripts, and imports can lose the record even if its name stays the same. | Record the target DocType as well as the name where a usage supports both masters. Compare links and report results on the same records before and after cutover. |
| Rebuilding a BOQ resource table can change the row IDs used to reverse allocations. | Migrate by saved row ID. Keep draft resource generation on its ordinary entry point. Apply price changes to existing rows where row IDs must survive. [Draft resource generation](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/resources.py#L82), [contract cancellation](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract/construction_contract.py#L2852) |
| The resource can resolve while the work-item account defaults or selected rate change. | Keep the work-item side of transaction mappings and account selection. Compare price-list rates and future invoice submission and reversal with the legacy baseline. |
| A legacy ID can have conflicting roles, or schema sync can complete before the data write fails. | Resolve ambiguous roles before cutover. Rehearse a dry run, a write failure, and a restore on a disposable copy. Keep site writes paused until the cutover checks pass. |

## Diagnosis

- `Construction Item.is_a_boq_item` fetches `category.is_a_boq_category`. The work-item form already filters out groups. Its controller checks that a category exists but does not enforce either classification flag. The category controller enforces minimum allocation and hierarchy but does not protect the saved flags. [Work-item schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_item/construction_item.json), [category controller](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_category/construction_category.py)
- BOQ resource generation uses `Construction Item` twice, for the work item and for the resource's name. BOQ and BOQ Variation Order also share `Construction Item MultiSelect` between saved work-item and resource filters. [Resource service](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/resources.py), [BOQ schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq/boq.json)
- `Resources Item Price` filters its picker to legacy resources, but the BOQ client also reads it for work-item rates. Purchase Receipt Allocation Logs copy `Item.custom_construction_item`, which both apps export as a Link to the shared master. A blanket Link target change would break those paths. [BOQ client](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq/boq.js), [allocation log controller](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/purchase_receipt_allocation_logs/purchase_receipt_allocation_logs.py)
- Aljar's tax client hard-codes `Category-12740`. Contracts and invoices call the shared resource-membership validator. The inspected Aljar Variation Order path does not call it or set up the same selectors. [Tax selectors](../frappe-bench/apps/aljar_system/aljar_system/public/js/utils/filter_utils.js), [Variation Order override](../frappe-bench/apps/aljar_system/aljar_system/override/variation_order.py)

## 1. Masters and category rules

| Record | Change |
| --- | --- |
| Construction Item | Keep the work-item name, task number, analysis, price-variance configuration, and accounting defaults. Require a leaf category with `is_a_boq_category = 1`. |
| Construction Resource | Add Details and Connections tabs. Carry over resource names, category, UOM, description, cost and resource attributes, rate, defaults, and existing restrictions. Keep legacy resource document names when moving them. Reuse account and dimension validation and existing default-field queries. |
| Construction Item Resource | Keep the table and the existing `item_code` field. Point it to `Construction Resource`. Keep its work-item parent, ratio, UOM and scrap fields. |
| Construction Category | Require `is_group = 0` on both masters. Require `is_a_boq_category = 0` for resources. Apply these rules in the link selectors and on server saves. |

In `Construction Category.validate`, compare both flags with the saved values. Reject either change if the saved category has children or its branch has linked masters or construction transactions. Include direct category fields such as scope and work type on historical rows, even if no master links to the category. Share the same usage check with the form's read-only state. Keep category naming, tree updates and minimum-allocation rules in the existing code.

Match Construction Item's effective permissions for the new resource master. Check Aljar Custom Permissions, User Permissions and link search results for users with and without access. Wire Connections to the resource-side link fields. Check attachments attached to the moved resource definitions. Use category joins and the existing BOQ reference context in place of `is_a_boq_item`. Remove the old field and its metadata filters and visibility expressions after updating the consumers.

## 2. Separate usages in implementation order

Keep existing field IDs, public method names, and mapping arguments. For fixed Links, change the target at the field that carries the resource. For shared links, preserve the value field and use a Dynamic Link with a companion DocType field. Validate the two allowed masters on the server. [Frappe Dynamic Link fields](https://docs.frappe.io/framework/user/en/basics/doctypes/fieldtypes)

### 2.1 BOQ analysis, selection, and pricing

| Usage to edit | Separation and check |
| --- | --- |
| Analysis and resource generation in `services/boq/resources.py` | Keep `Construction Item Resource.parent` and `BOQ Items Resources.master_item` on the work-item side. Retarget `Construction Item Resource.item_code` and `BOQ Items Resources.item_code`. Update the resource join and name lookup in both full generation and `add_boq_item_resources_for_children`. Keep the work-item join, ratios, scrap, quantities, and existing row references. [Source](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/resources.py#L100) |
| Work-item validation and lookup | Replace `is_a_boq_item` checks and fetches in `item_population.py`, `reference_context.py`, `validation.py`, `controllers/boq_upload_references.py`, BOQ forms, and related metadata. Keep `BOQ Child.item_code` and BOQ Variation Order work-row `item_code` on Construction Item. Preserve work-type scope, text mode, and minimum allocation. [Reference context](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/reference_context.py#L251) |
| Saved selectors and resource picker queries | Use a resource MultiSelect child only for `construction_items_resources` on BOQ and BOQ Variation Order. Move saved selector rows by `parenttype` and `parentfield`. Update `get_construction_items_resources` and `get_items_for_construction_contract_item_resource` in `services/boq/queries.py`. Their search results are resources. Keep the work-item IDs that scope those searches. [Resource queries](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/queries.py#L127) |
| Mapping dialogs and shared form visibility | Change `included_items_resource` and `excluded_items_resource` in both `boq.js` and `public/js/filters.js`. Keep `included_items` and `excluded_items` on Construction Item. In `public/js/utils.js`, make `set_item_link_fields` recognize the resource fields it already controls on BOQ, BOQ Variation Order, Contract, and Invoice. Verify text mode and both resource settings. [BOQ dialog](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq/boq.js#L2097), [shared dialog](../frappe-bench/apps/fabrica_construction/fabrica_construction/public/js/filters.js#L358), [visibility helper](../frappe-bench/apps/fabrica_construction/fabrica_construction/public/js/utils.js#L210) |
| Prices and Update BOQ | `Resources Item Price.construction_item` serves both masters. Keep the resource-first picker and support explicit work-item selection. Fetch UOM and details from the typed master. Match price list, target type, and name in BOQ work-item lookup, resource generation, and variation preview. Trace `resources_item_price.js`, shared `services/boq/mapping.py`, and Aljar `override/boq.py` through Update BOQ. Update the matching rows and recalculate through the BOQ service. Preserve work-item pricing and the original resource row IDs. [Work-item rate lookup](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq/boq.js#L1563), [shared Update BOQ](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/mapping.py#L678), [Aljar Update BOQ](../frappe-bench/apps/aljar_system/aljar_system/override/boq.py#L165) |

### 2.2 Transaction mappings and reversals

| Usage to edit | Separation and check |
| --- | --- |
| Contract, Tendering Request, Construction Quotation, and Contract Addendum | Use `services/boq/mapping.py` for shared expansion. Trace its callers through the Aljar BOQ override and each Create action. Retarget only the resource fields in the mapped child tables. Keep quantities, names, rates, amounts, `boq_child`, and `boq_items_resources` references. Verify allocation and cancellation on the original BOQ resource row. [Mapping](../frappe-bench/apps/fabrica_construction/fabrica_construction/services/boq/mapping.py#L182), [Aljar hooks](../frappe-bench/apps/aljar_system/aljar_system/hooks.py#L295) |
| Construction Invoice and contract Variation Order | Keep `item_code` as the work item in both mappings. Retarget invoice `item_resource`, `Variation Order Items.item_resources`, and variation log `item_resource`. Keep work-item and category defaults in `construction_controller.py` and the Aljar overrides. Follow saved contract-row references and JSON used during reversal. [Default selection](../frappe-bench/apps/fabrica_construction/fabrica_construction/controllers/construction_controller.py#L683), [variation log writer](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/variation_order_items_logs/variation_order_items_logs.py#L114) |
| BOQ Variation Order | For Add New Scope, update the analysis resource lookup, `_get_new_scope_resource_rates`, preview, and generation. Preserve the resource-mode rejection for missing analysis. In Update Current BOQ, keep preview and quantity updates on the original resource rows. In Update Zero Qty Items, preserve promotion, inactive rows, allocation, and cancellation. In `_restore_boq_child_resources_from_data`, fetch names for `item_code` from the resource master and `master_item` from the work-item master. [Preview](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/boq_variation_order.py#L183), [restoration](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/boq_variation_order.py#L771) |
| Aljar Purchase Taxes and Charges | Keep `custom_construction_item` on Construction Item. Retarget `custom_item_resource` and replace `Category-12740` checks with selection from the document's item/resource rows. Wire the existing membership validator into Variation Order save and submit. Keep the contract and invoice calls and the resource-mode condition. [Aljar selectors](../frappe-bench/apps/aljar_system/aljar_system/public/js/utils/filter_utils.js), [validator](../frappe-bench/apps/aljar_system/aljar_system/utils/construction_taxes.py) |
| Price Variance | Keep the contract-row work item and the work item's variance table eligibility. Preserve the mapped quantities, base rate, formula results, and requested variance type in the Aljar entry point. Check the type field separately as described in the inventory. [Mapper](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract/construction_contract.py#L3559) |

### 2.3 External references, reporting, and imports

| Usage to edit | Separation and check |
| --- | --- |
| Aljar Material Needed and Material Request | Retarget `Material Needed Item.item_resource` and `Material Request Item.custom_construction_item_resource`. Change the resource lookup in `get_boq_construction_item_resource` while keeping the work-item lookup on Construction Item. Use the same BOQ and work-item scope for selectors and save validation. Preserve mapping, quantities, purchasing Item links, and warehouse behavior. [Aljar lookup](../frappe-bench/apps/aljar_system/aljar_system/override/material_request.py#L373), [Material Request validation](../frappe-bench/apps/aljar_system/aljar_system/doc_events/material_request.py#L261) |
| Item and Purchase Receipt Allocation Logs | Match both Item customizations and pass the master type with the existing reference value when creating a log. Backfill the type from verified legacy references. Keep stock items, allocation row names, and the existing purchasing and stock rules. [Allocation log writer](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/purchase_receipt_allocation_logs/purchase_receipt_allocation_logs.py#L139) |
| BOQ Report, Contractor Report, and invoice summary | Keep BOQ Report Master Item as a work-item selector and change Item to a resource selector. Its Python query already reads `BOQ Items Resources.master_item` and `item_code`. Retarget Contractor Report's resource search and keep the invoice summary's work-item Link and resource Data column. Compare result rows and totals on the same saved filters. [BOQ filters](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/report/boq_report/boq_report.js#L25), [BOQ query](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/report/boq_report/boq_report.py#L65), [contractor filter](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/report/contractor_report/contractor_report.js#L39) |
| Connections, related records, and site consumers | Add Construction Resource to Referencing The Directly Related Linked Data. Follow fixed and typed links in the relevant parent and child rows. Check Connections, effective permissions, Property Setters, site scripts, uploads, templates and custom reports. Retain supported import and selection behavior. [Related records report](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/report/referencing_the_directly_related_linked_data/referencing_the_directly_related_linked_data.py#L123) |

After updating the consumers, search again for `Construction Item`, its SQL table name, `is_a_boq_item`, and `Category-12740`. Review remaining matches by role. Retain legacy reads of `is_a_boq_item` in preflight and remove the field from active metadata. Confirm that resource-only callers resolve Construction Resource and work-item callers still resolve Construction Item.

### Field inventory from the supplied site snapshot

The site queries identified 32 fields with `options = 'Construction Item'`, 26 in `DocField` and six in `Custom Field`. The tables below cover all 32 fields. Use this list alongside effective metadata, including Property Setters, and check stored values on the legacy copy before assigning migration rules.

| DocType from `DocField` | Planned disposition |
| --- | --- |
| BOQ Child | `work-item` · `item_code` |
| BOQ Variation Order Items | `work-item` · `item_code` |
| Construction Contract Items | `work-item` · `item_code`. `resource-item` · `item_resource`. |
| BOQ Items Resources | `work-item` · `master_item`. `resource-item` · `item_code`. Preserve the allocation row name. |
| Material Needed Item | `work-item` · `construction_item`. `resource-item` · `item_resource`. |
| Resources Item Price | `work-item` or `resource-item` · `construction_item`. The saved target DocType determines the role. |
| Variation Order Items Logs | `work-item` · `item_code`. `resource-item` · `item_resource`. Check embedded rows used during reversal. |
| Construction Base Log | Verify historical values in `construction_item` against the source contract and variation. |
| Construction Item MultiSelect | `work-item` · `item_code` under `construction_items`. `resource-item` · `item_code` under `construction_items_resources`. Move the latter to the resource selector child. |
| Construction Invoice Deductions | Verify `item_code` alongside Aljar's `custom_construction_item`. Preserve both fields and the deduction inputs and amounts. |
| Construction Contract Item | Verify historical values in `construction_item`. This is a separate DocType from Construction Contract Items. |
| `Price Variance  Child` | `work-item` · `construction_item`. The mapper copies the contract row's work item. |
| Construction Items Block Allocation Child | Verify `item` against its allocation source and preserve the child row links. |
| Construction Contract Items Logs | Verify historical values in `item_code` against the source contract. Preserve accounts and billing values. |
| Price Variance | Verify `price_variance_item` against Item Price Variance and the legacy values. See the mapper discrepancy below. |
| Variation Order Items | `work-item` · `item_code`. `resource-item` · `item_resources`. |
| Variation Order Construction Contract Item | `work-item` · `item_code`. Check mapping and upload. |
| Purchase Receipt Allocation Logs | `work-item` or `resource-item` · `construction_item`. Copy the DocType from the Item reference. |
| Construction Invoice Items | `work-item` · `item_code`. `resource-item` · `item_resource`. |
| Construction Item Resource | `resource-item` · `item_code`. Keep the work-item parent and analysis fields. |

| DocType from `Custom Field` | Planned disposition |
| --- | --- |
| Construction Invoice Deductions | Verify `custom_construction_item` independently of the standard `item_code` field. Check site scripts and legacy deduction rows. |
| Item | `work-item` or `resource-item` · `custom_construction_item`. Update both app exports and the allocation log writer. |
| Material Request Item | `work-item` · `custom_construction_item`. `resource-item` · `custom_construction_item_resource`. |
| Purchase Taxes and Charges | `work-item` · `custom_construction_item`. `resource-item` · `custom_item_resource`. |

For fields marked **Verify**, check the writer, the source row, and each populated target on the legacy copy. Keep confirmed work-item links. If a field has a supported resource use, choose a fixed or typed link based on the confirmed uses. Report unresolved values in preflight before any writes.

The Price Variance mapper sets `price_variance_item` from `frappe.flags.args.type`. It checks that value against `Construction Item Price Variance.item_code`, which links to `Item Price Variance`. Keep this value out of work-item and resource overlap counts until its target is verified. If saved values match the mapper's contract, correct the Link target to Item Price Variance while keeping those values. Report any conflicting values for resolution before cutover. [Price Variance mapper](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract/construction_contract.py#L3559), [variance configuration schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_item_price_variance/construction_item_price_variance.json)

The repository also defines `item_code` and `item_resource` links on Construction Contract Split Items and Contract Addendum Item. Those four fields did not appear in the supplied outputs. Check whether each DocType and field is present in the site's effective metadata. Where present, keep `item_code` on Construction Item and move `item_resource` to Construction Resource. The Variation Order Items Logs writer also saves JSON copies of contract and variation rows. Include their resource keys when checking cancellation and reversal data. [Split items schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract_split_items/construction_contract_split_items.json), [addendum schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/contract_addendum_item/contract_addendum_item.json), [variation log writer](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/variation_order_items_logs/variation_order_items_logs.py#L133)

## 3. Migration and rollback

Use the explicit migration on a disposable legacy copy first. Check the returned status and per-field counts after each call. `blocked` reports unresolved preflight findings. `failed` reports an execution failure and rolls back data writes. Apply after both apps' schema and customizations are synced.

```sh
bench --site LEGACY_COPY execute fabrica_construction.patches.separate_construction_resources.execute
bench --site LEGACY_COPY execute fabrica_construction.patches.separate_construction_resources.execute --kwargs '{"dry_run": False}'
bench --site LEGACY_COPY clear-cache
```

1. Use the reviewed inventory and disposable baseline from step 0. Include saved filters, attachments, and payloads read during cancellation. Resolve any remaining field meanings before planning the data write.
2. Run a read-only preflight under the legacy schema. Classify by category and check the result against the old flag and usage. Use analysis children and resource columns as resource evidence. Use BOQ and other work-item columns and analysis parents as work-item evidence. Resolve mixed rows against the classified master. Report missing master or category links, groups, flag conflicts, overlapping uses, ambiguous references and target-name conflicts. Use a site-wide block for any contradiction before making data changes.
3. Produce one deterministic mapping per resource. Prefer `old_name → same_name` in the new DocType. Report affected and skipped counts per table and field, with failing document and child-row IDs. Take a database and files backup with the deployed app revisions recorded. Finish pending construction jobs that carry legacy document data. Pause site writes from users, queues, and integrations for the cutover.
4. Sync both apps' schema and customizations before the data write. Use an explicit site-scoped migration step after sync because Frappe v15.64.0 applies fixtures and customizations after the post-model patches. Retain the preflight information across schema sync and verify the same inputs before applying. Keep the site in maintenance until the data checks pass. [Frappe migration order](https://docs.frappe.io/framework/user/en/database-migrations), [installed migration sequence](../frappe-bench/apps/frappe/frappe/migrate.py#L115)
5. Apply data-only changes in one transaction per site. Create resource masters and transfer their details, defaults, and attachments. Preserve the old name where possible. Backfill typed links and move saved resource selections. Update fixed link values when the mapped ID changes. Update restoration payloads when a stored name or target type changes. Keep all transaction rows, including BOQ resource allocations, at their saved IDs. Check the complete reference set before removing moved definitions from Construction Item. Keep financial fields and ledger rows outside the writes. [Frappe transaction model](https://docs.frappe.io/framework/user/en/api/database)
6. Before committing, reconcile affected, skipped and error counts for every inventoried field. Check that migrated links resolve and that work-item names and allocation row IDs match the baseline. Compare document statuses, rates, quantities, amounts, account fields, posting flags and ledger balances. For a repeated run, verify existing targets and the migrated state before reporting them as skipped. A conflicting or partial state is an error.
7. On a write failure, report the failing reference and roll back the data transaction. Rehearse restoring the database, files, and both previous app revisions on the disposable copy. During cutover, use the tested restore if schema sync fails or the committed migration fails verification. Clear the site cache and verify permission and link results before resuming site writes. Any recovery after reopening must preserve records written since cutover.

## 4. Verification against the story

Use the story's disposable staging setup and a fresh BOQ and contract per independent scenario. Capture the native invoice approval sequence and the original report filters before upgrading. Extend the existing BOQ resource, variation restoration, invoice, and Aljar override tests. Add targeted tests where the story calls for automated checks.

| Criteria | Pass condition |
| --- | --- |
| 1–2 | Work-item and resource links open their masters. The form offers only matching leaves. Direct saves reject groups and opposite types. A category with children or usage cannot change either flag. An unused childless category can change both. |
| 3, 12 | W1 quantity 10 yields R1 quantity 22, rate 5 and amount 110, with R2 excluded. A resource price of 6 yields 132 and W1 rate 13.2. With resource mode off, manual rate 7 yields 70 and no resource rows. Exercise supported work-item prices, text mode and minimum allocation. |
| 4–5 | Separate contract, tender and quotation mappings preserve W1, R1, 22 × 5 = 110 and source links. Verify inclusion and exclusion. Contract submission and cancellation move contracted quantity 0 → 22 → 0 on the same BOQ resource row. |
| 6 | With the recorded posting date, defaults and approval actions, invoice submission and cancellation match the legacy totals, accounts, vouchers, debit and credit amounts and contract billing balances. |
| 7–8 | Add New Scope creates and removes only its own rows and rejects missing analysis. Update Current BOQ previews and saves 44 and 220 at quantity 20, then restores 22 and 110. Update Zero Qty Items restores the inactive record and its references on cancel. The contract variation preserves source rows. Contract, invoice and variation tax drafts accept R1 and reject R2 through direct server saves in resource mode. |
| 9 | Material Needed creates a purchase Material Request with the same BOQ, W1, R1, purchasing item and quantity 1. Existing Item and allocation-log references still resolve for both master types. |
| 10 | Dry run leaves records as found. Migration preserves draft, submitted and cancelled records and their links. A repeat creates zero duplicates. Inject an overlap and a mid-write failure on separate copies. Confirm reporting, rollback and cancellation against the original BOQ resource row. |
| 11 | Compare all four reports against captured results. Check related documents from both masters. Call the Aljar Price Variance mapper with configured and absent types. Confirm eligible rows, requested type, quantity and adjustment formulas, and no persisted transaction. |

## Release checks

- Release `fabrica_construction` and the affected `aljar_system` extensions together. Limit stock and purchasing edits to the existing construction references.
- Close the usage inventory after checking effective permissions, saved mixed links, reports, scripts, and imports on staging. Resolve contradictions with the site owner before cutover.
- Complete the staging dry run, migration, repeat run, and rollback rehearsal. Require equivalent allocation and invoice cancellation results and matching report results before release. Keep the mapping and comparison report with the release record.
- Source inspection and the supplied field metadata inform this plan. Stored references, effective overrides, and staging outcomes still need verification.
