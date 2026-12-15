# Set up Marja

## Use it without migrating

Open a coding harness with the Marja directory as its working directory. Ask a question that names the security decision you’re working on. The root instructions lead to the security guidance through the [agent index](../agents/AGENTS.md). No install, service, Penny checkout or Penny extension is required by Marja.

## Add the guidance to another project

Launch from **Marja**, not the target. Supply the target directory as one path (quote it if it contains spaces). Use `recommended <target>` for the standard layout. It copies the complete library to `docs/agents/security` in the target, merges a route into its root `AGENTS.md`, and adds or merges the intermediate `docs/agents/AGENTS.md` route. For Claude Code, it also adds or merges the `CLAUDE.md` import where applicable. It preserves target instructions rather than substituting Marja’s bootstrap.

Use `integrate <target>` if the target already has an instruction or documentation system and you want it to stay in charge of navigation. The assistant inspects the layout, asks about ambiguous ownership or conflicts, and proposes a route. If there’s no system to adapt, it explains the recommended fallback before requesting approval. If you omit the mode, expect a preference question; if you omit the path, expect a location question.

Review the proposed files, merges, backup location and rollback plan. Selecting a mode is **not** write authorization. Approve the bounded plan explicitly before any target write. Exact copies are checked against Marja’s pinned paths and bytes before and after installation. If integration changes files inside the corpus, approve the path mapping and content diffs as part of the plan; the result is an adaptation, not an exact copy. See [validation](../agents/project.md#validation) for independent checks.

Afterward, review the reported diff and open a fresh harness session in the target root. Verify that its instructions route to the copied security index. If applying or validating the merge fails, reconcile attempted writes against the recorded backups and change list. Do not reset unrelated target edits.

## Find the setup skill

Replace the example `./target` with the intended path, relative to the Marja working directory or absolute. `integrate` uses the same invocation pattern.

| Harness | Example | Documented conditions |
| --- | --- | --- |
| [Pi](https://docs.earendil.com/pi/latest/skills) | `/skill:setup recommended ./target` | Discovers `.agents/skills/` in a [trusted project](https://docs.earendil.com/pi/latest/security#project-trust). Documented in Pi 1.7.0; automatic discovery dates to 0.54.0. No `.pi` adapter. |
| [OpenCode](https://opencode.ai/docs/skills/) | `@setup recommended ./target` | V2 discovery includes `.agents/skills/` and prefers it over the Claude entry for the same name. [V1.2.27](https://github.com/anomalyco/opencode/blob/v1.2.27/packages/web/src/content/docs/skills.mdx) documents the canonical path; use the installed version’s invocation mechanism. `/setup` is not supplied as a custom command. |
| [Claude Code](https://code.claude.com/docs/en/skills#choose-where-skills-load) | `/setup recommended ./target` | Uses the `.claude/skills/setup` directory link; trailing text is appended to the skill when it has no argument placeholders. The root import works independently of newer versions’ [direct AGENTS.md discovery](https://code.claude.com/docs/en/memory#agents-md) (v2.1.277+ with no applicable Claude instruction file taking precedence). |
| [Codex](https://developers.openai.com/codex/skills) | `$setup recommended ./target` | Mention the skill or select it with `/skills`; provide mode and path as ordinary text. Discovery includes `.agents/skills/`. |

Discovery depends on version, trust, configuration and checkout behavior. Open from the root rather than relying on parent-directory scanning. A checkout with Git [`core.symlinks=false`](https://git-scm.com/docs/git-config#Documentation/git-config.txt-coresymlinks) can materialize the Claude link as a text file. Use a symlink-capable checkout, or open the canonical [skill file](../../.agents/skills/setup/SKILL.md) explicitly and request the same workflow. Don’t keep a second portable skill body in Marja. These instructions are based on upstream documentation and Pi loader inspection, not an end-to-end harness test matrix.
