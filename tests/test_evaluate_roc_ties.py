"""E13-R2 (BL-100): the drawn ROC and CAP curves take tied scores as one threshold (ADR-0075: this file holds the rule).

A curve has one vertex per distinct score, the cumulative counts at the end of each group of ties, so a constant model
draws the diagonal and no curve depends on the order of the rows. The area statistics are the engine's and are not touched."""
from __future__ import annotations

import numpy as np
import pytest

from pipeline.stages import evaluate


def _old_vertices(p: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The vertices the code drew before the unit: one per row, in the stable order of the ranking."""
    y = np.asarray(y, dtype=int)
    ys = y[np.argsort(-np.asarray(p, dtype=float), kind="stable")]
    tpr = np.concatenate([[0], np.cumsum(ys)]) / max(1, y.sum())
    fpr = np.concatenate([[0], np.cumsum(1 - ys)]) / max(1, len(y) - y.sum())
    return fpr, tpr


def _mixed_sample(n: int = 200, seed: int = 3):
    rng = np.random.default_rng(seed)
    p = np.round(rng.uniform(size=n), 1)            # eleven distinct scores, ties everywhere
    y = (rng.uniform(size=n) < p).astype(int)
    return p, y


def test_roc_ties_constant_score_is_the_diagonal():
    y = np.array([1, 0, 0, 1, 0, 0, 0, 1, 0, 0])
    got = evaluate.roc_points(np.full(len(y), 0.05), y)
    assert got == {"fpr": [0.0, 1.0], "tpr": [0.0, 1.0]}
    cur = evaluate.curves(np.full(len(y), 0.05), y)
    assert cur["roc"] == {"fpr": [0.0, 1.0], "tpr": [0.0, 1.0]}
    assert cur["cap"]["population"] == [0.0, 1.0] and cur["cap"]["defaults"] == [0.0, 1.0]


def test_roc_ties_hand_computed_case():
    p = np.array([0.9, 0.9, 0.5, 0.5, 0.1])
    y = np.array([1, 0, 1, 1, 0])           # 3 defaults, 2 non-defaults
    roc = evaluate.roc_points(p, y)
    assert roc["fpr"] == [0.0, 0.5, 0.5, 1.0]
    assert roc["tpr"] == pytest.approx([0.0, 1 / 3, 1.0, 1.0], abs=1e-6)
    cap = evaluate.curves(p, y)["cap"]
    assert cap["population"] == pytest.approx([0.0, 0.4, 0.8, 1.0])
    assert cap["defaults"] == pytest.approx([0.0, 1 / 3, 1.0, 1.0], abs=1e-6)
    assert cap["default_rate"] == pytest.approx(0.6)


@pytest.mark.parametrize("seed", range(5))
def test_roc_ties_without_ties_equal_the_old_vertices(seed):
    rng = np.random.default_rng(seed)
    p = rng.permutation(500) / 500.0
    y = (rng.uniform(size=500) < p).astype(int)
    fpr, tpr = _old_vertices(p, y)
    fx, ty = evaluate._decimate(fpr, tpr, 101)
    got = evaluate.roc_points(p, y)
    assert got["fpr"] == fx and got["tpr"] == ty
    # before decimation too: n >= the vertex count keeps every vertex
    full = evaluate.roc_points(p, y, n=10_000)
    assert full["fpr"] == [round(float(v), 6) for v in fpr] and full["tpr"] == [round(float(v), 6) for v in tpr]


def test_roc_ties_the_row_order_does_not_matter():
    p, y = _mixed_sample()
    ref = evaluate.roc_points(p, y)
    ref_curves = evaluate.curves(p, y)
    for seed in range(5):
        perm = np.random.default_rng(seed).permutation(len(p))
        assert evaluate.roc_points(p[perm], y[perm]) == ref
        assert evaluate.curves(p[perm], y[perm]) == ref_curves
    # and the vertices are one per distinct score, plus the origin
    assert len(evaluate.roc_points(p, y, n=10_000)["fpr"]) == len(np.unique(p)) + 1


def test_roc_ties_a_tied_curve_is_a_straight_segment_between_scores():
    p = np.array([0.8] * 4 + [0.2] * 4)
    y = np.array([1, 0, 0, 1, 0, 0, 0, 1])
    roc = evaluate.roc_points(p, y)
    assert roc["fpr"] == pytest.approx([0.0, 0.4, 1.0], abs=1e-6)     # 2 of 5 non-defaults at the first score
    assert roc["tpr"] == pytest.approx([0.0, 2 / 3, 1.0], abs=1e-6)


@pytest.mark.parametrize("y", [np.zeros(6, dtype=int), np.ones(6, dtype=int)])
def test_roc_ties_a_sample_with_one_class_keeps_the_guard(y):
    p = np.array([0.9, 0.7, 0.7, 0.4, 0.2, 0.2])
    roc = evaluate.roc_points(p, y)
    # no division by zero: the missing class's rate stays 0 on every vertex (the old guard max(1, count))
    assert roc["fpr"][0] == 0.0 and roc["tpr"][0] == 0.0
    if y.sum() == 0:
        assert roc["tpr"] == [0.0] * len(roc["tpr"]) and roc["fpr"][-1] == 1.0
    else:
        assert roc["fpr"] == [0.0] * len(roc["fpr"]) and roc["tpr"][-1] == 1.0
    assert np.all(np.isfinite(roc["fpr"])) and np.all(np.isfinite(roc["tpr"]))


def test_roc_ties_decimation_keeps_the_first_and_the_last_vertex():
    rng = np.random.default_rng(11)
    p = rng.permutation(1000) / 1000.0
    y = (rng.uniform(size=1000) < p).astype(int)
    for n in (51, 101):
        roc = evaluate.roc_points(p, y, n)
        assert 2 <= len(roc["fpr"]) <= n
        assert (roc["fpr"][0], roc["tpr"][0]) == (0.0, 0.0)
        assert (roc["fpr"][-1], roc["tpr"][-1]) == (1.0, 1.0)
    cur = evaluate.curves(p, y)
    assert (cur["roc"]["fpr"][-1], cur["roc"]["tpr"][-1]) == (1.0, 1.0)
    assert (cur["cap"]["population"][-1], cur["cap"]["defaults"][-1]) == (1.0, 1.0)
