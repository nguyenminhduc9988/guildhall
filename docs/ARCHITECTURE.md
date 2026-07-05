# Guildhall Architecture

Guildhall turns a natural-language goal into delivered artifacts by running a
fixed, inspectable pipeline over a self-organising roster of AI agents. This
document explains each stage, the data that flows between them, and the seams
where you can extend the system.

## Design principles

1. **Runs with zero keys.** The whole pipeline is exercisable offline via the
   deterministic `EchoProvider`. This makes demos instant, CI hermetic, and the
   orchestration fully unit-testable. Real models are a drop-in swap.
2. **One cohesive package.** ~15 focused modules, not layers-of-layers. You can
   read the entire orchestrator (`guild/hall.py`) in one sitting.
3. **Everything is inspectable.** The plan is previewable (`guild plan`), memory
   is plain SQLite, and each run persists a full JSON snapshot plus a MANIFEST.
4. **Protocols over inheritance.** Providers and (future) tools are structural
   protocols — add capability without touching the core.

## The pipeline

```
goal ─► charter ─► recruit ─► plan ─► execute ─► grow
                                        │
                                   review gate
                                   (retry loop)
```

### 1. Charter — `Guildhall._charter`
The goal, plus any lessons recalled from memory, becomes a `Charter`
(mission, context, success criteria, deliverables). This is the contract the
rest of the run is measured against.

### 2. Recruit — `Guildhall._recruit`
The Recruiter designs the **smallest roster** of `Role`s that can deliver the
charter, capped by `max_members`. Proven roles from prior successful runs are
offered for reuse, so the guild converges on team shapes that work.

### 3. Plan — `Guildhall._plan`
The Planner emits a list of `Quest`s forming a **DAG**. Dependencies are
expressed as `@<index>` references and resolved to concrete quest ids by
`_resolve_deps`, which also strips self-references and forward-references —
guaranteeing an acyclic graph regardless of what the model returns.

### 4. Execute — `Guildhall._execute`
A thread pool runs quests **in parallel wherever the DAG allows** (bounded by
`max_parallel`):

- A quest becomes runnable when **all** its dependencies are `DONE`.
- If any dependency `FAILED`/`BLOCKED`, the quest is `BLOCKED` (its subtree is
  pruned, but unrelated branches keep going).
- Each quest runs behind a **review gate** (`member.review_quest`). On rejection
  the member revises against the reviewer's feedback, up to
  `max_review_retries + 1` attempts; exhausting them marks the quest `FAILED`.

Artifacts are written through a sandboxed `Workspace` that forbids path escape.

### 5. Grow — `Guildhall._grow`
On success, the Scribe distils reusable `Lesson`s and every role is promoted
into the proven-roles table (with a use counter). A failed retrospective can
never fail an otherwise-successful run.

## Data model (`models.py`)

| Type | Role |
|---|---|
| `Charter` | Structured framing of the goal |
| `Role` | A reusable job description + seed system prompt |
| `Quest` | A DAG node: objective, assignee, deps, acceptance, artifact, status |
| `Verdict` | A review gate's pass/score/feedback |
| `Lesson` | A durable, retrievable insight |
| `GuildRun` | The full, serialisable state of one run |

## Memory (`memory/store.py`)

A single SQLite file with three tables — `lessons`, `roles`, `runs`. Relevance
uses transparent **keyword overlap** (tokenise, drop stopwords, count
intersection) rather than embeddings: fast, dependency-free, and debuggable. A
vector backend is on the roadmap as an *optional* alternative, not a requirement.

## Providers (`llm/`)

A provider implements one method:

```python
class LLMProvider(Protocol):
    name: str
    def run(self, prompt: Prompt) -> str: ...
```

A `Prompt` carries `system`/`user` text (for real models) **and** a structured
`data` payload (for deterministic backends), plus a `kind` in
`{charter, roster, plan, quest, review, retro}`. `parse_json` robustly recovers
JSON from model responses (code fences, surrounding prose, wrapped arrays).

- `EchoProvider` — synthesises valid, deterministic responses from `data`.
- `LiteLLMProvider` — bridges to 100+ providers, requesting JSON output for
  structured kinds and retrying without `response_format` for models that reject
  it.

## Extension points

| I want to… | Do this |
|---|---|
| Use a different model | `--provider litellm --model <id>` or a custom provider object |
| Change team size / parallelism | `max_members`, `max_parallel` in config |
| Tighten/loosen quality gates | `max_review_retries` |
| Observe runs live | Pass `on_event=` (see `observability/ConsoleReporter`) |
| Persist runs elsewhere | `GUILD_HOME` / `home` setting |
