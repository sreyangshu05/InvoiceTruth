from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from invoicetruth.document import malware
from invoicetruth.document.malware import ScannerUnavailableError, WindowsDefenderScanner


def test_windows_defender_marks_clean_only_after_two_healthy_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "MpCmdRun.exe"
    executable.touch()
    monkeypatch.setattr(malware, "_is_windows", lambda: True)
    calls: list[list[str]] = []

    def run(args, **_kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="Scan finished.", stderr="")

    monkeypatch.setattr(malware.subprocess, "run", run)
    scanner = WindowsDefenderScanner(str(executable), str(tmp_path))
    health_checks = []
    monkeypatch.setattr(scanner, "_check_health", lambda: health_checks.append(True))

    verdict = scanner.scan(b"safe test data")

    assert verdict.status == "clean"
    scan_call = next(call for call in calls if "-Scan" in call)
    assert "-DisableRemediation" in scan_call
    assert not Path(scan_call[scan_call.index("-File") + 1]).exists()
    assert len(health_checks) == 2


def test_windows_defender_rejects_a_detection_or_scan_error(tmp_path: Path, monkeypatch) -> None:
    executable = tmp_path / "MpCmdRun.exe"
    executable.touch()
    monkeypatch.setattr(malware, "_is_windows", lambda: True)

    monkeypatch.setattr(
        malware.subprocess,
        "run",
        lambda *_args, **_kwargs: SimpleNamespace(
            returncode=2, stdout="detection or scan error", stderr=""
        ),
    )
    scanner = WindowsDefenderScanner(str(executable), str(tmp_path))
    monkeypatch.setattr(scanner, "_check_health", lambda: None)

    with pytest.raises(ScannerUnavailableError):
        scanner.scan(b"blocked data")


def test_windows_defender_fails_closed_when_protection_is_disabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = tmp_path / "MpCmdRun.exe"
    executable.touch()
    monkeypatch.setattr(malware, "_is_windows", lambda: True)
    monkeypatch.setattr(malware, "_defender_service_running", lambda: False)
    scanner = WindowsDefenderScanner(str(executable), str(tmp_path))

    with pytest.raises(ScannerUnavailableError, match="service is not running"):
        scanner._check_health()


def test_windows_defender_rejects_stale_signatures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(malware, "_defender_service_running", lambda: True)
    monkeypatch.setattr(
        malware,
        "_defender_signature_updated_at",
        lambda: datetime(2020, 1, 1, tzinfo=UTC),
    )

    with pytest.raises(ScannerUnavailableError, match="signatures are stale"):
        WindowsDefenderScanner("unused", "unused", max_signature_age_hours=1)._check_health()
