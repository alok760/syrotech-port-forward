import argparse
import unittest

from syrotech_port_forward.cli import valid_ip, valid_port


class CliValidationTest(unittest.TestCase):
    def test_valid_port(self):
        self.assertEqual(valid_port("6060"), 6060)
        for value in ("0", "65536"):
            with self.assertRaises(argparse.ArgumentTypeError):
                valid_port(value)

    def test_valid_ip(self):
        self.assertEqual(valid_ip("192.168.1.10"), "192.168.1.10")
        with self.assertRaises(argparse.ArgumentTypeError):
            valid_ip("not-an-ip")


if __name__ == "__main__":
    unittest.main()
