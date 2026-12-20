import asyncio
import socket
import threading
import time

from meshweaver.config import NodeConfig
from meshweaver.network.discovery import PeerDiscovery
from meshweaver.network.heartbeat import HeartbeatManager
from meshweaver.network.peer_registry import PeerRegistry
from meshweaver.network.protocol import (
    Message,
    decode_message,
    encode_message,
)
from meshweaver.network.udp import start_udp_listener
from meshweaver.node import Node
from meshweaver.tasks.executor import TaskExecutor


def test_two_nodes_complete_ping_pong_communication():
    async def run_test():
        node_a_id = "node-a"
        node_b_id = "node-b"

        pong_received = asyncio.Event()
        received_pong = []

        node_a_transport = None
        node_b_transport = None
        node_a_protocol = None
        node_b_protocol = None

        def node_a_handler(message, address, transport):
            if message.type == "PONG":
                received_pong.append(message)
                pong_received.set()

        def node_b_handler(message, address, transport):
            if message.type == "PING":
                response = Message(
                    type="PONG",
                    sender_id=node_b_id,
                    payload={"reply_to": message.message_id},
                )
                transport.sendto(encode_message(response), address)

        try:
            node_a_transport, node_a_protocol = await start_udp_listener(
                host="127.0.0.1",
                port=0,
                decoder=decode_message,
                message_handler=node_a_handler,
            )

            node_b_transport, node_b_protocol = await start_udp_listener(
                host="127.0.0.1",
                port=0,
                decoder=decode_message,
                message_handler=node_b_handler,
            )

            node_b_address = node_b_transport.get_extra_info("sockname")

            ping = Message(
                type="PING",
                sender_id=node_a_id,
                payload={"target": node_b_id},
            )

            node_a_transport.sendto(
                encode_message(ping),
                node_b_address,
            )

            await asyncio.wait_for(pong_received.wait(), timeout=2)

            assert len(received_pong) == 1

            pong = received_pong[0]

            assert pong.type == "PONG"
            assert pong.sender_id == node_b_id
            assert pong.payload["reply_to"] == ping.message_id

            assert node_a_protocol.transport is node_a_transport
            assert node_b_protocol.transport is node_b_transport

        finally:
            if node_a_transport is not None:
                node_a_transport.close()

            if node_b_transport is not None:
                node_b_transport.close()

            await asyncio.sleep(0)

        assert node_a_protocol.transport is None
        assert node_b_protocol.transport is None

    asyncio.run(run_test())


def test_udp_listener_continues_receiving_after_unreachable_send():
    async def run_test():
        received = asyncio.Event()
        transport = None
        sender = None

        def handler(_message, _address, _transport):
            received.set()

        try:
            transport, _protocol = await start_udp_listener(
                host="127.0.0.1",
                port=0,
                message_handler=handler,
            )
            listener_address = transport.get_extra_info("sockname")

            unavailable = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            unavailable.bind(("127.0.0.1", 0))
            unavailable_address = unavailable.getsockname()
            unavailable.close()

            for _ in range(10):
                transport.sendto(b"probe", unavailable_address)
                await asyncio.sleep(0.02)

            loop = asyncio.get_running_loop()
            sender, _ = await loop.create_datagram_endpoint(
                asyncio.DatagramProtocol,
                local_addr=("127.0.0.1", 0),
            )
            sender.sendto(b"still receiving", listener_address)

            await asyncio.wait_for(received.wait(), timeout=2)
        finally:
            if sender is not None:
                sender.close()
            if transport is not None:
                transport.close()
            await asyncio.sleep(0)

    asyncio.run(run_test())


def test_worker_answers_ping_while_sync_task_handler_is_running():
    async def run_test():
        worker_ready = threading.Event()
        worker_stop = threading.Event()
        task_started = threading.Event()
        worker_thread_error = []
        worker_port = 0
        pong_received = asyncio.Event()
        result_received = asyncio.Event()
        pong_delay = []
        pong_active_tasks = []
        result_payloads = []

        coordinator_transport = None
        coordinator_protocol = None

        def coordinator_handler(message, _address, _transport):
            if message.type == "PONG":
                pong_delay.append(time.monotonic() - ping_sent_at[0])
                pong_active_tasks.append(message.payload.get("active_tasks"))
                pong_received.set()
            elif message.type == "TASK_RESULT":
                result_payloads.append(message.payload)
                result_received.set()

        async def run_worker():
            nonlocal worker_port

            node = Node(node_id="worker")
            registry = PeerRegistry()
            discovery = PeerDiscovery(registry)
            heartbeat = None
            executor = None

            def on_message(message, address, transport):
                if heartbeat is None or executor is None:
                    return
                from meshweaver.__main__ import handle_message

                handle_message(
                    message,
                    address,
                    transport,
                    node,
                    discovery,
                    heartbeat,
                    registry,
                    task_executor=executor,
                    config=NodeConfig(listen_port=worker_port),
                )

            transport, _protocol = await start_udp_listener(
                host="127.0.0.1",
                port=0,
                decoder=decode_message,
                message_handler=on_message,
            )
            worker_port = transport.get_extra_info("sockname")[1]
            config = NodeConfig(listen_port=worker_port)
            heartbeat = HeartbeatManager(
                node_id=node.node_id,
                transport=transport,
                peer_registry=registry,
                tcp_port=1,
                active_tasks_provider=lambda: (
                    executor.active_task_count if executor is not None else 0
                ),
            )

            def slow_handler(_payload):
                task_started.set()
                time.sleep(0.3)
                return {"finished": True}

            executor = TaskExecutor(
                node.node_id,
                transport,
                registry,
                handlers={"slow": slow_handler},
                config=config,
            )
            worker_ready.set()
            try:
                while not worker_stop.is_set():
                    await asyncio.sleep(0.01)
            finally:
                transport.close()
                await asyncio.sleep(0)

        def worker_entry():
            try:
                asyncio.run(run_worker())
            except BaseException as exc:
                worker_thread_error.append(exc)
                worker_ready.set()

        worker_thread = threading.Thread(target=worker_entry, daemon=True)
        worker_thread.start()

        try:
            assert await asyncio.to_thread(worker_ready.wait, 3.0)
            assert not worker_thread_error

            coordinator_transport, coordinator_protocol = await start_udp_listener(
                host="127.0.0.1",
                port=0,
                decoder=decode_message,
                message_handler=coordinator_handler,
            )
            coordinator_id = "coordinator"

            assignment = Message(
                type="TASK_ASSIGN",
                sender_id=coordinator_id,
                payload={
                    "task_id": "blocking-task",
                    "task_type": "slow",
                    "payload": {},
                    "assignment_attempt": 1,
                },
            )
            coordinator_transport.sendto(
                encode_message(assignment),
                ("127.0.0.1", worker_port),
            )
            assert await asyncio.to_thread(task_started.wait, 2.0)

            ping = Message(
                type="PING",
                sender_id=coordinator_id,
                payload={"target": "worker"},
            )
            ping_sent_at = [time.monotonic()]
            coordinator_transport.sendto(
                encode_message(ping),
                ("127.0.0.1", worker_port),
            )

            await asyncio.wait_for(pong_received.wait(), timeout=1.0)
            await asyncio.wait_for(result_received.wait(), timeout=1.0)

            assert pong_delay[0] < 0.2
            assert pong_active_tasks == [1]
            assert result_payloads[0]["status"] == "COMPLETED"
            assert result_payloads[0]["execution_duration_seconds"] >= 0.25
            assert result_payloads[0]["assignment_attempt"] == 1
        finally:
            worker_stop.set()
            if coordinator_transport is not None:
                coordinator_transport.close()
            await asyncio.to_thread(worker_thread.join, 3.0)
            if coordinator_protocol is not None:
                assert coordinator_protocol.transport is None

        assert not worker_thread.is_alive()
        assert not worker_thread_error

    asyncio.run(run_test())
