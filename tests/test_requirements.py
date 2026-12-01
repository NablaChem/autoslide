from pathlib import Path

from autoslide import launcher
from autoslide.renderer import cover_metadata
from autoslide.requirements import missing_requirements, parse_requirements


def test_requires_lines_are_split_and_merged():
    markdown = (
        "##### Talk\n"
        ":author: A. Author\n"
        ":requires: pyscf, ase>=3.22\n"
        ":requires: pyscf,  rdkit\n"
    )
    assert parse_requirements(markdown) == ["pyscf", "ase>=3.22", "rdkit"]


def test_no_requires_line():
    assert parse_requirements("##### Talk\n:author: A. Author\n") == []


def test_requires_is_a_cover_field_not_text(parse):
    slides = parse("##### Talk\n:author: A. Author\n:requires: pyscf\n")
    cover = cover_metadata(slides[0])
    assert cover.author == "A. Author"
    assert cover.requires == "pyscf"


def test_missing_requirements():
    assert missing_requirements(["jinja2"]) == []
    assert missing_requirements(["jinja2<1"]) == ["jinja2<1"]
    assert missing_requirements(["no-such-package-autoslide"]) == [
        "no-such-package-autoslide"
    ]


def test_container_path_inside_and_outside(tmp_path):
    (tmp_path / "talks").mkdir()
    assert launcher._container_path(str(tmp_path / "talks" / "a.md"), tmp_path) == "talks/a.md"
    assert launcher._container_path(str(tmp_path.parent / "a.md"), tmp_path) is None


def test_build_context_skips_caches_and_hidden_files():
    files = [p.relative_to(launcher.PACKAGE_DIR) for p in launcher._package_files()]
    assert Path("docker/Dockerfile") in files
    assert Path("templates/preamble.tex.j2") in files
    assert not any("__pycache__" in p.parts or p.name.startswith(".") for p in files)


def test_nodocker_runs_cli_in_process(monkeypatch):
    calls = []
    monkeypatch.setattr("autoslide.cli.main", lambda **kw: calls.append(kw))
    monkeypatch.setattr(launcher, "_check_docker", lambda: calls.append("docker"))
    launcher.main(["--nodocker", "talk.md", "--poster"])
    assert calls == [{"args": ["talk.md", "--poster"], "prog_name": "autoslide"}]
