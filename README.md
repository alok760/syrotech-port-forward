# Syrotech Port Forward

A dependency-free Python CLI for adding virtual-server/port-forward rules to
Syrotech BOA-based routers when the ISP-customized web interface does not show
the required NAT controls.

## Why this project exists

This project came from troubleshooting an ISP-supplied Syrotech router on a
connection with a static public IPv4 address. The router accepted the normal
administrator login, but that account exposed only a restricted menu:

- Status
- LAN and Wi-Fi settings
- Basic security controls
- User management and reboot

The usual WAN, NAT, Virtual Server, port-forwarding, bridge-mode, and NAT
loopback pages were absent. The router still contained the BOA backend handler
used to create virtual-server rules, even though the ISP firmware did not link
to it in the normal administrator interface.

This tool automates the working backend request. It does not unlock
`superadmin`, bypass authentication, or modify ISP provisioning.

The original test environment was:

- Model: `SY-GPON-2010-WADONT`
- Firmware: `V2.1.08-260206`
- Router address: `http://192.168.1.1`
- Public connection: static IPv4 over a routed PPPoE WAN

Other Syrotech or Realtek/BOA firmware may use different fields or endpoints.

## Problems it solves

The CLI:

- Logs into the normal router account and maintains its session cookies.
- Extracts the router-generated verification code and CSRF token.
- Calls the hidden `/boaform/admin/formVrtsrv` virtual-server handler.
- Creates TCP, UDP, or combined TCP/UDP forwarding rules.
- Maps different external and internal ports when needed.
- Auto-detects the current computer's LAN address by default.
- Optionally submits the router's Commit/Reboot action.
- Optionally checks the local listener and tests the public TCP port from an
  external service.
- Optionally installs a host-local DNAT workaround for testing the public
  address from this computer when the router lacks NAT loopback.

It is useful when a port-forward page is hidden but the authenticated backend
handler remains available to the normal administrator account.

## What it does not solve

- It does not discover, reset, or bypass the ISP's `superadmin` password.
- It does not enable bridge mode or change PPPoE, VLAN, TR-069, or optical
  network provisioning.
- It does not enable router-wide NAT loopback/hairpin NAT.
- It does not make a closed local service reachable. An application must be
  listening on the forwarded internal address and port.
- It does not override ISP-side port filtering or carrier-grade NAT. Confirm
  that the router WAN address matches the public address first.
- It currently adds rules only; it does not list or delete existing rules.

The router may accept duplicate rules. Use distinct names and avoid repeatedly
adding the same mapping unless required.

## Install

The project has no third-party dependencies. It can be run directly:

```bash
cd syrotech-port-forward
./router-port-forward 6060 --test
```

For an installed `router-port-forward` command, create a virtual environment:

```bash
cd syrotech-port-forward
python3 -m venv .venv
.venv/bin/pip install -e .
```

On Debian/Ubuntu, install `python3-venv` first if `python3 -m venv` reports that
`ensurepip` is unavailable.

## Usage

Forward the same external and internal port to the current computer:

```bash
./router-port-forward 6060 --test
```

Forward TCP port `8080` to port `80` on another LAN host:

```bash
./router-port-forward 8080 \
  --lan-ip 192.168.1.20 \
  --internal-port 80 \
  --proto tcp
```

Commit the router configuration and reboot:

```bash
./router-port-forward 6060 --commit-reboot
```

The username defaults to `admin`. The password is never stored in the
repository: it is read from `ROUTER_PASS` or requested securely at runtime.

```bash
export ROUTER_USER=admin
export ROUTER_PASS='your-password'
./router-port-forward 6060
```

To avoid putting the password in shell history, omit `ROUTER_PASS` and enter
it at the prompt:

```bash
./router-port-forward 6060
Router password:
```

Run `./router-port-forward --help` for every option.

### Before testing

Confirm that the target service is listening on the LAN address, not only on
localhost:

```bash
ss -ltnup | grep ':6060'
```

For TCP, a listener should normally show `0.0.0.0:6060`,
`192.168.1.x:6060`, or `[::]:6060`. A service bound only to
`127.0.0.1:6060` cannot receive forwarded router traffic.

The `--test` option performs a TCP test. A UDP rule cannot be conclusively
validated using a TCP port checker.

## NAT loopback

The tested firmware forwards connections from the internet but does not appear
to support NAT loopback for the normal LAN path. This means:

```text
outside client -> public IP/domain -> forwarded service    works
LAN client     -> public IP/domain -> forwarded service    may time out
```

A domain name does not avoid the problem when public DNS resolves that domain
to the public IP. Router-wide solutions are NAT loopback support or split DNS,
where LAN clients resolve the domain directly to the server's private address.

The optional workaround below affects only the computer where it is run:

```bash
sudo ./router-port-forward 6060 --local-loopback-workaround
```

For all LAN devices, use split DNS or obtain router-wide NAT-loopback access
from the ISP.

## Safety and security

Port forwarding exposes a local service directly to the internet:

- Keep the exposed application patched and authenticated.
- Forward only ports that are required.
- Do not expose the router administration page.
- Replace default router credentials where the ISP firmware permits it.
- Treat `--commit-reboot` as disruptive because it temporarily disconnects
  the network.
- Store non-default credentials in environment variables rather than editing
  them into the source.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

The unit tests do not contact the router.

## Research and credits

The implementation was derived from and validated against the following:

- The HTML and JavaScript served by the user's own Syrotech router. These
  pages established the actual login fields, generated verification code,
  CSRF token, Commit/Reboot form, firmware version, WAN state, and the hidden
  BOA handler behavior used in this project.
- Ankur Pandey's
  [GPON ONU Manager reference implementation](https://gist.github.com/ankurpandeyvns/2f7a94da17645312a07e0c12aea4c4c1),
  which documented the `formVrtsrv` endpoint and virtual-server field names
  such as `wanStartPort`, `wanEndPort`, `serverIp`, `lanPort`, and
  `protoType`. This was the key public reference used to interpret the
  router's BOA API.
- [ipify](https://www.ipify.org/) for optional public-IP discovery.
- [Network Tools](https://networktools.dev/) for the optional external TCP
  port test.
- Python's
  [`urllib.request`](https://docs.python.org/3/library/urllib.request.html),
  [`http.cookiejar`](https://docs.python.org/3/library/http.cookiejar.html),
  and other standard-library modules. No third-party Python package is
  required at runtime.

This is an independent community tool. It is not affiliated with or endorsed
by Syrotech, any internet service provider, ipify, Network Tools, or the
referenced author.

Use it only on a router and network that you own or are authorized to
administer.
