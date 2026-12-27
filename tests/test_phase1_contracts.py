"""Architectural contract tests for Phase 1 (AST purity, schema, read-only, encoding)."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import unittest

_REPO_ROOT = Path(__file__).resolve().parent.parent
_CORE_DIR = _REPO_ROOT / "addon" / "appModules" / "stellaris_core"
_PLATFORM_DIR = _REPO_ROOT / "addon" / "appModules" / "stellaris_platform"
_TOOLS_DIR = _REPO_ROOT / "tools"
_TESTS_DIR = _REPO_ROOT / "tests"

_FORBIDDEN_CORE_IMPORTS = (
    "ctypes",
    "win32",
    "wx",
    "api",
    "ui",
    "speech",
    "braille",
    "tones",
    "nvda",
    "globalVars",
    "appModuleHandler",
    "scriptHandler",
    "stellaris_platform",
)


class TestPhase1Contracts(unittest.TestCase):
    def test_stellaris_core_ast_purity(self) -> None:
        py_files = sorted(_CORE_DIR.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 8)
        for path in py_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        for bad in _FORBIDDEN_CORE_IMPORTS:
                            self.assertFalse(
                                alias.name == bad or alias.name.startswith(f"{bad}."),
                                f"Forbidden import {alias.name} in {path}",
                            )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    for bad in _FORBIDDEN_CORE_IMPORTS:
                        self.assertFalse(
                            node.module == bad or node.module.startswith(f"{bad}."),
                            f"Forbidden from-import {node.module} in {path}",
                        )

    def test_oldgui_schema_single_source_of_truth(self) -> None:
        schema_path = _PLATFORM_DIR / "oldgui_schema.json"
        data = json.loads(schema_path.read_text(encoding="utf-8"))
        self.assertEqual(data["process_name"], "stellaris.exe")
        self.assertEqual(data["game_version"], "4.6.2")
        self.assertEqual(data["pe"]["time_date_stamp"], "0x6B12A621")
        self.assertEqual(data["pe"]["size_of_image"], "0x3A68000")
        self.assertEqual(data["globals_rva"]["g_pGui"], "0x339B5A8")
        self.assertEqual(data["globals_rva"]["g_pFrontEnd"], "0x335A3B8")
        self.assertEqual(data["widgets"]["checkbox"]["gui_object_offset"], "0x08")
        self.assertEqual(data["ccontainer_window"]["gui_object_offset"], "0x38")

    def test_win32_backend_is_strictly_read_only_memory(self) -> None:
        backend_path = _PLATFORM_DIR / "win32_memory_backend.py"
        text = backend_path.read_text(encoding="utf-8")
        for forbidden in ("WriteProcessMemory", "PROCESS_VM_WRITE", "PROCESS_ALL_ACCESS", "VirtualProtectEx"):
            self.assertNotIn(forbidden, text, f"Forbidden write API token {forbidden}")

    def test_new_files_utf8_no_bom_and_crlf(self) -> None:
        targets = (
            list(_CORE_DIR.rglob("*.py"))
            + list(_PLATFORM_DIR.rglob("*.py"))
            + list(_PLATFORM_DIR.rglob("*.json"))
            + [_REPO_ROOT / "addon" / "appModules" / "stellaris.py"]
            + [_REPO_ROOT / "addon" / "manifest.ini"]
            + [_REPO_ROOT / "addon" / "locale" / "it" / "manifest.ini"]
            + [_REPO_ROOT / "addon" / "locale" / "it" / "LC_MESSAGES" / "nvda.po"]
            + list((_REPO_ROOT / "scripts").glob("*.ps1"))
            + list(_TOOLS_DIR.glob("*.py"))
            + list(_TESTS_DIR.glob("*.py"))
        )
        self.assertGreater(len(targets), 18)
        for path in targets:
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), f"BOM found in {path}")
            bare_lf = raw.replace(b"\r\n", b"").find(b"\n")
            self.assertEqual(bare_lf, -1, f"Non-CRLF line ending found in {path}")

    def test_appmodule_router_line_budget(self) -> None:
        router = _REPO_ROOT / "addon" / "appModules" / "stellaris.py"
        lines = router.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 250, f"Router exceeded 250 lines: {len(lines)}")

    def test_manifest_and_scripts_present(self) -> None:
        self.assertTrue((_REPO_ROOT / "addon" / "manifest.ini").is_file())
        self.assertTrue((_REPO_ROOT / "addon" / "doc" / "it" / "readme.html").is_file())
        self.assertTrue((_REPO_ROOT / "addon" / "doc" / "en" / "readme.html").is_file())
        self.assertTrue((_REPO_ROOT / "scripts" / "deploy_nvda_addon.ps1").is_file())
        self.assertTrue((_REPO_ROOT / "scripts" / "build_nvda_addon_package.ps1").is_file())

    def test_nvda_package_import_simulation(self) -> None:
        """Simulate NVDA importing appModules.stellaris without addon/appModules on sys.path."""
        import subprocess
        import sys

        addon_dir = str(_REPO_ROOT / "addon")
        code = (
            "import sys, types; "
            f"sys.path[:] = [{addon_dir!r}, *[p for p in sys.path if 'appModules' not in p]]; "
            "mod_amh = types.ModuleType('appModuleHandler'); mod_amh.AppModule = object; "
            "sys.modules['appModuleHandler'] = mod_amh; "
            "mod_api = types.ModuleType('api'); mod_api.getForegroundObject = lambda: None; "
            "sys.modules['api'] = mod_api; "
            "mod_gui = types.ModuleType('gui'); mod_gui.mainFrame = None; sys.modules['gui'] = mod_gui; "
            "mod_log = types.ModuleType('logHandler'); mod_log.log = types.SimpleNamespace(info=lambda *a,**k:None, warning=lambda *a,**k:None, error=lambda *a,**k:None); "
            "sys.modules['logHandler'] = mod_log; "
            "mod_obj = types.ModuleType('NVDAObjects'); mod_obj.NVDAObject = object; sys.modules['NVDAObjects'] = mod_obj; "
            "mod_scr = types.ModuleType('scriptHandler'); mod_scr.script = (lambda **kw: (lambda f: f)); sys.modules['scriptHandler'] = mod_scr; "
            "mod_wx = types.ModuleType('wx'); mod_wx.Timer = object; mod_wx.EVT_TIMER = 1; mod_wx.CallAfter = lambda *a,**k:None; sys.modules['wx'] = mod_wx; "
            "import importlib; m = importlib.import_module('appModules.stellaris'); "
            "assert hasattr(m, 'AppModule')"
        )
        proc = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"NVDA import failed:\n{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
