# US-2026-12-0487 Technical Plan

Improve item entry, zero-quantity validation, and allocation choices in **BOQ Variation Order**. Implement the common behavior in `fabrica_construction`. Preserve Aljar's exemption for floor allocations on old BOQs. [User story](US-2026-12-0487.md)

## Proposed file changes

| File | Change |
| --- | --- |
| [boq_variation_order_items.json](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order_items/boq_variation_order_items.json) | Change the label of `item_code_text` to **Item Code Text**. Keep the existing fieldname so saved text stays on the same field. |
| [boq_variation_order.js](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/boq_variation_order.js) | Reuse the saved item mode to show and require the active item-code field in the grid and expanded row. Set the row's **Scope** from its selected **Work Type**. Show required markers from the effective field state. Apply the saved zero setting to quantity warnings. Register the Floor search for editable rows and the Filtering section. |
| [boq_variation_order.py](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/boq_variation_order.py) | Expose the linked BOQ's saved zero setting to the form. Handle a matching Add New Scope row at zero before the existing deletion path. Add a Floor link query for this DocType. |
| [flows/add_new_scope.py](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/flows/add_new_scope.py) | Validate zero quantities against the linked BOQ on save and submit. Report the affected row numbers when zero is disallowed. |
| [test_boq_variation_order.py](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/test_boq_variation_order.py) | Extend the existing tests for zero allowed and disallowed, matched and unmatched rows, and cancellation. Cover the Floor query's single and multiple parent selections. |

## Implementation details

### Item code, Scope, and required fields

- On draft load and grid render, use the existing visibility logic for linked and text modes. Apply the same visibility and required state to the grid and expanded row. Check the state again after saving and reopening.
- Add a child-row `work_type` handler. Read `parent_construction_category` from the selected Construction Category and set `scope` on that row. Apply the response only if the row still has that Work Type. This works with empty form-level filters and saves Scope with the draft.
- Render required markers from the field's current mandatory state after its conditions and site overrides are applied. In **Update Current BOQ**, an ordinary Floor row requires **Building Number** and **Floor**. For an Aljar BOQ marked `custom_old_data`, keep Building Number optional under the existing exemption. [Aljar client rule](../frappe-bench/apps/aljar_system/aljar_system/public/js/utils/hierarchy_utils.js) · [Aljar server rule](../frappe-bench/apps/aljar_system/aljar_system/override/boq_variation_order.py)

### Zero quantity in Add New Scope

Use the BOQ field `move_zero_quantity_items_on_submit`, labeled **Accept zero QTY**. The server reads it from the linked BOQ and enforces the rule in the flow's existing validation. The form uses the same saved value for quantity entry, spreadsheet warnings, and the submit prompt. [BOQ metadata](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq/boq.json)

| Saved setting | Row | Expected result |
| --- | --- | --- |
| Enabled | No match for the item and allocation | Insert a BOQ row at `0` through the existing insert path. |
| Enabled | Matching item and allocation | Keep the original row and quantity, including for a contracted row. Record no BOQ mutation for cancellation to reverse. |
| Disabled | Any row at `0` | Reject save and submit with the affected row number. |

Use the existing item and allocation match. Apply the matched-zero rule before the shared code checks contracted quantity or deletes a row. Keep the deletion rules and warnings for **Update Current BOQ**. On cancellation, only the zero row created by this order is eligible for removal.

### Allocation choices

Reuse the existing Project → Zone → Block → Building filters. In the schema, Block is `building_type`. Add a search for distinct Floor records through matching Units, with the user's link-search permissions. Filter by the selected Project, Zone, Block, and Building. A multi-select accepts any selected value at its level, while filters at different levels all apply. Filter Units by Floor once a Floor is selected.

Register the search on editable rows in both flows and in Filtering where visible. Use the row's Project for row searches and the linked BOQ's read-only Project for Filtering. Reuse the existing row logic that clears Floor and Unit when Building Number changes. Keep contracted-row locks and allow Aljar's old-data rows to search for Floor without selecting a Building. During the acceptance walkthrough, check the existing Filtering change that clears the item table, including manually added rows. [Current client logic](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/boq_variation_order/boq_variation_order.js)

## Branch and site compatibility

- **Develop.** Build on the existing manual Add Row support and saved `use_item_text` mode. The four production-code files in the table are the planned scope.
- **Master.** Review the pending `0454` work before porting. Master needs manual Add Row support and a saved item-mode source. The pending production work reads the current Construction Settings when it creates the order. The branch plan must account for that difference. If it still lacks a saved mode on the source BOQ, include `boq.json`, `boq.py`, and `boq_variation_order.json` in the prerequisite patch. Confirm how to handle pre-existing BOQs without a saved mode before adding any backfill. [Pending 0454 worktree](../.worktrees/fabrica-construction-US-2026-12-0454-production)
- **Customer apps.** Verify Aljar with ordinary and old BOQs, Alqamzi with its BOQ save override, and Kunouz with an existing Work Type whose parent is known. The proposed patch is app-local. Before staged testing, check the installed versions and site-level scripts and field overrides, including the deployed UC version because its configured branch was unavailable. [Site configurations](../scripts/sites)

## Verification after implementation

1. Use the six submitted BOQs from the story. Verify both item modes after reopening a draft, same-row Scope, and the required markers on the form, grid, and expanded row.
2. Verify zero on manual and spreadsheet-edited rows. With zero allowed, submit one new row and one row matching an original quantity of `5`. Confirm quantities of `0` and `5` respectively, then check cancellation. With zero disallowed, confirm the row-specific error and no BOQ change.
3. Verify single and multiple Building selections, Floor narrowing, and Floor and Unit clearing after a Building change. Confirm that Update Current BOQ keeps its contracted-row locks.
4. Run the checks on representative staging configurations for both branches. Include Aljar's old-data exemption, Alqamzi's linked-BOQ save, and Kunouz's Scope fixture.
