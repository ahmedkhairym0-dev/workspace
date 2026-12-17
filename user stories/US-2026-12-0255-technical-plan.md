# US-2026-12-0255 Technical Plan

Use **Accumulative Construction Contract** to select the quantity entry flow on Construction Invoice. Show read-only **Accumulative Quantity** and **Accumulative Amount** on each Material on Site row and in Totals. [User story](US-2026-12-0255.md)

## Current behavior

Material on Site stores `qty` and `amount` as values to date. The row controller subtracts the previous values to calculate current values. The contract carries forward the stored values to date for the next invoice. [Material on Site row controller](../frappe-bench/apps/fabrica_construction/fabrica_construction/fabrica_construction/doctype/material_on_site_items/material_on_site_items.py)

## Data entry

| Accumulative Construction Contract | Enter in Quantity | Example with Previous Quantity of 2 |
| --- | --- | --- |
| Checked | Full quantity to date | Enter **10**. Accumulative Quantity is **10** and Current Quantity is **8**. |
| Unchecked | Quantity for this invoice | Enter **8**. Accumulative Quantity is **10** and Current Quantity is **8**. |

Enter **Rate** in both modes. Use the invoice's existing checkbox value to select the flow. After saving, compare the accumulative and current values on the row and in Totals.

## Design

| File | Change |
| --- | --- |
| `material_on_site_items.json` | Add read-only Float `accumulative_quantity` and reuse the hidden Currency field `accumulative_amount`. Keep both fields hidden by default because the child DocType is shared. |
| `construction_invoice.json` | Add read-only Float `total_material_on_site_accumulative_quantity` and Currency `total_material_on_site_accumulative_amount` in Material on Site Totals. Use the invoice's `currency` for both new amount displays. |
| `construction_invoice.js` | Select one editable Quantity control for the invoice grid. Show the two read-only row fields. Populate the display fields on form refresh and after the existing Material on Site totals calculation. |

1. When checked, use `qty` as the Quantity input. Keep `current_quantity` read-only.
2. When unchecked, use `current_quantity` as the Quantity input and hide the `qty` control. On entry, set `qty` to `previous_quantity + current_quantity` before the existing save calculation. On open, derive the input from stored `qty - previous_quantity`.
3. Copy the calculated `qty` and `amount` into the accumulative display fields. Sum both values in the same pass over the invoice rows. Refresh the display without marking the form dirty.

The existing controller calculates amounts from the stored quantity to date and the row rate. Store the quantity to date in `qty` in both modes. This preserves the meaning of saved rows, the next invoice's opening balance, and the existing spreadsheet `qty` column.

## Acceptance checks

1. Use one staging draft per checkbox state. Each draft has two rows with the same UOM and Previous Quantity values of 2 and 0.
2. Set both rows' WIP Account and Cost Center from Construction Invoice Items. Enter the values below for each mode, then save and reopen each draft.

| Row | Quantity when checked | Quantity when unchecked | Rate | Accumulative Quantity | Accumulative Amount | Current Quantity | Current Amount |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 8 | 20 | 10 | 200 | 8 | 160 |
| 2 | 5 | 5 | 30 | 5 | 150 | 5 | 150 |
| **Totals** | | | | **15** | **350** | **13** | **310** |

3. Check that each reopened draft shows the input for its mode. Verify that both new fields are read-only and amounts use the invoice currency.
4. Open Material on Site on a Construction Contract and check that both new row fields are hidden.
5. Submit the unchecked draft and create the next invoice from its contract. Verify that the first row starts with Previous Quantity **10** and current Quantity **0**.
