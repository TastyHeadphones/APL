"""Synthetic placement and eligibility checks. Run with Python 3.8+.

Model a flat byte space with one permission set per aligned granule.
Linker edges are supplied explicitly. No disassembly or hardware access.
"""
from collections import deque
import unittest


def granules(start, size, unit):
    """Return the protection units touched by a half-open byte interval."""
    if start < 0 or size < 0 or unit <= 0:
        raise ValueError("invalid interval or granule")
    if size == 0:
        return range(0)
    return range(start // unit, (start + size - 1) // unit + 1)


def permissions(sections, unit):
    """Each section requires exactly the given permissions in this phase."""
    owners = {}
    for name, start, size, mode in sections:
        for page in granules(start, size, unit):
            if page in owners and owners[page][1] != mode:
                raise ValueError((owners[page][0], name, page))
            owners[page] = name, mode
    return {page: mode for page, (_, mode) in owners.items()}


def residency_failure(entry, bounds, instructions, edges):
    """Return the shortest failing path, or None for a closed resident graph.

    A missing edge list is unknown. An empty list certifies a leaf.
    """
    lower, upper = bounds
    if lower < 0 or lower > upper:
        raise ValueError("invalid region")
    work = deque([(entry,)])
    visited = set()
    while work:
        path = work.popleft()
        name = path[-1]
        if name in visited:
            continue
        visited.add(name)
        if name not in instructions or name not in edges:
            return path, "unknown"
        address, size = instructions[name]
        if size <= 0 or address < lower or address + size > upper:
            return path, "outside"
        for target in edges[name]:
            work.append(path + (target,))
    return None


def eligible(physical, *filters):
    """All integer masks use the same generation and logical IDs."""
    if physical < 0:
        raise ValueError("invalid physical mask")
    result = physical
    for mask in filters:
        if mask is not None:
            if mask < 0 or mask & ~physical:
                raise ValueError("invalid unit ID")
            result &= mask
    return result


class DeploymentTests(unittest.TestCase):
    def test_footprint_against_each_byte(self):
        for start in range(33):
            for size in range(33):
                for unit in range(1, 9):
                    expected = {i // unit for i in range(start, start + size)}
                    self.assertEqual(set(granules(start, size, unit)), expected)

    def test_disjoint_bytes_one_permission_domain(self):
        code = ("handler", 0, 3072, "rx")
        table = ("samples", 3072, 1024, "rw")
        with self.assertRaises(ValueError) as failure:
            permissions([code, table], 4096)
        self.assertEqual(failure.exception.args[0], ("handler", "samples", 0))
        moved = ("samples", 4096, 1024, "rw")
        self.assertEqual(permissions([code, moved], 4096), {0: "rx", 1: "rw"})
        self.assertEqual(permissions([code, table], 1024)[3], "rw")

    def test_linker_helper_escapes_region(self):
        code = {"entry": (0, 80), "stub": (80, 8), "helper": (0x08000000, 32)}
        graph = {"entry": ["stub"], "stub": ["helper"], "helper": []}
        self.assertEqual(residency_failure("entry", (0, 16384), code, graph),
                         (("entry", "stub", "helper"), "outside"))

    def test_last_byte_and_cycle(self):
        code = {"entry": (0, 4), "callee": (4092, 4)}
        graph = {"entry": ["callee"], "callee": ["entry"]}
        self.assertIsNone(residency_failure("entry", (0, 4096), code, graph))
        code["callee"] = (4092, 5)
        self.assertEqual(residency_failure("entry", (0, 4096), code, graph),
                         (("entry", "callee"), "outside"))

    def test_unresolved_target_cannot_certify_residency(self):
        code = {"handler": (0, 8)}
        self.assertEqual(residency_failure("handler", (0, 4096), code, {}),
                         (("handler",), "unknown"))

    def test_intersect_before_transfer(self):
        allowed = eligible(0xFF, 0xFD, 0x7F, 0x3C, 0x1C, 0x1A)
        self.assertEqual(allowed, 0x18)
        self.assertNotEqual(allowed, 0x1A)
        for receiver in range(256):
            child = eligible(0xFF, allowed, receiver)
            self.assertEqual(child & ~allowed, 0)
            self.assertEqual(child & ~receiver, 0)
            self.assertEqual(child, allowed & receiver)

    def test_empty_mask_and_missing_filter(self):
        self.assertEqual(eligible(0xF, None), 0xF)
        self.assertEqual(eligible(0xF, 0), 0)
        with self.assertRaises(ValueError):
            eligible(0xF, 0x10)


if __name__ == "__main__":
    unittest.main()
