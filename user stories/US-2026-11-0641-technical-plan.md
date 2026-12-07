# US-2026-11-0641 — Separate construction resources

Implementation plan for [US-2026-11-0641](US-2026-11-0641.md).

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

## 2. Links, prices and consumers

Use fixed Links for fields with one target. Keep existing field IDs. For mixed links, use the same value field as a Dynamic Link and add a companion DocType field. Restrict the companion to the two masters on the server. Use this for `Resources Item Price.construction_item` and for the existing Item and Purchase Receipt Allocation Logs construction references. Match price lookups by target type, document name and price list. Keep the previous work-item rate lookup and the legacy resource-first selection in the price form while allowing an explicit work-item price. Sync both apps' Item customizations and pass the companion type when creating allocation logs. [Frappe Dynamic Link fields](https://docs.frappe.io/framework/user/en/basics/doctypes/fieldtypes)

| Consumer | Implementation |
| --- | --- |
| BOQ, BOQ Child and BOQ Items Resources | Keep `BOQ Child.item_code` and `BOQ Items Resources.master_item` on Construction Item. Point `BOQ Items Resources.item_code` to Construction Resource. Update resource joins in `services/boq/resources.py` and `queries.py`. Update work-item filters in `item_population.py`, `reference_context.py`, `validation.py`, upload reference loading and BOQ client selectors. Keep text-mode and minimum-allocation checks. |
| Saved filters and mapping dialogs | Add a one-field Construction Resource MultiSelect child for `construction_items_resources` on BOQ and BOQ Variation Order. Keep the existing child for `construction_items`. Move saved resource selector rows by parent type and field. Update the shared mapping dialog's include and exclude resource pickers and queries. [Frappe v15 Table MultiSelect control](../frappe-bench/apps/frappe/frappe/public/js/frappe/form/controls/table_multiselect.js#L148) |
| Resources Item Price and Resources Price List | Fetch UOM and item details from the typed target. In Update BOQ, find BOQs through BOQ Child for work-item prices and BOQ Items Resources for resource prices. Use the saved price record to resolve its target type. Route shared and Aljar Update BOQ callers through the matching rate path. Update rates on existing resource rows and recalculate through the BOQ service. Keep price-list matching and verify the draft update from criterion 3. |
| Construction Contract, Tendering Request, Construction Quotation and Contract Addendum | Keep `services/boq/mapping.py` as the shared expansion path. Retarget resource fields in contract items, split items, addendum rows and the child tables used by tender and quotation. Keep quantities, names, rates, amounts and all source links. Use the saved `boq_items_resources` row name for submission and cancellation. |
| Construction Invoice and Variation Order | Update resource link metadata, fetches and mappings, including the plural `Variation Order Items.item_resources` field and historical rows. Keep account and dimension selection on the work-item path in `construction_controller.py` and Aljar overrides. Keep existing approval, billing, posting and reversal methods. |
| BOQ Variation Order | Keep the existing flow classes. For Add New Scope, update resource preview, price lookup and generation. Keep the missing-analysis rejection when resource mode is on. For Update Current BOQ, preserve item eligibility, resource row references and quantity restoration. For Update Zero Qty Items, preserve promotion, allocation, inactive rows and cancellation. Resolve `item_code` as a resource and `master_item` as a work item in saved restoration data. |
| Purchase Taxes and Charges | Retarget Aljar's `custom_item_resource` and remove the hard-coded category from both pickers. Limit the resource picker to the document rows for the selected work item. Reuse `validate_tax_item_resources` for Aljar's Variation Order save and submit paths as well as its existing contract and invoice paths. Keep the resource-mode condition and all account and charge logic. |
| Price Variance | Keep work-item and variance-type eligibility in the existing mapping. Verify `aljar_system.override.construction_contract.make_price_variance` through its server entry point. Preserve source contract, quantities, rates and formula results. |
| Material Needed and Material Request Item | Retarget `Material Needed Item.item_resource` and `Material Request Item.custom_construction_item_resource`. Update Aljar's `get_boq_construction_item_resource` search to read the resource master. Keep BOQ and work-item scoping. Validate the selected resource against the same allowed set on save. Preserve Material Needed mappings, purchasing-item quantities and warehouse behavior. |
| Logs, reports and imports | Classify each persisted field by its writer, including contract and variation logs and BOQ variation cancellation snapshots. Check both apps' custom fields and Property Setters. Update BOQ Report's Item filter and Contractor Report's resource filters. Keep the invoice summary's work-item Link and resource Data column, and verify the resource values from invoice rows. Add Construction Resource to Referencing The Directly Related Linked Data and follow both fixed and typed links. Check dashboards, uploads and saved filters for old link targets. |

### Field inventory from the supplied site snapshot

The site queries identified 32 fields with `options = 'Construction Item'`, 26 in `DocField` and six in `Custom Field`. The tables below cover all 32 fields. Use this list alongside effective metadata, including Property Setters, and check stored values on the legacy copy before assigning migration rules.

| DocType from `DocField` | Planned disposition |
| --- | --- |
| BOQ Child | Keep `item_code` on Construction Item. |
| BOQ Variation Order Items | Keep `item_code` on Construction Item. |
| Construction Contract Items | Keep `item_code` on Construction Item. Move `item_resource` to Construction Resource. |
| BOQ Items Resources | Keep `master_item` on Construction Item. Move `item_code` to Construction Resource. Preserve the allocation row name. |
| Material Needed Item | Keep `construction_item` on Construction Item. Move `item_resource` to Construction Resource. |
| Resources Item Price | Keep the `construction_item` value field and add the target DocType for work-item and resource prices. |
| Variation Order Items Logs | Keep `item_code` on Construction Item. Move `item_resource` to Construction Resource. Check the embedded contract and variation rows used during reversal. |
| Construction Base Log | Verify historical values in `construction_item` against the source contract and variation. |
| Construction Item MultiSelect | Keep `item_code` on Construction Item for work-item selectors. Move rows from the saved `construction_items_resources` field to the resource selector child. |
| Construction Invoice Deductions | Verify `item_code` alongside Aljar's `custom_construction_item`. Preserve both fields and the deduction inputs and amounts. |
| Construction Contract Item | Verify historical values in `construction_item`. This is a separate DocType from Construction Contract Items. |
| `Price Variance  Child` | Keep `construction_item` on Construction Item. The mapper copies the contract row's work item. |
| Construction Items Block Allocation Child | Verify `item` against its allocation source and preserve the child row links. |
| Construction Contract Items Logs | Verify historical values in `item_code` against the source contract. Preserve accounts and billing values. |
| Price Variance | Verify `price_variance_item` against Item Price Variance and the legacy values. See the mapper discrepancy below. |
| Variation Order Items | Keep `item_code` on Construction Item. Move `item_resources` to Construction Resource. |
| Variation Order Construction Contract Item | Keep `item_code` on Construction Item. Check the contract-row mapping and variation upload. |
| Purchase Receipt Allocation Logs | Keep the `construction_item` value field and add the target DocType. Preserve the log and allocation references. |
| Construction Invoice Items | Keep `item_code` on Construction Item. Move `item_resource` to Construction Resource. |
| Construction Item Resource | Move `item_code` to Construction Resource. Keep the existing work-item parent and analysis fields. |

| DocType from `Custom Field` | Planned disposition |
| --- | --- |
| Construction Invoice Deductions | Verify `custom_construction_item` independently of the standard `item_code` field. Check site scripts and legacy deduction rows. |
| Item | Keep the `custom_construction_item` value field and add the target DocType. Update both app exports and the allocation log writer. |
| Material Request Item | Keep `custom_construction_item` on Construction Item. Move `custom_construction_item_resource` to Construction Resource. |
| Purchase Taxes and Charges | Keep `custom_construction_item` on Construction Item. Move `custom_item_resource` to Construction Resource. |

For fields marked **Verify**, check the writer, the source row, and each populated target on the legacy copy. Keep confirmed work-item links. If a field has a supported resource use, choose a fixed or typed link based on the confirmed uses. Report unresolved values in preflight before any writes.

The Price Variance mapper sets `price_variance_item` from `frappe.flags.args.type`. It checks that value against `Construction Item Price Variance.item_code`, which links to `Item Price Variance`. Keep this value out of work-item and resource overlap counts until its target is verified. If saved values match the mapper's contract, correct the Link target to Item Price Variance while keeping those values. Report any conflicting values for resolution before cutover. [Price Variance mapper](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract/construction_contract.py#L3559), [variance configuration schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_item_price_variance/construction_item_price_variance.json)

The repository also defines `item_code` and `item_resource` links on Construction Contract Split Items and Contract Addendum Item. Those four fields did not appear in the supplied outputs. Check whether each DocType and field is present in the site's effective metadata. Where present, keep `item_code` on Construction Item and move `item_resource` to Construction Resource. The Variation Order Items Logs writer also saves JSON copies of contract and variation rows. Include their resource keys when checking cancellation and reversal data. [Split items schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/construction_contract_split_items/construction_contract_split_items.json), [addendum schema](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/contract_addendum_item/contract_addendum_item.json), [variation log writer](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/variation_order_items_logs/variation_order_items_logs.py#L133)

## 3. Migration and rollback

1. Capture a disposable legacy baseline before schema sync. Reconcile the supplied link inventory against effective metadata, including Property Setters. Inspect site Client Scripts, Server Scripts, custom and query reports, imports, and permissions. Record each supported reference by DocType, field, role and owning app. Include saved filters, attachments and payloads read during cancellation.
2. Run a read-only preflight under the legacy schema. Classify by category and check the result against the old flag and usage. Use analysis children and resource columns as resource evidence. Use BOQ and other work-item columns and analysis parents as work-item evidence. Resolve mixed rows against the classified master. Report missing master or category links, groups, flag conflicts, overlapping uses, ambiguous references and target-name conflicts. Use a site-wide block for any contradiction before making data changes.
3. Produce one deterministic mapping per resource. Prefer `old_name → same_name` in the new DocType. Report affected and skipped counts per table and field, with failing document and child-row IDs. Take a database and files backup with the deployed app revisions recorded. Pause site writes from users, queues and integrations for the cutover.
4. Sync both apps' schema and customizations before the data write. Use an explicit site-scoped migration step after sync because Frappe v15.64.0 applies fixtures and customizations after the post-model patches. Retain the preflight information across schema sync and verify the same inputs before applying. Keep the site in maintenance until the data checks pass. [Frappe migration order](https://docs.frappe.io/framework/user/en/database-migrations), [installed migration sequence](../frappe-bench/apps/frappe/frappe/migrate.py#L115)
5. Apply data-only changes in one transaction per site. Create the resource masters and transfer their resource details, defaults and attachments. Backfill typed links and move saved resource selections. Update resource references and restoration payloads by saved row ID. When the name is kept, a fixed Link only needs the target changed in metadata. Check the complete set of live references before removing migrated resource definitions from Construction Item. Leave accounting and transaction lifecycle methods out of the migration. [Frappe transaction model](https://docs.frappe.io/framework/user/en/api/database)
6. Before committing, reconcile affected, skipped and error counts for every inventoried field. Check that migrated links resolve and that work-item names and allocation row IDs match the baseline. Compare document statuses, rates, quantities, amounts, account fields, posting flags and ledger balances. For a repeated run, verify existing targets and the migrated state before reporting them as skipped. A conflicting or partial state is an error.
7. On a write failure, report the failing reference and roll back the data transaction. If schema sync fails or the release needs to be reversed after commit, restore the database and files backup with both previous app revisions. Verify the restore on the disposable copy before deployment.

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

## Release decisions and open evidence

- Use one coordinated release of `fabrica_construction` and the affected `aljar_system` extensions. Keep the split in these apps. Stock and purchasing changes are limited to resolving existing construction references.
- Confirm legacy resource-only fields, saved mixed links, effective permissions, report scripts and import formats on staging. Resolve contradictory data with the site owner before cutover. Keep the migration mapping and comparison report with the release record.
- The supplied site results confirm field options. Stored references, effective overrides, deployment and acceptance outcomes still need verification.
