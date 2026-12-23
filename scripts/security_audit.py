#!/usr/bin/env python3
"""Auditoría automatizada de seguridad antes de commits y pushes."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_EXTENSIONS = {
    ".env",
    ".pem",
    ".pfx",
    ".key",
    ".crt",
    ".p12",
    ".jks",
    ".keystore",
    ".exe",
    ".msi",
    ".dll",
    ".so",
    ".dylib",
    ".zip",
    ".7z",
    ".rar",
    ".pdf",
    ".log",
    ".pyc",
    ".pyo",
    ".session",
}

FORBIDDEN_PATH_PARTS = {
    "build",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

FORBIDDEN_BASENAME_PATTERNS = [
    re.compile(r"^\.env(\..+)?$", re.IGNORECASE),
    re.compile(r"^cookies?(\..+)?$", re.IGNORECASE),
    re.compile(r"^credentials.*\.json$", re.IGNORECASE),
    re.compile(r".*\.session$", re.IGNORECASE),
]

ALLOWED_SELF_PATHS = {
    "scripts/security_audit.py",
}

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Clave privada PEM", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("Token de GitHub", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("Token PAT de GitHub", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Clave de acceso AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Token de Slack", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    (
        "Asignación de credencial literal",
        re.compile(
            r"""(?i)\b(?:api_key|secret_key|access_token|private_key|auth_token)\b\s*[:=]\s*["']([^"'\s]{12,})["']"""
        ),
    ),
]


def _git_files(mode: str) -> list[str]:
    if mode == "staged":
        cmd = ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    else:
        cmd = ["git", "ls-files"]
    result = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _check_path(rel_path: str) -> list[str]:
    issues: list[str] = []
    normalized = rel_path.replace("\\", "/")
    path_obj = Path(normalized)

    for part in path_obj.parts[:-1]:
        if part in FORBIDDEN_PATH_PARTS:
            issues.append(f"Directorio prohibido: '{part}' en {normalized}")

    name = path_obj.name
    for pat in FORBIDDEN_BASENAME_PATTERNS:
        if pat.match(name):
            issues.append(f"Nombre de archivo prohibido: {normalized}")

    if path_obj.suffix.lower() in FORBIDDEN_EXTENSIONS:
        issues.append(f"Extensión prohibida ({path_obj.suffix}): {normalized}")

    return issues


def _is_binary(data: bytes) -> bool:
    return b"\x00" in data[:8192]


def _scan_file(rel_path: str, max_bytes: int) -> list[str]:
    issues = _check_path(rel_path)
    full_path = REPO_ROOT / rel_path
    if not full_path.is_file():
        return issues

    size = full_path.stat().st_size
    if size > max_bytes:
        size_mb = size / (1024 * 1024)
        limit_mb = max_bytes / (1024 * 1024)
        issues.append(f"Archivo demasiado grande ({size_mb:.2f} MB > {limit_mb:.2f} MB): {rel_path}")

    normalized = rel_path.replace("\\", "/")
    if normalized in ALLOWED_SELF_PATHS:
        return issues

    raw = full_path.read_bytes()
    if _is_binary(raw):
        return issues

    text = raw.decode("utf-8", errors="ignore")
    for line_no, line in enumerate(text.splitlines(), start=1):
        if "security-audit: ignore" in line:
            continue
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if match:
                issues.append(f"Posible secreto [{label}] en {rel_path}:{line_no}")
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Auditoría de seguridad previa a commit/push.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="Escanear archivos en staging (predeterminado).")
    group.add_argument("--all-tracked", action="store_true", help="Escanear todos los archivos versionados.")
    parser.add_argument("--max-mb", type=float, default=2.0, help="Tamaño máximo permitido por archivo en MB.")
    args = parser.parse_args(argv)

    mode = "all" if args.all_tracked else "staged"
    max_bytes = int(args.max_mb * 1024 * 1024)

    try:
        files = _git_files(mode)
    except subprocess.CalledProcessError as exc:
        print(f"[ERROR] No se pudo listar archivos de Git: {exc}", file=sys.stderr)
        return 2

    all_issues: list[str] = []
    for rel_path in files:
        all_issues.extend(_scan_file(rel_path, max_bytes))

    if all_issues:
        print(f"[BLOQUEADO] Auditoría de seguridad detectó {len(all_issues)} problema(s):", file=sys.stderr)
        for issue in all_issues:
            print(f"  - {issue}", file=sys.stderr)
        return 1

    scope_label = "archivos versionados" if mode == "all" else "archivos en staging"
    print(f"[OK] Auditoría de seguridad limpia: {len(files)} {scope_label} revisados (0 problemas).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
