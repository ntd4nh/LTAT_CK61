"""Test bộ tính chỉ số (việc E-01, phần chuẩn bị trước khi có S-03).

1. Ví dụ tính tay ở P-04 mục 7.5: đủ ba mức, đúng từng số; bắt được lỗi hoán đổi FP/FN (lỗi của BSP_SC).
2. Ca biên: không dự đoán dương, không nhãn dương → không chia cho 0, báo rõ; PR-AUC khi điểm bằng nhau.
3. Ghép dự đoán với nhãn trong đồ thị: báo lỗi khi thiếu, thừa, trùng, nút ảo, nhiều lần chạy, pred mâu thuẫn.
4. Dùng chung cho B0, B1 và mô hình: chạy trọn trên đồ thị giả của S-02 bằng dòng lệnh.

Chạy trong implement/: python -m pytest tests/test_eval_metrics.py
"""

from __future__ import annotations

import json
import random

import pytest

from sbpvd.eval import metrics as m
from sbpvd.graph import mock

# P-04 mục 7.5: nút 0–4 thuộc c1 (và có lời gọi ra ngoài), nút 5–9 thuộc c2; τ = τ_c = 0,5.
Y = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0]
P = [0.9, 0.6, 0.3, 0.8, 0.4, 0.2, 0.1, 0.55, 0.05, 0.35]


def hand_example(method: str = "ssgnn", scores=P) -> list[m.NodeEval]:
    return [m.NodeEval("g", i, Y[i], scores[i], int(scores[i] >= 0.5), ("f.sol", "c1" if i < 5 else "c2"),
                       "external-call" if i < 5 else None) for i in range(10)]


def approx(block: dict, **want):
    for key, value in want.items():
        got = block[key]
        assert (got is None and value is None) or got == pytest.approx(value, abs=5e-5), (key, got, value)


def test_hand_example_all_levels():
    metrics, warnings = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=0)
    approx(metrics["statement"], tp=2, fp=2, fn=1, tn=5, precision=0.5, recall=0.6667, f1=0.5714, fpr=0.2857,
           pr_auc=0.6984, support_pos=3, support_neg=7)
    approx(metrics["statement_candidates"], tp=2, fp=1, fn=1, tn=1, precision=0.6667, recall=0.6667, f1=0.6667,
           fpr=0.5, pr_auc=0.7556)
    approx(metrics["contract"], tp=1, fp=1, fn=0, tn=0, precision=0.5, recall=1.0, f1=0.6667)
    assert warnings == []
    assert set(metrics) == {"run_id", "method", "split", "seed", "threshold", "threshold_contract", "statement",
                            "statement_candidates", "contract", "by_call_kind"}
    assert list(metrics["by_call_kind"]) == ["external-call"]


def test_catches_fp_fn_swap():
    """Bộ tính đếm nhầm FP thành FN (như calculate_metrics() của BSP_SC) sẽ ra Precision 0,6667, Recall 0,5."""
    s = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.5,
                          run_id="r", split="test", seed=0)[0]["statement"]
    assert (s["precision"], round(s["recall"], 4)) == (0.5, 0.6667)
    assert m.confusion([1, 0], [0, 1]) == (0, 1, 1, 0)  # dự đoán 1 / nhãn 0 là FP; dự đoán 0 / nhãn 1 là FN


def test_contract_level_uses_its_own_threshold():
    """τ_c chọn riêng (P-04 mục 4.3): τ_c = 0,6 thì c2 (điểm 0,55) không bị báo, dù nút 7 vượt τ = 0,5."""
    metrics, _ = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.6,
                                   run_id="r", split="test", seed=0)
    approx(metrics["contract"], tp=1, fp=0, fn=0, tn=1, precision=1.0, recall=1.0, f1=1.0, pr_auc=1.0)
    assert metrics["threshold_contract"] == 0.6
    approx(metrics["statement"], tp=2, fp=2)  # mức câu lệnh vẫn theo τ


def test_rule_methods_have_no_pr_auc_and_or_at_contract_level():
    nodes = [m.NodeEval("g", i, n.label, float(n.pred), n.pred, n.contract, n.call_kind) for i, n in enumerate(hand_example())]
    metrics, _ = m.compute_metrics(nodes, method="b0a", threshold=0.5, threshold_contract=None,
                                   run_id="b0", split="test", seed=None)
    assert metrics["statement"]["pr_auc"] is None and metrics["contract"]["pr_auc"] is None
    assert metrics["threshold_contract"] is None
    approx(metrics["contract"], tp=1, fp=1)  # c2 có nút 7 dự đoán 1 → pred(c2) = 1


def test_no_positive_prediction_and_no_positive_label_do_not_divide_by_zero():
    nodes = [m.NodeEval("g", i, Y[i], 0.1, 0, ("f.sol", "c"), None) for i in range(10)]
    metrics, warnings = m.compute_metrics(nodes, method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=1)
    approx(metrics["statement"], tp=0, fp=0, fn=3, tn=7, precision=None, recall=0.0, f1=0.0, fpr=0.0)
    assert any("không có dự đoán dương" in w for w in warnings)
    negatives = [m.NodeEval("g", i, 0, 0.9, 1, ("f.sol", "c"), None) for i in range(3)]
    metrics, warnings = m.compute_metrics(negatives, method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=1)
    approx(metrics["statement"], tp=0, fp=3, precision=0.0, recall=None, f1=None, pr_auc=None)
    assert any("không có nhãn dương" in w for w in warnings)
    assert metrics["statement_candidates"]["support_pos"] == 0  # không có ứng viên: khối rỗng, không lỗi
    with pytest.raises(m.EvalError):
        m.compute_metrics([], method="ssgnn", threshold=0.5, threshold_contract=0.5, run_id="r", split="t", seed=0)
    with pytest.raises(m.EvalError):
        m.compute_metrics(hand_example(), method="gpt", threshold=0.5, threshold_contract=0.5, run_id="r", split="t", seed=0)


def test_missing_contract_threshold_is_reported():
    _, warnings = m.compute_metrics(hand_example(), method="b2", threshold=0.5, threshold_contract=None,
                                    run_id="r", split="val", seed=2)
    assert any("τ_c" in w for w in warnings)


def test_average_precision_ties_and_independent_check():
    assert m.average_precision([0, 0], [0.3, 0.2]) is None
    assert m.average_precision([1, 0], [0.5, 0.5]) == pytest.approx(0.5)  # điểm bằng nhau gộp một ngưỡng
    rng = random.Random(7)
    for _ in range(50):
        n = rng.randint(2, 40)
        labels = [rng.randint(0, 1) for _ in range(n)]
        scores = rng.sample(range(1000), n)  # không có điểm bằng nhau
        if not any(labels):
            continue
        order = sorted(range(n), key=lambda i: -scores[i])
        hits, precisions = 0, []
        for k, i in enumerate(order, start=1):  # AP = trung bình precision@k tại các vị trí dương
            if labels[i]:
                hits += 1
                precisions.append(hits / k)
        assert m.average_precision(labels, scores) == pytest.approx(sum(precisions) / len(precisions))


def test_best_threshold_prefers_larger_on_tie():
    tau, f1 = m.best_threshold(Y, P)  # τ = 0,6: TP 2, FP 1, FN 1 → F1 = 0,6667 (cao nhất)
    assert (tau, round(f1, 4)) == (0.6, 0.6667)
    # τ = 0,9 và τ = 0,6 cùng cho F1 = 0,6667 → lấy ngưỡng lớn hơn
    assert m.best_threshold([1, 0, 0, 1], [0.9, 0.8, 0.7, 0.6]) == (0.9, pytest.approx(2 / 3))


# ---------------------------------------------------------------------------
# Ghép với đồ thị
# ---------------------------------------------------------------------------

def graphs_and_predictions(method="ssgnn", count=40, seed=3):
    graphs = mock.generate(count, seed=seed)
    rng = random.Random(seed)
    preds = []
    for g in graphs:
        for n in g["nodes"]:
            if n["virtual"]:
                continue
            if method in m.CONTINUOUS_METHODS:
                score = round(min(1.0, max(0.0, 0.6 * n["label"] + rng.random() * 0.5)), 6)
            else:  # B0a: dự đoán 1 với mọi câu lệnh có lời gọi ra ngoài
                score = float(n["call_kind"] is not None)
            preds.append({"run_id": f"run-{method}", "method": method, "seed": 0 if method in m.CONTINUOUS_METHODS else None,
                          "graph_id": g["graph_id"], "node_id": n["id"], "file_path": g["file_path"],
                          "contract": g["contract"], "span": n["span"], "score": score, "pred": int(score >= 0.5),
                          "threshold": 0.5})
    return graphs, preds


def test_join_checks():
    graphs, preds = graphs_and_predictions()
    nodes, run = m.join(preds, graphs)
    assert len(nodes) == len(preds) and run == {"run_id": "run-ssgnn", "method": "ssgnn", "seed": 0, "threshold": 0.5}
    bad_cases = {
        "trùng": preds + [preds[0]],
        "thiếu dự đoán": preds[1:],
        "không có nút": preds + [{**preds[0], "node_id": 999}],
        "nút ảo": preds + [{**preds[0], "node_id": 0}],
        "đúng một lần chạy": preds[:-1] + [{**preds[-1], "run_id": "khác"}],
        "mâu thuẫn": [{**preds[0], "pred": 1 - preds[0]["pred"]}] + preds[1:],
        "khác đồ thị": [{**preds[0], "contract": "Khác"}] + preds[1:],
    }
    for message, rows in bad_cases.items():
        with pytest.raises(m.EvalError, match=message):
            m.join(rows, graphs)


def test_shared_by_rule_baseline_and_model_cli(tmp_path, capsys):
    for method in ("b0a", "ssgnn"):
        graphs, preds = graphs_and_predictions(method)
        gpath, ppath = tmp_path / f"{method}-graphs.jsonl", tmp_path / f"{method}-pred.jsonl"
        gpath.write_text("".join(json.dumps(g) + "\n" for g in graphs), encoding="utf-8")
        ppath.write_text("".join(json.dumps(p) + "\n" for p in preds), encoding="utf-8")
        out, md = tmp_path / f"{method}.json", tmp_path / f"{method}.md"
        args = ["--predictions", str(ppath), "--graphs", str(gpath), "--split", "test", "--out", str(out), "--md", str(md)]
        assert m.main(args + (["--threshold-contract", "0.5"] if method == "ssgnn" else [])) == 0
        metrics = json.loads(out.read_text(encoding="utf-8"))
        assert metrics["method"] == method
        if method == "b0a":  # P-04 mục 7.2: B0a luôn có Recall = 1 trên tập ứng viên
            assert metrics["statement_candidates"]["recall"] == 1.0 and metrics["statement"]["pr_auc"] is None
        else:
            assert 0 < metrics["statement"]["pr_auc"] <= 1
        assert "| Câu lệnh |" in md.read_text(encoding="utf-8")
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps({**preds[0], "node_id": 0}) + "\n", encoding="utf-8")
    assert m.main(["--predictions", str(bad), "--graphs", str(gpath), "--split", "test"]) == 1
    assert "[LỖI]" in capsys.readouterr().err
