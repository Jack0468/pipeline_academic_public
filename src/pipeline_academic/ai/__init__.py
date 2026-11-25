"""The AI layer (docs/REFACTOR_PLAN.md, R3).

    backend   who answers: the Backend protocol, the Gemini backend (agy or API, chosen by GEMINI_BACKEND), a fake
              for tests, a hand-off backend that writes a ready-to-paste bundle, and the retry policy
    schema    a small validator for the JSON-schema subset the reply schemas use (standard library only)
    tasks     each checked task: how its reply is parsed and validated; a malformed reply is a clear error and is
              asked for again once, never quietly accepted
    schemas/  the JSON schemas of the replies
"""
