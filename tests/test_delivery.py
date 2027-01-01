"""A slow extra cannot interrupt delivery after the child has taken some bytes."""
import os, signal, unittest
from unittest.mock import patch
import common, extras, probe, relay

class Delivery(unittest.TestCase):
    def test_short_write(self):
        with probe.Home() as h, patch.dict(os.environ, h.env, clear=True), patch.object(relay, "FAULTS", h.at + "/faults"):
            r = relay.Relay(["far"])
            r.extras = e = extras.Extras(r)
            r.out = lambda d: None
            r.fd = -1
            found = [(0, 0, "old")]
            clear = b"\x0b\x0b\x15\x15"
            for fail in (False, True):
                got = bytearray()
                def short_write(fd, d):
                    got.extend(d[:2])                      # the child took these before write returned
                    if signal.getitimer(signal.ITIMER_REAL)[0]:
                        r.guard.late()
                    return len(d[:2])
                def select_all():
                    if fail:
                        r.guard.late()
                    e.sel = found, 0
                e.select_all = select_all
                e.sel = found, 0
                r.guard.start()
                with patch.object(os, "write", short_write):
                    r.typed(b"first" + extras.ALL[0] + b"last")
                self.assertEqual(bytes(got), clear + b"first" + (b"" if fail else clear) + b"last")

    def test_drop_over_selection(self):
        with probe.Home() as h, patch.dict(os.environ, h.env, clear=True), patch.object(relay, "FAULTS", h.at + "/faults"):
            h.put("file", "")
            path = os.fsencode(h.at + "/file")
            r = relay.Relay(["far"], host="pretend")
            r.extras = e = extras.Extras(r)
            r.out = e.select_all = lambda *a: None
            clear = b"\x0b\x0b\x15\x15"
            for d, marked in ((relay.PASTE + path + relay.END, True), (path + extras.ALL[1] + b"tail", False)):
                got, starts = bytearray(), []
                r.send = got.extend
                e.sel = [(0, 0, "old")], 0
                with patch.object(extras.threading, "Thread") as worker:
                    worker.return_value.start.side_effect = lambda: starts.append(bytes(got))
                    r.guard.start()
                    r.typed(d)
                    self.assertEqual(starts, [clear])
                    worker.assert_called_once_with(target=e.carry, args=([os.fsdecode(path)], marked), daemon=True)
                self.assertEqual(bytes(got), clear if marked else clear + b"tail")
