"""Reference AL layout checks for padded 2D and 3D Morton views. Python 3.8+."""
from dataclasses import dataclass
from itertools import product
import unittest

if __package__:
    from .domain_dispatch import linear, morton_key
else:
    from domain_dispatch import linear, morton_key


def inside(point, shape):
    return len(point) == len(shape) and all(0 <= i < n for i, n in zip(point, shape))


@dataclass(frozen=True)
class Surface:
    """One power-of-two square or cube with logical padding and X in bit 0."""
    shape: tuple
    size: int = 4

    @property
    def bits(self):
        return (max(1, max(self.shape)) - 1).bit_length()

    def address(self, coord):
        if not inside(coord, self.shape):
            raise IndexError(coord)
        return self.size * morton_key(coord)

    def unmap(self, offset):
        key, interior = divmod(offset, self.size)
        rank = len(self.shape)
        if interior or not 0 <= key < 1 << (rank * self.bits):
            return None
        coord = tuple(sum(((key >> (rank * bit + axis)) & 1) << bit
                          for bit in range(self.bits)) for axis in range(rank))
        return coord if inside(coord, self.shape) else None


@dataclass(frozen=True)
class Crop:
    """An axis-aligned crop with nonzero steps, relative to its immediate parent."""
    parent: object
    shape: tuple
    origin: tuple
    step: tuple

    def __post_init__(self):
        if (len({len(self.parent.shape), len(self.step), len(self.origin),
                 len(self.shape)}) != 1 or 0 in self.step or min(self.shape) < 0):
            raise ValueError("invalid shape or step")
        for start, n, s, limit in zip(self.origin, self.shape, self.step, self.parent.shape):
            if n == 0:
                if not 0 <= start <= limit:
                    raise IndexError(start)
            elif not (0 <= start < limit and 0 <= start + (n - 1) * s < limit):
                raise IndexError(start)

    def address(self, coord):
        if not inside(coord, self.shape):
            raise IndexError(coord)
        return self.parent.address(tuple(o + s * i for o, s, i
                                         in zip(self.origin, self.step, coord)))

    def unmap(self, offset):
        parent = self.parent.unmap(offset)
        if parent is None:
            return None
        coord = []
        for i, o, s in zip(parent, self.origin, self.step):
            value, remainder = divmod(i - o, s)
            if remainder:
                return None
            coord.append(value)
        return tuple(coord) if inside(coord, self.shape) else None


def disjoint(offsets, width):
    starts = sorted(offsets)
    return all(a + width <= b for a, b in zip(starts, starts[1:]))


class LayoutCases(unittest.TestCase):
    def check_round_trip(self, view, physical_bytes):
        expected = {}
        for point in linear(view.shape):
            offset = view.address(point)
            self.assertTrue(0 <= offset < physical_bytes)
            self.assertNotIn(offset, expected)
            expected[offset] = point
            self.assertEqual(view.unmap(offset), point)
        for offset in range(-1, physical_bytes + 1):
            self.assertEqual(view.unmap(offset), expected.get(offset))

    def test_padding_and_element_starts(self):
        image = Surface((3, 3))
        self.assertEqual([image.address(p) // 4 for p in linear(image.shape)],
                         [0, 1, 4, 2, 3, 6, 8, 9, 12])
        self.assertEqual(image.unmap(48), (2, 2))
        for offset in (-4, 20, 49, 64):
            self.assertIsNone(image.unmap(offset))
        with self.assertRaises(IndexError):
            image.address((3, 0))

    def test_round_trip(self):
        for rank, limit in [(2, 8), (3, 4)]:
            for shape in product(range(limit + 1), repeat=rank):
                image = Surface(shape)
                self.check_round_trip(image, image.size << (image.bits * rank))

    def test_preserve_parent_mapping(self):
        image = Surface((4, 4))
        row = Crop(image, (3, 1), (1, 0), (1, 1))
        self.assertEqual([row.address((i, 0)) for i in range(3)], [4, 16, 20])
        self.assertIsNone(row.unmap(0))
        self.assertEqual(row.unmap(16), (1, 0))
        self.check_round_trip(row, 64)
        with self.assertRaises(IndexError):
            Crop(image, (3, 1), (1, 0), (2, 1))

    def test_step_and_nested_crop(self):
        volume = Surface((7, 5, 4))
        parent = Crop(volume, (3, 3, 2), (1, 0, 1), (2, 2, 1))
        child = Crop(parent, (2, 2, 2), (1, 2, 0), (1, -2, 1))
        self.assertEqual(child.address((1, 1, 1)), volume.address((5, 0, 2)))
        self.assertIsNone(child.unmap(volume.address((4, 0, 2))))
        self.assertIsNone(child.unmap(volume.address((3, 2, 1))))
        self.check_round_trip(child, 4 * 8**3)
        empty = Crop(parent, (0, 3, 2), (3, 0, 0), (1, 1, 1))
        self.check_round_trip(empty, 4 * 8**3)

        # Both invalid endpoints still map to real texels in the backing volume.
        inner = Crop(volume, (3, 3, 2), (1, 0, 1), (1, 1, 1))
        with self.assertRaises(IndexError):
            Crop(inner, (2, 1, 1), (2, 0, 0), (1, 1, 1))
        with self.assertRaises(IndexError):
            Crop(inner, (2, 1, 1), (0, 0, 0), (-1, 1, 1))
        with self.assertRaises(ValueError):
            Crop(inner, (2, 1, 1), (0, 0, 0), (0, 1, 1))

    def test_distinct_origins_and_footprints(self):
        self.assertFalse(disjoint([4 * (x + y) for x, y in linear((2, 2))], 4))
        self.assertFalse(disjoint([0, 2], 4))
        self.assertTrue(disjoint([4, 16, 20], 4))

    def test_match_order(self):
        image = Surface((3, 3))
        hits = [(2, 0), (0, 1)]
        self.assertEqual(min(hits, key=image.address), (0, 1))
        self.assertEqual(min(hits, key=lambda p: (p[1], p[0])), (2, 0))


if __name__ == "__main__":
    unittest.main()
