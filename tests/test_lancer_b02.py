"""Lanceur de la seconde borne, sans réseau ni processus externe."""

import argparse
import io
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import lancer_b02 as b02


class Launcher(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(io.StringIO()))
        self.which = self.enterContext(
            patch.object(b02.shutil, "which", return_value="/bin/ssh")
        )
        self.socket = self.enterContext(patch.object(b02.socket, "socket"))
        self.popen = self.enterContext(patch.object(b02.subprocess, "Popen"))
        self.process = self.popen.return_value
        self.process.poll.return_value = None
        self.browser = self.enterContext(patch.object(b02.webbrowser, "open"))
        self.http = self.enterContext(patch.object(b02, "HTTPConnection"))
        self.response = self.http.return_value.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = (
            b'{"status":"ok","mode":"simulation","dataset":"aero-demo-v1"}'
        )

    def test_destination(self):
        for valid in ("demo@PC1", "borne-2@pc1.test", "mon.nom@192.0.2.15"):
            self.assertEqual(b02.target(valid), valid)
        for invalid in (
            "-o@PC1",
            "demo@",
            "@PC1",
            "a@-X",
            "a@x -L",
            "a@b;c",
            "a@x@y",
            "a@a..b",
        ):
            with self.assertRaises(argparse.ArgumentTypeError):
                b02.target(invalid)

    def test_launch_b02_then_interrupt(self):
        self.process.wait.side_effect = (KeyboardInterrupt, None)
        self.assertEqual(b02.main(["demo@PC1"]), 0)
        (command,) = self.popen.call_args.args
        self.assertEqual(
            command[-3:], ["-L", "127.0.0.1:8765:127.0.0.1:8765", "demo@PC1"]
        )
        self.assertIn("ExitOnForwardFailure=yes", command)
        self.http.return_value.request.assert_called_once_with("GET", "/health")
        self.browser.assert_called_once_with("http://127.0.0.1:8765/?kiosk=B02")
        self.process.terminate.assert_called_once()

    def test_missing_client_and_port_conflict(self):
        self.which.return_value = None
        self.assertEqual(b02.main(["demo@PC1"]), 1)
        self.which.return_value = "ssh"
        self.socket.return_value.__enter__.return_value.bind.side_effect = OSError
        self.assertEqual(b02.main(["demo@PC1"]), 1)
        self.popen.assert_not_called()
        self.browser.assert_not_called()

    def test_wrong_service(self):
        for status, body in (
            (200, b"html"),
            (200, b'{"status":"ok"}'),
            (301, b""),
            (200, b"[]"),
        ):
            self.response.status, self.response.read.return_value = status, body
            self.assertFalse(b02.ready())
        self.http.return_value.request.side_effect = ConnectionRefusedError
        self.assertFalse(b02.ready())

    def test_no_browser_if_ssh_terminated(self):
        self.process.poll.side_effect = (None, 1, 1)
        self.assertEqual(b02.main(["demo@PC1"]), 1)
        self.browser.assert_not_called()
        self.process.terminate.assert_not_called()

    def test_timeout_cleanup(self):
        self.response.status = 503
        self.process.wait.side_effect = (subprocess.TimeoutExpired("ssh", 5), None)
        with patch.object(b02.time, "monotonic", side_effect=(0, 91)):
            self.assertEqual(b02.main(["demo@PC1"]), 1)
        self.browser.assert_not_called()
        self.process.terminate.assert_called_once()
        self.process.kill.assert_called_once()
