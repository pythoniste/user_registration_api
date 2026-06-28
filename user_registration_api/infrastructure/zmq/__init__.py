"""ZeroMQ REP adapter: a second inbound transport over the same input ports.

A **demonstration** driving adapter (see ``docs/bonus.md``): it proves the use
cases are transport-agnostic by driving them from a ZeroMQ request/reply socket
instead of HTTP. It is intentionally *not* wired into the running application —
only the tests construct it.
"""

from user_registration_api.infrastructure.zmq.dispatcher import CommandDispatcher
from user_registration_api.infrastructure.zmq.server import ZmqReplyServer

__all__ = ["CommandDispatcher", "ZmqReplyServer"]
