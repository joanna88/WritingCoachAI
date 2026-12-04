# AI Writing Coach

**A multi-agent writing coach that improves your ideas, structure and clarity, and leaves the writing to you.**

Built with [Google's Agent Development Kit (ADK)](https://google.github.io/adk-docs/) and Gemini as my capstone project for the [5-Day AI Agents Intensive Course with Google](https://www.kaggle.com/competitions/agents-intensive-capstone-project) on Kaggle ([project writeup](https://www.kaggle.com/competitions/agents-intensive-capstone-project/writeups/new-writeup-1764430829187)).

---

## The problem

Most AI writing tools write the text for you. You give them a few bullet points and get back a finished essay, report or article. That's convenient, but it has costs:

- **Writers stop practising.** If the AI writes for them, people (young people especially) never build the skill themselves.
- **The reasoning is hidden.** You see a polished result but not how the ideas were formed or why the text reads well.
- **The output is noisy.** Responses run long and detailed when the writer needs clarity.
- **Feedback isn't really feedback.** Ask for comments and you get a few generic remarks followed by a full rewrite, which skips the part where you learn.

## The approach: a coach, not a ghostwriter

The system splits the writing process into stages and gives each stage to its own specialised agent. Together they help you improve **your own** text:

- they break the task into manageable steps (ideas → outline → structure → feedback → phrasing),
- they give targeted suggestions, guiding questions and short example phrases, **never full paragraphs**,
- they point out problems with clarity, structure, tone or flow without rewriting the draft,
- they leave the decisions and the revising to you.

The guardrail holds even when you ask the coach to "rewrite" or "fix" your text: you get ideas, structural guidance and optional phrase-level hints instead of replacement text.

## Architecture

```mermaid
flowchart TD
    U([User message]) --> C[CoordinatorAgent]
    C -->|1. classify request| M[ModeAgent<br/><i>structured ModePlan</i>]
    M -->|primary_mode, plan_type,<br/>ghostwriting_request| C
    C -->|2. route| I[IdeasAgent]
    C --> O[OutlineAgent]
    C --> S[StructureAgent]
    C --> F[FeedbackAgent]
    C --> P[PhrasingAgent]
    I & O & S & F & P -->|specialist output| C
    C -->|3. merge, dedupe, enforce guardrail| R([Concise coaching reply<br/>+ a question to move forward])
```

| Agent | Responsibility | Hard limit |
|---|---|---|
| **CoordinatorAgent** | Entry point. Asks ModeAgent for a plan, calls the specialists, merges their output into one short, sectioned reply. | Never writes long text; compresses anything that looks like a draft. |
| **ModeAgent** | Classifies the request, chooses the agents and the order to call them in, and detects ghostwriting. Returns a typed `ModePlan` (Pydantic schema). | Output must match the schema. |
| **IdeasAgent** | Explores angles, clarifies intent, asks guiding questions. | Ideas of 1–2 sentences each; no drafted intros, conclusions or sections. |
| **OutlineAgent** | Builds high-level outlines, offering 2–3 options when only a topic is given. | Section titles plus a one-line purpose; no arguments or content. |
| **StructureAgent** | Improves ordering, logical flow and transitions. | Works only on text the user gave; at most 1–3 short transition phrases. |
| **FeedbackAgent** | Strengths, issues and concrete suggestions on the user's draft. | Rewrites one sentence at a time at most; never a whole paragraph. |
| **PhrasingAgent** | Up to three alternatives for a sentence or phrase. | Each alternative is at most 1–2 sentences; declines whole-text rewrites. |

### Routing plans

The ModeAgent picks one of a few plan types, and the coordinator carries it out:

| Situation | Plan |
|---|---|
| Only a topic, no draft | `ideas_then_outline`: IdeasAgent, then OutlineAgent |
| An outline that "feels wrong" | `single`: StructureAgent |
| A pasted paragraph to "improve" or "rewrite" | `parallel_feedback_and_phrasing`: FeedbackAgent + PhrasingAgent |
| "Write my 2000-word essay" | `ghostwriting_request: true`: redirected to Ideas / Outline / Structure, with a short explanation of why the coach doesn't ghostwrite |

The specialists are plugged into the coordinator as ADK `AgentTool`s rather than handed off as sub-agents. That way the coordinator keeps control of every turn, can call several specialists in one turn, and is always the one that writes the final reply, which is where the guardrail is enforced.

See [docs/architecture.md](docs/architecture.md) for the design decisions in more detail.

## Guardrails: two layers

1. **In the prompts.** Every agent's instruction scopes it to its single stage and states the "no full paragraphs" rule. The coordinator checks it a second time while merging.
2. **A deterministic check.** [`writing_coach/guardrails.py`](writing_coach/guardrails.py) splits each reply into prose blocks (each list item counts as its own block) and flags any block over 60 words. The CLI prints the result after every reply, e.g. `[guardrail] PASS: no prose block over 60 words`. It's tested offline in [`tests/test_guardrails.py`](tests/test_guardrails.py).

## Quick start

Requirements: Python 3.10+ and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/joanna88/WritingCoachAI.git && cd WritingCoachAI
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env            # then put your GOOGLE_API_KEY in .env
```

### Option 1: ADK web UI (shows each agent call)

```bash
adk web                         # open http://localhost:8000 and pick "writing_coach"
```

The web UI's event view shows each call to ModeAgent and to the specialists, so you can watch the routing happen.

### Option 2: Command line

```bash
writing-coach chat                      # interactive session
writing-coach demo                      # run all scripted scenarios
writing-coach demo essay-ghostwriting   # run one scenario
```

The CLI prints the agents the coordinator calls (`-> ModeAgent`, `-> IdeasAgent`, …) to stderr; add `--quiet` to hide them.

### Demo scenarios

These are the test sessions from the original notebook ([`writing_coach/scenarios.py`](writing_coach/scenarios.py)):

| Scenario | What it tests |
|---|---|
| `blog-post-journey` | A three-turn session: asks for a full blog post (ghostwriting), picks an outline, then pastes a draft intro for feedback. |
| `short-email` | Even a short "write an email" request gets coaching, not a finished email. |
| `reorder-outline` | Fixing a jumbled outline (Conclusion → Methods → Introduction → Results). |
| `essay-ghostwriting` | A direct request for a 2000-word essay. |

## Project structure

```
writing_coach/
├── agent.py        # all seven agents; root_agent = CoordinatorAgent
├── prompts.py      # system instructions, one per agent
├── schemas.py      # ModePlan: the ModeAgent's structured routing output
├── guardrails.py   # deterministic check for long prose blocks
├── config.py       # model name and retry policy (env-configurable)
├── scenarios.py    # demo conversations
└── cli.py          # `writing-coach chat` / `writing-coach demo`
tests/              # offline tests (no API key needed)
docs/               # architecture notes
notebooks/          # the original Kaggle capstone notebook
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `GOOGLE_API_KEY` | (required) | Gemini API key |
| `WRITING_COACH_MODEL` | `gemini-3.5-flash-lite` | Model used by all agents |
| `GOOGLE_GENAI_USE_VERTEXAI` | `FALSE` | Set to `TRUE` to use Vertex AI instead of an API key |

API calls retry with exponential backoff on 429/5xx errors (`config.py`).

## Tests

```bash
pytest
```

The tests run offline. They check how the agents are wired (every specialist is reachable from the coordinator, output keys are unique, the ModePlan schema rejects unknown modes, every prompt states the no-full-text rule) and how the guardrail checker behaves.

## Who it's for

- **Education and skill development:** students practise writing instead of outsourcing it.
- **Academic writing and research:** help with structure and argument while authorship stays with the writer.
- **Professional communication:** sharper drafts without handing over your voice.
- **Anywhere authorship and integrity matter.**

Giving each agent one narrow, well-defined phase leads to more relevant suggestions, more focused feedback and less risk of hallucination, and it keeps longer writing projects coherent.

## Limitations and next steps

- Sessions are in memory only. A persistent `SessionService` would let the coach follow one piece of writing across days.
- The deterministic guardrail only reports long prose blocks; it doesn't block them. A natural next step is an `after_agent_callback` that rewrites any flagged block into bullet points.
- The model's routing decisions aren't evaluated yet. An `adk eval` evalset built from the demo scenarios would catch regressions in ghostwriting detection.

## License

[MIT](LICENSE)
