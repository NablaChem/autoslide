"""The ``autoslide`` command: runs autoslide inside its Docker image.

Standard library only, so installing the command pulls in no dependencies.
The image is built locally from this very package (its Dockerfile lives in
``docker/``) and tagged with a hash of the package contents, so any change to
autoslide - a new version or a local edit - triggers a rebuild on next use.
Docker's layer cache keeps that rebuild to the last few seconds-long layers.

The current directory is mounted as ``/work``: the generated ``*-autoslide``
directory, its cache and the PDF land there exactly as with a local install.
Packages a deck asks for with ``:requires:`` go into the named volume
``autoslide-pkgs`` and so survive between runs.
"""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

IMAGE = "autoslide"
VOLUME = "autoslide-pkgs"
PACKAGE_DIR = Path(__file__).resolve().parent
#: autoslide options whose value is a path that must be mapped into /work.
OPTIONS_WITH_PATH = ("--theme",)
#: autoslide options taking a value that is not a path.
OPTIONS_WITH_VALUE = ("--primary-color", "--accent-color")

USAGE = """\
usage: autoslide [--rebuild | --nodocker] MARKDOWN_FILE [autoslide options]

Runs autoslide in Docker. The markdown file must lie in or below the current
directory, which is mounted into the container.

  --rebuild   rebuild the Docker image before running
  --nodocker  run with the local toolchain instead (needs XeLaTeX, Graphviz,
              ... and `pip install "autoslide[native]"`)
  --help-cli  show the options of autoslide itself
"""


def run_locally(args: List[str]) -> None:
    """Run autoslide in this Python, without Docker."""
    try:
        from .cli import main as cli_main
    except ImportError as error:
        sys.exit(
            f"--nodocker needs autoslide's Python dependencies ({error.name} is "
            'missing): pip install "autoslide[native]"'
        )
    cli_main(args=args, prog_name="autoslide")


def _package_files() -> List[Path]:
    return sorted(
        path
        for path in PACKAGE_DIR.rglob("*")
        if path.is_file()
        and path.suffix != ".pyc"
        and not any(
            part == "__pycache__" or part.startswith(".")
            for part in path.relative_to(PACKAGE_DIR).parts
        )
    )


def image_tag() -> str:
    digest = hashlib.sha256()
    for path in _package_files():
        digest.update(path.relative_to(PACKAGE_DIR).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return f"{IMAGE}:{digest.hexdigest()[:12]}"


def _docker(*args: str, **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], **kwargs)


def _check_docker() -> None:
    if shutil.which("docker") is None:
        sys.exit("autoslide needs Docker: install Docker Desktop (or Docker Engine on Linux).")
    result = _docker("info", "--format", "{{.ServerVersion}}", capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit("Docker is installed but not running: start Docker Desktop and try again.")


def _image_exists(tag: str) -> bool:
    return _docker("image", "inspect", tag, capture_output=True).returncode == 0


def build_image(tag: str) -> None:
    print(f"Building Docker image {tag} (the first build takes a few minutes)...",
          file=sys.stderr)
    with tempfile.TemporaryDirectory() as context:
        target = Path(context) / "autoslide"
        for path in _package_files():
            destination = target / path.relative_to(PACKAGE_DIR)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
        result = _docker(
            "build",
            "--tag", tag,
            "--label", "org.autoslide.image=1",
            "--file", str(target / "docker" / "Dockerfile"),
            context,
        )
    if result.returncode != 0:
        sys.exit("Building the Docker image failed.")
    _remove_old_images(tag)


def _remove_old_images(keep: str) -> None:
    listed = _docker(
        "image", "ls", IMAGE, "--format", "{{.Repository}}:{{.Tag}}",
        capture_output=True, text=True,
    )
    for tag in listed.stdout.split():
        if tag != keep:
            _docker("image", "rm", tag, capture_output=True)


def _container_path(argument: str, cwd: Path) -> Optional[str]:
    """``argument`` as a path inside ``/work``, or None if it is outside cwd."""
    try:
        relative = Path(argument).resolve().relative_to(cwd)
    except ValueError:
        return None
    return relative.as_posix()


def container_args(args: List[str], cwd: Path) -> List[str]:
    """``args`` with the markdown file and ``--theme`` paths mapped into /work."""
    args = list(args)

    def to_container(arg: str) -> str:
        inside = _container_path(arg, cwd)
        if inside is None:
            sys.exit(
                f"{arg} is outside the current directory; run autoslide from "
                "a directory that contains it."
            )
        return inside

    markdown_done = False
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in OPTIONS_WITH_PATH and index + 1 < len(args):
            args[index + 1] = to_container(args[index + 1])
            index += 2
            continue
        if arg.startswith("--theme="):
            args[index] = "--theme=" + to_container(arg[len("--theme="):])
        elif arg in OPTIONS_WITH_VALUE:
            index += 1  # skip the value
        elif not arg.startswith("-") and not markdown_done:
            args[index] = to_container(arg)
            markdown_done = True
        index += 1
    return args


def main(argv: Optional[List[str]] = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(USAGE)
        return

    rebuild = "--rebuild" in args
    nodocker = "--nodocker" in args
    args = [arg for arg in args if arg not in ("--rebuild", "--nodocker")]
    if "--help-cli" in args:
        args = ["--help"]

    if nodocker:
        run_locally(args)
        return

    args = container_args(args, Path.cwd().resolve())

    _check_docker()
    tag = image_tag()
    if rebuild or not _image_exists(tag):
        build_image(tag)

    command = ["docker", "run", "--rm", "--init"]
    if sys.stdin.isatty() and sys.stdout.isatty():
        command.append("-t")
    if hasattr(os, "getuid") and sys.platform.startswith("linux"):
        # Docker Desktop (macOS, Windows) maps file ownership by itself.
        command += ["--user", f"{os.getuid()}:{os.getgid()}"]
    command += [
        "--volume", f"{cwd}:/work",
        "--volume", f"{VOLUME}:/opt/extra",
        tag,
        *args,
    ]
    sys.exit(subprocess.run(command).returncode)


if __name__ == "__main__":
    main()
