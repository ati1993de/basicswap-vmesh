"""Regression cases for CI readiness; never start wallets or coin daemons."""

import tempfile
import unittest
from pathlib import Path

from tests.basicswap.selenium.wait_for_fixture import (
    PORTS,
    READY_MARKER,
    fixture_ready,
    wait_for_fixture,
)


class TestFixtureReadiness(unittest.TestCase):
    def run_wait(self, *, ready_at, node_times, stop_at=None, timeout=20):
        now = [0]
        probes = []

        def clock():
            return now[0]

        def sleep(seconds):
            now[0] += seconds

        def alive(pid):
            return stop_at is None or now[0] < stop_at

        def probe(port, request_timeout):
            self.assertGreater(request_timeout, 0)
            self.assertLessEqual(request_timeout, 2)
            probes.append((now[0], port))
            return now[0] >= node_times[port]

        wait_for_fixture(
            123,
            "fixture.log",
            timeout,
            clock=clock,
            sleep=sleep,
            alive=alive,
            ready=lambda _: now[0] >= ready_at,
            probe=probe,
        )
        return now[0], probes

    def test_first_node_is_not_readiness(self):
        # Original CI would enter Selenium at time zero when node 12701 is
        # reachable, even while the other nodes and setup are still pending.
        elapsed, probes = self.run_wait(
            ready_at=5, node_times={PORTS[0]: 0, PORTS[1]: 9, PORTS[2]: 11}
        )
        self.assertEqual(elapsed, 11)
        self.assertTrue(all(t >= 5 for t, _ in probes))
        self.assertEqual([port for t, port in probes if t == elapsed], list(PORTS))

    def test_setup_completion_is_required(self):
        elapsed, _ = self.run_wait(ready_at=7, node_times=dict.fromkeys(PORTS, 0))
        self.assertEqual(elapsed, 7)

    def test_fixture_exit_fails(self):
        with self.assertRaisesRegex(RuntimeError, "exited"):
            self.run_wait(ready_at=8, node_times=dict.fromkeys(PORTS, 0), stop_at=3)

    def test_unavailable_node_times_out(self):
        with self.assertRaisesRegex(RuntimeError, "Timed out"):
            self.run_wait(
                ready_at=1,
                node_times={PORTS[0]: 0, PORTS[1]: 100, PORTS[2]: 0},
                timeout=4,
            )

    def test_real_log_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "fixture.log"
            self.assertFalse(fixture_ready(log))
            log.write_bytes(b"Starting HTTP server 12701\n")
            self.assertFalse(fixture_ready(log))
            with log.open("ab") as stream:
                stream.write(b"\nINFO:root:" + READY_MARKER + b"\n")
            self.assertTrue(fixture_ready(log))


if __name__ == "__main__":
    unittest.main()
