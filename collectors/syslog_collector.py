#!/usr/bin/env python3
"""
Syslog Collector for SIEM

Receives syslog messages (UDP/TCP) and forwards them to the SIEM API.
Works with routers, firewalls, and other network devices.

Usage:
    python syslog_collector.py --port 514
    sudo python syslog_collector.py --port 514  # Port 514 requires root

Requirements:
    pip install requests
"""

import argparse
import json
import re
import socket
import socketserver
import threading
import time
import requests
from datetime import datetime
from queue import Queue, Empty
from typing import Optional

# Default configuration
DEFAULT_SIEM_URL = "http://localhost:8000"
DEFAULT_SIEM_API_KEY = "dev-api-key-change-me"
DEFAULT_PORT = 5514  # Non-privileged port (514 requires root)
BATCH_SIZE = 100
BATCH_TIMEOUT = 5  # seconds

# Syslog facility names
FACILITIES = {
    0: "kern", 1: "user", 2: "mail", 3: "daemon",
    4: "auth", 5: "syslog", 6: "lpr", 7: "news",
    8: "uucp", 9: "cron", 10: "authpriv", 11: "ftp",
    12: "ntp", 13: "security", 14: "console", 15: "solaris-cron",
    16: "local0", 17: "local1", 18: "local2", 19: "local3",
    20: "local4", 21: "local5", 22: "local6", 23: "local7"
}

# Syslog severity to log level mapping
SEVERITIES = {
    0: "CRITICAL",  # Emergency
    1: "CRITICAL",  # Alert
    2: "CRITICAL",  # Critical
    3: "ERROR",     # Error
    4: "WARN",      # Warning
    5: "INFO",      # Notice
    6: "INFO",      # Informational
    7: "DEBUG"      # Debug
}


class SyslogMessage:
    """Parse and represent a syslog message."""

    # RFC 3164 format: <PRI>TIMESTAMP HOSTNAME TAG: MESSAGE
    # RFC 5424 format: <PRI>VERSION TIMESTAMP HOSTNAME APP-NAME PROCID MSGID SD MSG

    PRIORITY_RE = re.compile(r'^<(\d{1,3})>')
    TIMESTAMP_RE = re.compile(
        r'(\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})|'  # BSD format
        r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})'    # ISO format
    )

    def __init__(self, raw: bytes, source_ip: str):
        self.raw = raw
        self.source_ip = source_ip
        self.timestamp = datetime.now()
        self.facility = "user"
        self.severity = 6  # Info
        self.level = "INFO"
        self.hostname = source_ip
        self.tag = ""
        self.message = ""

        self._parse()

    def _parse(self):
        try:
            text = self.raw.decode('utf-8', errors='replace').strip()
        except:
            text = str(self.raw)

        # Extract priority
        pri_match = self.PRIORITY_RE.match(text)
        if pri_match:
            pri = int(pri_match.group(1))
            self.facility = FACILITIES.get(pri >> 3, "unknown")
            self.severity = pri & 0x07
            self.level = SEVERITIES.get(self.severity, "INFO")
            text = text[pri_match.end():]

        # Try to extract timestamp
        ts_match = self.TIMESTAMP_RE.search(text)
        if ts_match:
            ts_str = ts_match.group(0)
            try:
                if 'T' in ts_str:
                    self.timestamp = datetime.fromisoformat(ts_str.replace('Z', '+00:00'))
                else:
                    # BSD format - add current year
                    ts_str = f"{datetime.now().year} {ts_str}"
                    self.timestamp = datetime.strptime(ts_str, "%Y %b %d %H:%M:%S")
            except:
                pass
            text = text[ts_match.end():].strip()

        # Extract hostname (next word)
        parts = text.split(None, 1)
        if len(parts) >= 1:
            # Check if it looks like a hostname/IP
            potential_host = parts[0]
            if re.match(r'^[\w\.-]+$', potential_host) and len(potential_host) < 64:
                self.hostname = potential_host
                text = parts[1] if len(parts) > 1 else ""

        # Extract tag (process name) - usually ends with : or []
        tag_match = re.match(r'^([\w\-\.]+)(?:\[(\d+)\])?:\s*', text)
        if tag_match:
            self.tag = tag_match.group(1)
            text = text[tag_match.end():]

        self.message = text.strip()

    def to_log(self, source_name: str = "syslog") -> dict:
        """Convert to SIEM log format."""
        return {
            "timestamp": self.timestamp.isoformat() + "Z",
            "source": source_name,
            "level": self.level,
            "message": self.message or self.raw.decode('utf-8', errors='replace')[:500],
            "metadata": {
                "source_ip": self.source_ip,
                "hostname": self.hostname,
                "facility": self.facility,
                "severity": self.severity,
                "tag": self.tag,
            }
        }


class SyslogCollector:
    """Collect syslog messages and send to SIEM."""

    def __init__(
        self,
        port: int = DEFAULT_PORT,
        siem_url: str = DEFAULT_SIEM_URL,
        siem_api_key: str = DEFAULT_SIEM_API_KEY,
        source_name: str = "syslog",
        use_tcp: bool = False,
    ):
        self.port = port
        self.siem_url = siem_url.rstrip("/")
        self.siem_api_key = siem_api_key
        self.source_name = source_name
        self.use_tcp = use_tcp

        self.queue = Queue()
        self.running = False
        self.stats = {"received": 0, "sent": 0, "errors": 0}

    def handle_message(self, data: bytes, address: tuple):
        """Handle incoming syslog message."""
        try:
            msg = SyslogMessage(data, address[0])
            self.queue.put(msg)
            self.stats["received"] += 1
        except Exception as e:
            print(f"Error parsing message: {e}")
            self.stats["errors"] += 1

    def send_batch(self, logs: list) -> bool:
        """Send a batch of logs to SIEM."""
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
            self.stats["sent"] += result.get("inserted", len(logs))
            return True
        except requests.RequestException as e:
            print(f"Error sending to SIEM: {e}")
            self.stats["errors"] += 1
            return False

    def batch_sender(self):
        """Background thread to batch and send logs."""
        batch = []
        last_send = time.time()

        while self.running or not self.queue.empty():
            try:
                msg = self.queue.get(timeout=1)
                batch.append(msg.to_log(self.source_name))

                # Send if batch is full or timeout reached
                if len(batch) >= BATCH_SIZE or (time.time() - last_send) >= BATCH_TIMEOUT:
                    if batch:
                        self.send_batch(batch)
                        batch = []
                        last_send = time.time()

            except Empty:
                # Timeout - send partial batch
                if batch and (time.time() - last_send) >= BATCH_TIMEOUT:
                    self.send_batch(batch)
                    batch = []
                    last_send = time.time()

        # Send remaining
        if batch:
            self.send_batch(batch)

    def run(self):
        """Start the syslog collector."""
        print(f"Starting Syslog Collector")
        print(f"  Listening on: {'TCP' if self.use_tcp else 'UDP'} port {self.port}")
        print(f"  SIEM URL: {self.siem_url}")
        print(f"  Source name: {self.source_name}")
        print()

        self.running = True

        # Start batch sender thread
        sender_thread = threading.Thread(target=self.batch_sender, daemon=True)
        sender_thread.start()

        # Create UDP socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            sock.bind(('0.0.0.0', self.port))
            print(f"Listening for syslog messages on UDP port {self.port}...")
            print("Press Ctrl+C to stop")
            print()

            while self.running:
                try:
                    sock.settimeout(1.0)
                    data, address = sock.recvfrom(65535)
                    self.handle_message(data, address)

                    # Print status periodically
                    if self.stats["received"] % 100 == 0 and self.stats["received"] > 0:
                        print(f"Stats: received={self.stats['received']}, sent={self.stats['sent']}, errors={self.stats['errors']}")

                except socket.timeout:
                    continue
                except KeyboardInterrupt:
                    break

        except PermissionError:
            print(f"Error: Port {self.port} requires root/admin privileges.")
            print(f"  Try: sudo python syslog_collector.py --port {self.port}")
            print(f"  Or use a higher port: python syslog_collector.py --port 5514")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            self.running = False
            sock.close()
            sender_thread.join(timeout=5)

        print(f"\nFinal stats: received={self.stats['received']}, sent={self.stats['sent']}, errors={self.stats['errors']}")


def main():
    parser = argparse.ArgumentParser(description="Collect syslog messages and send to SIEM")
    parser.add_argument(
        "--port", "-p",
        type=int,
        default=DEFAULT_PORT,
        help=f"Port to listen on (default: {DEFAULT_PORT}, use 514 for standard syslog)"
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
        "--source",
        default="syslog",
        help="Source name for logs (default: syslog)"
    )
    parser.add_argument(
        "--tcp",
        action="store_true",
        help="Use TCP instead of UDP (not yet implemented)"
    )

    args = parser.parse_args()

    collector = SyslogCollector(
        port=args.port,
        siem_url=args.siem_url,
        siem_api_key=args.siem_api_key,
        source_name=args.source,
        use_tcp=args.tcp,
    )

    collector.run()


if __name__ == "__main__":
    main()
