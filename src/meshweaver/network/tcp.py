"""Async TCP transport for MeshWeaver with optional mutual TLS."""

import asyncio
import hashlib
import inspect
import logging
import ssl
import struct
from collections.abc import Awaitable, Callable
from typing import Any

from meshweaver.network.protocol import (
    MAX_PACKET_SIZE,
    Message,
    decode_message,
    encode_message,
)

logger = logging.getLogger(__name__)

HEADER_SIZE = 4
DEFAULT_WRITE_TIMEOUT = 10.0

TCPMessageHandler = Callable[
    [Message, "MeshWeaverTCPConnection"],
    Awaitable[None] | None,
]


def build_server_ssl_context(
    certfile: str,
    keyfile: str,
    ca_file: str,
) -> ssl.SSLContext:
    """Build a TLS server context requiring a trusted client certificate."""
    context = ssl.create_default_context(
        ssl.Purpose.CLIENT_AUTH,
        cafile=ca_file,
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(certfile=certfile, keyfile=keyfile)
    return context


def build_client_ssl_context(
    certfile: str,
    keyfile: str,
    ca_file: str,
) -> ssl.SSLContext:
    """Build a TLS client context that verifies the server certificate."""
    context = ssl.create_default_context(
        ssl.Purpose.SERVER_AUTH,
        cafile=ca_file,
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    context.load_cert_chain(certfile=certfile, keyfile=keyfile)
    return context


class MeshWeaverTCPConnection:
    """One framed TCP connection to a remote MeshWeaver node."""

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        max_frame_size: int = MAX_PACKET_SIZE,
        write_timeout: float = DEFAULT_WRITE_TIMEOUT,
        read_timeout: float | None = None,
    ) -> None:
        self.reader = reader
        self.writer = writer
        self.max_frame_size = max_frame_size
        self.write_timeout = write_timeout
        self.read_timeout = read_timeout
        self._write_lock = asyncio.Lock()

    @property
    def peer_address(self) -> tuple[str, int] | None:
        """Return the remote peer's IP address and port."""
        address = self.writer.get_extra_info("peername")
        if isinstance(address, tuple) and len(address) >= 2:
            return str(address[0]), int(address[1])
        return None

    @property
    def peer_certificate_fingerprint(self) -> str | None:
        """Return the SHA-256 fingerprint of the authenticated TLS peer cert."""
        ssl_object = self.writer.get_extra_info("ssl_object")
        if ssl_object is None:
            return None
        certificate_der = ssl_object.getpeercert(binary_form=True)
        if not certificate_der:
            return None
        return hashlib.sha256(certificate_der).hexdigest()

    async def receive_message(self) -> Message:
        """Read and decode one length-prefixed message."""
        header = await self._read_exactly(HEADER_SIZE)
        frame_size = struct.unpack("!I", header)[0]

        if frame_size == 0 or frame_size > self.max_frame_size:
            raise ValueError(f"Invalid TCP frame size: {frame_size}")

        data = await self._read_exactly(frame_size)
        return decode_message(data)

    async def _read_exactly(self, size: int) -> bytes:
        """Read an exact number of bytes, optionally enforcing a timeout."""
        operation = self.reader.readexactly(size)

        if self.read_timeout is None:
            return await operation

        return await asyncio.wait_for(
            operation,
            timeout=self.read_timeout,
        )

    async def send_message(self, message: Message) -> None:
        """Encode and send one length-prefixed message."""
        data = encode_message(message)

        if not data or len(data) > self.max_frame_size:
            raise ValueError(f"Message size {len(data)} exceeds TCP frame limits")

        frame = struct.pack("!I", len(data)) + data

        async with self._write_lock:
            if self.writer.is_closing():
                raise ConnectionError("TCP connection is closing")

            self.writer.write(frame)
            await asyncio.wait_for(
                self.writer.drain(),
                timeout=self.write_timeout,
            )

    async def close(self) -> None:
        """Close this connection gracefully."""
        if not self.writer.is_closing():
            self.writer.close()

        try:
            await self.writer.wait_closed()
        except (ConnectionError, OSError):
            logger.debug("TCP connection closed with a socket error")


class MeshWeaverTCPServer:
    """Asynchronous TCP server supporting multiple framed messages."""

    def __init__(
        self,
        host: str,
        port: int,
        message_handler: TCPMessageHandler,
        *,
        max_frame_size: int = MAX_PACKET_SIZE,
        write_timeout: float = DEFAULT_WRITE_TIMEOUT,
        read_timeout: float | None = None,
        ssl_context: ssl.SSLContext | None = None,
        max_connections: int = 128,
    ) -> None:
        if not isinstance(host, str) or not host.strip():
            raise ValueError("host must be a non-empty string")

        if (
            not isinstance(port, int)
            or isinstance(port, bool)
            or not 0 <= port <= 65535
        ):
            raise ValueError("port must be between 0 and 65535")

        if (
            not isinstance(max_frame_size, int)
            or isinstance(max_frame_size, bool)
            or not 1 <= max_frame_size <= MAX_PACKET_SIZE
        ):
            raise ValueError(f"max_frame_size must be between 1 and {MAX_PACKET_SIZE}")

        if write_timeout <= 0:
            raise ValueError("write_timeout must be positive")

        if read_timeout is not None and read_timeout <= 0:
            raise ValueError("read_timeout must be positive or None")

        if not callable(message_handler):
            raise ValueError("message_handler must be callable")

        self.host = host
        self.port = port
        self.message_handler = message_handler
        self.max_frame_size = max_frame_size
        self.write_timeout = write_timeout
        self.read_timeout = read_timeout
        self.ssl_context = ssl_context
        self.max_connections = max(1, int(max_connections))

        self._server: asyncio.Server | None = None
        self._writers: set[asyncio.StreamWriter] = set()

    @property
    def is_running(self) -> bool:
        """Return whether the TCP server is accepting connections."""
        return self._server is not None and self._server.is_serving()

    @property
    def address(self) -> tuple[str, int] | None:
        """Return the actual listening address."""
        if self._server is None or not self._server.sockets:
            return None

        address = self._server.sockets[0].getsockname()
        return str(address[0]), int(address[1])

    async def start(self) -> None:
        """Start accepting incoming TCP connections."""
        if self._server is not None:
            raise RuntimeError("TCP server has already been started")

        self._server = await asyncio.start_server(
            self._handle_client,
            self.host,
            self.port,
            ssl=self.ssl_context,
        )

        logger.info("TCP listener started on %s", self.address)

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        """Process multiple messages from one connected client."""
        if len(self._writers) >= self.max_connections:
            logger.warning(
                "Rejecting TCP connection: active limit (%d) reached",
                self.max_connections,
            )
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            return

        self._writers.add(writer)

        connection = MeshWeaverTCPConnection(
            reader,
            writer,
            max_frame_size=self.max_frame_size,
            write_timeout=self.write_timeout,
            read_timeout=self.read_timeout,
        )

        logger.debug("TCP client connected: %s", connection.peer_address)

        try:
            while True:
                message = await connection.receive_message()

                try:
                    result: Any = self.message_handler(message, connection)

                    if inspect.isawaitable(result):
                        await result

                except Exception:
                    logger.exception(
                        "TCP message handler failed for %s",
                        connection.peer_address,
                    )

        except asyncio.IncompleteReadError:
            logger.debug(
                "TCP client disconnected: %s",
                connection.peer_address,
            )

        except asyncio.TimeoutError:
            logger.warning(
                "TCP client timed out: %s",
                connection.peer_address,
            )

        except (ConnectionError, OSError):
            logger.debug(
                "TCP connection lost: %s",
                connection.peer_address,
            )

        except Exception:
            logger.exception(
                "TCP connection failed: %s",
                connection.peer_address,
            )

        finally:
            self._writers.discard(writer)
            await connection.close()

    async def close(self) -> None:
        """Stop accepting connections and close active clients."""
        server = self._server
        self._server = None

        if server is not None:
            server.close()

        writers = list(self._writers)

        for writer in writers:
            writer.close()

        if writers:
            await asyncio.gather(
                *(writer.wait_closed() for writer in writers),
                return_exceptions=True,
            )

        if server is not None:
            await server.wait_closed()

        self._writers.clear()
        logger.info("TCP listener stopped")


class MeshWeaverTCPClient:
    """Send framed MeshWeaver messages to a remote TCP listener."""

    def __init__(
        self,
        *,
        max_frame_size: int = MAX_PACKET_SIZE,
        connect_timeout: float = 10.0,
        write_timeout: float = DEFAULT_WRITE_TIMEOUT,
        ssl_context: ssl.SSLContext | None = None,
    ) -> None:
        if (
            not isinstance(max_frame_size, int)
            or isinstance(max_frame_size, bool)
            or not 1 <= max_frame_size <= MAX_PACKET_SIZE
        ):
            raise ValueError(f"max_frame_size must be between 1 and {MAX_PACKET_SIZE}")

        if (
            not isinstance(connect_timeout, (int, float))
            or isinstance(connect_timeout, bool)
            or connect_timeout <= 0
        ):
            raise ValueError("connect_timeout must be positive")

        if (
            not isinstance(write_timeout, (int, float))
            or isinstance(write_timeout, bool)
            or write_timeout <= 0
        ):
            raise ValueError("write_timeout must be positive")

        self.max_frame_size = max_frame_size
        self.connect_timeout = float(connect_timeout)
        self.write_timeout = float(write_timeout)
        self.ssl_context = ssl_context

    async def send_message(
        self,
        host: str,
        port: int,
        message: Message,
    ) -> None:
        """Connect, send one message, and close the connection."""
        if not isinstance(host, str) or not host.strip():
            raise ValueError("host must be a non-empty string")

        if (
            not isinstance(port, int)
            or isinstance(port, bool)
            or not 1 <= port <= 65535
        ):
            raise ValueError("port must be between 1 and 65535")

        if not isinstance(message, Message):
            raise TypeError("message must be a Message instance")

        connection_args: dict[str, Any] = {}

        if self.ssl_context is not None:
            connection_args["ssl"] = self.ssl_context
            connection_args["server_hostname"] = host

        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port, **connection_args),
            timeout=self.connect_timeout,
        )

        connection = MeshWeaverTCPConnection(
            reader,
            writer,
            max_frame_size=self.max_frame_size,
            write_timeout=self.write_timeout,
        )

        try:
            await connection.send_message(message)
        finally:
            await connection.close()
