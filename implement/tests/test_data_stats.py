"""Test cho thống kê dữ liệu (D-08): số đếm lại khớp manifest, dữ liệu sai khóa hay sai manifest bị từ chối, mẫu cho
Slither cố định theo seed, tóm tắt Slither và kiểm tra nhãn, báo cáo có mục "hạn chế nhãn" kèm số liệu."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from sbpvd.data import stats as D
from sbpvd.data.dedup_split import make_lock


def _graph(sid: str, labels: list[tuple[int, str | None]], solc: str = "0.8.12") -> dict:
    nodes = [{"id": 0, "kind": "ENTRY", "virtual": True, "label": -1, "call_kind": None,
              "ast": {"types": ["ENTRY"], "values": ["ENTRY"], "parent": [-1]}}]
    for i, (label, kind) in enumerate(labels, start=1):
        nodes.append({"id": i, "kind": "ExpressionStatement", "virtual": False, "label": label, "call_kind": kind,
                      "ast": {"types": ["ExpressionStatement"] * (i + 1), "values": [""] * (i + 1), "parent": [-1] * (i + 1)}})
    return {"graph_id": sid, "sample_id": sid, "file_path": f"data/raw/{sid.split('__')[0]}.sol", "solc_version": solc,
            "contract": "C", "function": sid.split("__")[-1], "nodes": nodes}


SPEC = {  # sample_id -> (tập, nhãn các câu lệnh, biến thể, nguồn neutral)
    "c1__C__f__strip": ("train", [(1, "external-call"), (0, None)], "stripped", None),
    "c1__C__g__orig": ("train", [(0, "external-call"), (0, None), (0, "transfer")], "original_unguarded",
                       "unguarded_in_sbp_contract"),
    "c2__C__h__orig": ("train", [(0, "low-level-call"), (0, None)], "original_unguarded", "contract_without_sbp"),
    "c3__C__k__orig": ("train", [(0, None)], "original_unguarded", "contract_without_sbp"),
    "c4__C__m__strip": ("val", [(1, "low-level-call"), (0, "external-call")], "stripped", None),
    "c5__C__n__orig": ("test", [(0, "external-call")], "original_unguarded", "contract_without_sbp"),
}


def _build(tmp: Path, spec: dict = SPEC) -> dict[str, Path]:
    splits = tmp / "splits"
    splits.mkdir()
    rows = {s: [] for s in ("train", "val", "test")}
    for sid, (split, labels, _, _) in spec.items():
        rows[split].append(_graph(sid, labels, solc="0.6.12" if split == "val" else "0.8.12"))
    for split, gs in rows.items():
        (splits / f"{split}.jsonl").write_text("".join(json.dumps(g) + "\n" for g in gs), encoding="utf-8")
    summary = {}
    for split, gs in rows.items():
        nodes = [n for g in gs for n in g["nodes"] if not n["virtual"]]
        summary[split] = {"groups": 1, "samples": len(gs), "contracts": len({g["sample_id"].split("__")[0] for g in gs}),
                          "statements": len(nodes), "positives": sum(n["label"] == 1 for n in nodes)}
    manifest = {"format": "split-v1", "config_hash": "x", "inputs": {}, "counts": {}, "splits": summary,
                "samples": {sid: v[0] for sid, v in spec.items()},
                "label_conflicts": [{"kept": "c1__C__f__strip", "copies": 4, "positive_copies": 1}]}
    (splits / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    lock = tmp / "lock.json"
    lock.write_text(json.dumps(make_lock(splits, "test-v1")), encoding="utf-8")
    samples = tmp / "samples.jsonl"
    samples.write_text("".join(json.dumps({"sample_id": sid, "contract_uid": sid.split("__")[0], "variant": v[2],
                                           "neutral_source": v[3], "source_dataset": "sbp_dataset",
                                           "sbp": [{"type": "R1a"}] if v[2] == "stripped" else []}) + "\n"
                               for sid, v in spec.items()), encoding="utf-8")
    return {"splits": splits, "lock": lock, "samples": samples}


def test_counts_match_manifest_and_report_has_label_limits(tmp_path):
    p = _build(tmp_path)
    audit = tmp_path / "label-audit.csv"
    audit.write_text("item_id,stratum,category\nA1,duong,dung\nA2,duong,khong_khai_thac\nA3,neutral,dung\n"
                     "A4,neutral,nghi_lo_hong\n", encoding="utf-8")
    st = D.run_report(p["splits"], p["lock"], [p["samples"]], audit, tmp_path / "none", tmp_path / "data-stats.md",
                      tmp_path / "data-stats.json")
    tr = st["splits"]["train"]
    assert (tr["graphs"], tr["contracts"], tr["statements"], tr["positives"]) == (4, 3, 8, 1)
    assert tr["kind_label"] == {"external-call|0": 1, "external-call|1": 1, "low-level-call|0": 1, "transfer|0": 1}
    assert tr["neutral_source"] == {"contract_without_sbp": 2, "unguarded_in_sbp_contract": 1}
    assert tr["neutral_calls"] == {"contract_without_sbp": 1, "unguarded_in_sbp_contract": 2}
    assert st["splits"]["val"]["neutral_calls"] == {"(hàm có nhãn 1)": 1}
    assert st["splits"]["val"]["solc"] == {"0.6": 1} and st["splits"]["train"]["sbp_types"] == {"R1a": 1}
    assert st["label_conflicts"]["clusters"] == 1 and st["label_conflicts"]["positive_share"] == {"25–50%": 1}
    md = (tmp_path / "data-stats.md").read_text(encoding="utf-8")
    assert "## 6. Hạn chế nhãn" in md and "Neutral không đồng nghĩa an toàn" in md
    assert "Loại SBP không đồng nghĩa chắc chắn khai thác được" in md and "chỉ 1 câu" in md
    assert "| **Tổng** | 5 | 6 | 11 | 2 |" in md  # 5 hợp đồng, 6 hàm, 11 câu lệnh, 2 nhãn 1
    # câu lệnh nhãn 0 cùng loại lời gọi với câu lệnh nhãn 1: external-call (train, val, test) và low-level-call (train)
    assert "Có 4 câu lệnh nhãn 0" in md


def test_ratio_column_keeps_two_real_decimals(tmp_path):
    # external-call: 3 nhãn 1, 4 nhãn 0 → 4/3 = 1,33 (không phải 1,3 in thành "1,30"); tổng 6/4 = 1,50
    spec = dict(SPEC)
    spec["c6__C__p__strip"] = ("test", [(1, "external-call"), (1, "external-call")], "stripped", None)
    spec["c7__C__q__orig"] = ("test", [(0, "external-call")], "original_unguarded", "contract_without_sbp")
    p = _build(tmp_path, spec)
    D.run_report(p["splits"], p["lock"], [p["samples"]], tmp_path / "none.csv", tmp_path / "none",
                 tmp_path / "data-stats.md", tmp_path / "data-stats.json")
    rows = {ln.split("|")[1].strip(): ln for ln in (tmp_path / "data-stats.md").read_text(encoding="utf-8").splitlines()
            if ln.startswith("| `") or ln.startswith("| **Tổng** | 4 |")}
    assert rows["`external-call`"].endswith("| 1,33 |")
    assert rows["**Tổng**"].endswith("| 1,50 |")


def test_counts_that_differ_from_manifest_are_refused(tmp_path):
    p = _build(tmp_path)
    manifest = json.loads((p["splits"] / "manifest.json").read_text(encoding="utf-8"))
    manifest["splits"]["train"]["positives"] = 2
    (p["splits"] / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    p["lock"].write_text(json.dumps(make_lock(p["splits"], "test-v1")), encoding="utf-8")
    with pytest.raises(D.StatsError, match=r"train.positives: đếm 1, manifest 2"):
        D.compute(p["splits"], p["lock"], [p["samples"]])


def test_data_that_differs_from_lock_is_refused(tmp_path):
    p = _build(tmp_path)
    with open(p["splits"] / "val.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(_graph("c9__C__z__orig", [(0, None)])) + "\n")
    with pytest.raises(D.StatsError, match="không khớp"):
        D.compute(p["splits"], p["lock"], [p["samples"]])


def test_slither_sample_is_deterministic_and_respects_kind(tmp_path):
    p = _build(tmp_path)
    train = p["splits"] / "train.jsonl"
    a = D.draw_sample(train, "neutral", 2, 0, tmp_path / "a.jsonl")
    D.draw_sample(train, "neutral", 2, 0, tmp_path / "b.jsonl")
    assert (tmp_path / "a.jsonl").read_bytes() == (tmp_path / "b.jsonl").read_bytes()
    assert a["population"] == 2  # c1 g và c2 h: không có nhãn 1, có lời gọi; c3 k không có lời gọi
    picked = {json.loads(x)["sample_id"] for x in (tmp_path / "a.jsonl").read_text(encoding="utf-8").splitlines()}
    assert picked == {"c1__C__g__orig", "c2__C__h__orig"}
    pos = D.draw_sample(train, "positive", 1, 0, tmp_path / "p.jsonl")
    assert pos["population"] == 1
    with pytest.raises(D.StatsError):
        D.draw_sample(train, "neutral", 3, 0, tmp_path / "c.jsonl")


def test_slither_summary_counts_flagged_functions_on_analyzed_files(tmp_path):
    p = _build(tmp_path)
    D.draw_sample(p["splits"] / "train.jsonl", "neutral", 2, 0, tmp_path / "neutral-sample.jsonl")
    run = tmp_path / "slither-neutral"
    run.mkdir()
    (run / "predictions.jsonl").write_text(
        json.dumps({"graph_id": "c1__C__g__orig", "node_id": 1, "pred": 1}) + "\n"
        + json.dumps({"graph_id": "c1__C__g__orig", "node_id": 2, "pred": 0}) + "\n", encoding="utf-8")
    (run / "failures.jsonl").write_text(json.dumps({"file_path": "data/raw/c2.sol"}) + "\n", encoding="utf-8")
    meta = {"c1__C__g__orig": {"neutral_source": "unguarded_in_sbp_contract"}}
    s = D.slither_summary(tmp_path / "neutral-sample.jsonl", run, meta)
    assert (s["graphs"], s["analyzed"], s["flagged"]) == (2, 1, 1) and s["rate"] == 1.0
    assert s["by_neutral_source"] == {"unguarded_in_sbp_contract": {"flagged": 1, "analyzed": 1}}
    assert D.slither_summary(tmp_path / "khong-co.jsonl", run) is None
