"""Wrapping annotated substrings in \\tikzmarknode must keep the equation valid LaTeX."""

import re

import pytest

from autoslide.equations import create_tikzmarknode_equation_new

# A sub-/superscript marker directly followed by a node wrapper: TeX takes only
# the next token (\tikzmarknode) as the script argument and fails to compile.
UNBRACED_SCRIPT_NODE = re.compile(r"[_^]\s*\\tikzmarknode")


def _wrap(equation, specs):
    result, _, _ = create_tikzmarknode_equation_new(equation, specs, 0)
    return result


@pytest.mark.parametrize("marker", ["_", "^", "_ "])
def test_braced_script_argument_stays_braced(marker):
    # Regression for case.md: [[ {i} ]] matching the subscript of \sum_{i}
    result = _wrap(rf"\sum{marker}{{i}} h_{{ii}}", [("{i}", "Elektron"), ("h_{ii}", "Term")])
    assert not UNBRACED_SCRIPT_NODE.search(result)
    assert rf"\sum{marker}{{\tikzmarknode" in result


def test_case_md_energy_expression():
    equation = (
        r"E = \langle\Phi_\mathrm{SD}|\hat H|\Phi_\mathrm{SD}\rangle = \sum_{i} h_{ii}"
        r" + \frac{1}{2}\sum_{i,j}\left(J_{ij} - K_{ij}\right)"
    )
    specs = [("{i}", "Elektron"), ("h_{ii}", "Einteilchenterm"),
             ("J_{ij}", "Coulomb-Term"), ("K_{ij}", "Austausch-Term")]
    result = _wrap(equation, specs)
    assert not UNBRACED_SCRIPT_NODE.search(result)
    assert result.count(r"\tikzmarknode") == 4


def test_non_script_match_is_not_extra_braced():
    result = _wrap("a + b", [("b", "label")])
    assert result.startswith(r"a + \tikzmarknode")
