"""One synthetic scheduling domain. Run with Python 3.8+.

    python3 experiments/dispatch_admission.py why dispatch 1024
    python3 experiments/dispatch_admission.py -v

A serial state machine models atomic admission decisions. The peer count
and progress guarantee are inputs from a hypothetical scheduler. This
model has no GPU, timing information, or general deadlock detector.
"""
from dataclasses import dataclass, replace
from typing import Optional
import sys
import unittest


@dataclass(frozen=True)
class Variant:
    name: str
    local: int
    probe: int = 0
    peers: int = 2


@dataclass(frozen=True)
class Decision:
    variant: Variant
    generation: int
    available: int
    charge: int
    memory_upper_bound: int
    status: str
    reason: str

    @property
    def required_groups(self):
        return self.variant.peers

    def explain(self):
        return (
            f"{self.status} ({self.variant.name}, generation {self.generation})\n"
            f"local bytes per group = {self.variant.local} + {self.variant.probe}"
            f" before rounding, {self.charge} charged\n"
            f"memory upper bound = {self.available} // {self.charge}"
            f" = {self.memory_upper_bound}\n"
            f"required peers = {self.required_groups}\n{self.reason}"
        )


@dataclass(frozen=True)
class Domain:
    capacity: int = 65536
    granule: int = 1024
    guaranteed_peers: Optional[int] = 2
    progress: Optional[bool] = True

    def __post_init__(self):
        if self.capacity < 0 or self.granule <= 0:
            raise ValueError("invalid pool or granule")
        if self.guaranteed_peers is not None and self.guaranteed_peers < 0:
            raise ValueError("invalid peer guarantee")


class Pool:
    """Each object token denotes a unique reservation held by this pool."""

    def __init__(self, domain):
        self._domain = domain
        self._generation = 1
        self._held = {}
        self._running = {}

    def query(self, variant):
        if variant.local <= 0 or variant.probe < 0 or variant.peers <= 0:
            raise ValueError("model requires positive demand and peer count")
        d = self._domain
        live = list(self._held.values()) + list(self._running.values())
        free = d.capacity - sum(r.charge * r.required_groups for r in live)
        size = variant.local + variant.probe
        charge = ((size + d.granule - 1) // d.granule) * d.granule
        limit = free // charge
        status, reason = "eligible", "query only, no commitment"
        if limit < variant.peers:
            status = "rejected"
            reason = f"@requires_concurrent_residency({variant.peers}) exceeds local memory"
        elif d.guaranteed_peers is not None and d.guaranteed_peers < variant.peers:
            status, reason = "rejected", "insufficient guaranteed peers"
        elif d.progress is False:
            status, reason = "rejected", "required progress unavailable"
        elif d.guaranteed_peers is None or d.progress is None:
            status, reason = "unknown", "missing scheduling evidence"
        return Decision(variant, self._generation, free, charge, limit, status, reason)

    def reserve(self, variant):
        decision = self.query(variant)
        if decision.status != "eligible":
            return None
        token = object()
        self._held[token] = decision
        return token

    def commit(self, token, variant):
        decision = self._held.get(token)
        if decision is None or decision.generation != self._generation:
            raise ValueError("invalid reservation")
        if decision.variant != variant:
            raise ValueError("variant mismatch")
        completion = object()
        self._running[completion] = self._held.pop(token)
        return completion

    def abandon(self, token):
        del self._held[token]

    def complete(self, completion):
        # The caller supplies a verified last-use event.
        del self._running[completion]

    def reconfigure(self, domain):
        if self._held or self._running:
            raise ValueError("drain reservations and users first")
        self._generation += 1
        self._domain = domain


ORIGINAL = Variant("original17", 32768)
PROBE = Variant("probe18", 32768, probe=1024)


class Capture:
    """One queue and submission. Only the recorded evidence is available."""

    def __init__(self, decisions):
        self._decisions = dict(decisions)

    def explain_dispatch(self, number):
        return self._decisions.get(number)

    def why(self, number):
        decision = self.explain_dispatch(number)
        if decision is None:
            return "unknown (no recorded admission decision)"
        return decision.explain()


debug = Capture({1024: Pool(Domain()).query(PROBE)})


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.pool = Pool(Domain())

    def test_two_slots_do_not_imply_concurrent_scheduling(self):
        for peers, progress, expected in (
            (2, True, "eligible"), (1, True, "rejected"), (2, False, "rejected"),
            (None, True, "unknown"), (2, None, "unknown"),
        ):
            p = Pool(Domain(guaranteed_peers=peers, progress=progress))
            decision = p.query(ORIGINAL)
            self.assertEqual(decision.memory_upper_bound, 2)
            self.assertEqual(decision.status, expected)
            self.assertEqual(p.reserve(ORIGINAL) is not None, expected == "eligible")

    def test_probe_is_rejected_before_execution(self):
        decision = debug.explain_dispatch(1024)
        self.assertEqual(decision.status, "rejected")
        self.assertEqual(decision.charge * decision.required_groups - decision.available, 2048)
        self.assertEqual(decision.memory_upper_bound, 1)
        self.assertIn("@requires_concurrent_residency(2)", debug.why(1024))
        self.assertEqual(debug.why(1024), decision.explain())
        self.assertIsNone(self.pool.reserve(PROBE))

    def test_no_evidence(self):
        self.assertIsNone(debug.explain_dispatch(99))
        self.assertIn("unknown", debug.why(99))

    def test_round_each_group_before_adding(self):
        p = Pool(Domain(capacity=3072))
        self.assertEqual(p.query(Variant("pair", 1025)).charge, 2048)
        self.assertIsNone(p.reserve(Variant("pair", 1025)))

    def test_thresholds_against_counting_whole_granules(self):
        for capacity in range(33):
            for unit in range(1, 9):
                p = Pool(Domain(capacity, unit))
                for size in range(1, 34):
                    one_group = len(range(0, size, unit))
                    fits = 2 * one_group <= capacity // unit
                    self.assertEqual(p.query(Variant("x", size)).status == "eligible", fits)

    def test_old_query_is_not_a_reservation(self):
        first = self.pool.query(ORIGINAL)
        token = self.pool.reserve(ORIGINAL)
        self.assertEqual(first.status, "eligible")
        self.assertIsNone(self.pool.reserve(ORIGINAL))
        self.pool.abandon(token)
        self.assertEqual(self.pool.query(ORIGINAL), first)

    def test_commit_once_and_retain_until_last_use(self):
        token = self.pool.reserve(ORIGINAL)
        event = self.pool.commit(token, ORIGINAL)
        with self.assertRaises(ValueError):
            self.pool.commit(token, ORIGINAL)
        self.assertIsNone(self.pool.reserve(ORIGINAL))
        self.pool.complete(event)
        self.assertIsNotNone(self.pool.reserve(ORIGINAL))

    def test_wrong_pool_and_replacement_cannot_claim_token(self):
        token = self.pool.reserve(ORIGINAL)
        with self.assertRaises(ValueError):
            Pool(Domain()).commit(token, ORIGINAL)
        with self.assertRaises(ValueError):
            self.pool.commit(token, PROBE)
        self.pool.abandon(token)

    def test_reconfigure_needs_quiescence_and_new_token(self):
        token = self.pool.reserve(ORIGINAL)
        with self.assertRaises(ValueError):
            self.pool.reconfigure(Domain())
        event = self.pool.commit(token, ORIGINAL)
        with self.assertRaises(ValueError):
            self.pool.reconfigure(Domain())
        self.pool.complete(event)
        self.pool.reconfigure(Domain(capacity=32768))
        self.assertEqual(self.pool.query(ORIGINAL).generation, 2)
        self.assertIsNone(self.pool.reserve(ORIGINAL))
        with self.assertRaises(ValueError):
            self.pool.commit(token, ORIGINAL)

    def test_bad_counts(self):
        for change in (dict(local=0), dict(probe=-1), dict(peers=0)):
            with self.assertRaises(ValueError):
                self.pool.query(replace(ORIGINAL, **change))
        with self.assertRaises(ValueError):
            Domain(granule=0)


if __name__ == "__main__":
    if sys.argv[1:3] == ["why", "dispatch"] and len(sys.argv) == 4:
        print(debug.why(int(sys.argv[3])))
    else:
        unittest.main()
