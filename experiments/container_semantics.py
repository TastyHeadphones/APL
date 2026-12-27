"""Small executable cases for slice authority, growth and traversal. Python 3.8+."""
from dataclasses import dataclass
import unittest

if __package__:
    from .array_access import Cursor, access
    from .array_lifetimes import strides
else:
    from array_access import Cursor, access
    from array_lifetimes import strides


@dataclass(frozen=True)
class View:
    """An ordinary contiguous loan in one live allocation, in element units."""
    start: int
    count: int
    writable: bool = False

    def cursor(self):
        return Cursor(self.start, self.start + self.count, self.start)

    def try_array(self, extent, size=4, alignment=4, base=0, mutable=False):
        if mutable and not self.writable:
            raise PermissionError("missing exclusive loan")
        required, _ = strides((extent,), size, alignment)
        if (self.count != extent or self.count * size < required
                or (base + self.start * size) % alignment):
            return None
        # The new outer cursor is in rows. Return its allocation-relative bytes.
        return (base + self.start * size, required, (0, 1))

    def copy_array(self, data, extent):
        if extent != self.count:
            raise ValueError("wrong shape")
        return tuple(self.cursor().offset(i).load(data) for i in range(extent))


def try_view(cursor, n=None, initialized_end=None, exclusive=False, mutable=False):
    """Model a read-capable source with initialization tracked from slot zero."""
    if mutable and not exclusive:
        raise PermissionError("missing exclusive loan")
    available = cursor.end - cursor.pos
    count = available if n is None else n
    if not 0 <= count <= available:
        return None
    if count and initialized_end is not None and cursor.pos + count > initialized_end:
        raise ValueError("uninitialized payload")
    return View(cursor.pos, count, mutable)


def interval(n, lo, hi, closed=False):
    if not 0 <= lo <= hi or (hi >= n if closed else hi > n):
        raise IndexError((lo, hi))
    return View(lo, hi - lo + int(closed))


def required_capacity(count, n, additional, stride, bits):
    """Minimum requested capacity, independently of any growth factor."""
    usize_max = (1 << bits) - 1
    if not (0 <= count <= usize_max and 0 <= n <= usize_max and stride > 0):
        raise ValueError("invalid input")
    if additional and n > usize_max - count:
        raise OverflowError("count")
    required = count + n if additional else max(count, n)
    if required > usize_max // stride:
        raise OverflowError("allocation")
    if required > (usize_max >> 1) // stride:
        raise OverflowError("pointer span")
    return required


def swap_remove(slots, i, transfers):
    if not 0 <= i < len(slots):
        raise IndexError(i)
    last = len(slots) - 1
    result = slots[i]
    if i != last:
        transfers.append((last, i))
        slots[i] = slots[last]
    slots.pop()
    return result


class Traversal:
    """Track a single mutable iterator and the last use of each delivered loan."""

    def __init__(self, count, width=1):
        self.count, self.width = count, width
        self.index = 0
        self.active = True
        self.outputs = set()

    def advance(self):
        if self.width > 1 and self.outputs:
            raise PermissionError("window borrows the iterator")
        if self.index + self.width > self.count:
            self.active = False
            return None
        view = View(self.index, self.width, True)
        self.index += 1
        self.outputs.add(view)
        return view

    def check_change(self):
        if self.active or self.outputs:
            raise PermissionError("live traversal or delivered item")


class SliceCases(unittest.TestCase):
    def test_round_trip_only_narrows(self):
        for length in range(10):
            for pos in range(length + 1):
                p = Cursor(0, length, pos)
                self.assertEqual(try_view(p).count, length - pos)
                for n in range(length - pos + 1):
                    q = try_view(p, n).cursor()
                    self.assertEqual(q.bounds(4), (0, n * 4))
                    for i in range(n):
                        self.assertEqual(q.offset(i).load(range(length)), pos + i)
                    with self.assertRaises(IndexError):
                        q.offset(-1)
                    with self.assertRaises(IndexError):
                        q.offset(n).load(range(length))
                self.assertIsNone(try_view(p, length - pos + 1))

    def test_manual_example_and_subview(self):
        p = Cursor(0, 256, 64)
        self.assertEqual(try_view(p, 32).try_array(32), (256, 128, (0, 1)))
        parent = interval(256, 32, 128)
        child = try_view(parent.cursor().offset(16), 16)
        self.assertEqual(child, View(48, 16))
        self.assertIsNone(try_view(child.cursor(), 17))
        self.assertEqual(try_view(child.cursor()), child)
        self.assertNotEqual(try_view(p).cursor().bounds(), p.bounds())

    def test_closed_and_empty(self):
        self.assertEqual(interval(256, 0, 255, True).count, 256)
        self.assertEqual(interval(256, 256, 256), View(256, 0))
        for args in [(0, 0, 0, True), (4, 3, 1), (4, -1, 2), (4, 0, 5)]:
            with self.assertRaises(IndexError):
                interval(*args)

    def test_same_location_distinct_end(self):
        p = access(8, lambda: 5).offset(1)
        q = Cursor(0, 8, 6)
        self.assertEqual(p.pos, q.pos)
        self.assertEqual((p.bounds(), q.bounds()), ((-1, 0), (-6, 2)))
        self.assertEqual(try_view(p, 0), View(6, 0))
        self.assertIsNone(try_view(p, 1))
        self.assertEqual(try_view(q).count, 2)

    def test_full_object_storage(self):
        end = try_view(Cursor(0, 4, 4))
        self.assertIsNone(end.try_array(0))
        self.assertEqual(end.copy_array(range(4), 0), ())
        size, _ = strides((0,))
        self.assertEqual(View(0, 16).try_array(16, size), (0, 64, (0, 1)))
        self.assertIsNone(View(0, 16).try_array(15))
        self.assertIsNone(View(0, 16).try_array(16, base=2))

    def test_capability_is_not_a_length_check(self):
        p = Cursor(0, 8, 0)
        self.assertEqual(try_view(p, 3, initialized_end=3).count, 3)
        with self.assertRaises(ValueError):
            try_view(p, initialized_end=3)
        with self.assertRaises(PermissionError):
            try_view(p, 9, mutable=True)
        s = try_view(p, exclusive=True)
        with self.assertRaises(PermissionError):
            s.try_array(8, mutable=True)
        writable = try_view(p, exclusive=True, mutable=True)
        self.assertEqual(writable.try_array(8, mutable=True), (0, 32, (0, 1)))
        self.assertFalse(try_view(writable.cursor()).writable)


class ContainerCases(unittest.TestCase):
    def test_growth(self):
        self.assertEqual(required_capacity(3, 8, False, 4, 32), 8)
        self.assertEqual(required_capacity(3, 8, True, 4, 32), 11)
        self.assertEqual(required_capacity(3, 1, False, 4, 32), 3)
        self.assertEqual(required_capacity(0, 2**29 - 1, False, 4, 32), 2**29 - 1)
        for count, n, error in [(3, 2**32 - 1, "count"), (0, 2**30, "allocation"),
                                (0, 2**29, "pointer span")]:
            with self.assertRaisesRegex(OverflowError, error):
                required_capacity(count, n, True, 4, 32)

    def test_swap_remove_transfers(self):
        for n in range(33):
            original = [object() for _ in range(n)]
            for i in range(-1, n + 1):
                slots, transfers = original[:], []
                if not 0 <= i < n:
                    with self.assertRaises(IndexError):
                        swap_remove(slots, i, transfers)
                    self.assertEqual(slots, original)
                    self.assertFalse(transfers)
                    continue
                old = swap_remove(slots, i, transfers)
                self.assertIs(old, original[i])
                self.assertCountEqual(slots + [old], original)
                self.assertEqual(len(slots), n - 1)
                self.assertEqual(transfers, [] if i == n - 1 else [(n - 1, i)])
                expected = original[:-1]
                if i < n - 1:
                    expected[i] = original[-1]
                self.assertEqual(slots, expected)

    def test_disjoint_items_survive_exhaustion(self):
        it = Traversal(2)
        with self.assertRaises(PermissionError):
            it.check_change()
        a, b = it.advance(), it.advance()
        self.assertEqual(a.cursor().end, b.cursor().begin)
        self.assertIsNone(it.advance())
        self.assertIsNone(it.advance())
        it.outputs.remove(b)
        with self.assertRaises(PermissionError):
            it.check_change()
        it.outputs.remove(a)
        it.check_change()

    def test_overlapping_windows(self):
        it = Traversal(4, width=3)
        first = it.advance()
        with self.assertRaises(PermissionError):
            it.advance()
        it.outputs.remove(first)
        second = it.advance()
        self.assertEqual((first.start, second.start), (0, 1))
        self.assertLess(second.start, first.cursor().end)


if __name__ == "__main__":
    unittest.main()
