"""Every documented error code has help with a next step.

ERROR_HELP is what the agent, connection and job pages fall back to when their own
help has no entry for a code.
"""

from meeting_interface.api_client import API_UNREACHABLE, BAD_RESPONSE
from meeting_interface.messages import ERROR_HELP

# The operation's codes (design §1.4, "Codes"), plus the codes the
# interface raises itself. Add a code here when the API documents a new one.
DOCUMENTED_CODES = [
    "invalid_request",
    "unauthorized",
    "permission_denied",
    "run_in_progress",
    "outcome_unknown",
    "run_record_invalid",
    "provider_error",
    "provider_unavailable",
    "route_not_found",
    "method_not_allowed",
    "internal_error",
    API_UNREACHABLE,
    BAD_RESPONSE,
]


def test_every_documented_code_has_its_own_help():
    missing = [code for code in DOCUMENTED_CODES if code not in ERROR_HELP]

    assert missing == []
