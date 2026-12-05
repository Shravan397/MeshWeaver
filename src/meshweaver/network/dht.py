"""Kademlia Distributed Hash Table (DHT) routing, registry sync, and lookup."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import time
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, TypeAlias

from .peer_registry import PeerRecord, PeerRegistry, PeerStatus
from .protocol import (
    Message,
    MessageType,
    ProtocolValidationError,
    create_find_node_message,
    create_nodes_message,
    encode_message,
    validate_message,
)

logger = logging.getLogger(__name__)

ID_BITS = 160
MAX_NODE_ID = (1 << ID_BITS) - 1
DEFAULT_K = 20
DEFAULT_ALPHA = 3
DEFAULT_LOOKUP_TIMEOUT = 2.0
DEFAULT_MAX_ITERATIONS = 16

NodeID: TypeAlias = str | int
PeerQueryFunc: TypeAlias = Callable[
    [PeerRecord, NodeID],
    Awaitable[Iterable[PeerRecord | dict[str, Any]]],
]


class DHTError(ValueError):
    """Base error for Kademlia DHT operations."""


class InvalidNodeIDError(DHTError):
    """Raised when a node ID is empty, malformed, or outside the 160-bit space."""


class MalformedPeerError(DHTError):
    """Raised when a peer record has invalid or missing fields."""


class DuplicatePeerError(DHTError):
    """Raised when attempting to insert a peer ID that already exists."""


class SelfNodeError(DHTError):
    """Raised when attempting to insert the local node as a remote peer."""


class BucketFullError(DHTError):
    """Raised when inserting a new peer into a K-bucket already at capacity."""


def validate_node_id(node_id: NodeID) -> NodeID:
    """Validate a MeshWeaver string node ID or 160-bit integer ID.

    Valid representations:
    - Non-empty string with non-whitespace content.
    - Integer in the inclusive 160-bit range [0, 2**160 - 1].
    """
    if isinstance(node_id, bool) or node_id is None:
        raise InvalidNodeIDError("node_id must be a non-empty string or 160-bit int")

    if isinstance(node_id, int):
        if not 0 <= node_id <= MAX_NODE_ID:
            raise InvalidNodeIDError(
                f"integer node_id must be between 0 and {MAX_NODE_ID}"
            )
        return node_id

    if isinstance(node_id, str):
        if not node_id.strip():
            raise InvalidNodeIDError("string node_id must not be empty or whitespace")
        return node_id

    raise InvalidNodeIDError(f"unsupported node_id type: {type(node_id).__name__}")


def canonical_node_key(node_id: NodeID) -> str:
    """Return a canonical string key uniquely identifying a validated node ID."""
    validated = validate_node_id(node_id)
    if isinstance(validated, int):
        return f"int:{validated}"
    return f"str:{validated}"


def node_id_to_int(node_id: NodeID) -> int:
    """Deterministically convert a validated node ID into a 160-bit integer.

    - 160-bit integers in [0, 2**160 - 1] are returned as-is.
    - String node IDs (such as MeshWeaver's ``node-<hex>`` or UUID strings) are
      hashed with SHA-1 (160-bit digest) in big-endian byte order so the same
      node ID always maps deterministically to the same 160-bit integer.
    """
    validated = validate_node_id(node_id)
    if isinstance(validated, int):
        return validated

    digest = hashlib.sha1(validated.encode("utf-8")).digest()
    return int.from_bytes(digest, byteorder="big")


def xor_distance(node_id_a: NodeID, node_id_b: NodeID) -> int:
    """Calculate the Kademlia XOR distance between two node IDs."""
    int_a = node_id_to_int(node_id_a)
    int_b = node_id_to_int(node_id_b)
    return int_a ^ int_b


def _validate_peer_record(peer: PeerRecord) -> PeerRecord:
    """Validate that a PeerRecord has well-formed required fields."""
    if not isinstance(peer, PeerRecord):
        raise MalformedPeerError("peer must be a PeerRecord instance")

    validate_node_id(peer.node_id)

    if not isinstance(peer.host, str) or not peer.host.strip():
        raise MalformedPeerError("peer.host must be a non-empty string")

    if (
        isinstance(peer.port, bool)
        or not isinstance(peer.port, int)
        or not 1 <= peer.port <= 65535
    ):
        raise MalformedPeerError("peer.port must be an integer between 1 and 65535")

    if not isinstance(peer.status, PeerStatus):
        raise MalformedPeerError("peer.status must be a valid PeerStatus")

    if (
        isinstance(peer.last_seen, bool)
        or not isinstance(peer.last_seen, (int, float))
        or not math.isfinite(peer.last_seen)
    ):
        raise MalformedPeerError("peer.last_seen must be a finite number")

    return peer


def coerce_peer_record(
    raw_peer: Any,
    default_status: PeerStatus = PeerStatus.ACTIVE,
) -> PeerRecord:
    """Convert a PeerRecord or raw dictionary into a validated PeerRecord."""
    if isinstance(raw_peer, PeerRecord):
        return _validate_peer_record(replace(raw_peer))

    if not isinstance(raw_peer, dict):
        raise MalformedPeerError("peer entry must be a PeerRecord or dict")

    missing = {"node_id", "host", "port"} - raw_peer.keys()
    if missing:
        raise MalformedPeerError(
            f"peer entry missing required fields: {', '.join(sorted(missing))}"
        )

    normalized = dict(raw_peer)
    if "status" not in normalized:
        normalized["status"] = default_status

    try:
        record = PeerRecord.from_dict(normalized)
    except (KeyError, TypeError, ValueError) as exc:
        raise MalformedPeerError(f"invalid peer entry fields: {exc}") from exc

    return _validate_peer_record(record)


class KBucket:
    """Fixed-capacity Kademlia K-bucket ordered from least- to most-recently seen."""

    def __init__(self, k: int = DEFAULT_K) -> None:
        if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
            raise ValueError("bucket capacity k must be a positive integer")
        self.k = k
        self._peers: OrderedDict[str, PeerRecord] = OrderedDict()

    def __len__(self) -> int:
        return len(self._peers)

    def is_full(self) -> bool:
        """Return True when the bucket has reached capacity K."""
        return len(self._peers) >= self.k

    def contains(self, node_id: NodeID) -> bool:
        """Return True if a peer with ``node_id`` is present in this bucket."""
        key = canonical_node_key(node_id)
        return key in self._peers

    def get(self, node_id: NodeID) -> PeerRecord | None:
        """Return a copy of the peer record for ``node_id``, or None if absent."""
        key = canonical_node_key(node_id)
        peer = self._peers.get(key)
        return replace(peer) if peer is not None else None

    def oldest(self) -> PeerRecord | None:
        """Return a copy of the least-recently seen peer in this bucket."""
        if not self._peers:
            return None
        first_peer = next(iter(self._peers.values()))
        return replace(first_peer)

    def add(self, peer: PeerRecord) -> PeerRecord:
        """Insert a new peer into the bucket as most-recently seen.

        Raises:
            MalformedPeerError: If ``peer`` fails validation.
            DuplicatePeerError: If ``peer.node_id`` already exists in the bucket.
            BucketFullError: If the bucket already holds ``k`` peers.
        """
        _validate_peer_record(peer)
        key = canonical_node_key(peer.node_id)

        if key in self._peers:
            raise DuplicatePeerError(f"peer {peer.node_id!r} already exists in bucket")

        if self.is_full():
            raise BucketFullError(f"K-bucket is full (capacity={self.k})")

        stored = replace(peer)
        self._peers[key] = stored
        return replace(stored)

    def update(self, peer: PeerRecord) -> PeerRecord:
        """Update an existing peer in place and move it to most-recently seen.

        Raises:
            MalformedPeerError: If ``peer`` fails validation.
            KeyError: If ``peer.node_id`` is not present in the bucket.
        """
        _validate_peer_record(peer)
        key = canonical_node_key(peer.node_id)

        if key not in self._peers:
            raise KeyError(f"peer {peer.node_id!r} not found in bucket")

        stored = replace(peer)
        self._peers[key] = stored
        self._peers.move_to_end(key, last=True)
        return replace(stored)

    def remove(self, node_id: NodeID) -> bool:
        """Remove a peer by ID; return True if removed, False if not found."""
        key = canonical_node_key(node_id)
        return self._peers.pop(key, None) is not None

    def get_peers(self) -> list[PeerRecord]:
        """Return copies of peers ordered from least- to most-recently seen."""
        return [replace(peer) for peer in self._peers.values()]


class RoutingTable:
    """Kademlia routing table maintaining 160 distance-indexed K-buckets."""

    def __init__(self, local_node_id: NodeID, k: int = DEFAULT_K) -> None:
        self.local_node_id: NodeID = validate_node_id(local_node_id)
        self._local_int_id: int = node_id_to_int(self.local_node_id)

        if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
            raise ValueError("bucket capacity k must be a positive integer")
        self.k = k

        self.buckets: list[KBucket] = [KBucket(k=self.k) for _ in range(ID_BITS)]

    def _ensure_not_self(self, node_id: NodeID) -> int:
        """Validate ``node_id`` as a remote peer ID and return its integer form."""
        peer_int = node_id_to_int(node_id)
        if peer_int == self._local_int_id:
            raise SelfNodeError("cannot insert or store local node as a remote peer")
        return peer_int

    def get_bucket_index(self, node_id: NodeID) -> int:
        """Return the 0-based bucket index [0, 159] for a remote node ID."""
        peer_int = self._ensure_not_self(node_id)
        distance = self._local_int_id ^ peer_int
        return distance.bit_length() - 1

    def get_bucket(self, node_id: NodeID) -> KBucket:
        """Return the K-bucket responsible for ``node_id``."""
        return self.buckets[self.get_bucket_index(node_id)]

    def add_peer(self, peer: PeerRecord) -> PeerRecord:
        """Add a new remote peer to its corresponding K-bucket."""
        _validate_peer_record(peer)
        bucket = self.get_bucket(peer.node_id)
        return bucket.add(peer)

    def update_peer(self, peer: PeerRecord) -> PeerRecord:
        """Update an existing peer in its corresponding K-bucket."""
        _validate_peer_record(peer)
        bucket = self.get_bucket(peer.node_id)
        return bucket.update(peer)

    def upsert_peer(self, peer: PeerRecord) -> tuple[bool, PeerRecord | None]:
        """Insert or refresh a peer without silently evicting existing entries.

        Returns:
            ``(True, stored_peer)`` if inserted or refreshed.
            ``(False, None)`` if the target bucket is full (existing peers are
            preserved rather than overwritten).
        """
        _validate_peer_record(peer)
        bucket = self.get_bucket(peer.node_id)
        if bucket.contains(peer.node_id):
            return True, bucket.update(peer)
        if bucket.is_full():
            return False, None
        return True, bucket.add(peer)

    def remove_peer(self, node_id: NodeID) -> bool:
        """Remove a peer by ID from its bucket; return True if removed."""
        validate_node_id(node_id)
        if node_id_to_int(node_id) == self._local_int_id:
            return False
        bucket = self.get_bucket(node_id)
        return bucket.remove(node_id)

    def find_peer(self, node_id: NodeID) -> PeerRecord | None:
        """Find and return a copy of a peer by ID, or None if not present."""
        validate_node_id(node_id)
        if node_id_to_int(node_id) == self._local_int_id:
            return None
        bucket = self.get_bucket(node_id)
        return bucket.get(node_id)

    def get_all_peers(self) -> list[PeerRecord]:
        """Return copies of all known peers across all 160 buckets."""
        peers: list[PeerRecord] = []
        for bucket in self.buckets:
            peers.extend(bucket.get_peers())
        return peers

    def peer_count(self) -> int:
        """Return the total number of known remote peers."""
        return sum(len(bucket) for bucket in self.buckets)

    def __len__(self) -> int:
        return self.peer_count()

    def find_closest_nodes(
        self,
        target_id: NodeID,
        count: int = DEFAULT_K,
    ) -> list[PeerRecord]:
        """Return up to ``count`` known peers sorted by ascending XOR distance."""
        target_int = node_id_to_int(target_id)

        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("count must be a non-negative integer")

        if count == 0:
            return []

        candidates = [
            peer
            for peer in self.get_all_peers()
            if node_id_to_int(peer.node_id) != self._local_int_id
        ]

        if not candidates:
            return []

        candidates.sort(
            key=lambda p: (
                target_int ^ node_id_to_int(p.node_id),
                node_id_to_int(p.node_id),
            )
        )
        return candidates[:count]

    def get_closest_peers(
        self,
        target_id: NodeID,
        count: int = DEFAULT_K,
    ) -> list[PeerRecord]:
        """Local routing-table lookup returning peers closest to ``target_id``."""
        return self.find_closest_nodes(target_id=target_id, count=count)


@dataclass
class LookupResult:
    """Structured result from a Kademlia peer lookup operation."""

    target_id: NodeID
    peers: list[PeerRecord] = field(default_factory=list)
    queried_peer_ids: list[NodeID] = field(default_factory=list)
    failed_peer_ids: list[NodeID] = field(default_factory=list)
    discovered_count: int = 0
    iterations: int = 0
    network_queried: bool = False


class KademliaDHT:
    """Integrates Kademlia RoutingTable with MeshWeaver PeerRegistry and lookup."""

    def __init__(
        self,
        local_node_id: NodeID,
        registry: PeerRegistry | None = None,
        k: int = DEFAULT_K,
        alpha: int = DEFAULT_ALPHA,
        query_peer_fn: PeerQueryFunc | None = None,
        lookup_timeout: float = DEFAULT_LOOKUP_TIMEOUT,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
        transport: asyncio.DatagramTransport | None = None,
    ) -> None:
        self.local_node_id: NodeID = validate_node_id(local_node_id)
        self._local_int_id: int = node_id_to_int(self.local_node_id)

        if registry is not None and not isinstance(registry, PeerRegistry):
            raise TypeError("registry must be a PeerRegistry instance or None")
        self.registry: PeerRegistry = (
            registry if registry is not None else PeerRegistry()
        )

        if isinstance(alpha, bool) or not isinstance(alpha, int) or alpha <= 0:
            raise ValueError("alpha must be a positive integer")
        if (
            isinstance(lookup_timeout, bool)
            or not isinstance(lookup_timeout, (int, float))
            or not math.isfinite(lookup_timeout)
            or lookup_timeout <= 0
        ):
            raise ValueError("lookup_timeout must be a positive finite number")
        if (
            isinstance(max_iterations, bool)
            or not isinstance(max_iterations, int)
            or max_iterations <= 0
        ):
            raise ValueError("max_iterations must be a positive integer")

        self.alpha = alpha
        self.lookup_timeout = float(lookup_timeout)
        self.max_iterations = max_iterations
        self.query_peer_fn = query_peer_fn
        self.transport: asyncio.DatagramTransport | None = transport
        self._pending_requests: dict[str, asyncio.Future[list[dict[str, Any]]]] = {}
        self.routing_table = RoutingTable(local_node_id=self.local_node_id, k=k)

        self.sync_from_registry()

    def attach_transport(self, transport: asyncio.DatagramTransport | None) -> None:
        """Attach or detach the async UDP DatagramTransport used for DHT RPCs."""
        self.transport = transport

    def register_or_update_peer(
        self,
        peer: PeerRecord | dict[str, Any],
        sync_registry: bool = True,
        allow_unverified: bool = False,
    ) -> bool:
        """Validate and insert/refresh a peer in the routing table and registry.

        By default, inactive peers are removed rather than added. When
        ``allow_unverified=True`` (for peers discovered indirectly via NODES
        responses), unverified peers are retained as ``PeerStatus.INACTIVE``
        without falsely marking them active before direct contact.
        """
        default_status = PeerStatus.INACTIVE if allow_unverified else PeerStatus.ACTIVE
        try:
            record = coerce_peer_record(peer, default_status=default_status)
        except (
            MalformedPeerError,
            InvalidNodeIDError,
            ValueError,
            TypeError,
        ) as exc:
            logger.debug("Ignoring malformed peer record: %s", exc)
            return False

        try:
            peer_int = node_id_to_int(record.node_id)
        except InvalidNodeIDError as exc:
            logger.debug("Ignoring peer with invalid node_id: %s", exc)
            return False

        if peer_int == self._local_int_id:
            return False

        if record.status == PeerStatus.INACTIVE and not allow_unverified:
            self.remove_peer(record.node_id, remove_from_registry=False)
            return False

        if isinstance(record.node_id, str):
            existing_reg = self.registry.get_peer(record.node_id)
            if (
                existing_reg is not None
                and existing_reg.status == PeerStatus.ACTIVE
                and allow_unverified
            ):
                record = replace(
                    record,
                    status=PeerStatus.ACTIVE,
                    last_seen=existing_reg.last_seen,
                )

        inserted, _ = self.routing_table.upsert_peer(record)
        if sync_registry and isinstance(record.node_id, str):
            existing = self.registry.get_peer(record.node_id)
            if existing is None:
                self.registry.register_peer(
                    node_id=record.node_id,
                    host=record.host,
                    port=record.port,
                    status=record.status,
                    cpu_percent=record.cpu_percent,
                    last_seen=record.last_seen,
                    ram_percent=record.ram_percent,
                    ram_total_mb=record.ram_total_mb,
                    ram_available_mb=record.ram_available_mb,
                    resource_timestamp=record.resource_timestamp,
                )
            else:
                self.registry.update_peer(
                    node_id=record.node_id,
                    host=record.host,
                    port=record.port,
                    status=record.status,
                    cpu_percent=record.cpu_percent,
                    last_seen=record.last_seen,
                    refresh_last_seen=False,
                    ram_percent=record.ram_percent,
                    ram_total_mb=record.ram_total_mb,
                    ram_available_mb=record.ram_available_mb,
                    resource_timestamp=record.resource_timestamp,
                )
        return inserted

    def remove_peer(
        self,
        node_id: NodeID,
        remove_from_registry: bool = False,
    ) -> bool:
        """Remove a peer from the routing table and optionally from PeerRegistry."""
        removed = self.routing_table.remove_peer(node_id)
        if remove_from_registry and isinstance(node_id, str):
            self.registry.remove_peer(node_id)
        return removed

    def sync_from_registry(self) -> int:
        """Synchronize routing table entries with the attached PeerRegistry.

        Active registry peers are inserted/updated into K-buckets; inactive
        registry peers are preserved if already tracked in K-buckets or pruned
        when explicitly marked inactive. Returns active peers synced.
        """
        synced = 0
        for peer in self.registry.get_all_peers():
            if peer.status == PeerStatus.INACTIVE:
                if not self.routing_table.find_peer(peer.node_id):
                    self.routing_table.remove_peer(peer.node_id)
            elif self.register_or_update_peer(peer, sync_registry=False):
                synced += 1
        return synced

    def get_closest_local_peers(
        self,
        target_id: NodeID,
        count: int = DEFAULT_K,
    ) -> list[PeerRecord]:
        """Sync registry state and return closest local peers to ``target_id``."""
        self.sync_from_registry()
        return self.routing_table.get_closest_peers(target_id=target_id, count=count)

    def handle_find_node(
        self,
        message: Message,
        addr: tuple[str, int],
        transport: asyncio.DatagramTransport | None = None,
    ) -> Message:
        """Process an incoming FIND_NODE request and send/return a NODES response."""
        validate_message(message)
        if message.type != MessageType.FIND_NODE:
            raise ProtocolValidationError(
                reason=f"Expected FIND_NODE message, got {message.type}"
            )

        target_id: NodeID = message.payload["target_id"]
        request_id: str = message.payload["request_id"]
        requester_id: NodeID = message.payload["sender_id"]

        validate_node_id(target_id)
        validate_node_id(requester_id)

        if (
            isinstance(requester_id, str)
            and node_id_to_int(requester_id) != self._local_int_id
        ):
            self.register_or_update_peer(
                PeerRecord(
                    node_id=requester_id,
                    host=addr[0],
                    port=addr[1],
                    status=PeerStatus.ACTIVE,
                    last_seen=time.time(),
                ),
                sync_registry=True,
            )

        closest = self.routing_table.find_closest_nodes(
            target_id=target_id,
            count=self.routing_table.k,
        )
        requester_int = node_id_to_int(requester_id)
        serialized_nodes = [
            {
                "node_id": peer.node_id,
                "host": peer.host,
                "port": peer.port,
            }
            for peer in closest
            if node_id_to_int(peer.node_id) != requester_int
        ]

        response = create_nodes_message(
            sender_id=str(self.local_node_id),
            request_id=request_id,
            nodes=serialized_nodes,
        )

        active_transport = transport if transport is not None else self.transport
        if active_transport is not None and not active_transport.is_closing():
            active_transport.sendto(encode_message(response), addr)

        return response

    def handle_nodes_response(
        self,
        message: Message,
        addr: tuple[str, int] | None = None,
    ) -> bool:
        """Resolve an in-flight FIND_NODE future from a validated NODES response."""
        validate_message(message)
        if message.type != MessageType.NODES:
            raise ProtocolValidationError(
                reason=f"Expected NODES message, got {message.type}"
            )

        request_id: str = message.payload["request_id"]
        nodes: list[dict[str, Any]] = message.payload["nodes"]

        if addr is not None and node_id_to_int(message.sender_id) != self._local_int_id:
            self.register_or_update_peer(
                PeerRecord(
                    node_id=message.sender_id,
                    host=addr[0],
                    port=addr[1],
                    status=PeerStatus.ACTIVE,
                    last_seen=time.time(),
                ),
                sync_registry=True,
            )

        future = self._pending_requests.get(request_id)
        if future is None or future.done():
            return False

        future.set_result(list(nodes))
        return True

    def handle_message(
        self,
        message: Message,
        addr: tuple[str, int],
        transport: asyncio.DatagramTransport | None = None,
    ) -> Message | None:
        """Dispatch incoming DHT protocol messages (FIND_NODE / NODES)."""
        if not isinstance(message, Message):
            return None
        if message.type == MessageType.FIND_NODE:
            return self.handle_find_node(message, addr, transport=transport)
        if message.type == MessageType.NODES:
            self.handle_nodes_response(message, addr=addr)
            return None
        return None

    async def query_peer_over_network(
        self,
        peer: PeerRecord,
        target_id: NodeID,
    ) -> list[dict[str, Any]]:
        """Send a FIND_NODE UDP request to ``peer`` and await its NODES response."""
        if self.transport is None or self.transport.is_closing():
            raise ConnectionError("UDP transport is not attached or is closing")

        loop = asyncio.get_running_loop()
        request_id = str(uuid.uuid4())
        request_msg = create_find_node_message(
            sender_id=str(self.local_node_id),
            target_id=target_id,
            request_id=request_id,
        )
        encoded = encode_message(request_msg)

        future: asyncio.Future[list[dict[str, Any]]] = loop.create_future()
        self._pending_requests[request_id] = future

        try:
            self.transport.sendto(encoded, (peer.host, peer.port))
            raw_nodes = await asyncio.wait_for(future, timeout=self.lookup_timeout)
        finally:
            self._pending_requests.pop(request_id, None)

        self.register_or_update_peer(
            replace(peer, status=PeerStatus.ACTIVE, last_seen=time.time()),
            sync_registry=True,
        )
        return raw_nodes

    async def _query_single_peer(
        self,
        peer: PeerRecord,
        target_id: NodeID,
        query_fn: PeerQueryFunc,
    ) -> list[PeerRecord]:
        """Query one peer with timeout and malformed-response isolation."""
        raw_results = await asyncio.wait_for(
            query_fn(peer, target_id),
            timeout=self.lookup_timeout,
        )
        if raw_results is None:
            return []
        if isinstance(raw_results, (str, bytes, dict)):
            raise MalformedPeerError("peer response must be an iterable of peers")

        valid_peers: list[PeerRecord] = []
        for item in raw_results:
            try:
                if (
                    isinstance(item, dict)
                    and item.get("status") == PeerStatus.INACTIVE.value
                ):
                    continue
                if isinstance(item, PeerRecord) and item.status == PeerStatus.INACTIVE:
                    continue
                candidate = coerce_peer_record(
                    item,
                    default_status=PeerStatus.INACTIVE,
                )
            except (
                MalformedPeerError,
                InvalidNodeIDError,
                ValueError,
                TypeError,
            ) as exc:
                logger.debug(
                    "Ignoring malformed peer entry from %s: %s",
                    peer.node_id,
                    exc,
                )
                continue

            if node_id_to_int(candidate.node_id) == self._local_int_id:
                continue
            valid_peers.append(candidate)

        return valid_peers

    async def lookup_peers(
        self,
        target_id: NodeID,
        count: int | None = None,
        query_fn: PeerQueryFunc | None = None,
        max_iterations: int | None = None,
    ) -> LookupResult:
        """Perform iterative Kademlia peer lookup for ``target_id``.

        Seeds candidates from the local routing table and PeerRegistry. When an
        async ``query_fn`` transport callback or attached UDP ``transport`` is
        configured, iteratively queries up to ``alpha`` unqueried closest peers
        per round, merges valid newly discovered peers into the routing table
        and registry (without marking unverified peers as ACTIVE), and
        terminates once all closest ``k`` candidates have been queried or
        ``max_iterations`` is reached.
        """
        target_int = node_id_to_int(target_id)
        k_limit = self.routing_table.k if count is None else count
        if isinstance(k_limit, bool) or not isinstance(k_limit, int) or k_limit < 0:
            raise ValueError("count must be a non-negative integer")

        iter_limit = self.max_iterations if max_iterations is None else max_iterations
        if (
            isinstance(iter_limit, bool)
            or not isinstance(iter_limit, int)
            or iter_limit <= 0
        ):
            raise ValueError("max_iterations must be a positive integer")

        self.sync_from_registry()

        if k_limit == 0:
            return LookupResult(target_id=target_id)

        active_query_fn: PeerQueryFunc | None = (
            query_fn
            if query_fn is not None
            else (
                self.query_peer_fn
                if self.query_peer_fn is not None
                else (
                    self.query_peer_over_network if self.transport is not None else None
                )
            )
        )
        initial_peers = self.routing_table.find_closest_nodes(
            target_id=target_id,
            count=k_limit,
        )

        if active_query_fn is None or not initial_peers:
            return LookupResult(
                target_id=target_id,
                peers=initial_peers,
                network_queried=False,
            )

        shortlist: dict[str, PeerRecord] = {
            canonical_node_key(peer.node_id): peer for peer in initial_peers
        }
        queried_keys: set[str] = set()
        queried_ids: list[NodeID] = []
        failed_ids: list[NodeID] = []
        discovered_count = 0
        iterations = 0

        def _sorted_shortlist() -> list[PeerRecord]:
            ordered = sorted(
                shortlist.values(),
                key=lambda p: (
                    target_int ^ node_id_to_int(p.node_id),
                    node_id_to_int(p.node_id),
                ),
            )
            return ordered[:k_limit]

        while iterations < iter_limit:
            unqueried = [
                peer
                for peer in _sorted_shortlist()
                if canonical_node_key(peer.node_id) not in queried_keys
            ]
            if not unqueried:
                break

            batch = unqueried[: self.alpha]
            iterations += 1

            for peer in batch:
                key = canonical_node_key(peer.node_id)
                queried_keys.add(key)
                queried_ids.append(peer.node_id)

            tasks = [
                self._query_single_peer(peer, target_id, active_query_fn)
                for peer in batch
            ]
            responses = await asyncio.gather(*tasks, return_exceptions=True)

            for peer, response in zip(batch, responses, strict=True):
                if isinstance(response, BaseException):
                    logger.debug(
                        "DHT lookup query to %s failed: %s",
                        peer.node_id,
                        response,
                    )
                    failed_ids.append(peer.node_id)
                    continue

                for discovered in response:
                    disc_key = canonical_node_key(discovered.node_id)
                    if disc_key not in shortlist:
                        discovered_count += 1
                    shortlist[disc_key] = discovered
                    self.register_or_update_peer(
                        discovered,
                        sync_registry=True,
                        allow_unverified=True,
                    )

        return LookupResult(
            target_id=target_id,
            peers=_sorted_shortlist(),
            queried_peer_ids=queried_ids,
            failed_peer_ids=failed_ids,
            discovered_count=discovered_count,
            iterations=iterations,
            network_queried=True,
        )
