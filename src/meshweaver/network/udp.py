"""Async UDP transport for MeshWeaver."""

import asyncio
import errno
import logging
import socket
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

Decoder = Callable[[bytes], Any]
MessageHandler = Callable[
    [Any, tuple[str, int], asyncio.DatagramTransport],
    None,
]

WINERROR_CONNRESET = 10054


async def _create_udp_socket(host: str, port: int) -> socket.socket:
    """Create and configure the UDP socket before asyncio starts receiving."""
    loop = asyncio.get_running_loop()
    addresses = await loop.getaddrinfo(
        host,
        port,
        type=socket.SOCK_DGRAM,
    )
    if not addresses:
        raise OSError(f"Could not resolve UDP bind address {host!r}")

    family, socktype, proto, _, address = addresses[0]
    udp_socket = socket.socket(family, socktype, proto)

    try:
        udp_socket.setblocking(False)
        if hasattr(socket, "SIO_UDP_CONNRESET"):
            try:
                # Windows Proactor does not re-arm recvfrom after an IOCP error.
                udp_socket.ioctl(socket.SIO_UDP_CONNRESET, False)
            except OSError:
                logger.exception("Could not disable SIO_UDP_CONNRESET on UDP socket")
                raise
        udp_socket.bind(address)
    except BaseException:
        udp_socket.close()
        raise

    return udp_socket


def is_recoverable_udp_error(exc: BaseException) -> bool:
    """Return True for transient UDP socket errors such as WinError 10054."""
    if isinstance(exc, ConnectionResetError):
        return True
    if getattr(exc, "winerror", None) == WINERROR_CONNRESET:
        return True
    if getattr(exc, "errno", None) in (errno.ECONNRESET, WINERROR_CONNRESET):
        return True
    return False


class MeshWeaverUDPProtocol(asyncio.DatagramProtocol):
    """Handles incoming and outgoing UDP datagrams."""

    def __init__(
        self,
        decoder: Decoder | None = None,
        message_handler: MessageHandler | None = None,
    ) -> None:
        self.transport: asyncio.DatagramTransport | None = None
        self.decoder = decoder
        self.message_handler = message_handler
        self.recoverable_errors: int = 0

    def connection_made(
        self,
        transport: asyncio.BaseTransport,
    ) -> None:
        """Called when the UDP connection is established."""
        self.transport = transport  # type: ignore[assignment]

        socket_info = transport.get_extra_info("sockname")
        logger.info("UDP listener started on %s", socket_info)

    def datagram_received(
        self,
        data: bytes,
        addr: tuple[str, int],
    ) -> None:
        """Called whenever a UDP message arrives."""
        logger.debug("UDP datagram received from %s", addr)

        try:
            if self.decoder is not None:
                message = self.decoder(data)
            else:
                message = data.decode("utf-8")

            if self.message_handler is not None and self.transport is not None:
                self.message_handler(message, addr, self.transport)

        except Exception:
            logger.exception("Could not process message received from %s", addr)

    def error_received(self, exc: Exception) -> None:
        """Called when a UDP error occurs; ignores transient ICMP resets."""
        if is_recoverable_udp_error(exc):
            self.recoverable_errors += 1
            if self.recoverable_errors == 1 or self.recoverable_errors % 100 == 0:
                logger.warning(
                    "Ignored recoverable UDP socket error "
                    "(peer unreachable/closed; count=%d): %s",
                    self.recoverable_errors,
                    exc,
                )
            self._rearm_proactor_transport()
            return

        logger.error("UDP error: %s", exc)

    def _rearm_proactor_transport(self) -> None:
        """Re-arm Windows Proactor read/write loops after a recoverable UDP error."""
        transport = self.transport
        if transport is None or transport.is_closing():
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        if (
            hasattr(transport, "_loop_reading")
            and getattr(transport, "_read_fut", None) is None
        ):
            loop.call_soon(transport._loop_reading)
        if (
            hasattr(transport, "_loop_writing")
            and getattr(transport, "_write_fut", None) is None
            and getattr(transport, "_buffer", None)
        ):
            loop.call_soon(transport._loop_writing)

    def connection_lost(self, exc: Exception | None) -> None:
        """Called when the UDP connection is closed."""
        self.transport = None

        if exc is not None:
            logger.error("UDP connection lost: %s", exc)
        else:
            logger.info("UDP connection closed")


async def start_udp_listener(
    host: str,
    port: int,
    decoder: Decoder | None = None,
    message_handler: MessageHandler | None = None,
) -> tuple[asyncio.DatagramTransport, MeshWeaverUDPProtocol]:
    """Start an asynchronous UDP listener."""
    loop = asyncio.get_running_loop()
    udp_socket = await _create_udp_socket(host, port)

    try:
        transport, protocol = await loop.create_datagram_endpoint(
            lambda: MeshWeaverUDPProtocol(
                decoder=decoder,
                message_handler=message_handler,
            ),
            sock=udp_socket,
        )
    except BaseException:
        udp_socket.close()
        raise

    return transport, protocol  # type: ignore[return-value]
