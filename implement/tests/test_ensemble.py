"""Test luật gộp ba mô hình (việc X-09, ``docs/specs/ensemble-protocol.md``).

Chạy trong implement/: python -m pytest tests/test_ensemble.py
"""

from __future__ import annotations

import itertools
import json

import pytest

from sbpvd.eval import ensemble as N


def _row(score, tau, *, node=1, run="r", seed=0, method="ssgnn"):
    return {"schema_version": "prediction-v1", "run_id": run, "method": method, "seed": seed, "graph_id": "g",
            "node_id": node, "file_path": "a.sol", "contract": "C",
            "span": {"start_line": 1, "start_col": 1, "end_line": 1, "end_col": 2}, "score": score,
            "pred": int(score >= tau), "threshold": tau}


def test_hand_worked_examples_of_the_protocol():
    taus = (0.9, 0.8, 0.6)
    score, pred = N.combine((0.95, 0.85, 0.10), taus)
    assert pred == 1 and N.logit(score) == pytest.approx(0.348, abs=1e-3)
    score, pred = N.combine((0.99, 0.70, 0.50), taus)
    assert pred == 0 and N.logit(score) == pytest.approx(-0.405, abs=1e-3)


def test_score_crosses_half_exactly_when_two_of_three_report():
    taus = (0.9740985035896301, 0.5, 1.0)
    values = (0.0, 1e-30, 0.4999999701976776, 0.5, 0.9740984439849854, 0.9740985035896301, 0.9999999403953552, 1.0)
    for scores in itertools.product(values, repeat=3):  # gồm điểm bão hòa 0, 1 và điểm sát ngưỡng một nấc float32
        score, pred = N.combine(scores, taus)
        votes = sum(s >= t for s, t in zip(scores, taus))
        assert pred == int(votes >= 2) == int(score >= N.THRESHOLD) and 0.0 <= score <= 1.0


def test_needs_an_odd_number_of_models():
    for n in (0, 1, 2, 4):
        with pytest.raises(N.EnsembleError):
            N.combine([0.5] * n, [0.5] * n)
    with pytest.raises(N.EnsembleError):
        N.combine([0.5] * 3, [0.5] * 2)


def test_files_are_combined_row_by_row_and_mismatch_is_refused(tmp_path):
    taus, table = (0.9, 0.8, 0.6), [(0.95, 0.85, 0.1), (0.99, 0.7, 0.5)]
    paths = []
    for i, tau in enumerate(taus):
        p = tmp_path / f"m{i}.jsonl"
        p.write_text("".join(json.dumps(_row(s[i], tau, node=k + 1, run=f"r{i}", seed=i)) + "\n"
                             for k, s in enumerate(table)), encoding="utf-8")
        paths.append(p)
    out = tmp_path / "out" / "ens.jsonl"
    assert N.combine_files(paths, out, run_id="ens") == 2
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["pred"] for r in rows] == [1, 0] and {(r["run_id"], r["seed"], r["threshold"]) for r in rows} == {
        ("ens", 0, 0.5)}
    short = tmp_path / "short.jsonl"
    short.write_text(paths[2].read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    other = tmp_path / "other.jsonl"
    other.write_text("".join(json.dumps(_row(0.1, 0.6, node=k)) + "\n" for k in (1, 3)), encoding="utf-8")
    b2 = tmp_path / "b2.jsonl"
    b2.write_text("".join(json.dumps(_row(0.1, 0.6, node=k, method="b2")) + "\n" for k in (1, 2)), encoding="utf-8")
    for bad in (short, other, b2):
        dst = tmp_path / "bad.jsonl"
        with pytest.raises(N.EnsembleError):
            N.combine_files([paths[0], paths[1], bad], dst, run_id="ens")
        assert not dst.exists() and not list(tmp_path.glob("*.tmp"))


def test_definition_hash_follows_members_and_thresholds():
    members = [{"run_id": f"r{i}", "seed": i, "checkpoint_path": f"runs/r{i}/checkpoint.pt", "checkpoint_sha256": f"{i}",
                "threshold": 0.9} for i in range(3)]
    doc = N.definition(members)
    assert N.definition_hash({**doc, "threshold_contract": 0.7}) == N.definition_hash(doc)  # τ_c chọn sau trên val
    moved = [{**m, "checkpoint_path": "x"} for m in members]
    assert N.definition_hash(N.definition(moved)) == N.definition_hash(doc)
    assert N.definition_hash(N.definition([{**members[0], "threshold": 0.8}, *members[1:]])) != N.definition_hash(doc)
