"""Regression tests for v0.2.1 Clausewitz click timing, unified _INPUT, and Escape handling."""

from __future__ import annotations

import ctypes
from pathlib import Path
import sys
import unittest
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_MODULES = _REPO_ROOT / "addon" / "appModules"
if str(_APP_MODULES) not in sys.path:
    sys.path.insert(0, str(_APP_MODULES))

from stellaris_platform import action_executor as ae
from stellaris_platform import win32_memory_backend as wmb


class TestV021InputAndActivation(unittest.TestCase):
    def test_unified_input_struct_size_x64(self) -> None:
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(wmb._INPUT), 40)
        self.assertIn("mi", [f[0] for f in wmb._INPUT_UNION._fields_])
        self.assertIn("ki", [f[0] for f in wmb._INPUT_UNION._fields_])
        self.assertIn("hi", [f[0] for f in wmb._INPUT_UNION._fields_])

    def test_send_key_vk_passes_genuine_input_pointer(self) -> None:
        captured: list[tuple[int, int, int]] = []

        def _fake_send_input(count: int, ptr, cb_size: int) -> int:
            # Guard against the v0.2.0 LP__KINPUT TypeError by validating the exact ctypes pointer type.
            ev = ctypes.cast(ptr, ctypes.POINTER(wmb._INPUT)).contents
            self.assertEqual(ev.type, wmb.INPUT_KEYBOARD)
            self.assertEqual(cb_size, ctypes.sizeof(wmb._INPUT))
            captured.append((ev.union.ki.wVk, ev.union.ki.wScan, ev.union.ki.dwFlags))
            return count

        def _fake_pid(hwnd: int, pid_ptr) -> int:
            ctypes.cast(pid_ptr, ctypes.POINTER(ctypes.wintypes.DWORD)).contents.value = 1234
            return 1

        fake_u32 = mock.MagicMock()
        fake_u32.GetWindowThreadProcessId.side_effect = _fake_pid
        fake_u32.MapVirtualKeyW.return_value = 0x01
        fake_u32.SendInput.side_effect = _fake_send_input

        ex = ae.Win32ActionExecutor(pid_getter=lambda: 1234, hwnd_getter=lambda: 555)
        with (
            mock.patch.object(ae, "_U32", fake_u32),
            mock.patch.object(ae, "is_valid_process_hwnd", return_value=True),
            mock.patch.object(ae, "_focus_window_strict", return_value=True),
            mock.patch.object(ae.time, "sleep"),
        ):
            ok, reason = ex.send_key_vk(ae.VK_ESCAPE)

        self.assertTrue(ok, reason)
        self.assertEqual(
            captured,
            [(ae.VK_ESCAPE, 0x01, 0), (ae.VK_ESCAPE, 0x01, wmb.KEYEVENTF_KEYUP)],
        )

    def test_send_escape_prefers_nvda_key_sender_and_falls_back(self) -> None:
        sent: list[str] = []
        ex_nvda = ae.Win32ActionExecutor(
            pid_getter=lambda: 1234,
            hwnd_getter=lambda: 555,
            nvda_key_sender=sent.append,
        )
        with mock.patch.object(ae.time, "sleep"):
            ok, reason = ex_nvda.send_escape()
        self.assertTrue(ok)
        self.assertEqual(reason, "sent_nvda_gesture(escape)")
        self.assertEqual(sent, ["escape"])

        ex_raw = ae.Win32ActionExecutor(pid_getter=lambda: 1234, hwnd_getter=lambda: 555)
        with mock.patch.object(ex_raw, "send_key_vk", return_value=(True, "fallback")) as m_vk:
            ok2, reason2 = ex_raw.send_escape()
        self.assertTrue(ok2)
        self.assertEqual(reason2, "fallback")
        m_vk.assert_called_once_with(ae.VK_ESCAPE)

    def test_resolve_hwnd_falls_back_when_cached_hwnd_invalid(self) -> None:
        ex = ae.Win32ActionExecutor(pid_getter=lambda: 4242, hwnd_getter=lambda: 111)
        with (
            mock.patch.object(ae, "is_valid_process_hwnd", return_value=False),
            mock.patch.object(ae, "find_process_hwnd", return_value=9999) as m_find,
        ):
            hwnd, pid = ex._resolve_hwnd()
        self.assertEqual((hwnd, pid), (9999, 4242))
        m_find.assert_called_once_with(4242)

    def test_send_single_left_click_clausewitz_sequence_and_postmessage_fallback(self) -> None:
        events: list[tuple] = []

        def _make_fake_u32(send_input_ret: int):
            u = mock.MagicMock()
            u.IsWindow.return_value = True
            u.IsWindowVisible.return_value = True

            def _get_pid(hwnd: int, pid_ptr) -> int:
                ctypes.cast(pid_ptr, ctypes.POINTER(ctypes.wintypes.DWORD)).contents.value = 777
                return 1

            u.GetWindowThreadProcessId.side_effect = _get_pid
            u.GetSystemMetrics.side_effect = lambda idx: {76: 0, 77: 0, 78: 1280, 79: 720, 0: 1280, 1: 720}.get(idx, 0)
            u.SetCursorPos.side_effect = lambda x, y: events.append(("cursor", x, y)) or True

            def _si(count: int, ptr, cb_size: int) -> int:
                ev = ctypes.cast(ptr, ctypes.POINTER(wmb._INPUT)).contents
                events.append(("sendinput", ev.union.mi.dwFlags))
                return send_input_ret

            u.SendInput.side_effect = _si
            u.PostMessageW.side_effect = lambda h, msg, wp, lp: events.append(("postmsg", msg, wp, lp)) or True
            return u

        fake_u32 = _make_fake_u32(send_input_ret=1)
        with (
            mock.patch.object(wmb, "_U32", fake_u32),
            mock.patch.object(wmb, "get_client_rect_size", return_value=(1280, 720)),
            mock.patch.object(wmb, "get_client_origin_screen", return_value=(10, 20)),
            mock.patch.object(wmb, "_focus_window_strict", return_value=True),
            mock.patch.object(wmb.time, "sleep", side_effect=lambda s: events.append(("sleep", round(s, 3)))),
        ):
            ok, reason = wmb.send_single_left_click(55, 220, 435, expected_pid=777)

        self.assertTrue(ok, reason)
        self.assertIn("via=sendinput", reason)
        self.assertEqual(events[0], ("cursor", 230, 455))
        self.assertEqual(events[1][0], "sendinput")
        self.assertTrue(events[1][1] & wmb.MOUSEEVENTF_MOVE)
        self.assertTrue(events[1][1] & wmb.MOUSEEVENTF_ABSOLUTE)
        self.assertEqual(events[2], ("sleep", 0.045))
        self.assertEqual(events[3][0], "sendinput")
        self.assertTrue(events[3][1] & wmb.MOUSEEVENTF_LEFTDOWN)
        self.assertEqual(events[4], ("sleep", 0.055))
        self.assertEqual(events[5][0], "sendinput")
        self.assertTrue(events[5][1] & wmb.MOUSEEVENTF_LEFTUP)
        self.assertEqual(events[6], ("sleep", 0.06))

        # Now verify PostMessageW fallback when SendInput returns 0
        events.clear()
        fake_u32_blocked = _make_fake_u32(send_input_ret=0)
        with (
            mock.patch.object(wmb, "_U32", fake_u32_blocked),
            mock.patch.object(wmb, "get_client_rect_size", return_value=(1280, 720)),
            mock.patch.object(wmb, "get_client_origin_screen", return_value=(0, 0)),
            mock.patch.object(wmb, "_focus_window_strict", return_value=True),
            mock.patch.object(wmb.time, "sleep", side_effect=lambda s: events.append(("sleep", round(s, 3)))),
        ):
            ok_fb, reason_fb = wmb.send_single_left_click(55, 220, 435, expected_pid=777)

        self.assertTrue(ok_fb, reason_fb)
        self.assertIn("via=postmessage", reason_fb)
        post_msgs = [e[1] for e in events if e[0] == "postmsg"]
        self.assertEqual(post_msgs, [wmb.WM_MOUSEMOVE, wmb.WM_LBUTTONDOWN, wmb.WM_LBUTTONUP])


if __name__ == "__main__":
    unittest.main()
