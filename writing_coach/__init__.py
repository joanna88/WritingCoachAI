"""AI Writing Coach: a multi-agent writing coach built with Google ADK.

``adk web`` and ``adk run`` find an agent by importing this package and reading
``writing_coach.agent.root_agent``, so the package has to import ``agent``.
"""

from . import agent

__all__ = ["agent"]
