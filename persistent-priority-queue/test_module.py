
import os
import random
import tempfile
import unittest

from module import PersistentPriorityQueue, EmptyQueueError, ItemNotFoundError
from storage import FileStorage


class TestPersistentPriorityQueue(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp_dir, "queue.json")
        self.pq = PersistentPriorityQueue(storage=FileStorage(self.path))

    def _new_queue_same_file(self):
        """Simulate a process restart: fresh queue object, same backing file."""
        return PersistentPriorityQueue(storage=FileStorage(self.path))

    
    def test_empty_queue(self):
        self.assertTrue(self.pq.is_empty())
        with self.assertRaises(EmptyQueueError):
            self.pq.extract_min()
        with self.assertRaises(EmptyQueueError):
            self.pq.extract_max()
        with self.assertRaises(EmptyQueueError):
            self.pq.peek()

    def test_insert_and_len(self):
        self.pq.insert("a", 5)
        self.pq.insert("b", 1)
        self.pq.insert("c", 9)
        self.assertEqual(len(self.pq), 3)
        self.assertFalse(self.pq.is_empty())

    def test_peek_min_max(self):
        self.pq.insert("mid", 5)
        self.pq.insert("low", 1)
        self.pq.insert("high", 9)
        self.assertEqual(self.pq.peek_min()["value"], "low")
        self.assertEqual(self.pq.peek_max()["value"], "high")
        # peek should not remove
        self.assertEqual(len(self.pq), 3)

    def test_extract_min_order(self):
        priorities = [5, 1, 9, 3, 7, 2, 8, 0, 6, 4]
        for p in priorities:
            self.pq.insert(f"v{p}", p)
        extracted = [self.pq.extract_min()["priority"] for _ in priorities]
        self.assertEqual(extracted, sorted(priorities))
        self.assertTrue(self.pq.is_empty())

    def test_extract_max_order(self):
        priorities = [5, 1, 9, 3, 7, 2, 8, 0, 6, 4]
        for p in priorities:
            self.pq.insert(f"v{p}", p)
        extracted = [self.pq.extract_max()["priority"] for _ in priorities]
        self.assertEqual(extracted, sorted(priorities, reverse=True))
        self.assertTrue(self.pq.is_empty())

    def test_interleaved_extract_min_max(self):
        priorities = list(range(20))
        random.shuffle(priorities)
        for p in priorities:
            self.pq.insert(f"v{p}", p)

        seen = []
        take_min = True
        while not self.pq.is_empty():
            if take_min:
                seen.append(self.pq.extract_min()["priority"])
            else:
                seen.append(self.pq.extract_max()["priority"])
            take_min = not take_min

        self.assertEqual(sorted(seen), sorted(priorities))

    def test_update_priority_reorders(self):
        low_id = self.pq.insert("low", 1)
        self.pq.insert("mid", 5)
        self.pq.insert("high", 9)

        self.pq.update(low_id, priority=100)  # now the highest
        self.assertEqual(self.pq.peek_max()["id"], low_id)

    def test_update_value_only(self):
        item_id = self.pq.insert({"x": 1}, 5)
        self.pq.update(item_id, value={"x": 2})
        node = self.pq._heap.get_by_id(item_id)
        self.assertEqual(node.value, {"x": 2})
        self.assertEqual(node.priority, 5)

    def test_update_missing_raises(self):
        with self.assertRaises(ItemNotFoundError):
            self.pq.update("does-not-exist", priority=1)

    def test_delete(self):
        a = self.pq.insert("a", 1)
        self.pq.insert("b", 2)
        removed = self.pq.delete(a)
        self.assertEqual(removed["id"], a)
        self.assertEqual(len(self.pq), 1)
        with self.assertRaises(ItemNotFoundError):
            self.pq.delete(a)

    def test_duplicate_priorities(self):
        for i in range(5):
            self.pq.insert(f"v{i}", 3)
        mins = [self.pq.extract_min()["priority"] for _ in range(5)]
        self.assertEqual(mins, [3] * 5)

    def test_custom_id_and_conflict(self):
        self.pq.insert("first", 1, item_id="custom-id")
        with self.assertRaises(Exception):
            self.pq.insert("second", 2, item_id="custom-id")

    
    def test_persists_across_restart(self):
        self.pq.insert("a", 3)
        self.pq.insert("b", 1)
        self.pq.insert("c", 2)

        reloaded = self._new_queue_same_file()
        self.assertEqual(len(reloaded), 3)
        self.assertEqual(reloaded.extract_min()["value"], "b")
        self.assertEqual(reloaded.extract_min()["value"], "c")
        self.assertEqual(reloaded.extract_min()["value"], "a")

    def test_persists_after_delete_and_update(self):
        a = self.pq.insert("a", 1)
        b = self.pq.insert("b", 2)
        self.pq.update(b, priority=50)
        self.pq.delete(a)

        reloaded = self._new_queue_same_file()
        self.assertEqual(len(reloaded), 1)
        self.assertEqual(reloaded.peek_min()["id"], b)
        self.assertEqual(reloaded.peek_min()["priority"], 50)

    def test_large_random_stress(self):
        n = 300
        items = [(f"v{i}", random.uniform(-1000, 1000)) for i in range(n)]
        ids = [self.pq.insert(v, p) for v, p in items]

        # randomly update ~1/3 of them
        for item_id in random.sample(ids, n // 3):
            self.pq.update(item_id, priority=random.uniform(-1000, 1000))

        
        to_delete = random.sample(ids, n // 5)
        for item_id in to_delete:
            self.pq.delete(item_id)

        remaining_count = n - len(to_delete)
        self.assertEqual(len(self.pq), remaining_count)

        extracted = []
        while not self.pq.is_empty():
            extracted.append(self.pq.extract_min()["priority"])
        self.assertEqual(extracted, sorted(extracted))
        self.assertEqual(len(extracted), remaining_count)


if __name__ == "__main__":
    unittest.main()
