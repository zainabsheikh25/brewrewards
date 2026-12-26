"""Quick latency smoke check against the 2-second scan confirmation target."""
from __future__ import annotations

import statistics
import sys
import httpx


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    with httpx.Client(base_url=base, timeout=10.0) as client:
        login = client.post("/auth/login", json={"email": "staff@cedarsteam.cafe", "password": "Staff@1234"})
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        times = []
        for _ in range(20):
            r = client.post("/scans/lookup", json={"card_token": "BR-CEDAR-OMAR02"}, headers=headers)
            r.raise_for_status()
            times.append(r.elapsed.total_seconds() * 1000)
        p95 = sorted(times)[int(len(times) * 0.95) - 1]
        print(f"Lookup latency -> avg: {statistics.mean(times):.1f}ms | p95: {p95:.1f}ms | target: <2000ms")


if __name__ == "__main__":
    main()
