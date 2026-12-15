---
name: story-to-merge-requests
description: Prepare story-linked branches, commits, and merge requests for production and develop. Adapt the story independently to each branch.
---

# Story to Merge Requests

Deliver one user story against the app's production branch and `develop`.
Treat each branch as a separate implementation of the same requirements.

## Establish scope

1. Read the user story and extract its exact ID and acceptance criteria.
2. Identify the target app, its Git repository, and applicable repository instructions.
3. Inspect existing changes, commits, branches, remotes, and merge requests.
4. Identify the production base from repository evidence or explicit user instructions.
   Common names are `master`, `main`, and `version-15`.
   If multiple candidates remain, ask which one applies.
5. Use `develop` as the development base unless the user specifies another branch.

Preserve unrelated work. Do not stage changes from another story or app.
Creating this skill does not authorize running its workflow.

## Naming and references

Use a short description of the actual change.
Preserve the exact user story ID.

Branch names must end with the story ID:

- Production: `<type>/<task-slug>-production-<story-id>`
- Development: `<type>/<task-slug>-develop-<story-id>`

Example:

- `fix/interim-payment-totals-production-US-2026-12-0391`
- `fix/interim-payment-totals-develop-US-2026-12-0391`

Commit messages must contain a meaningful title and factual bullet points:

    fix: correct interim payment totals [US-2026-12-0391]
    - Calculate totals from the applicable payment rows
    - Preserve the required rounding behavior

Write each commit message from that branch's actual changes.
Do not reuse claims that apply only to the other implementation.

Merge request titles must include the outcome, target, and story ID:

- `fix: correct interim payment totals (production) [US-2026-12-0391]`
- `fix: correct interim payment totals (develop) [US-2026-12-0391]`

## Merge request defaults

Apply these settings to both production and development merge requests.
Record each feature branch's original base when identifying or creating that branch.
Use that base as the target. Do not assume the project's default branch is correct.
Keep source branch deletion unchecked.
Assign the merge request to Ahmed Khairy.
Resolve his account to its numeric user ID on the target GitLab instance.
If the name matches multiple accounts, ask for his username before selecting an assignee.

For a new merge request form URL, use `/<group>/<project>/-/merge_requests/new` with these query parameters:

- `merge_request[source_branch]`: the pushed feature branch.
- `merge_request[target_branch]`: that feature branch's recorded base.
- `merge_request[force_remove_source_branch]=0`: leave source branch deletion unchecked.
- `merge_request[assignee_ids][]`: Ahmed Khairy's resolved numeric user ID.
- `merge_request[title]`: the meaningful, story-linked title defined above.

URL-encode all parameter names and values.
Opening this URL only prefills the form. Report creation only after the merge request is submitted successfully.
For REST API creation, use `remove_source_branch=false`, the same `target_branch`, and `assignee_ids` containing his numeric ID.
Verify the target, assignee, and deletion setting before reporting delivery as complete.

## Production delivery

1. Inspect the user's existing production-based branch and its story changes.
2. Compare the changes with the production base and acceptance criteria.
3. Identify missing requirements before proposing any additional edits.
4. Propose a meaningful branch name, commit message, and merge request title.
5. Follow repository approval requirements before editing or committing.
6. Stage only the approved story changes.
7. Commit, push the feature branch, and create the merge request when authorized.
8. Target the identified production base explicitly.

Reuse existing commits and merge requests where applicable.
Do not duplicate a delivery that already exists.
Do not rewrite published history or rename a published branch without approval.

The merge request description must include the story reference, behavior changes,
validation results, and any unmet acceptance criteria.

## Development delivery

1. Fetch remote changes and update `develop` from its tracked remote branch.
2. Use a fast-forward update. If local history diverges, report it before proceeding.
3. Preserve existing work through a separate worktree when needed.
4. Create the development feature branch from the updated `develop` tip.
5. Read the story again and inspect the relevant implementation on `develop`.
6. Check which acceptance criteria already work on this branch.
7. Identify differences in APIs, schema, hooks, helpers, and application structure.
8. Explain the required development-specific change and obtain any required edit approval.
9. Implement only the missing requirements using development's existing patterns.
10. Validate this implementation separately.
11. Prepare its own branch name, commit message, and merge request.
12. Follow required commit approval, then push and target `develop` explicitly.

Use the production diff to understand intent.
Do not cherry-pick, merge the production feature branch, apply its patch,
or copy its files into the development branch.

If develop already satisfies the story, report the evidence.
Do not create an empty commit or merge request.

## Validation and completion

Check each acceptance criterion separately on both branches.
Follow repository rules for simulated versus executed tests.
Never describe simulated results as executed tests.

Before each delivery, inspect the complete diff against its target base.
Confirm that only the intended story changes are included.

Report each target's branch, commit, merge request link, and validation status.
Explain material implementation differences and any remaining blockers.
Do not merge either merge request or deploy either implementation.
