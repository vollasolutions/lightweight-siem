#!/usr/bin/env python3
"""
Network Device Discovery for SIEM

Scans the local network to discover devices and build an IP-to-name mapping.
Uses multiple methods: ARP, mDNS/Bonjour, and nmap (if available).

Usage:
    python network_discovery.py --network 192.168.86.0/24
    python network_discovery.py --network 192.168.86.0/24 --output devices.json

Requirements:
    pip install scapy zeroconf requests mac-vendor-lookup
"""

import argparse
import json
import socket
import subprocess
import sys
from pathlib import Path
from datetime import datetime

try:
    from scapy.all import ARP, Ether, srp
    HAS_SCAPY = True
except ImportError:
    HAS_SCAPY = False

try:
    from zeroconf import Zeroconf, ServiceBrowser, ServiceListener
    import time
    HAS_ZEROCONF = True
except ImportError:
    HAS_ZEROCONF = False

try:
    from mac_vendor_lookup import MacLookup
    HAS_MAC_LOOKUP = True
except ImportError:
    HAS_MAC_LOOKUP = False


class DeviceDiscovery:
    def __init__(self, network: str):
        self.network = network
        self.devices = {}  # ip -> {mac, hostname, vendor, mdns_name, source}

        if HAS_MAC_LOOKUP:
            self.mac_lookup = MacLookup()
            try:
                self.mac_lookup.update_vendors()
            except:
                pass  # Use cached data
        else:
            self.mac_lookup = None

    def arp_scan(self) -> dict:
        """Scan network using ARP requests (requires root/admin)."""
        if not HAS_SCAPY:
            print("Scapy not installed, skipping ARP scan. Install with: pip install scapy")
            return {}

        print(f"Running ARP scan on {self.network}...")
        try:
            # Create ARP request packet
            arp = ARP(pdst=self.network)
            ether = Ether(dst="ff:ff:ff:ff:ff:ff")
            packet = ether / arp

            # Send and receive
            result = srp(packet, timeout=3, verbose=0)[0]

            for sent, received in result:
                ip = received.psrc
                mac = received.hwsrc.upper()

                # Try to get hostname via reverse DNS
                hostname = None
                try:
                    hostname = socket.gethostbyaddr(ip)[0]
                except:
                    pass

                # Get vendor from MAC
                vendor = None
                if self.mac_lookup:
                    try:
                        vendor = self.mac_lookup.lookup(mac)
                    except:
                        pass

                self.devices[ip] = {
                    "mac": mac,
                    "hostname": hostname,
                    "vendor": vendor,
                    "mdns_name": None,
                    "source": "arp"
                }

            print(f"  Found {len(self.devices)} devices via ARP")
            return self.devices

        except PermissionError:
            print("  ARP scan requires root/admin privileges. Try: sudo python network_discovery.py")
            return {}
        except Exception as e:
            print(f"  ARP scan failed: {e}")
            return {}

    def mdns_scan(self, timeout: int = 5) -> dict:
        """Discover devices via mDNS/Bonjour."""
        if not HAS_ZEROCONF:
            print("Zeroconf not installed, skipping mDNS scan. Install with: pip install zeroconf")
            return {}

        print("Running mDNS discovery...")

        discovered = {}

        class MyListener(ServiceListener):
            def add_service(self, zc, type_, name):
                try:
                    info = zc.get_service_info(type_, name)
                    if info and info.addresses:
                        ip = socket.inet_ntoa(info.addresses[0])
                        hostname = info.server.rstrip('.')
                        discovered[ip] = hostname
                except:
                    pass

            def remove_service(self, zc, type_, name):
                pass

            def update_service(self, zc, type_, name):
                pass

        # Common service types to look for
        service_types = [
            "_http._tcp.local.",
            "_https._tcp.local.",
            "_workstation._tcp.local.",
            "_device-info._tcp.local.",
            "_googlecast._tcp.local.",
            "_spotify-connect._tcp.local.",
            "_airplay._tcp.local.",
            "_raop._tcp.local.",
            "_homekit._tcp.local.",
            "_hap._tcp.local.",
            "_smb._tcp.local.",
            "_afpovertcp._tcp.local.",
        ]

        try:
            zeroconf = Zeroconf()
            listener = MyListener()
            browsers = []

            for stype in service_types:
                try:
                    browser = ServiceBrowser(zeroconf, stype, listener)
                    browsers.append(browser)
                except:
                    pass

            time.sleep(timeout)
            zeroconf.close()

            # Merge mDNS results
            for ip, name in discovered.items():
                if ip in self.devices:
                    self.devices[ip]["mdns_name"] = name
                else:
                    self.devices[ip] = {
                        "mac": None,
                        "hostname": name,
                        "vendor": None,
                        "mdns_name": name,
                        "source": "mdns"
                    }

            print(f"  Found {len(discovered)} devices via mDNS")

        except Exception as e:
            print(f"  mDNS scan failed: {e}")

        return self.devices

    def nmap_scan(self) -> dict:
        """Scan network using nmap (if installed)."""
        print(f"Running nmap scan on {self.network}...")

        try:
            # Check if nmap is available
            result = subprocess.run(
                ["nmap", "-sn", "-oG", "-", self.network],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode != 0:
                print(f"  nmap failed: {result.stderr}")
                return {}

            # Parse greppable output
            count = 0
            for line in result.stdout.split("\n"):
                if "Host:" in line and "Status: Up" in line:
                    parts = line.split()
                    ip = parts[1]

                    # Extract hostname if present
                    hostname = None
                    if "(" in line and ")" in line:
                        start = line.index("(") + 1
                        end = line.index(")")
                        hostname = line[start:end]

                    if ip not in self.devices:
                        self.devices[ip] = {
                            "mac": None,
                            "hostname": hostname,
                            "vendor": None,
                            "mdns_name": None,
                            "source": "nmap"
                        }
                    elif hostname and not self.devices[ip].get("hostname"):
                        self.devices[ip]["hostname"] = hostname

                    count += 1

            print(f"  Found {count} devices via nmap")

        except FileNotFoundError:
            print("  nmap not installed. Install with: brew install nmap")
        except subprocess.TimeoutExpired:
            print("  nmap scan timed out")
        except Exception as e:
            print(f"  nmap scan failed: {e}")

        return self.devices

    def get_best_name(self, device: dict) -> str:
        """Get the best available name for a device."""
        # Priority: mdns_name > hostname > vendor + last IP octet
        if device.get("mdns_name"):
            return device["mdns_name"].split(".")[0]
        if device.get("hostname"):
            return device["hostname"].split(".")[0]
        if device.get("vendor"):
            return device["vendor"]
        return None

    def run_all(self) -> dict:
        """Run all discovery methods."""
        self.arp_scan()
        self.mdns_scan()
        self.nmap_scan()
        return self.devices

    def to_mapping(self) -> dict:
        """Convert to simple IP -> name mapping."""
        mapping = {}
        for ip, device in self.devices.items():
            name = self.get_best_name(device)
            if name:
                mapping[ip] = name
            else:
                mapping[ip] = f"Unknown-{ip.split('.')[-1]}"
        return mapping

    def print_table(self):
        """Print devices in a formatted table."""
        print("\n" + "=" * 80)
        print(f"{'IP Address':<16} {'MAC Address':<18} {'Name':<25} {'Vendor':<20}")
        print("=" * 80)

        for ip in sorted(self.devices.keys(), key=lambda x: [int(p) for p in x.split('.')]):
            device = self.devices[ip]
            name = self.get_best_name(device) or "-"
            mac = device.get("mac") or "-"
            vendor = (device.get("vendor") or "-")[:20]
            print(f"{ip:<16} {mac:<18} {name:<25} {vendor:<20}")

        print("=" * 80)
        print(f"Total: {len(self.devices)} devices")


def main():
    parser = argparse.ArgumentParser(description="Discover network devices")
    parser.add_argument(
        "--network",
        default="192.168.86.0/24",
        help="Network CIDR to scan (default: 192.168.86.0/24)"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output file for device mapping JSON"
    )
    parser.add_argument(
        "--method",
        choices=["all", "arp", "mdns", "nmap"],
        default="all",
        help="Discovery method to use"
    )

    args = parser.parse_args()

    discovery = DeviceDiscovery(args.network)

    if args.method == "all":
        discovery.run_all()
    elif args.method == "arp":
        discovery.arp_scan()
    elif args.method == "mdns":
        discovery.mdns_scan()
    elif args.method == "nmap":
        discovery.nmap_scan()

    discovery.print_table()

    # Save mapping
    mapping = discovery.to_mapping()

    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(__file__).parent / "device_mapping.json"

    output_data = {
        "generated_at": datetime.now().isoformat(),
        "network": args.network,
        "devices": discovery.devices,
        "mapping": mapping
    }

    with open(output_path, "w") as f:
        json.dump(output_data, f, indent=2)

    print(f"\nDevice mapping saved to: {output_path}")
    print("\nTo use this mapping with the Pi-hole collector, it will automatically")
    print("load device_mapping.json if present in the collectors directory.")


if __name__ == "__main__":
    main()
