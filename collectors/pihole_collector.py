#!/usr/bin/env python3
"""
Pi-hole Log Collector for SIEM

Supports Pi-hole v6 (new API at /api) and v5 (legacy /admin/api.php).

Usage:
    python pihole_collector.py --pihole-url http://192.168.1.x --password YOUR_PASSWORD

Requirements:
    pip install requests
"""

import argparse
import json
import time
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional

# Default configuration
DEFAULT_SIEM_URL = "http://localhost:8000"
DEFAULT_SIEM_API_KEY = "dev-api-key-change-me"
DEFAULT_POLL_INTERVAL = 30  # seconds


class PiholeV6Collector:
    """Collector for Pi-hole v6 (new API)."""

    def __init__(
        self,
        pihole_url: str,
        password: str,
        siem_url: str = DEFAULT_SIEM_URL,
        siem_api_key: str = DEFAULT_SIEM_API_KEY,
        device_mapping_file: Optional[str] = None,
    ):
        self.pihole_url = pihole_url.rstrip("/")
        self.password = password
        self.siem_url = siem_url.rstrip("/")
        self.siem_api_key = siem_api_key
        self.session_id: Optional[str] = None
        self.last_query_id = 0
        self.device_mapping = {}

        # Load device mapping
        self._load_device_mapping(device_mapping_file)

    def _load_device_mapping(self, mapping_file: Optional[str] = None):
        """Load device IP-to-name mapping from JSON file."""
        if mapping_file:
            mapping_path = Path(mapping_file)
        else:
            # Default: look for device_mapping.json in same directory
            mapping_path = Path(__file__).parent / "device_mapping.json"

        if mapping_path.exists():
            try:
                with open(mapping_path) as f:
                    data = json.load(f)
                    self.device_mapping = data.get("mapping", {})
                    print(f"Loaded {len(self.device_mapping)} device mappings from {mapping_path}")
            except Exception as e:
                print(f"Warning: Could not load device mapping: {e}")
        else:
            print(f"No device mapping file found at {mapping_path}")
            print("  Run: python network_discovery.py --network 192.168.86.0/24")

    def get_device_name(self, ip: str) -> Optional[str]:
        """Look up device name from IP address."""
        return self.device_mapping.get(ip)

    def authenticate(self) -> bool:
        """Authenticate with Pi-hole v6 API."""
        try:
            response = requests.post(
                f"{self.pihole_url}/api/auth",
                headers={"Content-Type": "application/json"},
                json={"password": self.password},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()

            if data.get("session", {}).get("valid"):
                self.session_id = data["session"]["sid"]
                print(f"Authenticated with Pi-hole (session valid for {data['session'].get('validity', '?')}s)")
                return True
            else:
                print(f"Authentication failed: {data}")
                return False
        except requests.RequestException as e:
            print(f"Authentication error: {e}")
            return False

    def get_queries(self, limit: int = 100) -> list:
        """Fetch DNS queries from Pi-hole v6 API."""
        if not self.session_id:
            if not self.authenticate():
                return []

        try:
            response = requests.get(
                f"{self.pihole_url}/api/queries",
                params={"length": limit},
                headers={"sid": self.session_id},
                timeout=30
            )

            # Re-authenticate if session expired
            if response.status_code == 401:
                print("Session expired, re-authenticating...")
                if self.authenticate():
                    return self.get_queries(limit)
                return []

            response.raise_for_status()
            data = response.json()
            return data.get("queries", [])
        except requests.RequestException as e:
            print(f"Error fetching from Pi-hole: {e}")
            return []

    def query_to_log(self, query: dict) -> dict:
        """Convert Pi-hole v6 query to SIEM log format."""
        # Map status to level
        status = query.get("status", "UNKNOWN")
        blocked_statuses = ["GRAVITY", "BLACKLIST", "REGEX", "EXTERNAL", "SPECIAL"]

        if any(s in status for s in blocked_statuses):
            level = "WARN"
            status_text = f"Blocked ({status})"
        elif status in ["FORWARDED", "CACHE", "CACHE_STALE"]:
            level = "INFO"
            status_text = status.replace("_", " ").title()
        else:
            level = "INFO"
            status_text = status

        domain = query.get("domain", "unknown")
        client_ip = query.get("client", {}).get("ip", "unknown")
        client_name = query.get("client", {}).get("name")
        query_type = query.get("type", "?")

        # Try to enrich with device mapping if Pi-hole doesn't have a name
        if not client_name:
            client_name = self.get_device_name(client_ip)

        # Format client string
        client_str = f"{client_name} ({client_ip})" if client_name else client_ip

        # Get timestamp
        ts = query.get("time", time.time())
        timestamp = datetime.fromtimestamp(ts).isoformat() + "Z"

        return {
            "timestamp": timestamp,
            "source": "pihole",
            "level": level,
            "message": f"DNS {query_type} query for {domain} from {client_str} - {status_text}",
            "metadata": {
                "query_id": query.get("id"),
                "query_type": query_type,
                "domain": domain,
                "client_ip": client_ip,
                "client_name": client_name,
                "status": status,
                "upstream": query.get("upstream"),
                "reply_type": query.get("reply", {}).get("type"),
                "reply_time_ms": query.get("reply", {}).get("time", 0) * 1000,
                "dnssec": query.get("dnssec"),
            }
        }

    def send_logs(self, logs: list) -> bool:
        """Send logs to SIEM API."""
        if not logs:
            return True

        try:
            response = requests.post(
                f"{self.siem_url}/api/v1/logs/batch",
                headers={
                    "Content-Type": "application/json",
                    "X-API-Key": self.siem_api_key,
                },
                json={"logs": logs},
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            print(f"Sent {result.get('inserted', len(logs))} logs to SIEM")
            return True
        except requests.RequestException as e:
            print(f"Error sending to SIEM: {e}")
            return False

    def collect_once(self) -> int:
        """Collect and send logs once. Returns number of logs sent."""
        queries = self.get_queries(limit=200)

        if not queries:
            return 0

        # Filter new queries (by ID)
        new_queries = []
        max_id = self.last_query_id

        for q in queries:
            query_id = q.get("id", 0)
            if query_id > self.last_query_id:
                new_queries.append(q)
                max_id = max(max_id, query_id)

        if new_queries:
            self.last_query_id = max_id

        if not new_queries:
            return 0

        # Convert to SIEM format
        logs = [self.query_to_log(q) for q in new_queries]

        # Send in batches of 500
        for i in range(0, len(logs), 500):
            batch = logs[i:i+500]
            self.send_logs(batch)

        return len(logs)

    def run(self, interval: int = DEFAULT_POLL_INTERVAL):
        """Run continuous collection loop."""
        print(f"Starting Pi-hole v6 collector")
        print(f"  Pi-hole URL: {self.pihole_url}")
        print(f"  SIEM URL: {self.siem_url}")
        print(f"  Poll interval: {interval}s")
        print()

        # Initial authentication
        if not self.authenticate():
            print("Initial authentication failed. Exiting.")
            return

        while True:
            try:
                count = self.collect_once()
                if count > 0:
                    print(f"Collected {count} new DNS queries")
            except KeyboardInterrupt:
                print("\nStopping collector...")
                break
            except Exception as e:
                print(f"Error during collection: {e}")

            time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Collect Pi-hole logs and send to SIEM")
    parser.add_argument(
        "--pihole-url",
        required=True,
        help="Pi-hole URL (e.g., http://192.168.1.100)"
    )
    parser.add_argument(
        "--password",
        "--api-token",
        dest="password",
        required=True,
        help="Pi-hole password or API token"
    )
    parser.add_argument(
        "--siem-url",
        default=DEFAULT_SIEM_URL,
        help=f"SIEM API URL (default: {DEFAULT_SIEM_URL})"
    )
    parser.add_argument(
        "--siem-api-key",
        default=DEFAULT_SIEM_API_KEY,
        help="SIEM API key"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_POLL_INTERVAL,
        help=f"Poll interval in seconds (default: {DEFAULT_POLL_INTERVAL})"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit (don't loop)"
    )
    parser.add_argument(
        "--device-mapping",
        help="Path to device mapping JSON file (default: collectors/device_mapping.json)"
    )

    args = parser.parse_args()

    collector = PiholeV6Collector(
        pihole_url=args.pihole_url,
        password=args.password,
        siem_url=args.siem_url,
        siem_api_key=args.siem_api_key,
        device_mapping_file=args.device_mapping,
    )

    if args.once:
        if not collector.authenticate():
            print("Authentication failed")
            return
        count = collector.collect_once()
        print(f"Collected {count} logs")
    else:
        collector.run(interval=args.interval)


if __name__ == "__main__":
    main()
