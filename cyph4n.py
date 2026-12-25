#!/usr/bin/env python3
"""Cyph4n Privacy Manager: desktop VPN profile management and diagnostics."""
import argparse
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request
import uuid

VERSION = "1.0.0"
APP = "cyph4n"
STATE = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local/state"))) / APP
VPN_TYPES = {"vpn", "wireguard"}
PUBLIC_IP_ENDPOINT = "https://api.ipify.org"
ANSI = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class AppError(Exception):
    pass


def run(args, timeout=20, interactive=False):
    if not shutil.which(args[0]):
        raise AppError(f"Missing command: {args[0]}. Run cyph4n doctor.")
    try:
        result = subprocess.run(args, check=False, text=True,
                                capture_output=not interactive, timeout=timeout,
                                env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AppError(f"Command failed: {args[0]}: {exc}") from exc
    if result.returncode != 0:
        message = (result.stderr or "").strip() if not interactive else ""
        raise AppError(f"{args[0]} exited {result.returncode}: {message[:400]}")
    return result.stdout or ""


def clean(text):
    return ANSI.sub("?", text)


def valid_uuid(value):
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError) as exc:
        raise AppError("Select a valid NetworkManager profile UUID.") from exc


def profiles(active=False):
    args = ["nmcli", "--terse", "--escape", "no", "--fields", "UUID,TYPE",
            "connection", "show"]
    if active:
        args.append("--active")
    entries = []
    for row in run(args).splitlines():
        fields = row.split(":")
        if len(fields) == 2 and fields[1] in VPN_TYPES:
            identifier = valid_uuid(fields[0])
            name = run(["nmcli", "--get-values", "connection.id", "connection",
                        "show", "uuid", identifier]).strip()
            entries.append((identifier, fields[1], clean(name)))
    return entries


def show_profiles(active=False):
    entries = profiles(active)
    if not entries:
        print("No active VPN profiles." if active else "No supported VPN profiles found.")
    for identifier, kind, name in entries:
        print(f"{identifier}  {kind:10}  {name}")
    return entries


def audit(action, outcome, identifier=None):
    # Only operation metadata: never store credentials or public IP addresses.
    try:
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        STATE.chmod(0o700)
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(STATE / "activity.jsonl", flags, 0o600)
        with os.fdopen(fd, "a") as handle:
            os.fchmod(handle.fileno(), 0o600)
            item = {"time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "action": action, "outcome": outcome}
            if identifier:
                item["profile_uuid"] = identifier
            handle.write(json.dumps(item) + "\n")
    except OSError:
        print("Warning: could not write the local activity log.", file=sys.stderr)


def change_connection(action, identifier, confirm=input):
    if os.geteuid() == 0:
        raise AppError("Run as your normal desktop user, not sudo. NetworkManager handles authorization.")
    identifier = valid_uuid(identifier)
    candidates = profiles(active=(action == "disconnect"))
    if identifier not in {p[0] for p in candidates}:
        raise AppError("Profile not found among eligible existing VPN connections.")
    if action == "connect" and identifier in {p[0] for p in profiles(True)}:
        print("Profile is already active.")
        return
    print("Use only a provider or organization-approved profile. VPN changes may interrupt connectivity.")
    if confirm(f"Type YES to {action} this profile: ").strip() != "YES":
        print("Cancelled.")
        return
    verb = "up" if action == "connect" else "down"
    args = ["nmcli", "--wait", "60"]
    if action == "connect":
        args.append("--ask")
    args += ["connection", verb, "uuid", identifier]
    try:
        run(args, timeout=90, interactive=True)
    except (AppError, KeyboardInterrupt):
        audit(action, "failed_or_interrupted", identifier)
        raise
    audit(action, "command_succeeded", identifier)
    print("NetworkManager operation completed. Check status and routing separately.")


def doctor():
    print(f"Cyph4n {VERSION} | Python {sys.version.split()[0]}")
    for command in ("nmcli", "ip", "resolvectl"):
        location = shutil.which(command)
        print(f"{command:12} {location or 'not installed'}")
    if shutil.which("nmcli"):
        section("NetworkManager", ["nmcli", "general", "status"])


def section(title, args):
    print(f"\n== {title} ==")
    try:
        print(run(args).strip() or "(no output)")
    except AppError as exc:
        print(f"Unavailable: {exc}")


def status():
    section("NetworkManager status", ["nmcli", "general", "status"])
    print("\n== Active VPN profiles ==")
    try:
        show_profiles(True)
    except AppError as exc:
        print(f"Unavailable: {exc}")
    section("IPv4 default routes", ["ip", "-4", "route", "show", "default"])
    section("IPv6 default routes", ["ip", "-6", "route", "show", "default"])
    print("\nActive VPN status does not prove all traffic uses it.")


def dns():
    print("Local DNS configuration only; this is not an external DNS leak test.")
    if shutil.which("resolvectl"):
        section("Resolver status", ["resolvectl", "status"])
    if shutil.which("nmcli"):
        section("NetworkManager DNS", ["nmcli", "-f", "GENERAL.DEVICE,IP4.DNS,IP6.DNS", "device", "show"])
    try:
        print("\n== /etc/resolv.conf ==")
        print(Path("/etc/resolv.conf").read_text()[:10000])
    except OSError as exc:
        print(f"Unavailable: {exc}")


def ipv6():
    section("IPv6 addresses", ["ip", "-6", "-brief", "address", "show"])
    section("IPv6 routes", ["ip", "-6", "route", "show"])
    print("Local IPv6 information only; it does not establish external exposure.")


def diagnostics():
    section("Network interfaces", ["ip", "-brief", "address", "show"])
    section("IPv4 routes", ["ip", "-4", "route", "show"])
    ipv6()
    dns()


def public_ip(confirm=input):
    print(f"This sends one HTTPS request to {PUBLIC_IP_ENDPOINT}. The provider sees the request's source IP.")
    if confirm("Continue? Type YES: ").strip() != "YES":
        print("Cancelled.")
        return
    try:
        # Respect the system's ordinary proxy settings. Never alter routes.
        with urllib.request.urlopen(PUBLIC_IP_ENDPOINT, timeout=8) as response:
            raw = response.read(128).decode("ascii").strip()
        print("Observed public IP:", ipaddress.ip_address(raw))
        print("This is a single observation, not proof of anonymous or system-wide routing.")
    except (OSError, ValueError) as exc:
        raise AppError(f"Public IP check failed: {exc}") from exc


def logs():
    path = STATE / "activity.jsonl"
    if not path.exists():
        print("No activity recorded.")
        return
    from collections import deque
    with path.open() as handle:
        for line in deque(handle, maxlen=30):
            print(clean(line.rstrip()))


def choose(action):
    entries = show_profiles(active=action == "disconnect")
    if entries:
        change_connection(action, input("Enter profile UUID: ").strip())


def menu():
    green = "\033[92m" if sys.stdout.isatty() and "NO_COLOR" not in os.environ else ""
    reset = "\033[0m" if green else ""
    options = {"1": lambda: choose("connect"), "2": lambda: choose("disconnect"),
               "3": status, "4": public_ip, "5": dns, "6": ipv6,
               "7": diagnostics, "8": doctor, "9": logs, "10": show_profiles}
    while True:
        print(f"""
{green}╔══════════════════════════════════════╗
║       C Y P H 4 N   P R I V A C Y    ║
║           MANAGER / v{VERSION}           ║
╚══════════════════════════════════════╝{reset}
 01  Connect existing approved VPN
 02  Disconnect existing VPN
 03  Connection status
 04  Public IP check
 05  DNS configuration
 06  IPv6 diagnostics
 07  Network diagnostics
 08  Dependency check
 09  Activity log
 10  List VPN profiles
 00  Exit""")
        try:
            selection = input("cyph4n > ").strip().lstrip("0") or "0"
            if selection == "0":
                return
            operation = options.get(selection)
            if operation:
                operation()
            else:
                print("Choose a listed option.")
        except AppError as exc:
            print(f"Error: {exc}")
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            return


def main(argv=None):
    parser = argparse.ArgumentParser(description="Manage existing approved NetworkManager VPN profiles and inspect network settings.")
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command")
    commands = {"menu": menu, "list": show_profiles, "status": status, "ip": public_ip,
                "dns": dns, "ipv6": ipv6, "diagnostics": diagnostics,
                "doctor": doctor, "logs": logs}
    for name in commands:
        sub.add_parser(name)
    for name in ("connect", "disconnect"):
        sub.add_parser(name).add_argument("uuid")
    args = parser.parse_args(argv)
    try:
        if args.command in ("connect", "disconnect"):
            change_connection(args.command, args.uuid)
        else:
            commands.get(args.command, menu)()
        return 0
    except (AppError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
