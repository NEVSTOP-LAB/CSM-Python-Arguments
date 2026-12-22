"""上游原生库同步工作流的隔离测试。"""

import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
SHA = "bcb98264c853984bbc92ae014eac67df810fac4a"
FILES = {
    "win32/libcsm_arguments.x86.dll": b"MZ-x86",
    "win64/libcsm_arguments.x64.dll": b"MZ-x64",
    "linux64/libcsm_arguments.x64.so": b"\x7fELF-x64",
    "linux-arm64/libcsm_arguments.arm64.so": b"\x7fELF-arm64",
    "win32/csm_massdata.x86.dll": b"MZ-massdata-x86",
    "win64/csm_massdata.x64.dll": b"MZ-massdata-x64",
    "linux64/libcsm_massdata.x64.so.1": b"\x7fELF-massdata-x64",
    "linux-arm64/libcsm_massdata.arm64.so.1": b"\x7fELF-massdata-arm64",
}


def _run_sync(tmp_path, version="0.2.2", old_sha=SHA, missing=None, changed=None):
    repo = tmp_path / "repo"
    source = tmp_path / "upstream"
    repo.mkdir()
    (source / "lib").mkdir(parents=True)
    header = source / "include" / "csm_arguments" / "base.h"
    header.parent.mkdir(parents=True)
    header.write_text(
        "#define CSM_ARGUMENTS_VERSION_MAJOR 0\n"
        "#define CSM_ARGUMENTS_VERSION_MINOR 2\n"
        "#define CSM_ARGUMENTS_VERSION_PATCH 2\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text(
        '[project]\nversion = "%s"\n' % version, encoding="utf-8")
    api = repo / "src" / "csm" / "arguments" / "_c_native" / "c_api.py"
    api.parent.mkdir(parents=True)
    api.write_text('UPSTREAM_COMMIT = "%s"\n' % old_sha, encoding="utf-8")
    (repo / "README.md").write_text(
        "[`%s`](https://github.com/NEVSTOP-LAB/CSM-C-Arguments/commit/%s)\n"
        % (old_sha[:7], old_sha), encoding="utf-8")
    for path, content in FILES.items():
        target = api.parent / "bin" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        if path != missing:
            (source / "lib" / Path(path).name).write_bytes(
                content + b"-new" if path == changed else content)
    workflow = (ROOT / ".github" / "workflows" /
                "update-c-arguments-binaries.yml").read_text(encoding="utf-8")
    script = workflow.split("          python - <<'PY'\n", 1)[1].split(
        "          PY\n", 1)[0]
    script = "\n".join(line[10:] for line in script.splitlines())
    output = tmp_path / "output"
    env = dict(os.environ, SOURCE_DIR=str(source), UPSTREAM_SHA=SHA,
               UPSTREAM_REPO="NEVSTOP-LAB/CSM-C-Arguments", GITHUB_OUTPUT=str(output))
    subprocess.run([sys.executable, "-c", script], cwd=str(repo),
                   env=env, check=True, capture_output=True)
    return repo, output.read_text(encoding="utf-8")


def test_sync_no_changes(tmp_path):
    _, output = _run_sync(tmp_path)
    assert output == "changed=false\n"


def test_sync_version_and_commit(tmp_path):
    repo, output = _run_sync(tmp_path, version="0.2.1", old_sha="a" * 40)
    assert "changed=true\n" in output
    assert "new_version=0.2.2\n" in output
    assert 'version = "0.2.2"' in (repo / "pyproject.toml").read_text(encoding="utf-8")
    assert "[`bcb9826`]" in (repo / "README.md").read_text(encoding="utf-8")


def test_sync_version_only(tmp_path):
    repo, output = _run_sync(tmp_path, version="0.2.1")
    assert "changed=true\n" in output
    assert 'version = "0.2.2"' in (repo / "pyproject.toml").read_text(encoding="utf-8")


def test_sync_binary_without_bumping_version(tmp_path):
    repo, output = _run_sync(tmp_path, changed="linux64/libcsm_arguments.x64.so")
    assert "changed=true\n" in output
    assert "new_version=0.2.2\n" in output
    assert (repo / "src/csm/arguments/_c_native/bin/linux64/libcsm_arguments.x64.so"
            ).read_bytes() == b"\x7fELF-x64-new"
    assert 'version = "0.2.2"' in (repo / "pyproject.toml").read_text(encoding="utf-8")


def test_sync_massdata_dependency_binary(tmp_path):
    repo, output = _run_sync(tmp_path, changed="linux64/libcsm_massdata.x64.so.1")
    assert "changed=true\n" in output
    assert "new_version=0.2.2\n" in output
    assert (repo / "src/csm/arguments/_c_native/bin/linux64/libcsm_massdata.x64.so.1"
            ).read_bytes() == b"\x7fELF-massdata-x64-new"
    assert 'version = "0.2.2"' in (repo / "pyproject.toml").read_text(encoding="utf-8")


def test_sync_missing_binary_skips_everything(tmp_path):
    repo, output = _run_sync(tmp_path, version="0.2.1", missing="win32/csm_massdata.x86.dll")
    assert output == "changed=false\n"
    assert 'version = "0.2.1"' in (repo / "pyproject.toml").read_text(encoding="utf-8")
