"""Kademlia Distributed Hash Table (DHT) routing and lookup foundation."""

from __future__ import annotations

import hashlib
import math
from collections import OrderedDict
from dataclasses import replace
from typing import TypeAlias

from .peer_registry import PeerRecord, PeerStatus

ID_BITS = 160
MAX_NODE_ID = (1 << ID_BITS) - 1
DEFAULT_K = 20

NodeID: TypeAlias = str | int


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
    - Non-empty string without leading/trailing whitespace-only content.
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

    raise InvalidNodeIDError(
        f"unsupported node_id type: {type(node_id).__name__}"
    )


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