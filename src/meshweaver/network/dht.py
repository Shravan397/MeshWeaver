"""Kademlia Distributed Hash Table (DHT) routing, registry sync, and lookup."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import math
import socket
import time
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field, replace
from typing import Any, TypeAlias

from .peer_registry import PeerRecord, PeerRegistry, PeerStatus
from .protocol import (
    ErrorCode,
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


@dataclass
class _PendingRequest:
    """Track the expected peer and endpoint for an in-flight DHT request."""

    future: asyncio.Future[list[dict[str, Any]]]
    expected_peer_id: str
    expected_endpoints: frozenset[tuple[str, int]]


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
    - String node IDs are hashed with SHA-1 to produce a 160-bit integer.
    """
    validated = validate_node_id(node_id)
    if isinstance(validated, int):
        return validated

    digest = hashlib.sha1(validated.encode("utf-8")).digest()
    return int.from_bytes(digest, byteorder="big")


def xor_distance(node_id_a: NodeID, node_id_b: NodeID) -> int:
    """Calculate the Kademlia XOR distance between two node IDs."""
    return node_id_to_int(node_id_a) ^ node_id_to_int(node_id_b)


def hash_node_id(node_id: NodeID) -> int:
    """Return the deterministic 160-bit integer identifier for node_id."""
    return node_id_to_int(node_id)


def calculate_distance(node_a: NodeID, node_b: NodeID) -> int:
    """Calculate the Kademlia XOR distance between two node IDs."""
    return xor_distance(node_a, node_b)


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
    """Fixed-capacity Kademlia K-bucket ordered least- to most-recently seen."""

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
        """Return True if a peer with node_id is present in this bucket."""
        return canonical_node_key(node_id) in self._peers

    def get(self, node_id: NodeID) -> PeerRecord | None:
        """Return a copy of a peer record, or None if absent."""
        peer = self._peers.get(canonical_node_key(node_id))
        return replace(peer) if peer is not None else None

    def oldest(self) -> PeerRecord | None:
        """Return a copy of the least-recently seen peer."""
        if not self._peers:
            return None
        return replace(next(iter(self._peers.values())))

    def add(self, peer: PeerRecord) -> PeerRecord:
        """Insert a new peer into the bucket as most-recently seen."""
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
        """Update an existing peer and move it to most-recently seen."""
        _validate_peer_record(peer)
        key = canonical_node_key(peer.node_id)

        if key not in self._peers:
            raise KeyError(f"peer {peer.node_id!r} not found in bucket")

        stored = replace(peer)
        self._peers[key] = stored
        self._peers.move_to_end(key, last=True)
        return replace(stored)

    def remove(self, node_id: NodeID) -> bool:
        """Remove a peer by ID; return True if removed."""
        return self._peers.pop(canonical_node_key(node_id), None) is not None

    def get_peers(self) -> list[PeerRecord]:
        """Return copies of peers ordered least- to most-recently seen."""
        return [replace(peer) for peer in self._peers.values()]


class RoutingTable:
    """Kademlia routing table maintaining 160 distance-indexed K-buckets."""

    def __init__(self, local_node_id: NodeID, k: int = DEFAULT_K) -> None:
        self.local_node_id = validate_node_id(local_node_id)
        self._local_int_id = node_id_to_int(self.local_node_id)

        if isinstance(k, bool) or not isinstance(k, int) or k <= 0:
            raise ValueError("bucket capacity k must be a positive integer")
        self.k = k
        self.buckets = [KBucket(k=self.k) for _ in range(ID_BITS)]

    def _ensure_not_self(self, node_id: NodeID) -> int:
        """Validate a remote peer ID and return its integer form."""
        peer_int = node_id_to_int(node_id)
        if peer_int == self._local_int_id:
            raise SelfNodeError("cannot insert or store local node as a remote peer")
        return peer_int

    def get_bucket_index(self, node_id: NodeID) -> int:
        """Return the 0-based bucket index [0, 159] for a remote node ID."""
        distance = self._local_int_id ^ self._ensure_not_self(node_id)
        return distance.bit_length() - 1

    def get_bucket(self, node_id: NodeID) -> KBucket:
        """Return the K-bucket responsible for a node ID."""
        return self.buckets[self.get_bucket_index(node_id)]

    def add_peer(self, peer: PeerRecord) -> PeerRecord:
        """Add a new remote peer to its corresponding K-bucket."""
        _validate_peer_record(peer)
        return self.get_bucket(peer.node_id).add(peer)

    def update_peer(self, peer: PeerRecord) -> PeerRecord:
        """Update an existing peer in its corresponding K-bucket."""
        _validate_peer_record(peer)
        return self.get_bucket(peer.node_id).update(peer)

    def upsert_peer(self, peer: PeerRecord) -> tuple[bool, PeerRecord | None]:
        """Insert or refresh a peer without silently evicting existing entries."""
        _validate_peer_record(peer)
        bucket = self.get_bucket(peer.node_id)

        if bucket.contains(peer.node_id):
            return True, bucket.update(peer)

        if bucket.is_full():
            return False, None

        return True, bucket.add(peer)

    def remove_peer(self, node_id: NodeID) -> bool:
        """Remove a peer by ID; return True if removed."""
        validate_node_id(node_id)
        if node_id_to_int(node_id) == self._local_int_id:
            return False
        return self.get_bucket(node_id).remove(node_id)

    def find_peer(self, node_id: NodeID) -> PeerRecord | None:
        """Find and return a copy of a peer by ID."""
        validate_node_id(node_id)
        if node_id_to_int(node_id) == self._local_int_id:
            return None
        return self.get_bucket(node_id).get(node_id)

    def get_all_peers(self) -> list[PeerRecord]:
        """Return copies of all known remote peers."""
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
        """Return up to count known peers sorted by ascending XOR distance."""
        target_int = node_id_to_int(target_id)

        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("count must be a non-negative integer")

        if count == 0:
            return []

        candidates = self.get_all_peers()
        candidates.sort(
            key=lambda peer: (
                target_int ^ node_id_to_int(peer.node_id),
                node_id_to_int(peer.node_id),
            )
        )
        return candidates[:count]

    def get_closest_peers(
        self,
        target_id: NodeID,
        count: int = DEFAULT_K,
    ) -> list[PeerRecord]:
        """Local routing-table lookup returning peers closest to target_id."""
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
    """Integrates RoutingTable with MeshWeaver PeerRegistry and lookup."""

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
        self.local_node_id = validate_node_id(local_node_id)
        self._local_int_id = node_id_to_int(self.local_node_id)

        if registry is not None and not isinstance(registry, PeerRegistry):
            raise TypeError("registry must be a PeerRegistry instance or None")

        self.registry = registry if registry is not None else PeerRegistry()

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
        self.transport = transport
        self._pending_requests: dict[str, _PendingRequest] = {}
        self._registry_synced_ids: set[str] = set()
        self._kv_store: dict[str, tuple[Any, float]] = {}
        self.routing_table = RoutingTable(local_node_id=self.local_node_id, k=k)

        self.sync_from_registry()

    def _evict_routing_endpoint_duplicates(
        self,
        keep_node_id: NodeID,
        host: str,
        port: int,
    ) -> None:
        """Remove stale routing-table peers sharing (host, port) with another ID."""
        keep_key = canonical_node_key(keep_node_id)
        for existing in self.routing_table.get_all_peers():
            if (
                canonical_node_key(existing.node_id) != keep_key
                and existing.host == host
                and existing.port == port
            ):
                self.routing_table.remove_peer(existing.node_id)
                if isinstance(existing.node_id, str):
                    self._registry_synced_ids.discard(existing.node_id)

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
        allow_unverified=True, indirectly discovered peers are retained as
        INACTIVE until direct contact verifies them.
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
            if existing_reg is not None:
                if existing_reg.status == PeerStatus.ACTIVE and allow_unverified:
                    record = replace(
                        existing_reg,
                        cpu_percent=(
                            record.cpu_percent
                            if record.cpu_percent is not None
                            else existing_reg.cpu_percent
                        ),
                        ram_percent=(
                            record.ram_percent
                            if record.ram_percent is not None
                            else existing_reg.ram_percent
                        ),
                        ram_total_mb=(
                            record.ram_total_mb
                            if record.ram_total_mb is not None
                            else existing_reg.ram_total_mb
                        ),
                        ram_available_mb=(
                            record.ram_available_mb
                            if record.ram_available_mb is not None
                            else existing_reg.ram_available_mb
                        ),
                        resource_timestamp=(
                            record.resource_timestamp
                            if record.resource_timestamp is not None
                            else existing_reg.resource_timestamp
                        ),
                    )
                else:
                    record = replace(
                        record,
                        cpu_percent=(
                            record.cpu_percent
                            if record.cpu_percent is not None
                            else existing_reg.cpu_percent
                        ),
                        ram_percent=(
                            record.ram_percent
                            if record.ram_percent is not None
                            else existing_reg.ram_percent
                        ),
                        ram_total_mb=(
                            record.ram_total_mb
                            if record.ram_total_mb is not None
                            else existing_reg.ram_total_mb
                        ),
                        ram_available_mb=(
                            record.ram_available_mb
                            if record.ram_available_mb is not None
                            else existing_reg.ram_available_mb
                        ),
                        resource_timestamp=(
                            record.resource_timestamp
                            if record.resource_timestamp is not None
                            else existing_reg.resource_timestamp
                        ),
                    )

        if record.status == PeerStatus.ACTIVE:
            self._evict_routing_endpoint_duplicates(
                record.node_id,
                record.host,
                record.port,
            )

        inserted, _ = self.routing_table.upsert_peer(record)

        if sync_registry and isinstance(record.node_id, str):
            if record.status == PeerStatus.ACTIVE:
                self.registry.evict_endpoint_duplicates(
                    record.node_id,
                    record.host,
                    record.port,
                )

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
                    tcp_port=record.tcp_port,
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
                    tcp_port=record.tcp_port,
                )
            self._registry_synced_ids.add(record.node_id)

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
        """Synchronize PeerRegistry state into the routing table.

        Active peers are deduplicated by endpoint, keeping the most recently
        seen peer. Inactive or removed peers are pruned from the routing table.
        Returns the number of active peers successfully synced.
        """
        synced = 0
        registry_peers = self.registry.get_all_peers()

        # Group ACTIVE peers by endpoint and choose a deterministic survivor.
        active_by_endpoint: dict[tuple[str, int], PeerRecord] = {}

        for peer in registry_peers:
            if peer.status != PeerStatus.ACTIVE:
                continue

            endpoint = (peer.host, peer.port)
            current = active_by_endpoint.get(endpoint)

            if current is None or (
                peer.last_seen,
                peer.node_id,
            ) > (
                current.last_seen,
                current.node_id,
            ):
                active_by_endpoint[endpoint] = peer

        # Remove duplicate registry records before synchronizing the snapshot.
        active_survivors = list(active_by_endpoint.values())
        for peer in active_survivors:
            self.registry.evict_endpoint_duplicates(
                peer.node_id,
                peer.host,
                peer.port,
            )

        active_registry_ids: set[str] = set()

        for peer in registry_peers:
            self._registry_synced_ids.add(peer.node_id)

            if peer.status == PeerStatus.INACTIVE:
                self.routing_table.remove_peer(peer.node_id)
                continue

            # Ignore active records that lost endpoint deduplication.
            survivor = active_by_endpoint.get((peer.host, peer.port))
            if survivor is None or survivor.node_id != peer.node_id:
                continue

            active_registry_ids.add(peer.node_id)

            if self.register_or_update_peer(peer, sync_registry=False):
                synced += 1

        for tracked_id in list(self._registry_synced_ids):
            if tracked_id not in active_registry_ids:
                self.routing_table.remove_peer(tracked_id)
                if self.registry.get_peer(tracked_id) is None:
                    self._registry_synced_ids.discard(tracked_id)

        return synced

    def get_closest_local_peers(
        self,
        target_id: NodeID,
        count: int = DEFAULT_K,
    ) -> list[PeerRecord]:
        """Sync registry state and return closest local peers to target_id."""
        self.sync_from_registry()
        return self.routing_table.get_closest_peers(target_id=target_id, count=count)

    def handle_find_node(
        self,
        message: Message,
        addr: tuple[str, int],
        transport: asyncio.DatagramTransport | None = None,
    ) -> Message:
        """Process an incoming FIND_NODE request and return/send a NODES response."""
        validate_message(message)

        if message.type != MessageType.FIND_NODE:
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"Expected FIND_NODE message, got {message.type}",
            )

        target_id: NodeID = message.payload["target_id"]
        request_id: str = message.payload["request_id"]
        requester_id: NodeID = message.payload["sender_id"]

        validate_node_id(target_id)
        validate_node_id(requester_id)

        # The outer message identity and payload identity must agree.
        if str(requester_id) != message.sender_id:
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                (
                    "FIND_NODE sender_id in payload does not match "
                    "the outer message sender_id"
                ),
            )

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

        self.sync_from_registry()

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
        """Resolve a pending FIND_NODE request from its expected peer only."""
        validate_message(message)

        if message.type != MessageType.NODES:
            raise ProtocolValidationError(
                ErrorCode.INVALID_PAYLOAD,
                f"Expected NODES message, got {message.type}",
            )

        request_id: str = message.payload["request_id"]
        nodes: list[dict[str, Any]] = message.payload["nodes"]

        pending = self._pending_requests.get(request_id)

        if pending is None or pending.future.done():
            return False

        # A response must identify the peer queried for this request.
        if message.sender_id != pending.expected_peer_id:
            logger.debug(
                "Ignoring NODES response for %s from unexpected peer %s",
                request_id,
                message.sender_id,
            )
            return False

        # Runtime UDP responses must include their source endpoint.
        if addr is None:
            logger.debug(
                "Ignoring NODES response for %s without a source endpoint",
                request_id,
            )
            return False

        source_endpoint = (str(addr[0]), int(addr[1]))

        if source_endpoint not in pending.expected_endpoints:
            logger.debug(
                "Ignoring NODES response for %s from unexpected endpoint %s",
                request_id,
                source_endpoint,
            )
            return False

        if not isinstance(nodes, list):
            logger.debug(
                "Ignoring NODES response for %s with non-list nodes",
                request_id,
            )
            return False

        validated_nodes: list[dict[str, Any]] = []
        seen_keys: set[str] = set()
        for raw_entry in nodes:
            try:
                candidate = coerce_peer_record(
                    raw_entry,
                    default_status=PeerStatus.INACTIVE,
                )
            except (
                MalformedPeerError,
                InvalidNodeIDError,
                ValueError,
                TypeError,
            ) as exc:
                logger.debug(
                    "Dropping malformed entry in NODES response %s: %s",
                    request_id,
                    exc,
                )
                continue

            if node_id_to_int(candidate.node_id) == self._local_int_id:
                continue

            cand_key = canonical_node_key(candidate.node_id)
            if cand_key in seen_keys:
                continue
            seen_keys.add(cand_key)

            normalized_entry: dict[str, Any] = {
                "node_id": candidate.node_id,
                "host": candidate.host,
                "port": candidate.port,
            }
            if isinstance(raw_entry, dict) and "status" in raw_entry:
                normalized_entry["status"] = raw_entry["status"]
            validated_nodes.append(normalized_entry)

        if node_id_to_int(message.sender_id) != self._local_int_id:
            existing_sender = self.registry.get_peer(message.sender_id)
            sender_status = (
                existing_sender.status
                if existing_sender is not None
                else PeerStatus.INACTIVE
            )
            self.register_or_update_peer(
                PeerRecord(
                    node_id=message.sender_id,
                    host=addr[0],
                    port=addr[1],
                    status=sender_status,
                    last_seen=time.time(),
                ),
                sync_registry=True,
            )

        pending.future.set_result(validated_nodes)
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
        """Send FIND_NODE to a peer and await its validated NODES response."""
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

        # Resolve the hostname before sending so we can validate the response
        # against the actual IP endpoint(s) that the hostname represents.
        resolved = await loop.getaddrinfo(
            peer.host,
            peer.port,
            type=socket.SOCK_DGRAM,
        )

        expected_endpoints = {
            (str(result[4][0]), int(result[4][1])) for result in resolved
        }

        # Validate the response against the IP endpoints resolved for this peer.

        future: asyncio.Future[list[dict[str, Any]]] = loop.create_future()

        self._pending_requests[request_id] = _PendingRequest(
            future=future,
            expected_peer_id=str(peer.node_id),
            expected_endpoints=frozenset(expected_endpoints),
        )

        try:
            self.transport.sendto(encoded, (peer.host, peer.port))
            raw_nodes = await asyncio.wait_for(
                future,
                timeout=self.lookup_timeout,
            )
        finally:
            self._pending_requests.pop(request_id, None)

            if not future.done():
                future.cancel()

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
        """Perform iterative Kademlia peer lookup for target_id.

        Seeds candidates from the local routing table and PeerRegistry. When an
        async query callback or attached UDP transport is configured, queries
        up to alpha unqueried closest peers per round and merges discovered
        peers without falsely marking indirectly discovered peers as active.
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
                key=lambda peer: (
                    target_int ^ node_id_to_int(peer.node_id),
                    node_id_to_int(peer.node_id),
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

    def store_value(self, key: str, value: Any) -> None:
        """Store an eventual key-value entry in the local DHT metadata store."""
        if not isinstance(key, str) or not key.strip():
            raise ValueError("key must be a non-empty string")
        self._kv_store[key] = (value, time.time())

    def get_value(self, key: str) -> Any | None:
        """Retrieve a value from the local DHT metadata store, or None."""
        entry = self._kv_store.get(key)
        return entry[0] if entry is not None else None

    def list_stored_keys(self) -> list[str]:
        """Return all keys stored in the local DHT metadata store."""
        return sorted(self._kv_store.keys())

    def prune_expired_peers(self, max_age_seconds: float) -> list[str]:
        """Remove routing-table peers whose last_seen exceeds max_age_seconds."""
        if max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be positive")
        now = time.time()
        removed: list[str] = []
        for peer in self.routing_table.get_all_peers():
            if now - peer.last_seen > max_age_seconds:
                if self.routing_table.remove_peer(peer.node_id):
                    removed.append(str(peer.node_id))
        return removed
