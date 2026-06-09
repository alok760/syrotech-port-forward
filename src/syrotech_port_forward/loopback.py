import os
import subprocess

from .client import Protocol


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        check=False,
        text=True,
        capture_output=True,
    )


def add_local_loopback_workaround(
    public_ip: str,
    external_port: int,
    internal_ip: str,
    internal_port: int,
    protocol: Protocol,
) -> None:
    """Add host-local DNAT rules; this does not enable router-wide hairpin NAT."""
    if os.geteuid() != 0:
        raise RuntimeError("local loopback workaround needs root; rerun with sudo")

    protocols = ("tcp", "udp") if protocol is Protocol.BOTH else (protocol.value,)
    for protocol_name in protocols:
        rule = [
            "iptables",
            "-t",
            "nat",
            "-C",
            "OUTPUT",
            "-d",
            public_ip,
            "-p",
            protocol_name,
            "--dport",
            str(external_port),
            "-j",
            "DNAT",
            "--to-destination",
            f"{internal_ip}:{internal_port}",
        ]
        if _run(rule).returncode == 0:
            continue

        add_rule = rule.copy()
        add_rule[3] = "-A"
        result = _run(add_rule)
        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "failed to add local iptables rule"
            )

