"""Error codes the interface's clients produce themselves.

Every client (agent, connections, documents, usage) turns a service that cannot be
reached, or a reply that is not the documented shape, into one of these codes, so
pages explain both the same way.
"""

# Codes the interface itself produces when a service gives no documented error.
API_UNREACHABLE = "api_unreachable"
BAD_RESPONSE = "bad_response"
