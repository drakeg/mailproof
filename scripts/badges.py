#!/usr/bin/env python3
"""Conservative, idempotent README badge generation (stdlib only)."""
from __future__ import annotations
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

START = "<!-- madmallard-badges:start -->"
END = "<!-- madmallard-badges:end -->"
TECH = {
    "Python": ("Python", "3776AB", "python"),
    "JavaScript": ("JavaScript", "F7DF1E", "javascript"),
    "TypeScript": ("TypeScript", "3178C6", "typescript"),
    "Go": ("Go", "00ADD8", "go"),
    "Rust": ("Rust", "000000", "rust"),
    "Docker": ("Docker", "2496ED", "docker"),
    "Docker Compose": ("Docker Compose", "2496ED", "docker"),
    "Terraform": ("Terraform", "844FBA", "terraform"),
    "Next.js": ("Next.js", "000000", "nextdotjs"),
    "Django": ("Django", "092E20", "django"),
    "FastAPI": ("FastAPI", "009688", "fastapi"),
    "React": ("React", "149ECA", "react"),
    "PostgreSQL": ("PostgreSQL", "4169E1", "postgresql"),
    "MariaDB": ("MariaDB", "003545", "mariadb"),
    "Vercel": ("Vercel", "000000", "vercel"),
    "GitHub Pages": ("GitHub Pages", "222222", "githubpages"),
    "Vue": ("Vue.js", "4FC08D", "vuedotjs"),
    "Svelte": ("Svelte", "FF3E00", "svelte"),
}
LICENSE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING")
MANIFESTS = ("package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml")
BADGE = "https://img.shields.io/badge/"

def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""

def cmd(*args: str, cwd: Path) -> str:
    try:
        p = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=10, check=False)
        return p.stdout.strip() if p.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""

def repository(root: Path) -> str | None:
    origin = cmd("git", "remote", "get-url", "origin", cwd=root)
    match = re.search(r"(?:github\.com[:/])([\w.-]+/[\w.-]+?)(?:\.git)?$", origin)
    return match.group(1) if match else None

def detected(root: Path) -> list[str]:
    found: set[str] = set()
    names = {p.name.lower() for p in root.iterdir()} if root.is_dir() else set()
    if any((root / n).exists() for n in ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile")):
        found.add("Python")
    if (root / "go.mod").exists(): found.add("Go")
    if (root / "Cargo.toml").exists(): found.add("Rust")
    if any(n.startswith("dockerfile") for n in names): found.add("Docker")
    if any((root / n).exists() for n in ("compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml")):
        found.update(("Docker", "Docker Compose"))
    if any(root.glob("*.tf")): found.add("Terraform")
    if (root / "vercel.json").exists(): found.add("Vercel")
    # A Pages workflow is deployment configuration; a GitHub Pages mention in prose is not.
    for wf in workflows(root):
        body = read(wf)
        if re.search(r"(?m)^\s*(?:-?\s*uses:\s*actions/deploy-pages@|environment:\s*github-pages\s*$)", body):
            found.add("GitHub Pages")
    pkg = read(root / "package.json")
    if pkg:
        try:
            obj = json.loads(pkg)
        except json.JSONDecodeError:
            obj = {}
        deps = {**obj.get("dependencies", {}), **obj.get("devDependencies", {})} if isinstance(obj, dict) else {}
        if (root / "tsconfig.json").exists() or "typescript" in deps: found.add("TypeScript")
        else: found.add("JavaScript")
        for name, signal in (("Next.js", "next"), ("React", "react"), ("Vue", "vue"), ("Svelte", "svelte")):
            if signal in deps: found.add(name)
    py = "\n".join(read(root / n) for n in ("pyproject.toml", "requirements.txt"))
    # pyproject.toml may express dependencies as a PEP 621 list of quoted strings.
    # Match packages only at the beginning of a requirement, not arbitrary prose.
    requirements = read(root / "requirements.txt")
    pyproject = read(root / "pyproject.toml")
    for name in ("Django", "FastAPI"):
        pattern = rf"(?im)^\s*{name}\s*(?:[=<>!~\[]|$)"
        if re.search(pattern, requirements) or re.search(rf'(?im)^\s*["\']{name}(?:[=<>!~\[]|["\'])', pyproject):
            found.add(name)
    # Database identification requires explicit local configuration; docs alone are not proof.
    configs = "\n".join(read(root / n) for n in ("compose.yml", "compose.yaml", "docker-compose.yml", "docker-compose.yaml"))
    for name, pattern in (("PostgreSQL", r"(?im)^\s*image:\s*['\"]?postgres(?::|@|['\"]?\s*$)"),
                          ("MariaDB", r"(?im)^\s*image:\s*['\"]?mariadb(?::|@|['\"]?\s*$)")):
        if re.search(pattern, configs): found.add(name)
    return sorted(found)

# Only display package versions backed by a committed npm lockfile.
# These are resolution versions, NOT claims about a running deployment.
NPM_PACKAGES = {
    "next": "Next.js",
    "react": "React",
    "vue": "Vue",
    "svelte": "Svelte",
    "typescript": "TypeScript",
}


def locked_versions(root: Path) -> dict[str, str]:
    """Exact npm resolutions in package-lock v2/v3, never manifest ranges."""
    try:
        manifest = json.loads(read(root / "package.json"))
        lock = json.loads(read(root / "package-lock.json"))
    except (ValueError, TypeError):
        return {}
    if not isinstance(manifest, dict) or not isinstance(lock, dict):
        return {}
    if lock.get("lockfileVersion") not in (2, 3):
        return {}
    packages = lock.get("packages")
    if not isinstance(packages, dict) or not isinstance(packages.get(""), dict):
        return {}
    root_lock = packages[""]
    results: dict[str, str] = {}
    for package, label in NPM_PACKAGES.items():
        requested = next(
            (deps[package] for kind in ("dependencies", "devDependencies")
             for deps in [manifest.get(kind)]
             if isinstance(deps, dict) and isinstance(deps.get(package), str)),
            None,
        )
        declared = next(
            (deps[package] for kind in ("dependencies", "devDependencies")
             for deps in [root_lock.get(kind)]
             if isinstance(deps, dict) and isinstance(deps.get(package), str)),
            None,
        )
        resolution = packages.get("node_modules/" + package)
        if not requested or requested != declared or not isinstance(resolution, dict):
            continue
        version = resolution.get("version")
        if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", version):
            results[label] = version
    return results


def shield(label: str, color: str, logo: str) -> str:
    path = quote(label, safe="").replace("-", "--")
    return f"{BADGE}{path}-{color}?logo={logo}&logoColor=white"

def workflows(root: Path) -> list[Path]:
    folder = root / ".github" / "workflows"
    return sorted(p for p in folder.glob("*") if p.suffix in (".yml", ".yaml") and p.is_file()) if folder.exists() else []

def generate(root: Path) -> str:
    slug = repository(root)
    lines: list[str] = []
    first = []
    versions = locked_versions(root)
    for name in detected(root):
        label, color, logo = TECH[name]
        shown = f"{label} {versions[name]} (locked)" if name in versions else label
        first.append(f"![{shown}]({shield(shown, color, logo)})")
    if first: lines.append(" ".join(first))
    second = []
    if slug:
        for workflow in workflows(root):
            # Official dynamic badge, with path escaped for URL use.
            path = quote(workflow.name, safe="")
            url = f"https://github.com/{slug}/actions/workflows/{path}"
            second.append(f"[![{workflow.stem}](https://github.com/{slug}/actions/workflows/{path}/badge.svg)]({url})")
        license_name = next((p for p in LICENSE_FILES if (root / p).is_file()), None)
        if license_name and re.search(
            r"(?i)(MIT License|Apache License|GNU GENERAL PUBLIC LICENSE|BSD [23]-Clause|Mozilla Public License|ISC License|Eclipse Public License|Creative Commons)",
            read(root / license_name),
        ):
            second.append(f"[![License](https://img.shields.io/github/license/{slug})](https://github.com/{slug}/blob/HEAD/{license_name})")
        # Releases badge only after independently verifying an actual published release.
        if cmd("gh", "release", "view", "--repo", slug, "--json", "tagName", "--jq", ".tagName", cwd=root):
            second.append(f"[![Release](https://img.shields.io/github/v/release/{slug})](https://github.com/{slug}/releases/latest)")
        second.extend([
            f"[![Issues](https://img.shields.io/github/issues/{slug})](https://github.com/{slug}/issues)",
            f"[![Pull requests](https://img.shields.io/github/issues-pr/{slug})](https://github.com/{slug}/pulls)",
        ])
    if second: lines.append(" ".join(second))
    return START + "\n" + "\n\n".join(lines) + "\n" + END

def apply(root: Path, *, write: bool) -> tuple[bool, str]:
    target = root / "README.md"
    if not target.is_file():
        raise ValueError(f"{root}: README.md missing; refusing to create or replace it")
    original = read(target)
    block = generate(root)
    if original.count(START) != original.count(END) or original.count(START) > 1:
        raise ValueError(f"{root}: malformed or duplicate badge markers; manual repair required")
    if START in original:
        updated = original[:original.index(START)] + block + original[original.index(END) + len(END):]
    else:
        lines = original.splitlines(keepends=True)
        heading = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
        if heading is None: raise ValueError(f"{root}: README has no H1; refusing to guess placement")
        lines.insert(heading + 1, "\n" + block + "\n")
        updated = "".join(lines)
    if updated == original: return False, "unchanged"
    if write: target.write_text(updated, encoding="utf-8")
    return True, ("updated" if write else "would update")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", action="append", default=[], help="Local repository path (repeatable)")
    parser.add_argument("--mode", choices=["dry-run", "write", "check"], default="dry-run")
    args = parser.parse_args()
    failed = False
    for path in args.repo or ["."]:
        root = Path(path).expanduser().resolve()
        try:
            changed, outcome = apply(root, write=args.mode == "write")
            print(f"{root}: {outcome}")
            if changed and args.mode == "check": failed = True
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            failed = True
    return 1 if failed else 0

if __name__ == "__main__": raise SystemExit(main())