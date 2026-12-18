"""Kiểm tra schema prediction-v1, metrics-v1, validator và bộ sinh dự đoán giả (việc S-03).

Ngoài các ca lỗi, test còn kiểm tra rằng đầu ra thật của mã đã có trong repo qua được validator:
bộ tính chỉ số E-01 (``sbpvd.eval.metrics``) và baseline Slither E-03 (``sbpvd.eval.slither_baseline``).
"""

from __future__ import annotations

import copy
import json

import pytest

from sbpvd.eval import metrics as M
from sbpvd.eval import mock_predictions as MP
from sbpvd.eval import validate as V
from sbpvd.graph import mock


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(40, seed=0)


@pytest.fixture(scope="module")
def preds(graphs):
    return MP.mock_predictions(graphs, method="ssgnn", seed=0)


def records(rows):
    return list(enumerate(rows, start=1))


def paths(issues):
    return {i.path for i in issues}


# ---------------------------------------------------------------------------
# Schema và dự đoán hợp lệ
# ---------------------------------------------------------------------------

def test_schemas_are_valid_json_schema():
    import jsonschema

    for path in (V.PREDICTION_SCHEMA, V.METRICS_SCHEMA):
        schema = json.loads(path.read_text(encoding="utf-8"))
        jsonschema.validators.validator_for(schema).check_schema(schema)


@pytest.mark.parametrize("method", ["ssgnn", "b2", "b3", "b0a", "b0b", "b1"])
def test_mock_predictions_are_valid_and_cover_every_statement_node(graphs, method):
    rows = MP.mock_predictions(graphs, method=method, seed=3)
    assert V.validate_prediction_records(records(rows), graphs) == []
    n_stmt = sum(1 for g in graphs for n in g["nodes"] if not n["virtual"])
    assert len(rows) == n_stmt


def test_mock_predictions_are_deterministic(graphs):
    assert MP.mock_predictions(graphs, seed=1) == MP.mock_predictions(graphs, seed=1)
    assert MP.mock_predictions(graphs, seed=1) != MP.mock_predictions(graphs, seed=2)


def test_b0a_mock_follows_the_rule(graphs):
    rows = MP.mock_predictions(graphs, method="b0a")
    kinds = {(g["graph_id"], n["id"]): n["call_kind"] for g in graphs for n in g["nodes"]}
    assert all(r["pred"] == int(kinds[(r["graph_id"], r["node_id"])] is not None) for r in rows)


def test_schema_version_is_optional(preds):
    row = {k: v for k, v in preds[0].items() if k != "schema_version"}
    assert V.validate_prediction(row) == []
    assert V.validate_prediction({**row, "schema_version": "prediction-v2"}) == []  # v2 gồm cả v1
    assert "schema_version" in paths(V.validate_prediction({**row, "schema_version": "prediction-v3"}))


# ---------------------------------------------------------------------------
# Tiêu chí hoàn thành: bắt lỗi thiếu score hoặc span
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("field", ["score", "span"])
def test_missing_score_or_span_is_caught(preds, field):
    row = {k: v for k, v in preds[0].items() if k != field}
    issues = V.validate_prediction(row)
    assert field in paths(issues) and any("thiếu" in i.message for i in issues)


# ---------------------------------------------------------------------------
# Luật liên trường của dự đoán
# ---------------------------------------------------------------------------

def test_prediction_rule_violations(preds):
    p = preds[0]
    cases = {
        "pred": {**p, "pred": 1 - p["pred"]},
        "seed": {**p, "seed": None},
        "node_id": {**p, "node_id": 0},
        "method": {**p, "method": "gpt"},
        "span": {**p, "span": {**p["span"], "end_line": p["span"]["start_line"] - 1}} if p["span"]["start_line"] > 1
        else {**p, "span": {"start_line": 2, "start_col": 1, "end_line": 1, "end_col": 1}},
    }
    for field, row in cases.items():
        assert field in paths(V.validate_prediction(row)), field


def test_binary_methods_need_null_seed_01_score_and_nominal_threshold(graphs):
    p = MP.mock_predictions(graphs, method="b1")[0]
    assert "seed" in paths(V.validate_prediction({**p, "seed": 0}))
    assert "score" in paths(V.validate_prediction({**p, "score": 0.3, "pred": 0}))
    assert "threshold" in paths(V.validate_prediction({**p, "threshold": 0.4}))


def test_file_level_rules(graphs, preds):
    dup = preds + [preds[0]]
    assert any("trùng nút" in i.message for i in V.validate_prediction_records(records(dup)))
    two_runs = copy.deepcopy(preds)
    two_runs[1]["run_id"] = "other"
    assert any("một lần chạy" in i.message for i in V.validate_prediction_records(records(two_runs)))


def test_coverage_against_graphs(graphs, preds):
    missing = V.validate_prediction_records(records(preds[1:]), graphs)
    assert any("thiếu dự đoán" in i.message for i in missing)
    ghost = {**preds[0], "graph_id": "khong-co"}
    assert any("không có nút" in i.message for i in V.validate_prediction_records(records(preds + [ghost]), graphs))
    moved = {**preds[0], "span": {**preds[0]["span"], "start_col": preds[0]["span"]["start_col"] + 1}}
    assert "span" in paths(V.validate_prediction_records(records([moved] + preds[1:]), graphs))


# ---------------------------------------------------------------------------
# Tích hợp với mã đã có: E-01 và E-03 phải xuất đúng schema
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("method", ["ssgnn", "b0a", "b1"])
def test_metrics_from_e01_are_valid(graphs, method):
    rows = MP.mock_predictions(graphs, method=method, seed=0)
    nodes, run = M.join(rows, graphs)
    metrics, _ = M.compute_metrics(nodes, split="test", threshold_contract=0.5 if method == "ssgnn" else None, **run)
    assert V.validate_metrics(metrics) == []


def test_e01_cli_output_is_valid(tmp_path, graphs, preds):
    gpath, ppath, out = tmp_path / "g.jsonl", tmp_path / "p.jsonl", tmp_path / "m.json"
    mock.write_jsonl(graphs, gpath)
    MP.write_jsonl(preds, ppath)
    assert V.validate_predictions_jsonl(ppath, gpath) == []
    assert M.main(["--predictions", str(ppath), "--graphs", str(gpath), "--split", "val", "--out", str(out)]) == 0
    assert V.validate_metrics(json.loads(out.read_text(encoding="utf-8"))) == []


def test_slither_baseline_predictions_are_valid(graphs):
    sb = pytest.importorskip("sbpvd.eval.slither_baseline")
    lines = {g["file_path"]: {n["span"]["start_line"] for n in g["nodes"][1:3] if n["span"]} for g in graphs}
    rows = sb.predict(graphs, lines, run_id="b1-test")
    assert rows and V.validate_prediction_records(records(rows), graphs) == []


def test_p04_hand_example_metrics_are_valid():
    """Ví dụ tính tay ở P-04 mục 7.5 phải ra bản ghi hợp lệ, đúng số."""
    labels = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0]
    scores = [0.9, 0.6, 0.3, 0.8, 0.4, 0.2, 0.1, 0.55, 0.05, 0.35]
    nodes = [M.NodeEval("g", i, labels[i], scores[i], int(scores[i] >= 0.5), ("f.sol", "c1" if i < 5 else "c2"),
                        "external-call" if i < 5 else None) for i in range(10)]
    m, _ = M.compute_metrics(nodes, method="ssgnn", threshold=0.5, threshold_contract=0.5, run_id="r",
                             split="test", seed=0)
    assert V.validate_metrics(m) == []
    assert (m["statement"]["precision"], round(m["statement"]["recall"], 4), round(m["statement"]["f1"], 4)) == (0.5, 0.6667, 0.5714)
    assert round(m["statement"]["pr_auc"], 4) == 0.6984 and round(m["statement_candidates"]["pr_auc"], 4) == 0.7556


# ---------------------------------------------------------------------------
# Luật liên trường của chỉ số
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def good_metrics(graphs, preds):
    nodes, run = M.join(preds, graphs)
    return M.compute_metrics(nodes, split="test", threshold_contract=0.5, **run)[0]


def test_metrics_rule_violations(good_metrics):
    def broken(fn):
        m = copy.deepcopy(good_metrics)
        fn(m)
        return paths(V.validate_metrics(m))

    assert "statement.support_pos" in broken(lambda m: m["statement"].__setitem__("support_pos", m["statement"]["support_pos"] + 1))
    assert "statement.precision" in broken(lambda m: m["statement"].__setitem__("precision", 0.123))
    assert "statement.f1" in broken(lambda m: m["statement"].__setitem__("f1", 0.999))
    assert "contract.pr_auc" in broken(lambda m: m["contract"].__setitem__("pr_auc", None))
    assert "threshold_contract" in broken(lambda m: m.__setitem__("threshold_contract", None))
    assert "split" in broken(lambda m: m.__setitem__("split", "validation"))
    assert "statement.tp" in broken(lambda m: m["statement"].pop("tp"))
    if good_metrics["by_call_kind"]:
        kind = next(iter(good_metrics["by_call_kind"]))

        def bump(m):
            b = m["by_call_kind"][kind]
            b["tn"] += 1
            b["support_neg"] += 1
            b["fpr"] = b["fp"] / (b["fp"] + b["tn"]) if b["fp"] + b["tn"] else None
        assert "by_call_kind" in broken(bump)


def test_binary_method_metrics_must_not_have_pr_auc(graphs):
    rows = MP.mock_predictions(graphs, method="b0a")
    nodes, run = M.join(rows, graphs)
    m, _ = M.compute_metrics(nodes, split="test", threshold_contract=None, **run)
    m["statement"]["pr_auc"] = 0.5
    assert "statement.pr_auc" in paths(V.validate_metrics(m))


# ---------------------------------------------------------------------------
# Dòng lệnh
# ---------------------------------------------------------------------------

def test_cli_round_trip(tmp_path, graphs):
    gpath, ppath = tmp_path / "g.jsonl", tmp_path / "p.jsonl"
    mock.write_jsonl(graphs, gpath)
    assert MP.main(["--graphs", str(gpath), "--out", str(ppath), "--method", "b2", "--seed", "4"]) == 0
    assert V.main(["predictions", str(ppath), "--graphs", str(gpath)]) == 0
    lines = ppath.read_text(encoding="utf-8").splitlines()
    bad = json.loads(lines[0])
    del bad["score"]
    ppath.write_text("\n".join([json.dumps(bad)] + lines[1:]) + "\n", encoding="utf-8")
    assert V.main(["predictions", str(ppath)]) == 1
