"""Command-line interface: an interactive chat and a scripted demo.

    writing-coach chat              # talk to the coach
    writing-coach demo              # run every scenario from the notebook
    writing-coach demo short-email  # run one scenario
"""

# The paragraph above is also the text of `writing-coach --help`, so it stays
# user-facing. Notes for maintainers:
#
# * `writing-coach` is the console script defined in pyproject.toml; it calls
#   main(). `python -m writing_coach` does the same through __main__.py.
# * The .env file has already been loaded by the time main() runs: importing
#   the agents imports writing_coach.config, which loads it.
# * Each chat, and each demo scenario, gets its own in-memory ADK session, so
#   nothing carries over between them, or between runs.
# * Which agents the coordinator calls goes to stderr and the replies go to
#   stdout, so `writing-coach demo > out.txt` saves only the conversation.

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .agent import root_agent
from .guardrails import check_response
from .scenarios import SCENARIOS

#: The app name ADK files sessions under. Any fixed string works for the CLI.
APP_NAME = "writing_coach"
#: The CLI has only one user, so every session belongs to this fixed user id.
USER_ID = "local_user"


class CoachSession:
    """One conversation with the coach, kept in memory.

    It wraps an ADK ``Runner`` and a single session, so a caller can send
    messages one at a time and get back plain-text replies. Earlier turns stay
    in the session, so the coach can refer back to them (e.g. "the outline you
    suggested"). Nothing is saved: the history is gone when the process ends.

    Create one with :meth:`start`, not the constructor, because creating an
    ADK session is asynchronous.

    Example:
        >>> session = await CoachSession.start()
        >>> reply = await session.ask("Help me plan an essay on sleep.")

    Attributes:
        runner: The ADK runner that runs ``root_agent`` (the CoordinatorAgent).
        session_id: The id of this conversation's session in the runner's
            session service.
        show_routing: Whether :meth:`ask` prints each agent call to stderr.
    """

    def __init__(self, runner: Runner, session_id: str, show_routing: bool) -> None:
        """Store an existing runner and session. Use :meth:`start` instead.

        Args:
            runner: A runner for ``root_agent``.
            session_id: The id of a session that already exists in
                ``runner``'s session service, under ``APP_NAME`` and ``USER_ID``.
            show_routing: Whether :meth:`ask` prints each agent call to stderr.
        """
        self.runner = runner
        self.session_id = session_id
        self.show_routing = show_routing

    @classmethod
    async def start(cls, show_routing: bool = True) -> "CoachSession":
        """Open a new conversation with an empty history.

        Each call creates its own session service and runner, so sessions
        never share state.

        Args:
            show_routing: Whether :meth:`ask` prints each agent call to stderr.

        Returns:
            A session ready for :meth:`ask`.
        """
        service = InMemorySessionService()
        runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=service)
        session = await service.create_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=str(uuid.uuid4())
        )
        return cls(runner, session.id, show_routing)

    async def ask(self, text: str) -> str:
        """Send one message to the coach and wait for its reply.

        The runner produces a stream of events while the coordinator works:
        calls to ModeAgent and the specialists, their results, and finally
        the coordinator's own answer. Only the events ADK marks as final
        responses make up the reply. The specialists' raw output is left out
        because the coordinator has already merged it into its answer.

        Args:
            text: The user's message: a request, an outline, a draft, etc.

        Returns:
            The coach's reply as plain text (usually Markdown). An empty string
            if the model returned no text.

        Raises:
            google.genai.errors.APIError: If the Gemini API still fails after
                the retries set in ``config.RETRY_OPTIONS``, e.g. because the
                API key is invalid or the model doesn't exist.
        """
        message = types.Content(role="user", parts=[types.Part(text=text)])
        reply_parts: list[str] = []
        async for event in self.runner.run_async(
            user_id=USER_ID, session_id=self.session_id, new_message=message
        ):
            if self.show_routing:
                for call in event.get_function_calls():
                    print(f"  -> {call.name}", file=sys.stderr)
            if event.is_final_response() and event.content and event.content.parts:
                reply_parts.extend(p.text for p in event.content.parts if p.text)
        return "\n".join(reply_parts).strip()


def _print_reply(reply: str) -> None:
    """Print the coach's reply, followed by its guardrail check.

    Args:
        reply: The text returned by :meth:`CoachSession.ask`. If it is empty,
            ``(no reply)`` is printed instead.
    """
    print(f"\nCoach >\n{reply or '(no reply)'}")
    print(f"\n[guardrail] {check_response(reply).summary()}")


async def chat(show_routing: bool) -> None:
    """Run an interactive chat in the terminal until the user quits.

    Every message goes to the same session, so the coach remembers the whole
    conversation. Blank input is ignored. Typing ``exit`` or ``quit``, or
    pressing Ctrl+D or Ctrl+C at the prompt, ends the chat.

    Args:
        show_routing: Whether to print which agents the coordinator calls.
    """
    session = await CoachSession.start(show_routing)
    print("AI Writing Coach. Paste a topic, outline or draft. Type 'exit' to quit.")
    while True:
        try:
            text = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if text.lower() in {"exit", "quit"}:
            return
        if text:
            _print_reply(await session.ask(text))


async def demo(names: list[str], show_routing: bool) -> None:
    """Play scripted conversations from :data:`scenarios.SCENARIOS`.

    Each scenario runs in its own new session, and its turns are sent in
    order, so later turns can build on earlier replies.

    Args:
        names: Names of the scenarios to run, in this order. An empty list
            runs every scenario. Names must already be validated (``main``
            does this); an unknown name raises ``KeyError``.
        show_routing: Whether to print which agents the coordinator calls.
    """
    for name in names or list(SCENARIOS):
        print(f"\n{'=' * 70}\nScenario: {name}\n{'=' * 70}")
        session = await CoachSession.start(show_routing)
        for turn in SCENARIOS[name]:
            print(f"\nYou > {turn}")
            _print_reply(await session.ask(turn))


def main(argv: list[str] | None = None) -> None:
    """Parse the command line and run ``chat`` or ``demo``.

    It checks the scenario names and the credentials before calling the model,
    so a typo or a missing key fails with a one-line message instead of a
    traceback from inside ADK.

    Args:
        argv: Command-line arguments, without the program name. ``None``
            (the default) uses ``sys.argv[1:]``; tests can pass a list.

    Raises:
        SystemExit: On ``--help``, on an invalid command or scenario name
            (exit code 2), or if no Gemini credentials are configured (exit
            code 1). Credentials are either ``GOOGLE_API_KEY`` or
            ``GOOGLE_GENAI_USE_VERTEXAI=TRUE``.
    """
    parser = argparse.ArgumentParser(prog="writing-coach", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quiet", action="store_true",
                        help="hide which agents the coordinator calls")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("chat", help="interactive session")
    demo_parser = sub.add_parser("demo", help="run the scripted scenarios")
    demo_parser.add_argument("scenario", nargs="*",
                             help=f"scenario names (default: all): {', '.join(SCENARIOS)}")
    args = parser.parse_args(argv)
    if args.command == "demo":
        unknown = [n for n in args.scenario if n not in SCENARIOS]
        if unknown:
            parser.error(f"unknown scenario(s): {', '.join(unknown)}")

    use_vertex = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "").lower() in {"1", "true"}
    if not use_vertex and not os.getenv("GOOGLE_API_KEY"):
        parser.exit(1, "GOOGLE_API_KEY is not set. Copy .env.example to .env and add your key.\n")

    if args.command == "chat":
        asyncio.run(chat(show_routing=not args.quiet))
    else:
        asyncio.run(demo(args.scenario, show_routing=not args.quiet))


if __name__ == "__main__":
    main()
