import argparse
import getpass
import ipaddress
import os
import sys
import urllib.parse

from .client import Protocol, RouterClient
from .loopback import add_local_loopback_workaround
from .network import discover_lan_ip, external_port_test, get_public_ip, tcp_connect


def valid_port(value: str) -> int:
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def valid_ip(value: str) -> str:
    try:
        return str(ipaddress.ip_address(value))
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Add a port-forward rule to a Syrotech BOA-based router."
    )
    parser.add_argument("port", type=valid_port, help="external/WAN port")
    parser.add_argument("--router", default="http://192.168.1.1")
    parser.add_argument("--username", default=os.environ.get("ROUTER_USER", "admin"))
    parser.add_argument(
        "--password",
        default=os.environ.get("ROUTER_PASS"),
        help="router password; defaults to ROUTER_PASS or a secure prompt",
    )
    parser.add_argument("--lan-ip", type=valid_ip, help="internal target IP")
    parser.add_argument(
        "--internal-port",
        type=valid_port,
        help="internal target port; defaults to the external port",
    )
    parser.add_argument(
        "--proto",
        choices=[protocol.value for protocol in Protocol],
        default=Protocol.BOTH.value,
    )
    parser.add_argument("--name", help="rule name; defaults to pf_<port>")
    parser.add_argument("--no-force-logout", action="store_true")
    parser.add_argument(
        "--commit-reboot",
        action="store_true",
        help="commit configuration and reboot the router",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="run local and external TCP reachability tests",
    )
    parser.add_argument(
        "--local-loopback-workaround",
        action="store_true",
        help="add host-local DNAT; this is not router-wide hairpin NAT",
    )
    return parser


def run(args: argparse.Namespace) -> None:
    router_host = urllib.parse.urlparse(args.router).hostname or "192.168.1.1"
    lan_ip = args.lan_ip or discover_lan_ip(router_host)
    internal_port = args.internal_port or args.port
    protocol = Protocol(args.proto)
    name = args.name or f"pf_{args.port}"
    password = args.password or getpass.getpass("Router password: ")

    print(f"target: {args.port}/{protocol.value} -> {lan_ip}:{internal_port}")
    client = RouterClient(
        args.router,
        args.username,
        password,
        force_logout=not args.no_force_logout,
    )
    client.login()
    final_url = client.add_forward(
        name,
        args.port,
        lan_ip,
        internal_port,
        protocol,
    )
    print(f"router accepted rule '{name}' ({final_url})")

    public_ip = None
    if args.local_loopback_workaround or args.test:
        public_ip = get_public_ip()

    if args.local_loopback_workaround:
        add_local_loopback_workaround(
            public_ip,
            args.port,
            lan_ip,
            internal_port,
            protocol,
        )
        print(
            "installed host-local DNAT workaround "
            f"for {public_ip}:{args.port} -> {lan_ip}:{internal_port}"
        )

    if args.commit_reboot:
        client.commit_reboot()
        print("router commit/reboot submitted")

    if args.test:
        state = "open" if tcp_connect(lan_ip, internal_port) else "closed"
        print(f"local TCP {lan_ip}:{internal_port}: {state}")
        try:
            result = external_port_test(public_ip, args.port)
            print(
                f"external TCP {public_ip}:{args.port}: "
                f"{result.get('status')} ({result.get('ms')} ms)"
            )
        except Exception as error:
            print(f"external TCP {public_ip}:{args.port}: test failed ({error})")


def main() -> None:
    try:
        run(build_parser().parse_args())
    except KeyboardInterrupt:
        print("aborted", file=sys.stderr)
        raise SystemExit(130)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        raise SystemExit(1)
