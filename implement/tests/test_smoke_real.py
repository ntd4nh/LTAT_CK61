"""Test cho lệnh I-02 ``sbpvd.scripts.smoke_real`` (chạy thông cả chuỗi trên một lát nhỏ dữ liệu thật).

Các hàm phụ (chia tạm, đọc đồ thị đã lưu) được test trên dữ liệu viết tay. Lần chạy thật trên dữ liệu của dự án cần
``data/`` (không có trên Git) và gọi solc nên chậm; chỉ chạy khi đặt ``SBPVD_REAL_SMOKE=1``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from sbpvd.scripts import smoke_real as SR

ROOT = Path(__file__).resolve().parents[1]


def _units(pos: int, neg: int) -> list[dict]:
    return ([{"uid": f"p{i:02d}", "positives": 1 + i} for i in range(pos)]
            + [{"uid": f"n{i:02d}", "positives": 0} for i in range(neg)])


def test_temp_split_interleaves_positive_and_negative_units_separately():
    split = SR.temp_split(_units(5, 10))
    pos = [split[f"p{i:02d}"] for i in range(5)]
    neg = [split[f"n{i:02d}"] for i in range(10)]
    assert pos == list(SR.PATTERN)                      # đủ 5 đơn vị có nhãn 1 thì mọi tập tạm đều có nhãn 1
    assert neg == list(SR.PATTERN) * 2
    assert set(split) == {u["uid"] for u in _units(5, 10)}


def test_temp_split_is_order_independent():
    units = _units(7, 9)
    assert SR.temp_split(units) == SR.temp_split(list(reversed(units)))


def test_graph_id_of_reads_only_the_line_head():
    line = json.dumps({"schema_version": "graph-v1", "graph_id": "g-1", "nodes": []}, separators=(",", ":"))
    assert SR.graph_id_of(line) == "g-1"
    assert SR.graph_id_of('{"schema_version":"graph-v1"}') is None
    late = '{"pad":"' + "x" * 500 + '","graph_id":"g-2"}'
    assert SR.graph_id_of(late) is None                # khóa nằm quá xa đầu dòng: không phải dòng của G-04


def test_stored_graphs_returns_only_wanted_ids(tmp_path):
    path = tmp_path / "train.jsonl"
    rows = [{"schema_version": "graph-v1", "graph_id": f"g{i}", "nodes": [i]} for i in range(5)]
    path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8")
    found = SR.stored_graphs({"g1", "g3", "missing"}, path)
    assert found == {"g1": rows[1], "g3": rows[3]}


@pytest.mark.skipif(os.environ.get("SBPVD_REAL_SMOKE") != "1"
                    or not (ROOT / "data" / "splits" / "manifest.json").exists()
                    or not (ROOT / "data" / "compiled" / "status.csv").exists(),
                    reason="cần data/ thật và SBPVD_REAL_SMOKE=1 (chạy chậm, gọi solc)")
def test_real_slice_runs_end_to_end(tmp_path):
    report = SR.run(tmp_path / "smoke", units=12, positive_units=6, epochs=1, log=lambda _m: None)
    assert report["ok"] and report["issues"] == []
    assert report["compare_with_stored_samples"]["mismatched"] == 0
    assert report["compare_with_data_v1_graphs"]["identical"] == report["graphs"]
    assert report["predictions"] > 0
