<div align="center">

# 🏰 Guildhall

### Assemble a guild of AI agents that **self-builds** a roster, **self-runs** a task DAG, and **self-grows** a memory of lessons.

*Give it a goal. It recruits the specialists, plans the work, executes it behind quality gates, ships the artifacts — and gets smarter every run.*

[![CI](https://github.com/nguyenminhduc9988/guildhall/actions/workflows/ci.yml/badge.svg)](https://github.com/nguyenminhduc9988/guildhall/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Coverage](https://img.shields.io/badge/coverage-92%25-brightgreen)
![Type checked](https://img.shields.io/badge/mypy-clean-2b5b84)
![License](https://img.shields.io/badge/license-MIT-111827)
![Zero keys to try](https://img.shields.io/badge/API%20keys%20to%20try-0-14b8a6)

</div>

---

## Why Guildhall

Most "AI company / multi-agent org" frameworks are impressive but hard to *actually run*: you need live model keys, a vector database, and a stack of services just to see one task complete. Guildhall is built the other way around — **it runs the moment you install it, with zero API keys**, then scales up to any real model when you're ready.

```bash
pip install guildhall
guild run "Draft a go-to-market plan for a habit-tracking app"
```

That command charters the goal, recruits a roster, plans a quest DAG, executes every quest behind a review gate, writes real artifact files to disk, and records what it learned — **without a single network call**. Swap in a real model with one flag when you want production output:

```bash
guild run "..." --provider litellm --model gpt-4o-mini   # or claude-3-5-sonnet, ollama/llama3, ...
```

<table>
<tr><td width="50%" valign="top">

### ❌ Typical agent-org frameworks
- Won't start without live LLM keys + a vector DB
- Dozens of layers/plugins to trace one task
- Opaque memory hidden in an embedding store
- Hard to unit-test (everything is non-deterministic)
- "Magic" orchestration you can't inspect

</td><td width="50%" valign="top">

### ✅ Guildhall
- **Runs offline** with a deterministic provider — 0 keys
- **One cohesive package**, ~15 focused modules
- **Plain SQLite memory** you can open and read
- **Fully deterministic + 92% test coverage**
- **A DAG you can preview** (`guild plan`) before running

</td></tr>
</table>

---

## The three pillars

Guildhall reframes an "AI company" as a **guild**: you don't manage employees, you charter a mission and specialists self-organise around it.

| Pillar | What happens | Where it lives |
|---|---|---|
| 🏗️ **Self-built** | A raw goal becomes a **Charter**, then a **Recruiter** designs the smallest roster of role-specialists that can deliver it (reusing proven roles from memory). | `guild/hall.py::_charter/_recruit` |
| ⚙️ **Self-run** | A **Planner** decomposes the charter into a **quest DAG**; quests execute in parallel where the graph allows, each behind a **review gate** with bounded retries. | `guild/hall.py::_plan/_execute` |
| 🌱 **Self-grown** | A **retrospective** distils durable lessons and promotes proven roles into a persistent store, retrieved into the next run's charter. | `memory/store.py` |

### How a run flows

```mermaid
flowchart LR
    G([🎯 Goal]) --> C[📜 Charter<br/>mission · criteria · deliverables]
    C --> R[🧑‍🤝‍🧑 Recruit<br/>design the roster]
    R --> P[🗺️ Plan<br/>build the quest DAG]
    P --> E{{⚙️ Execute<br/>parallel + review gates}}
    E -->|pass| D[📦 Artifacts + MANIFEST]
    E -->|reject| E
    D --> M[🌱 Retrospective<br/>lessons + proven roles]
    M -.recalled next run.-> C
    M --> S[(🧠 SQLite memory)]
```

Every quest passes a **Reviewer** gate before its output can unblock downstream quests. Fail the gate and the member revises against the feedback (up to a configurable retry budget); exhaust it and the quest fails, blocking only its dependents — the rest of the DAG still ships.

---

## Quick start

### Install

```bash
pip install guildhall            # core: runs fully offline
pip install "guildhall[llm]"     # + litellm for 100+ real model providers
```

### Run a goal (offline, deterministic)

```console
$ guild run "Build a landing page for a note-taking app"
╭────────────────────────────────────────────╮
│ 🏰 Guildhall                               │
│ Build a landing page for a note-taking app │
╰────────────────────────────────────────────╯
📜 Charter: Build a landing page for a note-taking app
🧑‍🤝‍🧑 Recruited 3: Strategist, Builder, Writer
🗺️  Planned 3 quests
  ▶ Strategy brief
    ✔ review of Strategy brief (score 1.00, attempt 1)
  ✓ Strategy brief → 01_strategy_brief.md
  ▶ Primary build
  ✓ Primary build → 02_build.md
  ▶ Final deliverable
  ✓ Final deliverable → 03_deliverable.md
● Run succeeded — workspace: ~/.guildhall/runs/run_7d74811a/workspace
```

Artifacts (`01_strategy_brief.md`, `02_build.md`, `03_deliverable.md`, `MANIFEST.md`) are written to the run's workspace.

### Preview the plan without executing

```bash
guild plan "Write a competitive analysis of 3 CRMs"
```

### Inspect the grown memory

```bash
guild memory "landing page"     # proven roles + lessons relevant to a query
guild runs                      # history of every run
```

### Use a real model

```bash
export OPENAI_API_KEY=sk-...
guild run "Write a technical blog post on vector databases" \
  --provider litellm --model gpt-4o-mini
```

Any [litellm](https://docs.litellm.ai/docs/providers) model works: `claude-3-5-sonnet`, `gemini/gemini-1.5-pro`, `groq/llama-3.1-70b`, `ollama/llama3`, `openrouter/...`, etc.

---

## Use it as a library

```python
from guildhall import Guildhall, Settings

hall = Guildhall(Settings(provider="echo"))     # or provider="litellm", model=...
run = hall.run("Draft a launch checklist for a mobile game")

print(run.status)                 # RunStatus.SUCCEEDED
for quest in run.quests:
    print(quest.title, quest.status, "→", quest.artifact)

# Memory persists and is recalled automatically on the next run.
print(hall.memory.stats())        # {'lessons': 2, 'roles': 3, 'runs': 1}
```

Attach a live reporter, or your own event sink:

```python
from guildhall.observability import ConsoleReporter

Guildhall(on_event=ConsoleReporter().handle).run("...")
# or: on_event=lambda kind, payload: my_dashboard.push(kind, payload)
```

---

## Configuration

Settings resolve in priority order: **explicit args → `GUILD_*` env vars → `guildhall.yaml` → defaults.**

```yaml
# guildhall.yaml (in cwd or ~/.guildhall/)
provider: litellm
model: gpt-4o-mini
temperature: 0.4
max_members: 6         # roster cap
max_parallel: 4        # concurrent quests
max_review_retries: 2  # revision budget per quest
```

| Key | Env var | Default | Meaning |
|---|---|---|---|
| `provider` | `GUILD_PROVIDER` | `echo` | `echo` (offline) or `litellm` |
| `model` | `GUILD_MODEL` | `gpt-4o-mini` | litellm model id |
| `max_members` | `GUILD_MAX_MEMBERS` | `6` | Max roles recruited |
| `max_parallel` | `GUILD_MAX_PARALLEL` | `4` | Max quests running at once |
| `max_review_retries` | `GUILD_MAX_REVIEW_RETRIES` | `2` | Review→revise attempts |
| `home` | `GUILD_HOME` | `~/.guildhall` | Runs + memory location |

---

## Extending Guildhall

Guildhall is small and protocol-driven — add capability without forking.

### A custom LLM provider

Any object with a `name` and a `run(prompt) -> str` method is a provider:

```python
from guildhall.llm import Prompt

class MyProvider:
    name = "mine"
    def run(self, prompt: Prompt) -> str:
        # prompt.kind ∈ {charter, roster, plan, quest, review, retro}
        # prompt.system / prompt.user for real models,
        # prompt.data for structured, deterministic backends.
        return call_my_model(prompt.system, prompt.user)

Guildhall(provider=MyProvider()).run("...")
```

### The workspace is sandboxed

Members write through a `Workspace` confined to the run directory — path-escape attempts (`..`, absolute paths) raise, so an agent can never write outside its sandbox.

---

## Architecture

```
src/guildhall/
├── models.py            # typed domain: Charter, Role, Quest, Verdict, Lesson, GuildRun
├── config.py            # layered settings (args > env > yaml > defaults)
├── llm/
│   ├── base.py          # Prompt + LLMProvider protocol + robust JSON parsing
│   ├── echo_provider.py # deterministic, offline backend (the "runs with 0 keys" magic)
│   └── litellm_provider.py
├── guild/
│   ├── prompts.py       # every pipeline step's prompt (NL + structured payload)
│   ├── member.py        # a role bound to a provider; executes quests + review gate
│   └── hall.py          # the orchestrator: charter→recruit→plan→execute→grow
├── memory/store.py      # SQLite lessons / proven roles / run history + keyword recall
├── tools/workspace.py   # sandboxed artifact filesystem
└── observability/       # Rich live reporter
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design and extension points.

---

## Development

```bash
git clone https://github.com/nguyenminhduc9988/guildhall
cd guildhall
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest --cov=guildhall     # 35 tests, 92% coverage
ruff check src tests       # lint
ruff format src tests      # format
mypy                       # type check
```

---

## Roadmap

- [ ] Streaming, cost, and latency accounting per member (observability layer)
- [ ] Resumable runs (`guild resume <run_id>`) from persisted state
- [ ] Real tool-calling loop (web fetch, code exec) inside a quest
- [ ] Vector recall as an *optional* memory backend alongside keyword recall
- [ ] Human-in-the-loop approval gates for high-risk quests
- [ ] Channel adapters (Slack / Telegram) to charter goals from chat

Contributions welcome — see [`CONTRIBUTING.md`](CONTRIBUTING.md).

---

## Acknowledgements

The *self-built / self-run / self-grown* framing that inspired this project comes from the excellent [HKUDS/OpenOPC](https://github.com/HKUDS/OpenOPC). Guildhall is an independent, ground-up reimplementation of that idea with a different architecture and a zero-dependency-to-try philosophy.

## License

[MIT](LICENSE) © 2026 Duc Nguyen
