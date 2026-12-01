"""``:requires:`` lines on the cover: extra pip packages a deck's plots need.

    ##### My Lecture
    :author: A. Author
    :requires: pyscf, ase>=3.22

Inside the Docker image (``$AUTOSLIDE_EXTRA`` set) missing requirements are
pip-installed into that prefix, a named volume that persists between runs, so
each package is installed once. A constraints file pins everything the image
ships, so a requirement cannot swap out e.g. the numpy autoslide relies on.
Outside the image nothing is installed; missing packages only cause a warning.
"""

import importlib
import os
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from typing import List

PREFIX = ":requires:"
CONSTRAINTS = "/opt/autoslide/constraints.txt"


def parse_requirements(markdown: str) -> List[str]:
    """All comma-separated entries of every ``:requires:`` line, in order."""
    found: List[str] = []
    for line in markdown.splitlines():
        line = line.strip()
        if line.startswith(PREFIX):
            for item in line[len(PREFIX):].split(","):
                item = item.strip()
                if item and item not in found:
                    found.append(item)
    return found


def missing_requirements(requirements: List[str]) -> List[str]:
    """Requirements not satisfied by the installed distributions."""
    from packaging.requirements import Requirement

    missing = []
    for text in requirements:
        requirement = Requirement(text)
        try:
            installed = version(requirement.name)
        except PackageNotFoundError:
            missing.append(text)
            continue
        if requirement.specifier and not requirement.specifier.contains(
            installed, prereleases=True
        ):
            missing.append(text)
    return missing


def ensure_requirements(markdown: str) -> None:
    requirements = parse_requirements(markdown)
    if not requirements:
        return
    missing = missing_requirements(requirements)
    if not missing:
        return

    prefix = os.environ.get("AUTOSLIDE_EXTRA")
    if not prefix:
        print(
            f"Warning: required packages not installed: {', '.join(missing)}",
            file=sys.stderr,
        )
        return

    print(f"Installing required packages: {', '.join(missing)}", file=sys.stderr)
    command = [
        sys.executable, "-m", "pip", "install",
        "--prefix", prefix,
        "--no-cache-dir",
        "--disable-pip-version-check",
        "--no-warn-script-location",
        "--root-user-action", "ignore",
    ]
    if os.path.exists(CONSTRAINTS):
        command += ["--constraint", CONSTRAINTS]
    if subprocess.run(command + missing).returncode != 0:
        sys.exit(f"Could not install {', '.join(missing)}")
    importlib.invalidate_caches()
    if not os.path.ismount(prefix):
        print(
            "Note: packages were installed into a throwaway container. Add "
            f"'-v autoslide-pkgs:{prefix}' to keep them between runs.",
            file=sys.stderr,
        )
