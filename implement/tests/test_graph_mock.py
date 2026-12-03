"""Test bộ sinh đồ thị giả graph-v1 (việc S-02).

1. ≥200 đồ thị giả qua validator; tất định theo seed; lệnh CLI ghi đúng tệp.
2. Kiểm tra trực tiếp (không qua validator) theo tiêu chí của kế hoạch: chỉ số nút trong cạnh và chỉ số
   cha trong cây đều hợp lệ, nút ảo có label = -1.
3. Mock phủ đủ loại nút, loại cạnh, call_kind, cây bị cắt, mã chết; nhãn lệch lớp theo luật L1.
4. Bản nháp G-05 nạp được mock: từ vựng, tensor hóa từng đồ thị, độ cao nút cây cho Tree-LSTM theo tầng,
   gộp batch giữ đúng độ dời chỉ số (thay cho tiêu chí "C nạp được mock bằng bản nháp G-05").

Chạy trong implement/: python -m pytest tests/test_graph_mock.py
"""

from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache

from sbpvd.graph import mock
from sbpvd.graph.validate import load_limits, validate_jsonl, validate_records

COUNT = 200


@lru_cache(maxsize=1)
def graphs() -> tuple[dict, ...]:
    return tuple(mock.generate(COUNT, seed=0))


def statement_nodes():
    return [n for g in graphs() for n in g["nodes"] if not n["virtual"]]


# ---------------------------------------------------------------------------
# 1. Hợp lệ, tất định, CLI
# ---------------------------------------------------------------------------

def test_mock_passes_validator():
    assert len(graphs()) == COUNT >= 200
    assert validate_records(enumerate(graphs(), start=1)) == []


def test_mock_is_deterministic():
    again = mock.generate(COUNT, seed=0)
    assert [mock.dumps(g) for g in again] == [mock.dumps(g) for g in graphs()]
    # Đồ thị thứ i không phụ thuộc số lượng sinh.
    assert mock.generate(20, seed=0) == list(graphs()[:20])
    assert mock.generate(20, seed=1) != list(graphs()[:20])


def test_cli_writes_valid_jsonl(tmp_path, capsys):
    out = tmp_path / "mock" / "graphs.jsonl"
    assert mock.main(["--count", "30", "--seed", "0", "--out", str(out)]) == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines == [mock.dumps(g) for g in graphs()[:30]]
    assert validate_jsonl(out) == []
    assert '"graphs": 30' in capsys.readouterr().out


# ---------------------------------------------------------------------------
# 2. Tiêu chí của kế hoạch, kiểm tra trực tiếp
# ---------------------------------------------------------------------------

def test_edge_indices_parent_indices_and_virtual_labels():
    for g in graphs():
        nodes = g["nodes"]
        assert [n["id"] for n in nodes] == list(range(len(nodes)))
        for s, d, _ in g["edges"]:
            assert 0 <= s < len(nodes) and 0 <= d < len(nodes), g["graph_id"]
        for n in nodes:
            t, v, p = n["ast"]["types"], n["ast"]["values"], n["ast"]["parent"]
            assert len(t) == len(v) == len(p) and p[0] == -1
            assert all(0 <= p[i] < i for i in range(1, len(p))), (g["graph_id"], n["id"])
            if n["virtual"]:
                assert n["label"] == -1 and n["kind"] in ("ENTRY", "EXIT")
            else:
                assert n["label"] in (0, 1)
        assert nodes[0]["kind"] == "ENTRY" and nodes[-1]["kind"] == "EXIT"


# ---------------------------------------------------------------------------
# 3. Phủ đủ trường hợp; nhãn lệch lớp
# ---------------------------------------------------------------------------

def test_mock_covers_all_kinds():
    nodes = statement_nodes()
    kinds = {n["kind"] for n in nodes}
    assert kinds == {"ExpressionStatement", "VariableDeclarationStatement", "Return", "EmitStatement",
                     "RevertStatement", "Throw", "Break", "Continue", "InlineAssembly", "IfStatement",
                     "WhileStatement", "DoWhileStatement", "ForStatement", "TryStatement"}
    edge_types = {e[2] for g in graphs() for e in g["edges"]}
    assert edge_types == {"seq", "true", "false", "loop_back", "break", "continue", "return", "revert"}
    assert {n["call_kind"] for n in nodes} == {None, "external-call", "low-level-call", "low-level-call-value",
                                               "delegatecall", "send", "transfer", "wrapper"}
    assert {g["solc_version"] for g in graphs()} == {"0.4.26", "0.8.34"}
    limits = load_limits()
    assert any(n["truncated"] and "TRUNC" in n["ast"]["types"] for n in nodes)  # cắt theo độ sâu
    assert any(n["truncated"] and len(n["ast"]["types"]) == limits["max_tree_nodes"] for n in nodes)  # theo số nút
    assert any(n["unreachable"] for n in nodes)
    assert any(n["writes_state"] for n in nodes)
    assert any(g["unsupported"] == ["InlineAssembly"] for g in graphs())
    # for không điều kiện (chỉ có cạnh true), try nhiều catch, if có lời gọi ở điều kiện
    out_types = lambda g, i: Counter(e[2] for e in g["edges"] if e[0] == i)  # noqa: E731
    headers = [(g, n) for g in graphs() for n in g["nodes"] if n["kind"] in ("ForStatement", "TryStatement", "IfStatement")]
    assert any(n["kind"] == "ForStatement" and out_types(g, n["id"]) == Counter({"true": 1}) for g, n in headers)
    assert any(n["kind"] == "TryStatement" and out_types(g, n["id"])["false"] == 2 for g, n in headers)
    assert any(n["kind"] == "IfStatement" and n["call_kind"] for g, n in headers)
    assert any(n["span"]["end_line"] > n["span"]["start_line"] for n in statement_nodes())


def test_labels_are_imbalanced_and_follow_l1():
    nodes = statement_nodes()
    positive = sum(n["label"] for n in nodes)
    rate = positive / len(nodes)
    assert 0.02 <= rate <= 0.15, rate  # lệch lớp: nhãn 1 là thiểu số
    for g in graphs():
        stripped = g["sample_id"].endswith(("__strip-R1a", "__strip-R1b"))
        stmts = g["nodes"][1:-1]
        if stripped:  # hàm đã gỡ SBP: nhãn 1 ⇔ có lời gọi ra ngoài; có ≥1 nhãn 1
            assert all(n["label"] == int(n["call_kind"] is not None) for n in stmts)
            assert any(n["label"] == 1 for n in stmts)
        else:  # hàm neutral: mọi nhãn 0, kể cả câu lệnh có lời gọi ra ngoài
            assert all(n["label"] == 0 for n in stmts)
    assert any(n["call_kind"] and n["label"] == 0 for n in nodes)
    stripped_count = sum(g["sample_id"].endswith(("strip-R1a", "strip-R1b")) for g in graphs())
    assert 0.2 <= stripped_count / COUNT <= 0.4


# ---------------------------------------------------------------------------
# 4. Bản nháp G-05: nạp mock thành mảng chỉ số
# ---------------------------------------------------------------------------

SPECIALS = ["<PAD>", "<UNK>", "<NONE>"]


def build_vocab(train: list[dict], min_freq: int = 1) -> tuple[dict[str, int], dict[str, int]]:
    """Từ vựng types và values chỉ từ đồ thị train (P-04 mục 3.1: rỗng → <NONE>, lạ → <UNK>)."""
    count_t, count_v = Counter(), Counter()
    for g in train:
        for n in g["nodes"]:
            count_t.update(n["ast"]["types"])
            count_v.update(v for v in n["ast"]["values"] if v)
    vocab = lambda c: {tok: i for i, tok in enumerate(SPECIALS + sorted(t for t, k in c.items() if k >= min_freq))}  # noqa: E731
    return vocab(count_t), vocab(count_v)


def tensorize(g: dict, vt: dict[str, int], vv: dict[str, int]) -> dict[str, list]:
    """Một đồ thị → các mảng mà Tree-LSTM theo tầng và GNN cần."""
    out = {k: [] for k in ("type_id", "value_id", "tree_parent", "tree_owner", "height", "root",
                           "edge_src", "edge_dst", "virtual", "y")}
    for n in g["nodes"]:
        base = len(out["type_id"])
        t, v, p = n["ast"]["types"], n["ast"]["values"], n["ast"]["parent"]
        heights = [0] * len(t)
        for j in range(len(t) - 1, 0, -1):  # con đứng sau cha trong duyệt trước
            heights[p[j]] = max(heights[p[j]], heights[j] + 1)
        out["type_id"] += [vt.get(x, vt["<UNK>"]) for x in t]
        out["value_id"] += [vv.get(x, vv["<UNK>"]) if x else vv["<NONE>"] for x in v]
        out["tree_parent"] += [base + x if x >= 0 else -1 for x in p]
        out["tree_owner"] += [n["id"]] * len(t)
        out["height"] += heights
        out["root"].append(base)
        out["virtual"].append(n["virtual"])
        out["y"].append(n["label"])
    for s, d, _ in g["edges"]:
        out["edge_src"].append(s)
        out["edge_dst"].append(d)
    return out


def batch(items: list[dict[str, list]]) -> dict[str, list]:
    """Gộp nhiều đồ thị: dời chỉ số nút đồ thị và nút cây."""
    out = {k: [] for k in items[0]}
    node_off = tree_off = 0
    for it in items:
        out["type_id"] += it["type_id"]
        out["value_id"] += it["value_id"]
        out["height"] += it["height"]
        out["virtual"] += it["virtual"]
        out["y"] += it["y"]
        out["tree_parent"] += [x + tree_off if x >= 0 else -1 for x in it["tree_parent"]]
        out["tree_owner"] += [x + node_off for x in it["tree_owner"]]
        out["root"] += [x + tree_off for x in it["root"]]
        out["edge_src"] += [x + node_off for x in it["edge_src"]]
        out["edge_dst"] += [x + node_off for x in it["edge_dst"]]
        node_off += len(it["y"])
        tree_off += len(it["type_id"])
    return out


def check_tensors(t: dict[str, list]) -> None:
    n_nodes, n_tree = len(t["y"]), len(t["type_id"])
    assert len(t["value_id"]) == len(t["tree_parent"]) == len(t["tree_owner"]) == len(t["height"]) == n_tree
    assert len(t["root"]) == len(t["virtual"]) == n_nodes
    for j, par in enumerate(t["tree_parent"]):
        if par == -1:
            assert t["root"][t["tree_owner"][j]] == j  # mỗi gốc ứng đúng một nút đồ thị
        else:
            assert 0 <= par < n_tree and t["tree_owner"][par] == t["tree_owner"][j]  # cha cùng cây
            assert t["height"][par] > t["height"][j]  # xử lý theo tầng: con trước cha
    assert all(0 <= x < n_nodes for x in t["edge_src"] + t["edge_dst"])
    assert all((y == -1) == v for y, v in zip(t["y"], t["virtual"]))


def test_g05_draft_loads_mock():
    train, rest = list(graphs()[:160]), list(graphs()[160:])
    vt, vv = build_vocab(train)
    assert {"ENTRY", "EXIT", "IfStatement"} <= set(vt) and {"STATE_VAR", "PARAM", "value"} <= set(vv)
    singles = [tensorize(g, vt, vv) for g in graphs()]
    for t in singles:
        check_tensors(t)
    unknown = sum(x == vv["<UNK>"] for t in singles[160:] for x in t["value_id"])
    assert unknown < 0.05 * sum(len(t["value_id"]) for t in singles[160:])  # tập token hữu hạn nhờ chuẩn hóa

    # Batch k đồ thị: giữ đúng số nút, cạnh, độ dời so với xử lý từng đồ thị riêng.
    for k in (1, 8, 32):
        parts = singles[:k]
        b = batch(parts)
        check_tensors(b)
        assert len(b["y"]) == sum(len(p["y"]) for p in parts)
        assert len(b["edge_src"]) == sum(len(p["edge_src"]) for p in parts)
        off = 0
        for p, g in zip(parts, graphs()[:k]):
            span = range(off, off + len(p["y"]))
            assert b["y"][span.start:span.stop] == [n["label"] for n in g["nodes"]]
            off += len(p["y"])
    assert rest  # phần còn lại dùng như validation: tensor hóa không cần từ vựng của nó
