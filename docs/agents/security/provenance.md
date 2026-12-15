# Corpus provenance

Marja imported Penny’s 235-file security tree at commit `708ed8317370d7c29026a79b8f83bca015b692b4` on 2026-12-15. The import preserves source paths within the corpus, decision records, source citations, and historical evidence limits. Marja changed links and supporting guidance for standalone use; it did not renew acceptance or exercise any target.

## Standalone changes

- Deployment references now resolve to a local adaptation of Penny’s deployment conventions. The effective route, transport, directional containment, maintenance, and rollback controls travel with the corpus.
- Proportionality, bounded evidence, and comparison/oracle references now resolve to [evidence principles](assurance/evidence-principles.md); upstream lookup is covered by [dependency guidance](coding/dependencies.md#current-upstream-documentation). The secure-coding baseline uses the local routing index instead of requiring a documentation graph.
- The behavior-evidence example link was repaired. The finding report now links to the defensive owner map, and the temporary evidence prefix no longer assumes Penny. No evidence fixture was run.
- The original acceptance records and their identifiers remain as history. Path-history pairs record old names, not required files. Manifest operands name the original repository-relative paths; when the corpus is relocated, the subtree suffix still identifies the corresponding file, but path-sensitive manifest identities must not be silently rebased.

## Module identities

Each row uses the exact listed order, path spelling, two spaces, lowercase per-file SHA-256, and LF from the [acceptance contract record](assurance/acceptance/module-acceptance-records.md#documentary-scope). The table compares recomputed source and initial Marja snapshots. These are content identities, not review receipts. All eight records were already `reassessment-due` upstream; changed Marja bytes are also `reassessment-due`, and matching bytes do not renew acceptance. Source-record comparison is against the recorded second-stage identity.

| Module | Source snapshot SHA-256 | Marja snapshot SHA-256 | Source vs. recorded identity |
| --- | --- | --- | --- |
| `MOD-WEB-01` | `e9e1b8083920fbfe540c74f4669f33d824f478ae2c904966887555a5c6f26a6e` | Same as source | Matches |
| `MOD-NET-01` | `3640598e7ced38c75c66fc9e1c17c47600ce5a94f566047c26f031f1850e2ae5` | `169b16d0de8dfd13ecee10448ca49a14a9f9848289622e767aaa7ab4704c8aa9` | Matches |
| `MOD-IDC-01` | `5d194e07b826430a8df699f866d947bba671588e28c00e7be60f2fc5c5df84ff` | Same as source | Matches |
| `MOD-CLI-01` | `3da6c030d0a4b1abe4395121b03bc5091b3188ac7efbf30fa800912de843309f` | Same as source | Matches |
| `MOD-NAT-01` | `9dcea218ca48490f3eaf25b94e511bac69b23fd6f28c2e22d4bbf79bc3153b3a` | `d93f21937760cd6ad474ffaa601ed9c5cc85b8543f238ab9bc56825048f7c797` | Matches |
| `MOD-CRY-01` | `c65dd2dde28ee0b6916cba94925d2ea5e63729676dd6445667052e3519ebb3ce` | Same as source | Matches |
| `MOD-HWO-01` | `bc9563b9c71afd09f765dc3e5de302fc8ea398acd26b0fe1cc78c858e6ada881` | Same as source | Matches |
| `MOD-AI-01` | `d6af3aa055f9dbf0b473056f9a513023d8b8e1c76a926afdb011a11d99fe3fe2` | Same as source | Matches |

## Inherited license and notices

Penny contains a GNU Affero General Public License v3 text. The [verbatim inherited license text](LICENSE) is packaged here so it travels with the corpus; it is not a new license declaration for Marja’s original tooling or a conclusion about every third-party source cited in the corpus. Preserve the upstream notices and this dated change record. Before distributing Marja or integrating it into a project that will be distributed, confirm the applicable rights, notices, and compatibility with that project’s terms. Do not infer a relicensing grant from this extraction or a citation.
