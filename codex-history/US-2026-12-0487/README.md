# US-2026-12-0487 session handoff

Saved 2026-12-17. The story improves item entry, required-field markers, and allocation choices in BOQ Variation Order. The app is `fabrica_construction`. GitLab remote project is `frappe_erp/fabrica_construction` on `git.fabrica-dev.com`.

[User story](../../user%20stories/US-2026-12-0487.md) · [Technical plan](../../user%20stories/US-2026-12-0487-technical-plan.md)

## Delivery state

| Target | Feature branch | Base commit | Staged patch |
| --- | --- | --- | --- |
| `develop` | `fix/boq-variation-order-develop-US-2026-12-0487` | `21075a15231d029a2f9fa67e8c3fcaaf8769f4cf` | [develop.patch](develop.patch) |
| `master` | `fix/boq-variation-order-production-US-2026-12-0487` | `e7c5c004f45ecabde43e4fe236b7bfc35f1a0643` | [master.patch](master.patch) |

Both patches contain the complete staged changes for their branch, including the new allocation module. The original worktrees are `.worktrees/fabrica-construction-US-2026-12-0487-develop` and `.worktrees/fabrica-construction-US-2026-12-0487-master`. The ordinary bench app checkout holds an earlier staged copy. The separate `0454` worktrees contain existing work for a different story.

The feature branches are local. Commits, pushes, and merge requests await explicit approval under the repository instructions.

## Implemented behavior

- Use the saved BOQ item mode to show and require the active **Item Code** or **Item Code Text** field. Preserve the typed value on save and reopen.
- Fill the row's **Scope** from the selected **Work Type's Parent Construction Category**. Text-mode Add New Scope drafts can save before Work Type is set. Work Type is required on submit.
- Show required markers in the form, grid, and expanded row. Apply the Work Type and allocation conditions and preserve Aljar's legacy Floor exemption.
- Filter Zone, Block, Building, Floor, and Unit by their selected parents in editable rows and visible Filtering. Find distinct Floors through Units and support multi-select parents. Clear a row's Floor and Unit when its Building changes.
- Enforce the linked BOQ's saved **Accept zero QTY** setting in Add New Scope. When enabled, insert an unmatched row at zero and preserve a matching row's quantity. When disabled, report the affected rows. Keep the existing Update Current BOQ quantity rules.
- Apply the requested follow-up hierarchy checks to the header and row data. Validate changed Floor allocations while preserving unchanged mapped allocations during quantity-only edits.

Develop already had saved item mode and manual Add Row support. Master adds those prerequisites, retains the previous fallback for older BOQs without a stored mode, and preserves the existing Filtering visibility.

Aljar has a BOQ Variation Order override for legacy Floor allocations without a Building on old BOQs. Alqamzi customizes the linked BOQ controller. Kunouz hides the category parent fields on the Construction Category form. Select a known valid category when testing Scope there. The UC manifest refers to a customer-app branch that was unavailable in GitLab, so its deployed version is still unverified.

## Verification

The staged versions passed syntax and diff checks, isolated JavaScript marker checks, and the new mocked regression checks. The full mocked test module had 24 of 25 tests pass on develop and 22 of 23 on master. In both branches, `test_new_scope_preview_calculates_resource_rates_per_row` also failed on the unchanged baseline.

Browser and staging acceptance checks remain pending. Use the story's six separate BOQs to verify both Item Code modes after reopen, the matching and unmatched zero cases, same-row Scope, conditional asterisks, and single- and multi-parent allocation choices in both flows.

## Resume on another PC

Copy this folder to the other PC using a private transfer. The patches carry the uncommitted code. A normal Git fetch only brings down the base commits. The linked story and plan were local files, so copy them separately if the other workspace does not have them.

Run these commands from the `fabrica_construction` repository in a clean checkout. Use the copied folder's absolute path in place of `/path/to/US-2026-12-0487`. Run each pair in a separate checkout or switch branches only after preserving the first branch's staged changes.

```sh
git switch -c fix/boq-variation-order-develop-US-2026-12-0487 21075a15231d029a2f9fa67e8c3fcaaf8769f4cf
git apply --index /path/to/US-2026-12-0487/develop.patch
```

```sh
git switch -c fix/boq-variation-order-production-US-2026-12-0487 e7c5c004f45ecabde43e4fe236b7bfc35f1a0643
git apply --index /path/to/US-2026-12-0487/master.patch
```

Fetch the respective target if the base commit is absent. If a feature branch already exists, inspect its status before applying a patch.

## Draft commit messages

### Develop

```text
fix: improve BOQ Variation Order entry and validation [US-2026-12-0487]

- Show the active Item Code field and mark required fields
- Fill row Scope from Work Type and filter allocation choices by parent
- Apply the linked BOQ's saved zero-quantity policy on save and submit
```

### Production

```text
fix: improve BOQ Variation Order entry and validation [US-2026-12-0487]

- Use the linked BOQ's saved item mode and enable manual Add New Scope rows
- Mark required fields, fill Scope, and validate allocation choices
- Apply the saved zero-quantity policy and preserve matching BOQ rows
```

After approval, commit and push each feature branch and open its merge request against the target in the table. Use a story-linked title with the target, assign the MR to Ahmed Khairy, and keep the source branch after merge. Verify the assignee on the target GitLab instance. Include the known baseline failure and pending staging checks in each MR.
