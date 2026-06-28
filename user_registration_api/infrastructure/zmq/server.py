"""ZeroMQ REP server: a thin recv/dispatch/send loop over a request/reply socket.

``REP`` is strict lock-step (one in-flight request per peer), which mirrors the
REST request/reply shape exactly and keeps the demo easy to reason about. The
concurrent production variant (``ROUTER``/``DEALER`` with a worker pool) is
described in ``docs/bonus.md``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Self

import zmq
import zmq.asyncio

if TYPE_CHECKING:
    from types import TracebackType

    from user_registration_api.infrastructure.zmq.dispatcher import CommandDispatcher

__all__ = ["ZmqReplyServer"]


class ZmqReplyServer:
    """Serves the use cases over a ZeroMQ ``REP`` socket (one request, one reply).

    A driving adapter that mirrors the REST adapter on a different transport: it
    receives a JSON command envelope, hands it to the dispatcher, and sends the
    reply back. Use it as an async context manager; ``serve_forever`` runs the
    loop (typically as a background task).
    """

    def __init__(self, dispatcher: CommandDispatcher, address: str) -> None:
        """Initialize with the dispatcher to drive and the bind address."""
        self._dispatcher = dispatcher
        self._address = address
        self._context: zmq.asyncio.Context | None = None
        self._socket: zmq.asyncio.Socket | None = None
        self._endpoint = ""

    async def __aenter__(self) -> Self:
        """Bind the REP socket and resolve the (possibly wildcard) endpoint."""
        self._context = zmq.asyncio.Context()
        self._socket = self._context.socket(zmq.REP)
        self._socket.bind(self._address)
        self._endpoint = str(self._socket.getsockopt_string(zmq.LAST_ENDPOINT))
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the socket and terminate the context."""
        if self._socket is not None:
            self._socket.close(linger=0)
        if self._context is not None:
            self._context.term()

    @property
    def endpoint(self) -> str:
        """The bound endpoint, e.g. ``tcp://127.0.0.1:54321``."""
        return self._endpoint

    async def serve_forever(self) -> None:
        """Receive requests and reply, until cancelled or the context terminates."""
        if self._socket is None:
            message = "server is not bound; enter the async context first"
            raise RuntimeError(message)
        socket = self._socket
        try:
            while True:
                raw = await socket.recv()
                reply = await self._dispatcher.handle(raw)
                await socket.send(reply)
        except zmq.error.ContextTerminated:
            return
