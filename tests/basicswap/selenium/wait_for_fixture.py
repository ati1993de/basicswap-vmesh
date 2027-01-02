#!/usr/bin/env python3
"""Wait for the local persistent regtest fixture, not just its first HTTP node."""

import argparse
import os
from pathlib import Path
import time
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler

READY_MARKER = b"Looping indefinitely, ctrl+c to exit."
PORTS = (12701, 12702, 12703)
OPENER = build_opener(ProxyHandler({}))


def fixture_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def fixture_ready(log_path):
    try:
        with Path(log_path).open("rb") as stream:
            # The marker is logged on every fixture loop, after all nodes,
            # wallet setup, initial blocks and update threads have started.
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - 65536))
            return READY_MARKER in stream.read(65536)
    except FileNotFoundError:
        return False


def probe_node(port, timeout):
    try:
        with OPENER.open(
            f"http://127.0.0.1:{port}/json/coins", timeout=timeout
        ) as response:
            return response.status == 200
    except (OSError, URLError):
        return False


def wait_for_fixture(
    pid,
    log_path,
    timeout,
    *,
    clock=time.monotonic,
    sleep=time.sleep,
    alive=fixture_alive,
    ready=fixture_ready,
    probe=probe_node,
):
    if pid <= 0 or not 1 <= timeout <= 600:
        raise ValueError("Invalid fixture PID or timeout")
    deadline = clock() + timeout
    while clock() < deadline:
        if not alive(pid):
            raise RuntimeError("Persistent regtest fixture exited before readiness")
        if ready(log_path):
            all_ready = True
            for port in PORTS:
                remaining = deadline - clock()
                if remaining <= 0 or not probe(port, min(2, remaining)):
                    all_ready = False
                    break
            if all_ready and alive(pid) and clock() < deadline:
                return
        remaining = deadline - clock()
        if remaining > 0:
            sleep(min(1, remaining))
    raise RuntimeError("Timed out waiting for all persistent regtest nodes and setup")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pid", type=int)
    parser.add_argument("log_path")
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    wait_for_fixture(args.pid, args.log_path, args.timeout)
    print("Persistent regtest fixture ready: all three HTTP nodes and setup complete.")


if __name__ == "__main__":
    main()
