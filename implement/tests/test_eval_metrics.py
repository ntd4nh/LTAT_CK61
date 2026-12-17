"""Test bộ tính chỉ số (việc E-01).

1. Ví dụ tính tay ở P-04 mục 7.5: đủ ba mức, đúng từng số; bắt được lỗi hoán đổi FP/FN (lỗi của BSP_SC).
   Thêm một ví dụ tính tay cho khối ``by_call_kind`` và mức hợp đồng của phương pháp 0/1.
2. Ca biên: không dự đoán dương, không nhãn dương → không chia cho 0, báo rõ; PR-AUC khi điểm bằng nhau
   (đối chiếu scikit-learn và một công thức độc lập).
3. Chọn ngưỡng: hòa thì lấy ngưỡng lớn hơn, kể cả ca Danh báo ở M-03; khớp bản duyệt vét cạn bằng phân số.
4. Ghép dự đoán với nhãn trong đồ thị: báo lỗi khi thiếu, thừa, trùng, nút ảo, nhiều lần chạy, pred mâu thuẫn;
   ``evaluate()`` chạy validator ``prediction-v1`` (S-03) trước và ``metrics-v1`` sau.
5. Dùng chung cho B0, B1 và mô hình: đủ 6 phương pháp, cả bằng hàm lẫn bằng dòng lệnh.

Chạy trong implement/: python -m pytest tests/test_eval_metrics.py
"""

from __future__ import annotations

import json
import random
import time
from fractions import Fraction

import pytest

from sbpvd.eval import metrics as m
from sbpvd.eval import validate as V
from sbpvd.eval.mock_predictions import mock_predictions
from sbpvd.graph import mock

# P-04 mục 7.5: nút 0–4 thuộc c1 (và có lời gọi ra ngoài), nút 5–9 thuộc c2; τ = τ_c = 0,5.
Y = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0]
P = [0.9, 0.6, 0.3, 0.8, 0.4, 0.2, 0.1, 0.55, 0.05, 0.35]
ALL_METHODS = ("ssgnn", "b2", "b3", "b0a", "b0b", "b1")


def hand_example(method: str = "ssgnn", scores=P, kinds=None) -> list[m.NodeEval]:
    kinds = kinds or ["external-call"] * 5 + [None] * 5
    return [m.NodeEval("g", i, Y[i], scores[i], int(scores[i] >= 0.5), ("f.sol", "c1" if i < 5 else "c2"), kinds[i])
            for i in range(10)]


def approx(block: dict, **want):
    for key, value in want.items():
        got = block[key]
        assert (got is None and value is None) or (value is not None and got == pytest.approx(value, abs=5e-5)), \
            (key, got, value)


def test_hand_example_all_levels():
    metrics, warnings = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=0)
    approx(metrics["statement"], tp=2, fp=2, fn=1, tn=5, precision=0.5, recall=0.6667, f1=0.5714, fpr=0.2857,
           pr_auc=0.6984, support_pos=3, support_neg=7)
    approx(metrics["statement_candidates"], tp=2, fp=1, fn=1, tn=1, precision=0.6667, recall=0.6667, f1=0.6667,
           fpr=0.5, pr_auc=0.7556, support_pos=3, support_neg=2)
    # Mức hợp đồng: c1 (gold 1, score 0,9) → TP; c2 (gold 0, score 0,55) → FP. Bảng P-04 mục 7.5 ghi "—" cho FPR
    # và PR-AUC; theo mục 7.3 và schema metrics-v1 (S-03) thì tính như mục 7.1: FPR = 1/1, AP = 1 (dương đứng đầu).
    approx(metrics["contract"], tp=1, fp=1, fn=0, tn=0, precision=0.5, recall=1.0, f1=0.6667, fpr=1.0, pr_auc=1.0,
           support_pos=1, support_neg=1)
    assert warnings == []
    assert set(metrics) == {"schema_version", "run_id", "method", "split", "seed", "threshold", "threshold_contract",
                            "statement", "statement_candidates", "contract", "by_call_kind"}
    assert metrics["schema_version"] == "metrics-v1"
    assert list(metrics["by_call_kind"]) == ["external-call"]
    assert V.validate_metrics(metrics) == []


def test_hand_example_by_call_kind():
    """Nút 0–2 là ``external-call``, nút 3–4 là ``send``. Tính tay:
    external-call: y 1,1,1; p 0,9 0,6 0,3 → TP 2, FN 1; P = 1, R = 2/3, F1 = 0,8; không có âm → FPR không xác định;
                   AP = 1 (mọi nút đều dương). send: y 0,0; p 0,8 0,4 → FP 1, TN 1; P = 0, R và F1 không xác định;
                   FPR = 0,5; PR-AUC không xác định. Tổng hai khối bằng khối tập ứng viên."""
    kinds = ["external-call"] * 3 + ["send"] * 2 + [None] * 5
    metrics, _ = m.compute_metrics(hand_example(kinds=kinds), method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                   run_id="r", split="val", seed=0)
    by = metrics["by_call_kind"]
    assert list(by) == ["external-call", "send"]
    approx(by["external-call"], tp=2, fp=0, fn=1, tn=0, precision=1.0, recall=0.6667, f1=0.8, fpr=None, pr_auc=1.0)
    approx(by["send"], tp=0, fp=1, fn=0, tn=1, precision=0.0, recall=None, f1=None, fpr=0.5, pr_auc=None)
    approx(metrics["statement_candidates"], tp=2, fp=1, fn=1, tn=1)
    assert V.validate_metrics(metrics) == []


def test_catches_fp_fn_swap():
    """Bộ tính đếm nhầm FP thành FN (như calculate_metrics() của BSP_SC) sẽ ra Precision 0,6667, Recall 0,5."""
    s = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.5,
                          run_id="r", split="test", seed=0)[0]["statement"]
    assert (s["fp"], s["fn"]) == (2, 1)
    assert (s["precision"], round(s["recall"], 4)) == (0.5, 0.6667)
    assert m.confusion([1, 0], [0, 1]) == (0, 1, 1, 0)  # dự đoán 1 / nhãn 0 là FP; dự đoán 0 / nhãn 1 là FN
    assert m.confusion([1, 1, 0], [1, 0, 1]) == (1, 1, 1, 0)


def test_contract_level_uses_its_own_threshold():
    """τ_c chọn riêng (P-04 mục 4.3): τ_c = 0,6 thì c2 (điểm 0,55) không bị báo, dù nút 7 vượt τ = 0,5."""
    metrics, _ = m.compute_metrics(hand_example(), method="ssgnn", threshold=0.5, threshold_contract=0.6,
                                   run_id="r", split="test", seed=0)
    approx(metrics["contract"], tp=1, fp=0, fn=0, tn=1, precision=1.0, recall=1.0, f1=1.0, fpr=0.0, pr_auc=1.0)
    assert metrics["threshold_contract"] == 0.6
    approx(metrics["statement"], tp=2, fp=2)  # mức câu lệnh vẫn theo τ


def test_rule_methods_have_no_pr_auc_and_or_at_contract_level():
    """B0, B1 (P-04 mục 7.3): pred(c) = OR của ŷ. Dự đoán 0/1 lấy từ ví dụ 7.5 ở τ = 0,5: c1 có nút 0, 1, 3
    dự đoán 1 → pred 1 (gold 1, TP); c2 có nút 7 dự đoán 1 → pred 1 (gold 0, FP)."""
    for method in ("b0a", "b0b", "b1"):
        nodes = [m.NodeEval("g", n.node_id, n.label, float(n.pred), n.pred, n.contract, n.call_kind)
                 for n in hand_example()]
        metrics, _ = m.compute_metrics(nodes, method=method, threshold=0.5, threshold_contract=None,
                                       run_id="b", split="test", seed=None)
        assert all(metrics[b]["pr_auc"] is None for b in ("statement", "statement_candidates", "contract"))
        assert metrics["threshold_contract"] is None
        approx(metrics["contract"], tp=1, fp=1, fn=0, tn=0, precision=0.5, recall=1.0, f1=0.6667, fpr=1.0)
        approx(metrics["statement"], tp=2, fp=2, fn=1, tn=5)  # cùng dự đoán 0/1 với ví dụ 7.5
        assert V.validate_metrics(metrics) == []


def test_no_positive_prediction_and_no_positive_label_do_not_divide_by_zero():
    nodes = [m.NodeEval("g", i, Y[i], 0.1, 0, ("f.sol", "c"), None) for i in range(10)]
    metrics, warnings = m.compute_metrics(nodes, method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=1)
    approx(metrics["statement"], tp=0, fp=0, fn=3, tn=7, precision=None, recall=0.0, f1=0.0, fpr=0.0)
    approx(metrics["contract"], tp=0, fp=0, fn=1, tn=0, precision=None, recall=0.0, f1=0.0, fpr=None)
    assert any("statement: không có dự đoán dương" in w for w in warnings)
    assert V.validate_metrics(metrics) == []
    table = m.to_markdown(metrics, warnings)
    assert "- Lưu ý: statement: không có dự đoán dương nào" in table and "| — |" in table

    negatives = [m.NodeEval("g", i, 0, 0.9, 1, ("f.sol", "c"), None) for i in range(3)]
    metrics, warnings = m.compute_metrics(negatives, method="ssgnn", threshold=0.5, threshold_contract=0.5,
                                          run_id="r", split="test", seed=1)
    approx(metrics["statement"], tp=0, fp=3, precision=0.0, recall=None, f1=None, pr_auc=None)
    assert any("statement: không có nhãn dương" in w for w in warnings)
    assert metrics["statement_candidates"]["support_pos"] == 0  # không có ứng viên: khối rỗng, không lỗi
    assert V.validate_metrics(metrics) == []
    with pytest.raises(m.EvalError):
        m.compute_metrics([], method="ssgnn", threshold=0.5, threshold_contract=0.5, run_id="r", split="t", seed=0)
    with pytest.raises(m.EvalError):
        m.compute_metrics(hand_example(), method="gpt", threshold=0.5, threshold_contract=0.5, run_id="r", split="t", seed=0)


def test_missing_contract_threshold_is_reported():
    metrics, warnings = m.compute_metrics(hand_example(), method="b2", threshold=0.5, threshold_contract=None,
                                          run_id="r", split="val", seed=2)
    assert any("τ_c" in w for w in warnings)
    assert metrics["threshold_contract"] == 0.5  # tạm dùng τ, và báo rõ


def test_f1_is_exact_on_ties():
    """F1 = 2TP / (2TP + FP + FN): hai cấu hình có cùng F1 = 3/5 phải ra đúng cùng một số thực."""
    assert m.f1_score(9, 8, 4) == m.f1_score(12, 15, 1) == 0.6
    assert m.f1_score(0, 0, 3) == 0.0 and m.f1_score(0, 5, 0) is None


# ---------------------------------------------------------------------------
# PR-AUC
# ---------------------------------------------------------------------------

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


def test_average_precision_matches_sklearn_with_ties():
    """Đối chiếu với ``sklearn.metrics.average_precision_score`` (cùng công thức Σ (R_n − R_{n−1}) P_n, điểm
    bằng nhau gộp một ngưỡng), trên dữ liệu có rất nhiều điểm bằng nhau."""
    sk = pytest.importorskip("sklearn.metrics")
    rng = random.Random(11)
    checked = 0
    for _ in range(300):
        n = rng.randint(1, 60)
        labels = [int(rng.random() < 0.3) for _ in range(n)]
        scores = [rng.choice([0.0, 0.1, 0.25, 0.5, 0.75, 1.0]) for _ in range(n)]
        if not any(labels):
            assert m.average_precision(labels, scores) is None
            continue
        assert m.average_precision(labels, scores) == pytest.approx(sk.average_precision_score(labels, scores), abs=1e-12)
        checked += 1
    assert checked > 200


# ---------------------------------------------------------------------------
# Chọn ngưỡng (P-04 mục 4.3)
# ---------------------------------------------------------------------------

def _exact_best(labels, scores):
    """Duyệt vét cạn bằng phân số: mọi giá trị điểm, F1 dạng Fraction, hòa thì giữ ngưỡng lớn hơn."""
    n_pos = sum(labels)
    best = None
    for tau in sorted(set(scores), reverse=True):
        tp = sum(1 for y, s in zip(labels, scores) if s >= tau and y)
        fp = sum(1 for y, s in zip(labels, scores) if s >= tau and not y)
        f1 = Fraction(2 * tp, 2 * tp + fp + n_pos - tp)
        if best is None or f1 > best[1]:
            best = (tau, f1)
    return best


def test_best_threshold_prefers_larger_on_tie():
    tau, f1 = m.best_threshold(Y, P)  # τ = 0,6: TP 2, FP 1, FN 1 → F1 = 0,6667 (cao nhất)
    assert (tau, round(f1, 4)) == (0.6, 0.6667)
    # τ = 0,9 và τ = 0,6 cùng cho F1 = 0,6667 → lấy ngưỡng lớn hơn
    assert m.best_threshold([1, 0, 0, 1], [0.9, 0.8, 0.7, 0.6]) == (0.9, pytest.approx(2 / 3))


def test_best_threshold_tie_reported_by_m03():
    """Ca Danh báo ở báo cáo M-03 mục 6: τ = 0,9 (TP 9, FP 8, FN 4) và τ = 0,5 (TP 12, FP 15, FN 1) cùng có
    F1 = 3/5. Bản cũ tính 2PR/(P+R) ra 0,5999999999999999 ở một bên nên chọn nhầm 0,5."""
    labels = [1] * 9 + [0] * 8 + [1] * 3 + [0] * 7 + [1] + [0] * 5
    scores = [0.9] * 17 + [0.5] * 10 + [0.1] * 6
    assert m.best_threshold(labels, scores) == (0.9, 0.6)


def test_best_threshold_matches_exact_reference():
    rng = random.Random(5)
    for _ in range(400):
        n = rng.randint(1, 50)
        labels = [int(rng.random() < 0.35) for _ in range(n)]
        grid = rng.choice([[0.1, 0.5, 0.9], [round(k / 20, 2) for k in range(21)], None])
        scores = [rng.choice(grid) if grid else round(rng.random(), 3) for _ in range(n)]
        ref_tau, ref_f1 = _exact_best(labels, scores)
        tau, f1 = m.best_threshold(labels, scores)
        assert tau == ref_tau and f1 == float(ref_f1), (labels, scores)


def test_best_threshold_edge_cases_and_scale():
    assert m.best_threshold([0, 0, 0], [0.2, 0.7, 0.4]) == (0.7, 0.0)  # không có nhãn dương: τ = điểm lớn nhất
    with pytest.raises(m.EvalError):
        m.best_threshold([], [])
    with pytest.raises(m.EvalError):
        m.best_threshold([1, 0], [0.5])
    rng = random.Random(0)  # O(n log n): 200.000 điểm khác nhau (bản cũ O(n²) không chạy nổi)
    labels = [int(rng.random() < 0.02) for _ in range(200_000)]
    scores = [rng.random() for _ in range(200_000)]
    start = time.perf_counter()
    tau, f1 = m.best_threshold(labels, scores)
    assert time.perf_counter() - start < 10 and 0 < f1 <= 1 and tau in set(scores)


# ---------------------------------------------------------------------------
# Ghép với đồ thị, validator S-03, dùng chung cho mọi phương pháp
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def graphs():
    return mock.generate(40, seed=3)


def test_join_checks(graphs):
    preds = mock_predictions(graphs, method="ssgnn", seed=0, run_id="run-ssgnn")
    nodes, run = m.join(preds, graphs)
    assert len(nodes) == len(preds) and run == {"run_id": "run-ssgnn", "method": "ssgnn", "seed": 0, "threshold": 0.5,
                                         "vulnerability": "reentrancy"}
    virtual = next(n["id"] for n in graphs[0]["nodes"] if n["virtual"])
    bad_cases = {
        "trùng": preds + [preds[0]],
        "thiếu dự đoán": preds[1:],
        "không có nút": preds + [{**preds[0], "node_id": 999}],
        "nút ảo": preds + [{**preds[0], "node_id": virtual}],
        "đúng một lần chạy": preds[:-1] + [{**preds[-1], "run_id": "khác"}],
        "mâu thuẫn": [{**preds[0], "pred": 1 - preds[0]["pred"]}] + preds[1:],
        "khác đồ thị": [{**preds[0], "contract": "Khác"}] + preds[1:],
    }
    for message, rows in bad_cases.items():
        with pytest.raises(m.EvalError, match=message):
            m.join(rows, graphs)
        with pytest.raises(m.EvalError, match="prediction-v2"):  # evaluate() chặn ngay ở validator S-03
            m.evaluate(rows, graphs, split="test", threshold_contract=0.5)


def test_evaluate_rejects_what_only_the_validator_sees(graphs):
    preds = mock_predictions(graphs, method="ssgnn", seed=0)
    no_score = [{k: v for k, v in preds[0].items() if k != "score"}] + preds[1:]
    wrong_span = [{**preds[0], "span": {**preds[0]["span"], "start_line": preds[0]["span"]["start_line"] + 1}}] + preds[1:]
    b0_with_seed = [{**p, "seed": 0} for p in mock_predictions(graphs, method="b0a")]
    for rows, field in ((no_score, "score"), (wrong_span, "span"), (b0_with_seed, "seed")):
        with pytest.raises(m.EvalError, match=f"prediction-v2.*{field}"):
            m.evaluate(rows, graphs, split="test", threshold_contract=0.5)
    with pytest.raises(m.EvalError, match="split"):
        m.evaluate(preds, graphs, split="validation", threshold_contract=0.5)


@pytest.mark.parametrize("method", ALL_METHODS)
def test_shared_by_every_method(graphs, method):
    """Mô hình (ssgnn, b2, b3), B0 (b0a, b0b) và B1 đi qua cùng một đường; bản ghi qua validator metrics-v1."""
    preds = mock_predictions(graphs, method=method, seed=4)
    continuous = method in m.CONTINUOUS_METHODS
    metrics, _ = m.evaluate(preds, graphs, split="test", threshold_contract=0.7 if continuous else None)
    assert V.validate_metrics(metrics) == []
    assert metrics["method"] == method and metrics["statement"]["support_pos"] == sum(
        n["label"] == 1 for g in graphs for n in g["nodes"])
    assert metrics["statement"]["tp"] + metrics["statement"]["fp"] + metrics["statement"]["fn"] + \
        metrics["statement"]["tn"] == len(preds)
    if continuous:
        assert metrics["threshold_contract"] == 0.7 and 0 < metrics["statement"]["pr_auc"] <= 1
    else:
        assert metrics["threshold_contract"] is None and metrics["statement"]["pr_auc"] is None
    if method == "b0a":  # P-04 mục 7.2: B0a luôn có Recall = 1 trên tập ứng viên
        assert metrics["statement_candidates"]["recall"] == 1.0


def test_cli_for_rule_baseline_and_model(tmp_path, capsys, graphs):
    gpath = tmp_path / "graphs.jsonl"
    gpath.write_text("".join(json.dumps(g) + "\n" for g in graphs), encoding="utf-8")
    for method in ("b0a", "ssgnn"):
        ppath = tmp_path / f"{method}-pred.jsonl"
        ppath.write_text("".join(json.dumps(p) + "\n" for p in mock_predictions(graphs, method=method)), encoding="utf-8")
        out, md = tmp_path / "out" / f"{method}.json", tmp_path / f"{method}.md"
        args = ["--predictions", str(ppath), "--graphs", str(gpath), "--split", "test", "--out", str(out), "--md", str(md)]
        assert m.main(args + (["--threshold-contract", "0.5"] if method == "ssgnn" else [])) == 0
        assert V.main(["metrics", str(out)]) == 0  # dòng lệnh validator S-03 nhận tệp E-01 ghi ra
        assert json.loads(out.read_text(encoding="utf-8"))["method"] == method
        assert "| Câu lệnh |" in md.read_text(encoding="utf-8")
    capsys.readouterr()
    bad = tmp_path / "bad.jsonl"
    rows = mock_predictions(graphs, method="ssgnn")
    bad.write_text("".join(json.dumps({**p, "score": None} if i == 0 else p) + "\n" for i, p in enumerate(rows)),
                   encoding="utf-8")
    assert m.main(["--predictions", str(bad), "--graphs", str(gpath), "--split", "test", "--out",
                   str(tmp_path / "bad.json")]) == 1
    err = capsys.readouterr().err
    assert "[LỖI]" in err and "dòng 1: score" in err
    assert not (tmp_path / "bad.json").exists()  # đầu vào sai thì không ghi gì
