import unittest

from syrotech_port_forward.client import Protocol, Response, RouterClient


class FakeRouterClient(RouterClient):
    def __init__(self):
        super().__init__("http://router", "test-user", "test-password")
        self.calls = []

    def request(self, path, data=None, timeout=8):
        self.calls.append((path, data, timeout))
        if path == "/mgm_dev_reboot.asp":
            return Response(
                200,
                "http://router/mgm_dev_reboot.asp",
                "<input name='csrftoken' value='token-123'>",
            )
        return Response(200, "http://router/mgm_dev_reboot.asp", "")


class RouterClientTest(unittest.TestCase):
    def test_extracts_csrf_in_both_attribute_orders(self):
        self.assertEqual(
            RouterClient.extract_csrf(
                "<input name='csrftoken' value='abc123'>"
            ),
            "abc123",
        )
        self.assertEqual(
            RouterClient.extract_csrf(
                '<input value="xyz789" name="csrftoken">'
            ),
            "xyz789",
        )

    def test_extracts_generated_verification_code(self):
        html = "document.getElementById('check_code').value='yix0s';"
        self.assertEqual(RouterClient.extract_verification_code(html), "yix0s")

    def test_add_forward_builds_expected_router_payload(self):
        client = FakeRouterClient()

        final_url = client.add_forward(
            "web",
            6060,
            "192.168.1.10",
            8080,
            Protocol.TCP,
        )

        self.assertEqual(final_url, "http://router/mgm_dev_reboot.asp")
        path, payload, _ = client.calls[-1]
        self.assertEqual(path, "/boaform/admin/formVrtsrv")
        self.assertEqual(payload["wanStartPort"], "6060")
        self.assertEqual(payload["wanEndPort"], "6060")
        self.assertEqual(payload["lanPort"], "8080")
        self.assertEqual(payload["serverIp"], "192.168.1.10")
        self.assertEqual(payload["protoType"], "1")
        self.assertEqual(payload["csrftoken"], "token-123")

    def test_protocol_values_match_router_firmware(self):
        self.assertEqual(Protocol.TCP.router_value, "1")
        self.assertEqual(Protocol.UDP.router_value, "2")
        self.assertEqual(Protocol.BOTH.router_value, "4")


if __name__ == "__main__":
    unittest.main()
