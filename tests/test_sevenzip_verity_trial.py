"""Synthetic fs-verity trial and explicitly simulated reopen regressions."""
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from sevenzip_verity_trial import (Pin, Window, VerityUnavailable, create_fixture,
                                   measure, name_for)


class VerityTrialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = os.open(self.temp.name, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.directory)

    def simulated_pin(self, ordinal, payload):
        # Ordinary mutable test file; mocked verity is NOT kernel evidence.
        path = os.path.join(self.temp.name, name_for(ordinal))
        with open(path, "xb") as stream:
            stream.write(payload)
        s = os.stat(path)
        return Pin(ordinal, s.st_dev, s.st_ino, s.st_size,
                   hashlib.sha256(payload).digest(), bytes([ordinal])*32)

    def test_simulated_window_limits_and_order(self):
        first = self.simulated_pin(1, b"abc")
        second = self.simulated_pin(2, b"abc")
        with self.assertRaises(ValueError):
            Window(self.directory, [second, first])
        with self.assertRaises(ValueError):
            Window(self.directory, [first, first])
        w = Window(self.directory, [first, second], max_reads=2, max_bytes=4)
        with patch("sevenzip_verity_trial.measure", side_effect=[
                first.verity, first.verity, second.verity, second.verity]):
            self.assertEqual(w.read(1, 0, 2), b"ab")
            self.assertEqual(w.read(2, 1, 2), b"bc")
            with self.assertRaisesRegex(ValueError, "budget"):
                w.read(1, 0, 1)
        self.assertEqual((w.reads, w.work), (2, 4))
        self.assertTrue(w.failed)

    def test_simulated_replacement_and_digest_mismatch(self):
        p = self.simulated_pin(1, b"abc")
        w = Window(self.directory, [p])
        with patch("sevenzip_verity_trial.measure", return_value=b"x"*32):
            with self.assertRaisesRegex(ValueError, "identity"):
                w.read(1, 0, 1)
        self.assertTrue(w.failed)
        # Retain old inode to prevent reuse while replacing the name.
        path = os.path.join(self.temp.name, name_for(1))
        os.rename(path, path+".old")
        with open(path, "xb") as stream:
            stream.write(b"abc")
        w = Window(self.directory, [p])
        with patch("sevenzip_verity_trial.measure", return_value=p.verity):
            with self.assertRaisesRegex(ValueError, "identity"):
                w.read(1, 0, 1)

    def test_replaced_fifo_rejected_without_blocking(self):
        p = self.simulated_pin(1, b"abc")
        path = os.path.join(self.temp.name, name_for(1))
        os.rename(path, path+".old")
        os.mkfifo(path)
        w = Window(self.directory, [p])
        with self.assertRaisesRegex(ValueError, "regular descriptor"):
            w.read(1, 0, 1)
        self.assertTrue(w.failed)

    def test_unsealed_ordinary_file_fails_closed(self):
        p = self.simulated_pin(1, b"abc")
        w = Window(self.directory, [p])
        with self.assertRaises(OSError):
            w.read(1, 0, 1)
        self.assertTrue(w.failed)

    def test_kernel_verity_fixture_if_available(self):
        payload = b"synthetic-only"*6000
        try:
            p = create_fixture(self.directory, 1, payload,
                               hashlib.sha256(payload).digest())
        except VerityUnavailable as exc:
            print("GEOCITIES_VERITY " + json.dumps(
                {"status": "unavailable", "errno": exc.errno}, sort_keys=True))
            self.skipTest("fs-verity unavailable or not permitted")
        w = Window(self.directory, [p])
        self.assertEqual(w.read(1, 65530, 32), payload[65530:65562])
        # No bytes written: attempt to open the synthetic sealed file for write.
        with self.assertRaises(PermissionError):
            fd = os.open(name_for(1), os.O_WRONLY, dir_fd=self.directory)
            os.close(fd)
        self.assertEqual(w.read(1, 0, 32), payload[:32])
        print("GEOCITIES_VERITY " + json.dumps(
            {"status": "synthetic-kernel-pass", "bytes": len(payload),
             "reopens": w.reads}, sort_keys=True))
