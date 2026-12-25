# Cyph4n Privacy Manager 1.0.0

A local terminal utility for Kali Linux desktops with NetworkManager. It manages
existing WireGuard and VPN connections approved by your organization or provider,
and offers read-only network diagnostics. No I2P, pip dependencies or Tor routing.

## Install

Recommended: download the Debian package and inspect it with
`dpkg-deb --info ./cyph4n-privacy_1.0.0_all.deb`. Then install locally:

    sudo apt install ./cyph4n-privacy_1.0.0_all.deb

Run as a normal, non-root user:

    cyph4n

Alternative: extract the source ZIP, enter its directory and run:

    sh install.sh
    ~/.local/bin/cyph4n

The source installation needs Python 3. NetworkManager (nmcli) is required for
VPN features and iproute2 (ip) for route diagnostics. If NetworkManager is not
already used by your system, consult your system administrator before installing
or enabling it, particularly on remotely administered systems.

## Usage

    cyph4n doctor
    cyph4n list
    cyph4n status
    cyph4n ip
    cyph4n dns
    cyph4n ipv6
    cyph4n diagnostics
    cyph4n logs

The interactive menu also lets you connect/disconnect existing NetworkManager VPN
profiles by UUID after typing YES. No profile or network configuration is created,
and nothing connects automatically. Authentication remains with NetworkManager.
A VPN provider or administrator must first supply and configure an approved
profile. Connecting may interrupt network access; avoid doing this during remote
administration sessions and do not disconnect a VPN needed for work.

The public IP operation makes one request to api.ipify.org after explicit consent.
Its output is only the public address observed by that service for that particular
request; it does not show whether every application uses the same network path.
DNS and IPv6 diagnostics are local inspection, not comprehensive leak testing.
Split tunneling, IPv6 or DNS configuration can affect coverage; consult the VPN
administrator to verify requirements.

## Logs and safety

VPN change attempts are logged locally under
`$XDG_STATE_HOME/cyph4n/activity.jsonl` or
`~/.local/state/cyph4n/activity.jsonl` by default. The utility creates the app
directory with restrictive permissions and logs timestamps, action, outcome
and profile UUID only. Logs are not uploaded. The last 30 records are displayed.
Diagnostics may reveal local addresses and profile names; review before sharing.

There is no automatic IP rotation, proxying of scans, traffic interception,
firewall manipulation, automatic rollback, or assurance of anonymity. NetworkManager
controls its own VPN changes and routes. If an operation fails, check `cyph4n status`
and contact the administrator rather than modifying firewall or routing rules.
Use bank-approved connectivity for authorized banking assessments.

## Uninstall

For Debian installation: `sudo apt remove cyph4n-privacy`.
For source installation: `sh uninstall.sh`.
Uninstall does not change existing network profiles or delete local activity logs.

## Development and validation

    python3 -m unittest discover -s tests -v
    python3 cyph4n.py --help

Tests mock NetworkManager and network access. Live VPN connectivity, the public IP
provider and the Kali desktop integration must be verified on the target system.
The Debian package is architecture-independent and includes the executable and
this documentation. Version 1.0.0 requires no third-party Python libraries.
