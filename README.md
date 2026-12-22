# agents-workflow

**A multi-agent software development workflow for [Claude Code](https://docs.claude.com/en/docs/claude-code).**
One coordinating session, 17 specialised agents, process scaled to the size of each request, and a human who makes every decision that matters.

> The system files are written in Italian, my working language. This page explains how the system works.

---

## Why

One AI agent on a long task tends to lose context, skip checks, make decisions nobody asked for, and say "done" before it is done. This repository turns that into an engineering process:

- **Separation of roles.** The agent that writes the code is never the one that reviews it. The agent that makes a decision is never the one that challenges it.
- **Proportional process.** A typo fix doesn't go through architecture review. A payment flow does.
- **Everything on file.** Specs, designs, tasks, objections and checks live in versioned Markdown, so any session (human or AI) can pick the work up again.
- **Decisions outlive features.** A design decision that binds the whole project is promoted, on acceptance, to a project-level decision record (ADR). Triage, architect, planner, reviewer and challenger read them, and changing one takes an explicit `Supera:` (supersedes).
- **One word, one meaning.** A short glossary fixes the system's terms, in the spirit of ASD-STE100 controlled language: no synonyms across instructions and documents.
- **Human in the loop where it counts.** Production, secrets, database writes, paid AI calls and final acceptance always need my explicit OK.
- **The system improves itself.** Errors are logged, recurring ones get fixed, and a dedicated agent proposes changes to the workflow based on real sessions.

---

## How a request flows

```mermaid
flowchart TD
    U([Request from me]) --> M[Main session<br/>coordinates, never writes code]
    M --> T[triage<br/>area, weight, risk, rules]
    T --> C1[challenger<br/>can only raise weight or risk]
    C1 --> W{Weight}

    W -->|XS / S| E1[Executor]
    W -->|M / L| FA[functional-analyst<br/>spec.md + acceptance criteria]
    FA --> AR[architect<br/>design.md]
    AR --> C2[challenger<br/>objections on spec and design]
    C2 --> P[planner<br/>tasks with dependencies]
    P --> E2[Executors in parallel<br/>one git worktree each]

    E1 --> CK[Automated checks<br/>tests, lint, types]
    E2 --> CK
    CK --> R[reviewer · security · test<br/>clean context, no edits]
    R -->|fail, max 2 attempts| E2
    R --> FE[Feature end<br/>criteria verified one by one]
    FE --> H([My review:<br/>accepted · to fix · discard])
    H -->|accepted| D[Merged into develop]
```

### Weights

Every request gets a weight, and the weight decides the path:

| Weight | Path | Time budget |
|---|---|---|
| **XS** | executor → automated checks → my review | 30 min |
| **S** | executor → automated checks → reviewer → my review | 2 h |
| **M** | short analysis → architect if needed → planner → executors → checks and reviewer → feature-end verification → my review | 1 day |
| **L** | full analysis → **my OK** → architect → planner → **my OK** → executors → checks and reviewer → feature-end verification → my review | agreed |

Agents can **raise** weight and risk on their own. Only I can **lower** them. If the time budget is exceeded by 2x, the work stops and I'm told.

Risk is independent of weight: a request that touches login, payments, personal data, migrations or secrets adds security, privacy, accessibility, performance or SEO checks even on XS.

---

## The agents

| Group | Agent | Role |
|---|---|---|
| **Planning** | `triage` | Classifies the request: area, weight, risk, applicable rules, phases to activate |
| | `functional-analyst` | Writes `spec.md`: what and why, with testable acceptance criteria. No technical choices |
| | `architect` | Writes `design.md`, analyses new repositories, writes stack profiles. Doesn't change requirements |
| | `planner` | Splits a feature into tasks with area, weight, risk, rules, dependencies and files touched |
| **Adversarial** | `challenger` | Challenges other agents' decisions with concrete objections *before* they take effect. Never rewrites anything |
| **Executors** | `design` · `frontend` · `backend` · `database` · `devops` · `mobile` · `documentation` · `test` | Write the code for their area, following the task, the spec and the standards. No git commands |
| **Control** | `reviewer` | Reviews the diff with a clean context against task rules, spec criteria and standards. Read-only |
| | `security` | Reviews changes touching auth, permissions, secrets, data, payments, and fixes the vulnerabilities it is assigned |
| | `test` | Test strategy, end-to-end tests, and final verification of every acceptance criterion |
| **Meta** | `system-analyst` | Analyses logged errors and real sessions, proposes what to remove, change or add to the system |

Analysis, design, review and challenge agents run on Opus. Triage and executors run on Sonnet. Read-only agents have no write tools at all.

### The challenger

The challenger is the part that changes results the most. It reads the spec, the design and the code, but **not** the conversation, so it can't inherit my assumptions. Its objections are classified `blocker`, `important` or `minor`, and the rule for answering them is strict:

> An objection can be rejected only with verifiable evidence written in the documents: a file and line, a repeatable measurement, a decision I wrote down before the objection, or a cost estimate. "It was intentional" is not evidence.

It also restates what it thinks the feature is for. If that summary differs from my request, the difference becomes a blocker.

---

## Multi-project management

All projects live in one private workspace, with one folder per project:

```
~/projects/
├── _standards/          ← shared standards (this repo)
├── _template/           ← skeleton for a new project (this repo)
├── system-errors.md     ← errors of the workflow itself
└── <project>/
    ├── project.md       ← repo, stack, commands, git policy, risk paths, my rules
    ├── status.md        ← short index: state, work in progress, next steps
    ├── access.md        ← references to secrets, never the values
    ├── errors.md        ← project errors, with occurrence count
    ├── docs/
    ├── decisioni/       ← project-level decision records (ADR-NNNN), with an index
    └── features/<feature>/
        ├── spec.md
        ├── design.md
        ├── challenges.md
        └── tasks/001-<name>.md
```

- **Automatic project detection.** When I open a session inside any repository, the main session reads `git remote -v`, normalises it to `org/repo` (host aliases don't matter) and finds the matching `project.md`. No match or more than one, and it stops and asks.
- **Per-project policy.** Each `project.md` declares who commits (`agent` or `user`), the branching model (gitflow or custom), the stack profiles in use, which paths are risky, and the permissions I have granted, with dates and my exact words.
- **Isolation.** A session never opens another project's folders. Secrets are passed only to the single command that uses them, read from the macOS keychain.
- **State that survives sessions.** `status.md` holds ordered next steps. A vague "go on" picks up the first open step. Long sessions save their decisions to files before suggesting a fresh session.
- **Onboarding a new project.** The template is copied, and for an empty repository `architect` proposes stack options, `challenger` objects, I choose, and the choice is recorded with its reasoning.

### Git

With `commit: agent`, only the main session runs git: executors never do. Independent tasks run **in parallel, each in its own git worktree**, with dependencies symlinked instead of reinstalled. There are guards on open worktrees and free disk space, no force pushes, and no history rewriting. With gitflow, each task branch merges into the feature branch, and the feature merges into `develop` only after I accept it.

---

## Code standards

Standards come in three layers. Each layer overrides the one below it:

1. **Repository conventions**, recorded in `project.md`, each citing the file it was derived from.
2. **Stack profiles** (`standards/stacks/`), e.g. [`nextjs-16.md`](standards/stacks/nextjs-16.md): 17 rules built from the official docs, covering the proxy as a non-security boundary, server/client data exposure, nonce-based CSP, image sources, version upgrades and a build that never sees production credentials. A profile is written by `architect`, challenged, and used only after I approve it.
3. **General quality rules** ([`standards/quality.md`](standards/quality.md)): 15 rules, `Q-01` to `Q-15`.

Every rule has the same shape, so it can be checked rather than argued:

```
### Q-08: permissions checked server-side for every protected operation
Why:        the client can be bypassed.
Exception:  none.
Check:      security and test.
```

A task lists the rule IDs that apply to it. The final check reports each one as **respected**, **violated** or **not applicable**. Some highlights:

| ID | Rule |
|---|---|
| Q-03 | Every business rule lives in exactly one place |
| Q-05 | Inputs validated at the boundaries |
| Q-06 / Q-07 | No secrets in code or logs, no queries built by concatenating input |
| Q-09 | Every behaviour change has a test that would fail without it |
| Q-10 | Deterministic tests: no dependency on time, order or real network |
| Q-15 | The change is limited to what the task asks for |

There is also a **design catalogue** (`standards/design/`): reusable UI and motion solutions (smooth scroll, blur reveal, mask reveal, pinned horizontal gallery, scroll-driven 3D object, etc.) with working TypeScript/React code, each tagged by how expensive it is to apply to a new project.

---

## Guardrails

| Always requires my explicit OK | Why |
|---|---|
| Production: reads, writes, migrations, deploys | Irreversible or customer-facing |
| Secrets, accounts, permissions | Security |
| Database writes, E2E runs | Side effects |
| Paid AI or paid services | Cost. Allowed only within a per-feature budget and a per-launch cap I write in `project.md`, after a dry run up to the first spending point |
| Lowering weight or risk, accepting a defect as a trade-off | Quality |

There is an explicit **autonomy mode**. If I ask in clear words to work without stopping, the scope, the covered features and the spending budget and caps are written down first, and the session still stops at every item above.

---

## Learning loop

```mermaid
flowchart LR
    E[Something goes wrong] --> L[Logged in errors.md<br/>what, cause, proposed fix]
    L -->|2nd occurrence or damage| F[Becomes a next step<br/>and gets fixed]
    L --> SA[system-analyst<br/>reads errors and sessions]
    SA --> CH[challenger<br/>objects to proposals]
    CH --> ME([I approve changes<br/>to the workflow])
```

Metrics are measured, not written by hand: `metriche-task.py` joins each task file (initial vs. final weight, risks, attempts) with the saved sessions (start, end, executor and check minutes, launches), and `consumi-agenti.py` counts tokens and time per agent. That makes estimates, bottlenecks and costly checks visible.

---

## Repository layout

| Folder | Contents | Installed at |
|---|---|---|
| `claude/CLAUDE.md` | Instructions for the main (coordinating) session | `~/.claude/CLAUDE.md` |
| `claude/procedure/` | Procedures read only when needed: new project, user verification, autonomy mode, paid runs | read from `~/agents-workflow/claude/procedure/` |
| `claude/agents/` | Agent definitions: role, tools, model, effort | `~/.claude/agents/` |
| `claude/skills/` | Skills: shared executor rules, accessibility, privacy, performance, SEO, duplicate rules check | `~/.claude/skills/<name>/` |
| `standards/` | Quality rules, stack profiles, document formats, design catalogue with code | `~/projects/_standards/` |
| `template/` | Skeleton of a new project folder | `~/projects/_template/` |

Project documents (`~/projects/<project>/`) are private and not part of this repository.

## Installation

```bash
git clone https://github.com/FCabiddu/agents-workflow.git ~/agents-workflow
mkdir -p ~/.claude/skills ~/projects
ln -s ~/agents-workflow/claude/CLAUDE.md ~/.claude/CLAUDE.md
ln -s ~/agents-workflow/claude/agents ~/.claude/agents
for s in ~/agents-workflow/claude/skills/*; do ln -s "$s" ~/.claude/skills/; done
ln -s ~/agents-workflow/standards ~/projects/_standards
ln -s ~/agents-workflow/template ~/projects/_template
```

If files already exist at those paths, move them away first.

## License

MIT, see [`LICENSE`](LICENSE).
