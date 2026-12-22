import os

from csm.arguments._c_native import c_api


def test_windows_loader_registers_dependency_directory(monkeypatch, tmp_path):
    directory = tmp_path / "win64"
    directory.mkdir()
    library_path = directory / "libcsm_arguments.x64.dll"
    library_path.write_bytes(b"MZ")
    events = []
    dll_directory_handle = object()
    library = object()

    def add_dll_directory(path):
        events.append(("directory", path))
        return dll_directory_handle

    def load_library(path):
        events.append(("load", path))
        return library

    monkeypatch.setattr(c_api, "_BIN_DIR", str(tmp_path))
    monkeypatch.setattr(c_api, "_LIBRARY", None)
    monkeypatch.setattr(c_api, "_DLL_DIRECTORY_HANDLE", None)
    monkeypatch.setattr(c_api, "_platform_library_names",
                        lambda: ("win64", "libcsm_arguments.x64.dll"))
    monkeypatch.setattr(c_api.sys, "platform", "win32")
    monkeypatch.setattr(c_api.os, "add_dll_directory",
                        add_dll_directory, raising=False)
    monkeypatch.setattr(c_api.ctypes, "CDLL", load_library)
    monkeypatch.setattr(c_api, "_bind", lambda loaded: loaded)

    assert c_api._library() is library
    assert events == [
        ("directory", os.fspath(directory)),
        ("load", os.fspath(library_path)),
    ]
    assert c_api._DLL_DIRECTORY_HANDLE is dll_directory_handle
