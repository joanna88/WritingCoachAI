"""Structured output for the ModeAgent's routing plan.

:class:`ModePlan` is passed to ADK as the ModeAgent's ``output_schema``. ADK
asks Gemini for JSON that fits the schema, and validates the answer with
Pydantic. The ModeAgent can therefore only return values the coordinator
expects, and a missing key or an unknown mode fails validation instead of
being passed on silently.

The ``Field`` descriptions are part of the schema the model sees, so they
also tell it how to fill each field.
"""

from typing import Literal

from pydantic import BaseModel, Field

#: The five kinds of help. Each one is handled by the specialist of the same
#: name: "ideas" by IdeasAgent, "outline" by OutlineAgent, and so on.
Mode = Literal["ideas", "outline", "structure", "feedback", "phrasing"]


class ModePlan(BaseModel):
    """How the coordinator should handle the user's latest message.

    The CoordinatorAgent gets this plan from ModeAgent at the start of every
    turn and decides from it which specialists to call. It is also saved in
    session state under ``"mode_plan"``.

    Attributes:
        primary_mode: The main kind of help the user needs. Its specialist
            is always called.
        secondary_modes: More modes to handle in the same turn, e.g.
            ``["phrasing"]`` alongside ``"feedback"``. Often empty.
        recommended_agents: The specialists' agent names, e.g.
            ``["IdeasAgent", "OutlineAgent"]``. This repeats the modes in the
            form the coordinator calls them by, and isn't checked against them.
        plan_type: How to run the calls: ``"single"``,
            ``"parallel_feedback_and_phrasing"``, ``"ideas_then_outline"``, or
            another short label the model makes up. It's free text so the
            model can describe new combinations.
        ghostwriting_request: True if the user wants finished text written
            for them (a whole essay, email, report...). The coordinator then
            limits itself to ideas, outline and structure, and explains why.
        explanation: The model's reason for the plan, in a sentence or two.
            Useful when debugging routing.
    """

    primary_mode: Mode = Field(description="The main kind of help the user needs.")
    secondary_modes: list[Mode] = Field(
        default_factory=list,
        description="Further modes to run this turn, if any.",
    )
    recommended_agents: list[str] = Field(
        default_factory=list,
        description="Agent names to call this turn, e.g. IdeasAgent, FeedbackAgent.",
    )
    plan_type: str = Field(
        description=(
            "single | parallel_feedback_and_phrasing | ideas_then_outline "
            "| another short label"
        ),
    )
    ghostwriting_request: bool = Field(
        description="True when the user asks for finished text to be written for them.",
    )
    explanation: str = Field(description="One or two sentences on why this plan fits.")
