import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cyph4n as c

ID = "12345678-1234-1234-1234-123456789abc"


class Tests(unittest.TestCase):
    def test_valid_uuid(self):
        self.assertEqual(c.valid_uuid(ID.upper()), ID)
        with self.assertRaises(c.AppError):
            c.valid_uuid("--help")

    def test_profile_filter(self):
        data = ID + ":vpn\n" + ID + ":ethernet\n"
        with patch.object(c, "run", side_effect=[data, "Approved VPN\n"]) as runner:
            self.assertEqual(c.profiles(), [(ID, "vpn", "Approved VPN")])
            self.assertEqual(runner.call_count, 2)

    def test_connect_cancelled(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", side_effect=[[(ID, "vpn", "Name")], []]), patch.object(c, "run") as run:
            c.change_connection("connect", ID, confirm=lambda _: "no")
            run.assert_not_called()

    def test_connect_approved(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", side_effect=[[(ID, "vpn", "Name")], []]), patch.object(c, "run") as run, patch.object(c, "audit") as audit:
            c.change_connection("connect", ID, confirm=lambda _: "YES")
            run.assert_called_once_with(["nmcli", "--wait", "60", "--ask", "connection", "up", "uuid", ID], timeout=90, interactive=True)
            audit.assert_called_once_with("connect", "command_succeeded", ID)

    def test_disconnect_existing(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", return_value=[(ID, "wireguard", "Name")]), patch.object(c, "run") as run, patch.object(c, "audit"):
            c.change_connection("disconnect", ID, confirm=lambda _: "YES")
            run.assert_called_once_with(["nmcli", "--wait", "60", "connection", "down", "uuid", ID], timeout=90, interactive=True)

    def test_unknown_profile_rejected(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", return_value=[]), patch.object(c, "run") as run:
            with self.assertRaises(c.AppError):
                c.change_connection("connect", ID)
            run.assert_not_called()

    def test_root_rejected(self):
        with patch.object(c.os, "geteuid", return_value=0), patch.object(c, "run") as run:
            with self.assertRaises(c.AppError):
                c.change_connection("connect", ID)
            run.assert_not_called()

    def test_already_active(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", return_value=[(ID, "vpn", "Name")]), patch.object(c, "run") as run:
            c.change_connection("connect", ID)
            run.assert_not_called()

    def test_connection_failure_logged(self):
        with patch.object(c.os, "geteuid", return_value=1000), patch.object(c, "profiles", return_value=[(ID, "vpn", "Name")]), patch.object(c, "run", side_effect=c.AppError("failed")), patch.object(c, "audit") as audit:
            with self.assertRaises(c.AppError):
                c.change_connection("disconnect", ID, confirm=lambda _: "YES")
            audit.assert_called_once_with("disconnect", "failed_or_interrupted", ID)

    def test_public_ip_consent(self):
        with patch.object(c.urllib.request, "urlopen") as url:
            c.public_ip(confirm=lambda _: "no")
            url.assert_not_called()

    def test_public_ip_validated(self):
        fake = MagicMock()
        fake.__enter__.return_value.read.return_value = b"192.0.2.3"
        out = io.StringIO()
        with patch.object(c.urllib.request, "urlopen", return_value=fake), contextlib.redirect_stdout(out):
            c.public_ip(confirm=lambda _: "YES")
        self.assertIn("192.0.2.3", out.getvalue())

    def test_no_shell(self):
        with patch.object(c.shutil, "which", return_value="/usr/bin/nmcli"), patch.object(c.subprocess, "run") as call:
            call.return_value.returncode = 0
            call.return_value.stdout = "ok"
            self.assertEqual(c.run(["nmcli", "general", "status"]), "ok")
            self.assertNotIn("shell", call.call_args.kwargs)


if __name__ == "__main__":
    unittest.main()
