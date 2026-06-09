import json
import socket
import urllib.parse
import urllib.request


def discover_lan_ip(router_host: str) -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect((router_host, 80))
        return sock.getsockname()[0]
    finally:
        sock.close()


def tcp_connect(host: str, port: int, timeout: int = 3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def get_public_ip() -> str:
    request = urllib.request.Request(
        "https://api.ipify.org",
        headers={"User-Agent": "syrotech-port-forward/1.0"},
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        return response.read().decode().strip()


def external_port_test(public_ip: str, port: int) -> dict:
    url = (
        "https://api.networktools.dev/v1/port-test?"
        + urllib.parse.urlencode({"host": public_ip, "port": str(port)})
    )
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "curl/8.0 syrotech-port-forward/1.0",
        },
    )
    with urllib.request.urlopen(request, timeout=12) as response:
        return json.loads(response.read().decode("utf-8", "replace"))

