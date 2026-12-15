# Vendored third-party skills (step 3.9, D-018 copy mode)

- **Source:** verified git blobs at pinned commits, copied by `scripts/vendor_skills.py`. Upstream license files sit beside each copy (`UPSTREAM-LICENSE*`).
- **Inventory:** per-file sha256 and folder hashes in `skills/INVENTORY.jsonl`. Check with `/usr/bin/python3 -I -S -B scripts/vendor_skills.py verify --inventory skills/INVENTORY.jsonl --root .`
- **Local modifications:** none (`"modified": false`). Overrides live in this file, not in the copies.

| Skill | Upstream | Commit |
|---|---|---|
| test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review, using-git-worktrees | obra/superpowers (MIT) | 522986dabe61 |
| sympy, hypothesis-generation | K-Dense-AI/scientific-agent-skills (MIT) | 157fc7be3a4b |

## Activation status
**ACTIVE (D-030, human approval 2026-12-16):** test-driven-development, systematic-debugging, verification-before-completion, receiving-code-review, as user-scope symlinks `~/.agents/skills/<name>` → this folder's copy, and `~/.claude/skills/<name>` → `../../.agents/skills/<name>`. Lead review verdict: no conflict with AGENTS.md gates once the overrides below apply; they rank below gates and human instructions (D-011).

**NOT ACTIVE:** using-git-worktrees, sympy, hypothesis-generation, and every helper script.

Rule kept from 2026-12-14 for any further activation:
1. The lead reviews each SKILL.md for conflicts with AGENTS.md (gates, D-012, D-017) and records the verdict here.
2. The human approves activation.

## Harness overrides (take precedence over the vendored text; D-011)
- **using-git-worktrees:** never create a worktree in place or commit `.gitignore` implicitly (upstream L108/L122). Use the lead-assigned checkout (ARCHITECTURE §8 W1). If unavailable: STOP.
- **systematic-debugging:** `find-polluter.sh` and `condition-based-waiting-example.ts` are reference text only; never executed.
- **hypothesis-generation:** the 7 helper scripts are **inert**. Running them needs separate human approval, then the inspected runner `/usr/bin/python3 -I -S -B`, with only the verified `scripts/` dir on `sys.path` (DEPENDENCY_INVENTORY §3). Bare `python3` examples in its text are overridden.
- **sympy:** run only in the analysis env (D-018), never in the Isaac Lab env.
