# Marja maintenance

Marja is portable documentation, a static setup skill, and a read-only validator with a checked source inventory. It has no service, package install, or deployment step. Inherited examples are documents; do not run them as part of repository validation. A setup request authorizes target writes only after the operator approves the bounded plan.

## Routing and portability

Keep root `AGENTS.md` a bootstrap: one H1, concise reading guidance, no procedures, and one triggered route to the next-level `docs/agents/AGENTS.md` index. Keep `CLAUDE.md` to one H1 and one triggered Markdown route to the root `AGENTS.md`, not an automatic import. In `docs/agents/`, each directory containing routed Markdown needs an `AGENTS.md` with an H1 and one entry per direct Markdown child and direct child index. Use `MUST READ FOR`, `READ WHEN`, or `CONSULT WHEN` followed by a positive trigger, ` — ` and a short description. Update the parent route in the same change as adding, moving or removing a page. Keep `docs/humans/` prose-based and free of `AGENTS.md`.

The root bootstrap budget is 60 physical lines and 4,096 UTF-8 bytes. Other Markdown pages can use up to 250 lines and 16,384 bytes. Split pages by responsibility before making them larger. Keep local links portable and relative, and use inline links, reference definitions and ATX headings or explicit HTML ids for fragments. Use link syntax for actual dependencies rather than relying on bare paths. The security subtree must resolve independently; do not depend on files outside it. Keep historical path spellings only as labeled evidence. Public primary URLs are allowed as citations, not as a replacement for required local instructions.

Keep the canonical skill at `.agents/skills/setup/SKILL.md`, with only the portable `name` and `description` frontmatter and ordinary text arguments. Keep `.claude/skills/setup` a real directory containing only `SKILL.md`, with the same portable frontmatter fields and one triggered Markdown route to `../../../.agents/skills/setup/SKILL.md`. The wrapper must tell the assistant to read the canonical skill in full and carry it out with the original user arguments unchanged; it must not contain a second workflow. See the [setup guide](../humans/setup.md#find-the-setup-skill) for supported discovery and invocation evidence.

## Validation

From the Marja root, run Python 3.10 or later; only the standard library is required:

```sh
python3 tools/validate.py
python3 -B -m unittest discover -s tools -p 'test_*.py'
```

To check a copied corpus, run the **trusted Marja validator**, not a script from the target. The argument is the actual copied security directory, even if integrated at a different location:

```sh
python3 tools/validate.py --corpus '/path/to/target/docs/agents/security'
```

Full and ordinary `--corpus` checks compare every regular file’s corpus-relative path and raw SHA-256 with Marja’s pinned `tools/corpus.sha256` inventory. Missing, changed and unexpected files fail, including files under hidden or cache directories inside the corpus. Empty directories and modes are not part of byte identity; symlinks and special files in the corpus are rejected. The inventory lives beside the trusted validator, outside the corpus, and is neither copied by setup nor read from the target.

Run on a stable checkout or copied snapshot; the validator is not a filesystem sandbox for a tree being modified concurrently. The command exits nonzero on errors. Full mode checks the local tree (excluding `.git` and Python bytecode cache directories outside the corpus); corpus mode checks only the supplied subtree, not the target’s wiring. The checks cover routing shape/reachability, portable filenames and local destinations, links and fragments, document budgets, the root and Claude routes, the route-only setup wrapper, canonical skill structure, and likely corpus paths in prose, including code spans. Only the obsolete operand of an explicitly marked historical rename is exempt from resolution. Keep links in the supported Markdown forms: the validator is not a full renderer, and its prose scan cannot recognize every implicit dependency. Manually audit changed prose, examples, and external citations for hidden dependencies; it does not access the network or establish security, acceptance, or harness behavior.

## Refresh the pinned inventory

Only refresh after deliberate canonical corpus changes. Generate a candidate on a trusted Marja checkout, never from a migration target. The maintainer command checks structure and prints the candidate to standard output; it does not update the pinned file or pass the normal inventory check.

```sh
candidate=$(mktemp tools/.corpus.sha256.XXXXXX)
python3 tools/validate.py --inventory-candidate > "$candidate"
```

Stop if generation fails. Review `diff -u tools/corpus.sha256 "$candidate"` together with the actual corpus diff. Account for **every added, removed and changed path**, including non-Markdown files; reject unexplained changes. Only after review, replace the pinned file explicitly with `mv "$candidate" tools/corpus.sha256` and rerun full validation, tests, and a standalone-copy check. Do not refresh a pin to accept a failed copy. Keep the inventory with the canonical corpus change under the same review.

When changing inherited guidance, inspect the source diff, retain domain evidence provenance and exact historical acceptance identifiers, and mark affected packet identities `reassessment-due` pending qualified review. Report commands and results, changed scope, and any checks not run. Do not claim runtime tests from static checks or copy operational authorization between projects.

## Adapted copies

Keep a separate UTF-8 JSON record outside the target and have the operator approve its exact contents and the corresponding diffs. Use two top-level keys:

- `source_inventory_sha256`: SHA-256 of the trusted `tools/corpus.sha256` file, including its final LF.
- `changes`: object keyed by each changed or moved source path, relative to the corpus root. Each value has `destination` (corpus-relative path), `sha256` (lowercase SHA-256 of the approved destination bytes), and `delta` (nonempty description of the change and why it is needed; say explicitly when a move changes no bytes).

Unlisted source paths map to themselves with their original digests. The completed mapping must be one-to-one, without omitted or additional files; keep project-specific wrapper docs outside the corpus. Keep the corpus self-contained and preserve evidence provenance and source citations. Review the actual diffs for preserved controls and flag affected identities `reassessment-due`; the record and checker cannot make that judgment or establish approval.

```sh
python3 tools/validate.py --corpus '/path/to/adapted/corpus' --adaptation '/path/to/approved.json'
```

Run this against both staged and final trees with the same approved record. It verifies all mapped paths and bytes and runs the standalone structure checks, but reports an adaptation, not an exact match. A target-generated record or one reconstructed from the final files is not an approval or an independent comparison.
