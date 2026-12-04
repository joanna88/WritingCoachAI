"""Runtime configuration, read from environment variables (or a .env file).

This module loads the ``.env`` file. It looks in the folder this file is in
(``writing_coach/``) and then in each parent folder, and uses the first
``.env`` it finds. Variables already set in the shell are not overwritten, so
``WRITING_COACH_MODEL=... writing-coach chat`` takes priority over ``.env``.

The values are read once, when the module is imported, which happens as soon
as anything imports the agents. Changing a variable after that has no effect.

The Gemini credentials (``GOOGLE_API_KEY`` or the Vertex AI settings) are not
read here: the ``google-genai`` client reads them from the environment itself.
"""

import os

from dotenv import load_dotenv
from google.genai import types

load_dotenv()

#: Gemini model used by every agent. Override with WRITING_COACH_MODEL.
MODEL_NAME: str = os.getenv("WRITING_COACH_MODEL", "gemini-3.5-flash-lite")

#: Retry transient API errors (429 rate limits, 5xx server errors) with exponential
#: backoff: at most 5 attempts, starting with a 1s wait and making each wait
#: about 7x longer than the one before. Errors
#: that won't go away on a retry (e.g. 400 invalid key, 404 unknown model) fail
#: immediately.
RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=5,
    exp_base=7,
    initial_delay=1,
    http_status_codes=[429, 500, 503, 504],
)
