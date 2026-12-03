"""E29 (1.02.000, E13-R-b): a finding's evidence can cite the rate of ONE rule of a simulation row, ``rate:<row key>#<rule>``.

An id without the suffix keeps its meaning (the row, shown at the rail's level). The F-PSI-BANDS finding cites, for each of its two
shifts, the fixed band's rate and the chi-square benchmark's rate at 5 %, so the reader sees the two rates its sentence compares.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from pipeline.core import manifest as m  # noqa: E402

ROW = {"key": "stability.psi@s0.2", "rates": {"p<0.05": {}, "p<0.01": {}, "metric>0.25": {}}}
STUDY = {"key": "market.duration_test#1@null", "rates": {"p<0.05": {}}}  # a row key holds a '#' of its own
OUTPUTS = {"simulations": [ROW, STUDY]}


def _check(evidence: list[str], outputs=OUTPUTS) -> None:
    finding = {"id": "F-X", "severity": "S2", "status": "accepted", "title": {"en": "t", "es": "t"}, "evidence": evidence}
    m._check_findings([finding], set(), "C22/x", m._rate_keys(outputs))


def test_a_suffixed_id_is_valid_when_the_row_holds_the_rule():
    _check(["rate:stability.psi@s0.2#metric>0.25", "rate:stability.psi@s0.2#p<0.05", "rate:stability.psi@s0.2"])


@pytest.mark.parametrize("evidence, words", [
    ("rate:stability.psi@s0.2#metric>0.9", "metric>0.9"),     # a rule the row does not hold
    ("rate:stability.psi@s0.2#", "empty rule"),                # an empty rule
    ("rate:stability.psi@s0.2#p<0.05#p<0.01", "second '#'"),   # a second #
    ("rate:stability.nothing@s0.2#p<0.05", "stability.nothing@s0.2"),  # a row that does not exist
])
def test_a_malformed_or_unknown_suffix_is_refused_with_a_message_naming_the_id(evidence, words):
    with pytest.raises(m.ContractViolation) as e:
        _check([evidence])
    assert evidence in str(e.value) and words in str(e.value)


def test_a_row_key_with_its_own_hash_is_a_row_and_can_carry_a_rule():
    assert m.split_rate_id("rate:market.duration_test#1@null") == ("market.duration_test#1@null", None)
    assert m.split_rate_id("rate:market.duration_test#1@null#p<0.05") == ("market.duration_test#1@null", "p<0.05")
    _check(["rate:market.duration_test#1@null", "rate:market.duration_test#1@null#p<0.05"])


def test_an_id_without_a_suffix_is_judged_as_before():
    _check(["rate:stability.psi@s0.2"])
    with pytest.raises(m.ContractViolation, match="cites rates not in this artifact"):
        _check(["rate:stability.psi@s9"])


def test_f_psi_bands_cites_the_band_then_the_benchmark_for_each_shift():
    from pipeline.cases import c22_validator as v

    band = v._psi_rules()[1].label
    assert band == "metric>0.25"  # the rule the builder records (Book.run keeps each rule under its label)
    f = v.psi_bands_finding()
    assert f["id"] == "F-PSI-BANDS"
    assert f["evidence"] == [
        f"rate:stability.psi@s0.2#{band}", f"rate:stability.psi@s0.2#{v.RULES[0]}",
        f"rate:stability.psi@s0.1#{band}", f"rate:stability.psi@s0.1#{v.RULES[0]}",
    ]
    rates = {r: {} for r in (*v.RULES, *(x.label for x in v._psi_rules()))}
    outputs = {"simulations": [{"key": f"stability.psi@s{s:g}", "rates": rates} for s in v.DRIFT]}
    m._check_findings([f], set(), "C22/drift", m._rate_keys(outputs))  # the manifest accepts it


def test_the_design_text_states_the_grammar():
    root = Path(__file__).resolve().parents[1] / "docs" / "design" / "features" / "c22-validator" / "requirements.md"
    assert "rate:<key>#<rule>" in root.read_text(encoding="utf-8")
