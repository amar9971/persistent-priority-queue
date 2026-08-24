
from __future__ import annotations

import itertools
import uuid
from dataclasses import dataclass
from typing import Any, Optional

from storage import FileStorage, StorageBackend

_MISSING = object()


@dataclass
class _Node:
    id: str
    priority: float
    value: Any
    seq: int  # insertion order, used only for stable persistence/debugging

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "priority": self.priority,
            "value": self.value,
            "seq": self.seq,
        }


class QueueError(Exception):
    """Base class for priority-queue errors."""


class EmptyQueueError(QueueError):
    """Raised when extract_min/extract_max/peek is called on an empty queue."""


class ItemNotFoundError(QueueError):
    """Raised when update/delete references an id that isn't in the queue."""


class _MinMaxHeap:
    """
    Array-backed min-max heap with an auxiliary id -> index map so items
    can be located, updated and removed in O(log n) by id (not just by
    being the current min/max).
    """

    def __init__(self):
        self._arr: list[_Node] = []
        self._index_of: dict[str, int] = {}

    
    def __len__(self) -> int:
        return len(self._arr)

    @staticmethod
    def _level(i: int) -> int:
        return (i + 1).bit_length() - 1  # floor(log2(i+1))

    @staticmethod
    def _is_min_level(i: int) -> bool:
        return _MinMaxHeap._level(i) % 2 == 0

    @staticmethod
    def _parent(i: int) -> Optional[int]:
        return None if i == 0 else (i - 1) // 2

    @staticmethod
    def _grandparent(i: int) -> Optional[int]:
        p = _MinMaxHeap._parent(i)
        return None if p is None else _MinMaxHeap._parent(p)

    def _children(self, i: int) -> list[int]:
        c = [2 * i + 1, 2 * i + 2]
        return [x for x in c if x < len(self._arr)]

    def _grandchildren(self, i: int) -> list[int]:
        gc = []
        for c in self._children(i):
            gc.extend(self._children(c))
        return gc

    def _swap(self, i: int, j: int) -> None:
        self._arr[i], self._arr[j] = self._arr[j], self._arr[i]
        self._index_of[self._arr[i].id] = i
        self._index_of[self._arr[j].id] = j

    
    def push(self, node: _Node) -> None:
        self._arr.append(node)
        i = len(self._arr) - 1
        self._index_of[node.id] = i
        self._bubble_up(i)

    def _bubble_up(self, i: int) -> None:
        parent = self._parent(i)
        if parent is None:
            return
        if self._is_min_level(i):
            if self._arr[i].priority > self._arr[parent].priority:
                self._swap(i, parent)
                self._bubble_up_max(parent)
            else:
                self._bubble_up_min(i)
        else:
            if self._arr[i].priority < self._arr[parent].priority:
                self._swap(i, parent)
                self._bubble_up_min(parent)
            else:
                self._bubble_up_max(i)

    def _bubble_up_min(self, i: int) -> None:
        gp = self._grandparent(i)
        while gp is not None and self._arr[i].priority < self._arr[gp].priority:
            self._swap(i, gp)
            i = gp
            gp = self._grandparent(i)

    def _bubble_up_max(self, i: int) -> None:
        gp = self._grandparent(i)
        while gp is not None and self._arr[i].priority > self._arr[gp].priority:
            self._swap(i, gp)
            i = gp
            gp = self._grandparent(i)

    
    def peek_min(self) -> _Node:
        if not self._arr:
            raise EmptyQueueError("priority queue is empty")
        return self._arr[0]

    def peek_max(self) -> _Node:
        if not self._arr:
            raise EmptyQueueError("priority queue is empty")
        if len(self._arr) == 1:
            return self._arr[0]
        children = self._children(0)
        best = children[0]
        if len(children) == 2 and self._arr[children[1]].priority > self._arr[best].priority:
            best = children[1]
        return self._arr[best]

    def _index_of_max(self) -> int:
        if len(self._arr) == 1:
            return 0
        children = self._children(0)
        best = children[0]
        if len(children) == 2 and self._arr[children[1]].priority > self._arr[best].priority:
            best = children[1]
        return best

    #  removal
    def pop_min(self) -> _Node:
        if not self._arr:
            raise EmptyQueueError("priority queue is empty")
        return self._remove_at(0)

    def pop_max(self) -> _Node:
        if not self._arr:
            raise EmptyQueueError("priority queue is empty")
        return self._remove_at(self._index_of_max())

    def remove_by_id(self, item_id: str) -> _Node:
        idx = self._index_of.get(item_id)
        if idx is None:
            raise ItemNotFoundError(f"no item with id {item_id!r}")
        return self._remove_at(idx)

    def get_by_id(self, item_id: str) -> _Node:
        idx = self._index_of.get(item_id)
        if idx is None:
            raise ItemNotFoundError(f"no item with id {item_id!r}")
        return self._arr[idx]

    def _remove_at(self, i: int) -> _Node:
        removed = self._arr[i]
        last = len(self._arr) - 1
        del self._index_of[removed.id]
        if i == last:
            self._arr.pop()
            return removed
        self._arr[i] = self._arr[last]
        self._index_of[self._arr[i].id] = i
        self._arr.pop()
        if i < len(self._arr):
            self._trickle_down(i)
            self._bubble_up(i)
        return removed

    def _trickle_down(self, i: int) -> None:
        if self._is_min_level(i):
            self._trickle_down_min(i)
        else:
            self._trickle_down_max(i)

    def _trickle_down_min(self, i: int) -> None:
        while True:
            candidates = self._children(i) + self._grandchildren(i)
            if not candidates:
                return
            m = min(candidates, key=lambda idx: self._arr[idx].priority)
            if m in self._grandchildren(i):
                if self._arr[m].priority < self._arr[i].priority:
                    self._swap(i, m)
                    parent_of_m = self._parent(m)
                    if parent_of_m is not None and self._arr[m].priority > self._arr[parent_of_m].priority:
                        self._swap(m, parent_of_m)
                    i = m
                    continue
                return
            else:  # m is a child
                if self._arr[m].priority < self._arr[i].priority:
                    self._swap(i, m)
                return

    def _trickle_down_max(self, i: int) -> None:
        while True:
            candidates = self._children(i) + self._grandchildren(i)
            if not candidates:
                return
            m = max(candidates, key=lambda idx: self._arr[idx].priority)
            if m in self._grandchildren(i):
                if self._arr[m].priority > self._arr[i].priority:
                    self._swap(i, m)
                    parent_of_m = self._parent(m)
                    if parent_of_m is not None and self._arr[m].priority < self._arr[parent_of_m].priority:
                        self._swap(m, parent_of_m)
                    i = m
                    continue
                return
            else:  # m is a child
                if self._arr[m].priority > self._arr[i].priority:
                    self._swap(i, m)
                return

    def all_nodes(self) -> list[_Node]:
        return list(self._arr)


class PersistentPriorityQueue:
   

    def __init__(self, storage: Optional[StorageBackend] = None):
        self._storage = storage or FileStorage("data/priority_queue.json")
        self._heap = _MinMaxHeap()
        self._seq_counter = itertools.count()
        self._load()

    # persistence 
    def _load(self) -> None:
        items = self._storage.load()
        max_seq = -1
        for record in items:
            node = _Node(
                id=record["id"],
                priority=record["priority"],
                value=record["value"],
                seq=record["seq"],
            )
            self._heap.push(node)
            max_seq = max(max_seq, record["seq"])
        self._seq_counter = itertools.count(max_seq + 1)

    def _persist(self) -> None:
        self._storage.save([n.to_dict() for n in self._heap.all_nodes()])

    # public API 
    def insert(self, value: Any, priority: float, item_id: Optional[str] = None) -> str:
        """Insert `value` with the given `priority`. Returns the item's id."""
        item_id = item_id or uuid.uuid4().hex
        if item_id in self._heap._index_of:
            raise QueueError(f"an item with id {item_id!r} already exists")
        node = _Node(id=item_id, priority=priority, value=value, seq=next(self._seq_counter))
        self._heap.push(node)
        self._persist()
        return item_id

    def extract_min(self) -> dict:
        """Remove and return the item with the lowest priority."""
        node = self._heap.pop_min()
        self._persist()
        return node.to_dict()

    def extract_max(self) -> dict:
        """Remove and return the item with the highest priority."""
        node = self._heap.pop_max()
        self._persist()
        return node.to_dict()

    def peek(self, mode: str = "min") -> dict:
        """Return (without removing) the current min or max item."""
        if mode == "min":
            return self._heap.peek_min().to_dict()
        if mode == "max":
            return self._heap.peek_max().to_dict()
        raise ValueError("mode must be 'min' or 'max'")

    def peek_min(self) -> dict:
        return self._heap.peek_min().to_dict()

    def peek_max(self) -> dict:
        return self._heap.peek_max().to_dict()

    def update(
        self,
        item_id: str,
        priority: Any = _MISSING,
        value: Any = _MISSING,
    ) -> dict:
        """
        Update the priority and/or value of an existing item, re-heapifying
        as needed. Raises ItemNotFoundError if item_id isn't present.
        """
        existing = self._heap.get_by_id(item_id)  # raises if missing
        new_priority = existing.priority if priority is _MISSING else priority
        new_value = existing.value if value is _MISSING else value

        if priority is _MISSING:
            # Priority unchanged: no need to move the node, just mutate value.
            existing.value = new_value
        else:
            removed = self._heap.remove_by_id(item_id)
            updated = _Node(id=removed.id, priority=new_priority, value=new_value, seq=removed.seq)
            self._heap.push(updated)

        self._persist()
        return self._heap.get_by_id(item_id).to_dict()

    def delete(self, item_id: str) -> dict:
        """Remove and return the item with the given id."""
        node = self._heap.remove_by_id(item_id)
        self._persist()
        return node.to_dict()

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def __len__(self) -> int:
        return len(self._heap)

    def items(self) -> list[dict]:
        """Return a snapshot of all items currently in the queue (any order)."""
        return [n.to_dict() for n in self._heap.all_nodes()]
