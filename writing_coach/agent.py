"""Agent definitions for the AI Writing Coach.

There are seven agents, and all of them are built when this module is imported:

* ``mode_agent`` (ModeAgent) reads the user's message and returns a
  :class:`~writing_coach.schemas.ModePlan`: which kind of help is needed, which
  specialists to call, and whether the request is ghostwriting.
* Five specialists, each limited to one stage of writing: ``ideas_agent``,
  ``outline_agent``, ``structure_agent``, ``feedback_agent`` and
  ``phrasing_agent``. They are listed together in ``SPECIALISTS``.
* ``coordinator_agent`` (CoordinatorAgent) receives every user message. It asks
  ModeAgent for a plan, calls the specialists the plan names, and merges their
  answers into one short reply.

``root_agent`` is the CoordinatorAgent. ADK looks for that name: ``adk web``,
``adk run`` and the CLI all load it from here.

The coordinator gets the other agents as ``AgentTool``s, not ``sub_agents``.
It calls a specialist like a function and gets its answer back, so the
specialists never talk to the user directly and every reply goes through the
coordinator's no-ghostwriting rules. See docs/architecture.md, decision 1.

Each agent's ``output_key`` also saves its latest answer in session state
(e.g. ``state["mode_plan"]``), where you can look at it in ``adk web``.

The instructions are in :mod:`writing_coach.prompts`. The model and retry
settings are in :mod:`writing_coach.config`.
"""

from google.adk.agents import Agent
from google.adk.models.google_llm import Gemini
from google.adk.tools import AgentTool

from . import prompts
from .config import MODEL_NAME, RETRY_OPTIONS
from .schemas import ModePlan


def _model() -> Gemini:
    """Create the Gemini model for one agent.

    Every agent gets its own instance, configured from
    :mod:`writing_coach.config`: the model name from ``WRITING_COACH_MODEL``
    and the retry policy for rate limits and server errors.

    Returns:
        A model object to pass as ``Agent(model=...)``.
    """
    return Gemini(model=MODEL_NAME, retry_options=RETRY_OPTIONS)


mode_agent = Agent(
    name="ModeAgent",
    model=_model(),
    description="Classifies the request, detects ghostwriting, and returns a routing plan.",
    instruction=prompts.MODE_INSTRUCTION,
    output_schema=ModePlan,
    output_key="mode_plan",
)

ideas_agent = Agent(
    name="IdeasAgent",
    model=_model(),
    description="Brainstorms angles and guiding questions. Never drafts text.",
    instruction=prompts.IDEAS_INSTRUCTION,
    output_key="text_ideas",
)

outline_agent = Agent(
    name="OutlineAgent",
    model=_model(),
    description="Produces high-level outlines with one-line section purposes.",
    instruction=prompts.OUTLINE_INSTRUCTION,
    output_key="text_outline",
)

structure_agent = Agent(
    name="StructureAgent",
    model=_model(),
    description="Improves ordering, logical flow, and transitions of the user's ideas.",
    instruction=prompts.STRUCTURE_INSTRUCTION,
    output_key="text_structure",
)

feedback_agent = Agent(
    name="FeedbackAgent",
    model=_model(),
    description="Gives targeted, actionable critique of the user's draft.",
    instruction=prompts.FEEDBACK_INSTRUCTION,
    output_key="text_feedback",
)

phrasing_agent = Agent(
    name="PhrasingAgent",
    model=_model(),
    description="Offers up to three short alternatives for a sentence or phrase.",
    instruction=prompts.PHRASING_INSTRUCTION,
    output_key="text_phrasing",
)

#: The five stage specialists, in the order of the writing process. The
#: coordinator gets each one as a tool, and the tests loop over this list.
SPECIALISTS = [ideas_agent, outline_agent, structure_agent, feedback_agent, phrasing_agent]

coordinator_agent = Agent(
    name="CoordinatorAgent",
    model=_model(),
    description=prompts.COORDINATOR_DESCRIPTION,
    instruction=prompts.COORDINATOR_INSTRUCTION,
    tools=[AgentTool(agent=mode_agent), *(AgentTool(agent=a) for a in SPECIALISTS)],
)

#: The entry point ADK looks for. Keep this name: ``adk web`` and ``adk run`` need it.
root_agent = coordinator_agent
