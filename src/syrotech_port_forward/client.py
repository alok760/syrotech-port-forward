from dataclasses import dataclass
from enum import Enum
import http.cookiejar
import re
import urllib.error
import urllib.parse
import urllib.request


class Protocol(str, Enum):
    TCP = "tcp"
    UDP = "udp"
    BOTH = "both"

    @property
    def router_value(self) -> str:
        return {
            Protocol.TCP: "1",
            Protocol.UDP: "2",
            Protocol.BOTH: "4",
        }[self]


@dataclass(frozen=True)
class Response:
    status: int
    url: str
    body: str


class RouterClient:
    """HTTP client for the BOA admin interface used by Syrotech routers."""

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        force_logout: bool = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.force_logout = force_logout
        self.cookie_jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar)
        )

    def request(
        self,
        path: str,
        data: dict[str, str] | None = None,
        timeout: int = 8,
    ) -> Response:
        url = self.base_url + path
        body = None
        headers = {"User-Agent": "syrotech-port-forward/1.0"}
        if data is not None:
            body = urllib.parse.urlencode(data).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"

        request = urllib.request.Request(url, data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=timeout) as response:
                return Response(
                    response.status,
                    response.geturl(),
                    response.read().decode("utf-8", "replace"),
                )
        except urllib.error.HTTPError as error:
            return Response(
                error.code,
                url,
                error.read().decode("utf-8", "replace"),
            )

    @staticmethod
    def extract_csrf(html: str) -> str:
        patterns = (
            r"name=['\"]csrftoken['\"]\s+value=['\"]([^'\"]+)['\"]",
            r"value=['\"]([^'\"]+)['\"]\s+name=['\"]csrftoken['\"]",
        )
        return RouterClient._first_match(html, patterns)

    @staticmethod
    def extract_verification_code(html: str) -> str:
        patterns = (
            r"check_code['\"]\)\.value=['\"]([^'\"]+)['\"]",
            r"id=['\"]check_code['\"].*?value=['\"]([^'\"]+)['\"]",
        )
        return RouterClient._first_match(html, patterns, re.DOTALL)

    @staticmethod
    def _first_match(html: str, patterns: tuple[str, ...], flags: int = 0) -> str:
        for pattern in patterns:
            match = re.search(pattern, html, flags)
            if match:
                return match.group(1)
        return ""

    @staticmethod
    def _clean_error(body: str) -> str:
        return " ".join(re.sub(r"<[^>]+>", " ", body).split())

    def login(self) -> str:
        if self.force_logout:
            self.request("/boaform/admin/formLogout", data={}, timeout=4)

        login_page = self.request("/admin/login.asp")
        csrf = self.extract_csrf(login_page.body)
        verification_code = self.extract_verification_code(login_page.body)
        if not csrf:
            raise RuntimeError("could not find router CSRF token")
        if not verification_code:
            raise RuntimeError("could not find router verification code")

        response = self.request(
            "/boaform/admin/formLogin",
            data={
                "username": self.username,
                "psd": self.password,
                "sec_lang": "0",
                "loginSelinit": "",
                "ismobile": "",
                "verification_code": verification_code,
                "csrftoken": csrf,
            },
        )
        lower_body = response.body.lower()
        if "error:" in lower_body or "bad password" in lower_body:
            raise RuntimeError(f"login failed: {self._clean_error(response.body)}")
        if response.status >= 400:
            raise RuntimeError(f"login failed: HTTP {response.status}")
        return response.url

    def fresh_csrf(self) -> str:
        response = self.request("/mgm_dev_reboot.asp")
        return self.extract_csrf(response.body)

    def add_forward(
        self,
        name: str,
        external_port: int,
        internal_ip: str,
        internal_port: int,
        protocol: Protocol,
    ) -> str:
        data = {
            "cusSrvName": name,
            "remotehost": "",
            "IpPrefixLen": "0",
            "wanStartPort": str(external_port),
            "wanEndPort": str(external_port),
            "protoType": protocol.router_value,
            "serverIp": internal_ip,
            "lanPort": str(internal_port),
            "vrtenable": "1",
            "action": "add",
            "submit-url": "/mgm_dev_reboot.asp",
        }
        csrf = self.fresh_csrf()
        if csrf:
            data["csrftoken"] = csrf

        response = self.request("/boaform/admin/formVrtsrv", data=data)
        lower_body = response.body.lower()
        if response.status >= 400:
            raise RuntimeError(f"forward add failed: HTTP {response.status}")
        if "error:" in lower_body or "parameters error" in lower_body:
            raise RuntimeError(
                f"forward add failed: {self._clean_error(response.body)}"
            )
        return response.url

    def commit_reboot(self) -> Response:
        csrf = self.fresh_csrf()
        if not csrf:
            raise RuntimeError("could not find commit/reboot CSRF token")
        return self.request(
            "/boaform/admin/formReboot",
            data={
                "submit-url": "/mgm_dev_reboot.asp",
                "csrftoken": csrf,
            },
            timeout=10,
        )

