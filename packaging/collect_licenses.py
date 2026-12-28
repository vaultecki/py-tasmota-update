"""Write the license texts of all bundled third-party components into one file.

Has to run with the interpreter that gets bundled: Python packages are
resolved from its installed distributions, so the result always matches the
versions that are actually shipped. Fails if a license text is missing.
"""

from __future__ import annotations

import argparse
import re
import sysconfig
from importlib.metadata import Distribution, PackageNotFoundError, distribution
from pathlib import Path

LICENSES_DIR = Path(__file__).parent / "licenses"
RUNTIME_ROOTS = ["requests", "pynacl"]
LICENSE_FILE_RE = re.compile(r"\.dist-info/(.*/)?(LICEN[CS]E|COPYING|NOTICE)[^/]*$", re.IGNORECASE)


def collect_distributions(names: list[str]) -> dict[str, Distribution]:
    """Resolve ``names`` and their installed non-optional dependencies."""
    found: dict[str, Distribution] = {}
    pending = list(names)
    while pending:
        name = re.sub(r"[-_.]+", "-", pending.pop()).lower()
        if name in found:
            continue
        found[name] = distribution(name)
        for requirement in found[name].requires or []:
            match = re.match(r"[\w.-]+", requirement)
            if match is None or re.search(r"\bextra\s*==", requirement):
                continue
            try:
                distribution(match.group())
            except PackageNotFoundError:
                continue  # excluded by an environment marker
            pending.append(match.group())
    return dict(sorted(found.items()))


def distribution_section(name: str, dist: Distribution) -> tuple[str, str]:
    files = [f for f in dist.files or [] if LICENSE_FILE_RE.search(f.as_posix())]
    if not files:
        raise SystemExit(f"No license file found in distribution {name}")
    texts = [Path(str(dist.locate_file(f))).read_text(encoding="utf-8") for f in files]
    # Some licenses (e.g. MPL-2.0) require telling users where the source is.
    source = f"Source: https://pypi.org/project/{name}/{dist.version}/"
    return f"{name} {dist.version}", "\n\n".join([source, *texts])


def python_license() -> str:
    """The license installed with CPython (on Windows it also covers Tcl/Tk, OpenSSL, ...)."""
    candidates = [
        Path(sysconfig.get_config_var("installed_base")) / "LICENSE.txt",
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
    ]
    for path in candidates:
        if path.is_file():
            return path.read_text(encoding="utf-8")
    raise SystemExit(f"Python license not found, tried: {', '.join(map(str, candidates))}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--dist",
        action="append",
        default=[],
        help="additional distribution, without its dependencies",
    )
    parser.add_argument(
        "--file", action="append", default=[], metavar="NAME=PATH", help="additional license file"
    )
    args = parser.parse_args()

    sections = [
        (f"Python {sysconfig.get_config_var('py_version')}", python_license()),
        (
            "Software incorporated into Python",
            (LICENSES_DIR / "python-incorporated-software.rst").read_text(encoding="utf-8"),
        ),
        (
            "libffi (part of cffi)",
            (LICENSES_DIR / "libffi.txt").read_text(encoding="utf-8"),
        ),
    ]
    for entry in args.file:
        name, _, path = entry.partition("=")
        sections.append((name, Path(path).read_text(encoding="utf-8")))
    distributions = collect_distributions(RUNTIME_ROOTS)
    distributions |= {name: distribution(name) for name in args.dist}
    for name, dist in distributions.items():
        sections.append(distribution_section(name, dist))

    parts = ["tasmota-update bundles the following third-party software:\n"]
    parts += [f"  - {title}" for title, _ in sections]
    for title, text in sections:
        parts.append(f"\n{'=' * 78}\n{title}\n{'=' * 78}\n\n{text.strip()}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(parts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
