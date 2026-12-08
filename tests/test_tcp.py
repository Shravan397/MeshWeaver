
"""Tests for the MeshWeaver asynchronous TCP transport."""

import asyncio
import struct

import pytest

from meshweaver.network.protocol import Message, decode_message, encode_message
from meshweaver.network.tcp import MeshWeaverTCPServer


def make_message(target: str = "127.0.0.1:9000") -> Message:
    """Create a valid test message."""
    return Message(
        type="PING",
        sender_id="test-node",
        payload={"target": target},
    )


def test_tcp_server_receives_and_replies():
    async def scenario():
        received = []

        async def handler(message, connection):
            received.append(message)
            await connection.send_message(message)

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            try:
                message = make_message()
                data = encode_message(message)
                writer.write(struct.pack("!I", len(data)) + data)
                await writer.drain()

                header = await asyncio.wait_for(
                    reader.readexactly(4), timeout=2
                )
                size = struct.unpack("!I", header)[0]
                response = decode_message(
                    await asyncio.wait_for(
                        reader.readexactly(size), timeout=2
                    )
                )

                assert response.message_id == message.message_id
                assert len(received) == 1
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_handles_multiple_messages_on_one_connection():
    async def scenario():
        received = []

        async def handler(message, connection):
            received.append(message.message_id)
            await connection.send_message(message)

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            try:
                messages = [make_message(f"target-{i}") for i in range(3)]

                combined = b""
                for message in messages:
                    data = encode_message(message)
                    combined += struct.pack("!I", len(data)) + data

                writer.write(combined)
                await writer.drain()

                responses = []
                for _ in messages:
                    header = await asyncio.wait_for(
                        reader.readexactly(4), timeout=2
                    )
                    size = struct.unpack("!I", header)[0]
                    data = await asyncio.wait_for(
                        reader.readexactly(size), timeout=2
                    )
                    responses.append(decode_message(data))

                assert received == [message.message_id for message in messages]
                assert [message.message_id for message in responses] == [
                    message.message_id for message in messages
                ]
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_handles_concurrent_clients():
    async def scenario():
        received = []

        async def handler(message, connection):
            received.append(message.sender_id)
            await connection.send_message(message)

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        async def client(sender_id):
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            try:
                message = Message(
                    type="PING",
                    sender_id=sender_id,
                    payload={"target": "127.0.0.1:9000"},
                )
                data = encode_message(message)
                writer.write(struct.pack("!I", len(data)) + data)
                await writer.drain()

                header = await asyncio.wait_for(
                    reader.readexactly(4), timeout=2
                )
                size = struct.unpack("!I", header)[0]
                response = decode_message(
                    await asyncio.wait_for(
                        reader.readexactly(size), timeout=2
                    )
                )

                assert response.sender_id == sender_id
            finally:
                writer.close()
                await writer.wait_closed()

        try:
            await asyncio.gather(
                client("node-a"),
                client("node-b"),
                client("node-c"),
            )
            assert sorted(received) == ["node-a", "node-b", "node-c"]
        finally:
            await server.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("frame_size", [0, 33])
def test_tcp_server_rejects_invalid_frame_sizes(frame_size):
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer(
            "127.0.0.1",
            0,
            handler,
            max_frame_size=32,
        )
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            try:
                writer.write(struct.pack("!I", frame_size))
                await writer.drain()

                data = await asyncio.wait_for(reader.read(), timeout=2)
                assert data == b""
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_closes_cleanly():
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        assert server.is_running

        await server.close()

        assert not server.is_running
        assert server.address is None

    asyncio.run(scenario())


def test_tcp_server_handles_incomplete_header():
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            writer.write(b"\x00\x00")
            await writer.drain()

            writer.close()
            await writer.wait_closed()

            assert await asyncio.wait_for(reader.read(), timeout=2) == b""
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_handles_incomplete_payload():
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            writer.write(struct.pack("!I", 20) + b"short")
            await writer.drain()

            writer.close()
            await writer.wait_closed()

            assert await asyncio.wait_for(reader.read(), timeout=2) == b""
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_rejects_malformed_message():
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            host, port = server.address
            reader, writer = await asyncio.open_connection(host, port)

            writer.write(struct.pack("!I", 4) + b"nope")
            await writer.drain()

            assert await asyncio.wait_for(reader.read(), timeout=2) == b""

            writer.close()
            await writer.wait_closed()
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_rejects_second_start():
    async def scenario():
        async def handler(message, connection):
            pass

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        try:
            with pytest.raises(RuntimeError):
                await server.start()
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_server_closes_active_client():
    async def scenario():
        connected = asyncio.Event()

        async def handler(message, connection):
            connected.set()

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        await server.start()

        host, port = server.address
        reader, writer = await asyncio.open_connection(host, port)

        try:
            # Send a valid message so the server registers and processes
            # this client before shutdown starts.
            message = make_message()
            data = encode_message(message)

            writer.write(struct.pack("!I", len(data)) + data)
            await writer.drain()

            await asyncio.wait_for(connected.wait(), timeout=2)

            await server.close()

            assert not server.is_running
            assert await asyncio.wait_for(reader.read(), timeout=2) == b""
        finally:
            writer.close()
            await writer.wait_closed()

    asyncio.run(scenario())


def test_tcp_client_sends_message_to_server():
    from meshweaver.network.tcp import MeshWeaverTCPClient

    async def scenario():
        received = asyncio.Event()
        messages = []

        async def handler(message, connection):
            messages.append(message)
            received.set()

        server = MeshWeaverTCPServer("127.0.0.1", 0, handler)
        client = MeshWeaverTCPClient()

        await server.start()
        try:
            host, port = server.address
            message = make_message()

            await client.send_message(host, port, message)
            await asyncio.wait_for(received.wait(), timeout=2)

            assert len(messages) == 1
            assert messages[0].message_id == message.message_id
            assert messages[0].sender_id == message.sender_id
        finally:
            await server.close()

    asyncio.run(scenario())


def test_tcp_client_rejects_invalid_endpoint():
    from meshweaver.network.tcp import MeshWeaverTCPClient

    async def scenario():
        client = MeshWeaverTCPClient()
        message = make_message()

        with pytest.raises(ValueError):
            await client.send_message("", 9000, message)

        with pytest.raises(ValueError):
            await client.send_message("127.0.0.1", 0, message)

    asyncio.run(scenario())


def test_tcp_client_propagates_connection_error():
    from meshweaver.network.tcp import MeshWeaverTCPClient

    async def scenario():
        client = MeshWeaverTCPClient(connect_timeout=1)

        with pytest.raises(OSError):
            await client.send_message(
                "127.0.0.1",
                1,
                make_message(),
            )

    asyncio.run(scenario())
