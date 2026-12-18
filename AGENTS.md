# Catalyst

A commodities derivatives pricing library exposed to Excel through Excel-DNA.
Python 3.13.13, managed with uv. Run everything through `uv run`.

## Principles

PRINCIPLES.md holds the tenets these rules derive from. When no rule applies, or a rule and a tenet conflict, the tenet decides.

## Before finishing any task

Run `.\check.ps1` (format, lint, types, tests) and fix what it reports.
Never add `# type: ignore` or `# noqa` to make it pass; fix the code.

## Style

- The seam validates types, once: a function's prepared path, `Registered.run` in `bridge.py`,
  which the host fetches once at registration, checks every argument against the
  function's own signature and hands the library the typed value, and converts the result by
  the declared return type. `docs/seam/inputs.md` and `docs/seam/outputs.md` are the map, and
  `docs/seam/README.md` is the way into everything written about the seam.
- No coercion at the seam. A boolean is not a number, text is never a number, empty text is not text.
- Blank and missing are different facts. Only a missing argument takes a declared default; a blank cell fails.
- The seam checks each argument alone, by type and shape, never by meaning. Meaning belongs to the library.
- No `isinstance` or `type(x) is` checks on internal calls. No `runtime_checkable` Protocols.
- No `__post_init__` that re-checks what its caller already established. Normalize, do not verify.
- `match` over enums with `assert_never` in the default arm. `NewType` for units and digests.
- Numerical code takes arrays and returns arrays. No per-item loops.
- No reload support, no retired-name lists, no compatibility shims. Cut over and let stale callers fail.

## Tests

- Use example tests for specific cases, property tests for general rules,
  and goldens for reviewed reference outputs.
- Test observable behavior and meaningful work budgets. Assertions that
  unwanted work or side effects do not occur are valid.
- Never change source and golden files in the same pull request.

## Docs

- Read in this order: PRINCIPLES.md, this file, `docs/architecture.md`, then the page that owns what you are changing.
- One owner per fact. A page says what the code does today and links to the owner for the rest;
  the owners are the table in `docs/seam/working.md` §10. A change edits the owners it changed and
  the references that no longer hold, not every page that mentions the feature.
- No routine stamps on a current page: no `Built in #N`, `since #N`, status lines or test inventories.
  A link to the pull request or ticket that explains a decision stays; a ticket carries its own
  status, and `docs/seam/history.md` the chronology.

## GitHub issues and Projects

Keep scope and acceptance criteria in the GitHub issue. When creating or updating one,
maintain its [Catalyst project](https://github.com/users/gobbles404/projects/1) fields in the same task.

- Check for an existing issue and parent arc first. For work in an arc, use GitHub's
  **sub-issue** relationship. A mention of the parent in the body does not populate
  the arc's filtered views. Leave standalone issues unparented.
- For a new arc, describe the outcome and stopping point in the parent issue.
  Set `Level` to `Arc` and `Next step` to the next decision or action.
- Set `Level` to `Issue` for sub-issues and standalone work. Put prerequisite issue
  numbers in `Depends on` and a short, observable acceptance check in `Desk check`
  where applicable. Leave unused fields blank.
- Set `Status` to match the work. Use `Discovery` for open requirements, `Backlog`
  for queued or blocked work, `Ready` when engineering can start, `In progress` for
  implementation or review, `UAT` for desk verification, and `Done` once verified.
  Closing an issue sets `Done`. Moving a card to `Done` leaves the issue open.
- Open issues are added automatically. Verify the parent and saved fields in the
  project and check the relevant view. If access is missing, report the issue link
  and exactly which updates remain.

## Pull requests

- One purpose. Conventional commit titles: `feat(scope): ...`, `fix(scope): ...`, `chore: ...`.
- Say what you did not do.

## Performance

- Work is measured by counts, not time. Code that prices, caches, hashes, or
  converts data takes a `WorkCounter` and reports what it did.
- Every change to such code keeps or updates the budget tests under
  `tests/performance`, and the pull request states the counts before and after.
- `tools/performance` holds the profiler and memory scripts. Use them to find
  where time goes; never gate a merge on a timing.
