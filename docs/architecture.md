# Architecture and design decisions

## How one turn runs

```mermaid
sequenceDiagram
    actor User
    participant C as CoordinatorAgent
    participant M as ModeAgent
    participant S as Specialists<br/>(Ideas / Outline / Structure / Feedback / Phrasing)

    User->>C: "Write a 2000-word essay on climate change for me."
    C->>M: classify the request
    M-->>C: ModePlan {primary_mode: "ideas", secondary_modes: ["outline"],<br/>plan_type: "ideas_then_outline", ghostwriting_request: true}
    C->>S: IdeasAgent(topic)
    S-->>C: numbered angles + clarifying questions
    C->>S: OutlineAgent(topic + chosen angles)
    S-->>C: 2-3 outline options, one line per section
    C-->>User: why the coach doesn't ghostwrite, ideas, outline options,<br/>"Which angle would you like to draft first?"
```

## Design decisions

### 1. Specialists as `AgentTool`s, not sub-agents

ADK has two ways to compose agents: a **transfer** (`sub_agents=[...]`), where control passes to the child agent and the child answers the user, and an **`AgentTool`**, where the parent calls the child like a function and gets its output back.

The coach uses `AgentTool` because the guardrail has to sit in one place. When a transfer happens, a specialist talks to the user directly and nothing reviews what it says. With tools, every specialist's output goes back to the coordinator, which merges it, removes duplicates and compresses anything that looks like finished prose. The coordinator can also call several specialists in one turn (e.g. Feedback and Phrasing).

### 2. A separate ModeAgent for routing

The coordinator could classify requests itself. Making routing a separate step has three benefits:

- **Ghostwriting detection is explicit.** It's a boolean field (`ghostwriting_request`), not something implied by the coordinator's wording.
- **Routing can be inspected.** The plan is stored in session state under `mode_plan` and shows up in the `adk web` event view.
- **Routing can be tested.** `ModePlan` is a Pydantic model passed to ADK as `output_schema`, so Gemini returns JSON constrained to the schema instead of free text that has to be parsed.

In the original notebook the ModeAgent returned JSON only because its prompt asked for it. Here the schema enforces it.

### 3. Narrow agents with deliberately small outputs

Each specialist's prompt sets a scope ("only analyze text the user provided"), an output format (fixed section headers, bullet counts) and length limits ("1–2 sentences per idea", "up to 3 alternatives"). Narrow agents are easier to keep on task, and the fixed formats make it easy for the coordinator to merge their output.

Every reply ends with a question. The coach is meant to run as a conversation, so each turn should hand the next step back to the writer.

### 4. Two layers of guardrails

| Layer | Where | Kind |
|---|---|---|
| Prompts | Every agent's instruction, plus the coordinator's merge rules | Probabilistic: the model follows it almost always, not always |
| Prose-block check | `guardrails.check_response` | Deterministic: flags any prose block over 60 words |

The deterministic check splits a reply on blank lines and list markers, so a long bulleted reply passes and a ghostwritten paragraph doesn't. Right now it only reports (in the CLI). Running it inside an ADK `after_agent_callback` would make it enforce the rule.

### 5. A small, cheap model

Every agent runs on `gemini-3.5-flash-lite` by default. The tasks are narrow and the outputs short, so a small model is enough, and a single user turn can involve 3–4 model calls. `WRITING_COACH_MODEL` switches all agents to a different model at once.

## Changes from the Kaggle notebook

The agents, their roles and their prompts come from the capstone notebook (kept in [`notebooks/`](../notebooks/)). Turning the notebook into a repository involved:

- splitting it into an installable package that `adk web` / `adk run` can find (`root_agent` in `writing_coach/agent.py`),
- moving the prompts into `prompts.py` and fixing their typos and formatting,
- replacing the ModeAgent's prompt-only JSON with a Pydantic `output_schema`,
- in PhrasingAgent, changing what happens when the user asks to rewrite a whole text: instead of asking the user to paste a shorter piece, it now offers alternatives for the 1–2 sentences that matter most,
- adding a CLI (`chat`, `demo`), the deterministic guardrail check and an offline test suite,
- reading configuration from environment variables / `.env` instead of Kaggle Secrets.
