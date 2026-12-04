"""Offline checks of how the agents are wired. No model calls, no API key needed."""

import pytest
from pydantic import ValidationError

from writing_coach.agent import SPECIALISTS, mode_agent, root_agent
from writing_coach.schemas import ModePlan

EXPECTED_TOOLS = {
    "ModeAgent", "IdeasAgent", "OutlineAgent",
    "StructureAgent", "FeedbackAgent", "PhrasingAgent",
}


def test_root_agent_is_coordinator():
    """ADK starts every conversation at root_agent, so it must be the CoordinatorAgent."""
    assert root_agent.name == "CoordinatorAgent"


def test_coordinator_exposes_every_agent_as_a_tool():
    """The coordinator can reach ModeAgent and all five specialists, and nothing else."""
    assert {tool.name for tool in root_agent.tools} == EXPECTED_TOOLS


def test_specialists_have_unique_output_keys():
    """Each specialist saves its answer under its own state key; a shared key would overwrite another agent's answer."""
    keys = [agent.output_key for agent in SPECIALISTS]
    assert len(set(keys)) == len(keys) == 5


def test_mode_agent_returns_structured_plan():
    """ModeAgent's answer is validated against ModePlan, not returned as free text."""
    assert mode_agent.output_schema is ModePlan


def test_every_agent_states_the_no_full_text_rule():
    """Every prompt that produces user-facing text repeats the no-full-paragraphs guardrail."""
    for agent in [root_agent, *SPECIALISTS]:
        text = agent.instruction.lower()
        assert "paragraph" in text or "full text" in text, agent.name


def test_mode_plan_accepts_a_valid_plan():
    """A plan shaped like the ModeAgent's expected answer validates."""
    plan = ModePlan.model_validate({
        "primary_mode": "ideas",
        "secondary_modes": ["outline"],
        "recommended_agents": ["IdeasAgent", "OutlineAgent"],
        "plan_type": "ideas_then_outline",
        "ghostwriting_request": True,
        "explanation": "The user asked for a full essay.",
    })
    assert plan.ghostwriting_request


def test_mode_plan_rejects_unknown_mode():
    """A mode outside the five known ones fails validation instead of reaching the coordinator."""
    with pytest.raises(ValidationError):
        ModePlan.model_validate({
            "primary_mode": "ghostwrite",
            "plan_type": "single",
            "ghostwriting_request": False,
            "explanation": "",
        })
