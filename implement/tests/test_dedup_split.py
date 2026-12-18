"""Kiểm tra lọc trùng, gom nhóm và chia tập (việc D-06) trên bộ dữ liệu giả ``sbpvd.data.mock_corpus``.

Tiêu chí hoàn thành:
  1. không ``group_id`` nào nằm ở hơn một tập;
  2. không hash hàm nào nằm ở hơn một tập;
  3. kiểm tra gần trùng chéo tập dưới ngưỡng;
  4. báo cáo tỷ lệ lớp từng tập;
  5. chạy lại cùng seed cho manifest giống hệt.
Kèm: các ca trùng tuyệt đối, gần trùng, hàm thư viện, xung đột nhãn được xử lý đúng; bộ kiểm tra bắt được manifest
bị làm hỏng; manifest dùng được với bộ chặn rò rỉ của M-03.
"""

from __future__ import annotations

import copy
import hashlib
import json
import random

import pytest

np = pytest.importorskip("numpy", reason='cần numpy: cài nhóm eval hoặc ml (README, mục "Cài thêm khi cần")')

from sbpvd.data import dedup_split as D  # noqa: E402
from sbpvd.data import mock_corpus as MC  # noqa: E402
from sbpvd.data.validate import validate_jsonl as validate_samples  # noqa: E402
from sbpvd.graph.validate import validate_jsonl as validate_graphs  # noqa: E402


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    return MC.build(tmp_path_factory.mktemp("corpus"), contracts=60, seed=0)


def build(corpus, **cfg):
    base = D.load_config()
    base.update(cfg)
    return D.build_split([corpus.samples], [corpus.graphs], corpus.sources, base=corpus.root, cfg=base)


@pytest.fixture(scope="module")
def result(corpus):
    return build(corpus)


def check(manifest, corpus, fps, **kw):
    return D.check_split(manifest, [corpus.graphs], fps, **kw)


def source_shingles(corpus, uid):
    rows = D.read_sources(corpus.sources)[uid]
    parts = [D.shingles(D.tokens((corpus.root / r["local_path"]).read_text(encoding="utf-8")), 5) for r in rows]
    return np.unique(np.concatenate(parts))


# ---------------------------------------------------------------------------
# Token, trùng tuyệt đối, MinHash
# ---------------------------------------------------------------------------

def test_tokens_drop_comments_and_whitespace_but_keep_strings():
    text = ('pragma solidity ^0.8.0; // chú thích\r\n/* khối\n nhiều dòng */ contract A {\n'
            '  string s = "a // không phải chú thích /* */";\tbytes h = hex"00ff";\n'
            "  function f() { x += 1e18; y = 0xAbC >>> 2; }\n} /* chưa đóng")
    assert D.tokens(text) == [
        "pragma", "solidity", "^", "0.8", ".0", ";", "contract", "A", "{",
        "string", "s", "=", '"a // không phải chú thích /* */"', ";", "bytes", "h", "=", 'hex"00ff"', ";",
        "function", "f", "(", ")", "{", "x", "+=", "1e18", ";", "y", "=", "0xAbC", ">>>", "2", ";", "}", "}",
    ]


def test_exact_digest_ignores_only_comments_and_whitespace():
    rng = random.Random(1)
    text = MC._render("A", MC._body(rng))
    same = MC._reformat(text, random.Random(2))
    assert same != text
    fp = D.fingerprint([text], 5, 128)
    assert D.fingerprint([same], 5, 128).digest == fp.digest
    assert D.fingerprint([text.replace("contract A", "contract B")], 5, 128).digest != fp.digest
    # hợp đồng nhiều tệp: không phụ thuộc thứ tự tệp
    assert D.fingerprint(["a;", "b;"], 5, 128).digest == D.fingerprint(["b;", "a;"], 5, 128).digest


def test_minhash_estimate_is_close_to_true_jaccard():
    rng = random.Random(3)
    base = [f"t{rng.randrange(10**6)}" for _ in range(3000)]
    for keep in (1.0, 0.95, 0.8, 0.5, 0.0):
        other = [t if rng.random() < keep else f"u{rng.randrange(10**6)}" for t in base]
        a, b = D.shingles(base, 5), D.shingles(other, 5)
        est = float(np.mean(D.minhash(a, 128) == D.minhash(b, 128)))
        assert abs(est - D.jaccard(a, b)) <= 0.1, (keep, est, D.jaccard(a, b))


def test_minhash_signature_is_pinned():
    """Chữ ký chỉ phụ thuộc vào văn bản: đổi cách băm thì manifest đổi, phải lên data-v2."""
    sig = D.fingerprint(["contract A { uint256 x = 1; function f() public { x += 2; } }"], 5, 128).signature
    assert sig.dtype == np.uint64 and len(sig) == 128
    assert hashlib.sha256(sig.astype("<u8").tobytes()).hexdigest()[:16] == PINNED_SIGNATURE


PINNED_SIGNATURE = "c0f72d6fd350a3ab"


def test_mock_corpus_passes_validators(corpus):
    assert validate_samples(corpus.samples) == []
    assert validate_graphs(corpus.graphs) == []
    assert corpus.truth["samples"] == corpus.truth["graphs"] + 1  # đúng một mẫu không có đồ thị


# ---------------------------------------------------------------------------
# Tiêu chí 1–4: không rò rỉ, tỷ lệ lớp
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("exhaustive_limit", [D.EXHAUSTIVE_LIMIT, 0], ids=["moi-cap", "ung-vien-lsh"])
def test_no_leak_between_splits(result, corpus, exhaustive_limit):
    c = check(result.manifest, corpus, result.fingerprints, exhaustive_limit=exhaustive_limit)
    assert c.group_leaks == [] and c.function_leaks == [] and c.near_dup_leaks == []
    assert c.exhaustive == (exhaustive_limit > 0)
    assert c.max_cross_jaccard < 0.8 and c.ok
    if c.exhaustive:  # LSH chỉ đưa ra cặp đủ giống; dữ liệu giả không có cặp nào như vậy ở hai tập
        n = len(result.manifest["contracts"])
        sizes = [v["contracts"] for v in result.manifest["splits"].values()]
        assert c.cross_pairs_checked == (n * n - sum(k * k for k in sizes)) // 2


def test_every_kept_sample_follows_its_contract_group(result):
    m = result.manifest
    for sid, split in m["samples"].items():
        assert m["groups"][m["contracts"][D.contract_of(sid)]]["split"] == split
    assert set(m["samples"]).isdisjoint(m["removed"])
    assert len(m["samples"]) + len(m["removed"]) == m["counts"]["samples_in"]


def test_class_ratio_reported_and_stratified(result):
    sp = result.manifest["splits"]
    groups = result.manifest["groups"].values()
    # trọng số của từng tầng: số nhãn 1 ở tầng dương, số câu lệnh ở tầng âm; lệch không quá nhóm lớn nhất của tầng
    for positive, key in ((True, "positives"), (False, "statements")):
        gs = [g for g in groups if (g["positives"] > 0) == positive]
        total, biggest = sum(g[key] for g in gs), max(g[key] for g in gs)
        for s, target in (("train", 0.8), ("val", 0.1), ("test", 0.1)):
            load = sum(g[key] for g in gs if g["split"] == s)
            assert abs(load - target * total) <= biggest, (positive, s, load, total)
    for s in D.SPLITS:
        assert sp[s]["positive_rate"] == round(sp[s]["positives"] / sp[s]["statements"], 6)
    for s in ("val", "test"):  # cả hai tầng đều có mặt ở val và test
        assert any(g["split"] == s and g["positives"] > 0 for g in groups)
        assert any(g["split"] == s and g["positives"] == 0 for g in groups)


# ---------------------------------------------------------------------------
# Các ca trùng
# ---------------------------------------------------------------------------

def test_exact_duplicate_contract_is_removed(result, corpus):
    first, copy_ = corpus.truth["exact"]
    m = result.manifest
    dropped = [sid for sid in m["removed"] if D.contract_of(sid) == copy_]
    assert dropped and all(m["removed"][s] == {"reason": "dup_contract", "dup_of": first} for s in dropped)
    assert first in m["contracts"] and copy_ not in m["contracts"]


def test_near_duplicates_share_a_group_far_ones_do_not(result, corpus):
    m = result.manifest
    near, far = corpus.truth["near"], corpus.truth["far"]
    assert D.jaccard(*(source_shingles(corpus, u) for u in near)) >= 0.8
    assert D.jaccard(*(source_shingles(corpus, u) for u in far)) < 0.8
    assert m["contracts"][near[0]] == m["contracts"][near[1]]
    assert m["contracts"][far[0]] != m["contracts"][far[1]]
    assert [near[0], near[1]] in [p[:2] for p in m["near_dup_pairs"]]


def test_library_function_kept_once_without_merging_groups(result, corpus):
    m = result.manifest
    lib = corpus.truth["library"]
    kept = [s for s in lib["sample_ids"] if s in m["samples"]]
    assert len(kept) == 1
    assert all(m["removed"][s] == {"reason": "dup_function", "dup_of": kept[0]} for s in lib["sample_ids"]
               if s != kept[0])
    assert len({m["contracts"][u] for u in lib["contracts"]}) == len(lib["contracts"])


def test_label_conflict_keeps_positive_copy_and_is_logged(result, corpus):
    m = result.manifest
    pos, neu = corpus.truth["conflict"]["positive"], corpus.truth["conflict"]["neutral"]
    assert pos in m["samples"] and m["removed"][neu] == {"reason": "dup_function", "dup_of": pos}
    assert {"kept": pos, "copies": 2, "positive_copies": 1} in m["label_conflicts"]
    assert m["counts"]["label_conflicts"] == len(m["label_conflicts"]) >= 1


def test_sample_without_graph_is_removed(result, corpus):
    assert result.manifest["removed"][corpus.truth["no_graph"]] == {"reason": "no_graph", "dup_of": ""}


def test_multi_file_contract_is_one_unit(result, corpus):
    uid = corpus.truth["project"]
    assert len(D.read_sources(corpus.sources)[uid]) == 2
    assert uid in result.manifest["contracts"]


# ---------------------------------------------------------------------------
# Tiêu chí 5: chạy lại cùng seed cho manifest giống hệt
# ---------------------------------------------------------------------------

def test_same_seed_gives_identical_manifest(result, corpus):
    assert D.dumps_manifest(build(corpus).manifest) == D.dumps_manifest(result.manifest)


def test_streamed_manifest_is_byte_identical(result, tmp_path):
    path = tmp_path / "manifest.json"
    sha = D.write_manifest(result.manifest, path)
    text = D.dumps_manifest(result.manifest).encode("utf-8")
    assert path.read_bytes() == text and sha == hashlib.sha256(text).hexdigest()


def test_cli_twice_gives_identical_files(corpus, tmp_path):
    def run(out):
        return D.main(["run", "--samples", str(corpus.samples), "--graphs", str(corpus.graphs), "--sources",
                       str(corpus.sources), "--base", str(corpus.root), "--out", str(out)])
    assert run(tmp_path / "a") == 0 and run(tmp_path / "b") == 0
    for name in ("manifest.json", "train.jsonl", "val.jsonl", "test.jsonl"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_other_seed_gives_other_split_still_without_leak(result, corpus):
    other = build(corpus, seed=1)
    assert other.manifest["samples"].keys() == result.manifest["samples"].keys()
    assert other.manifest["samples"] != result.manifest["samples"]
    assert check(other.manifest, corpus, other.fingerprints).ok


# ---------------------------------------------------------------------------
# Bộ kiểm tra bắt được manifest hỏng
# ---------------------------------------------------------------------------

def _other(split):
    return "val" if split != "val" else "test"


def corrupt_sample_split(m, corpus):
    sid = next(s for s in m["samples"] if m["groups"][m["contracts"][D.contract_of(s)]]["samples"] > 1)
    m["samples"][sid] = _other(m["samples"][sid])
    return "group_leaks"


def corrupt_near_dup_into_other_split(m, corpus):
    a, b = corpus.truth["near"]
    g = m["contracts"][a]
    new = _other(m["groups"][g]["split"])
    m["groups"][g]["contracts"].remove(b)
    m["groups"][f"g-{b}"] = {**m["groups"][g], "split": new, "contracts": [b]}
    m["contracts"][b] = f"g-{b}"
    for sid in m["samples"]:
        if D.contract_of(sid) == b:
            m["samples"][sid] = new
    return "near_dup_leaks"


def corrupt_function_kept_twice(m, corpus):
    for sid, r in m["removed"].items():
        if r["reason"] == "dup_function":
            own = m["contracts"].get(D.contract_of(sid))
            if own and m["groups"][own]["split"] != m["samples"][r["dup_of"]]:
                m["samples"][sid] = m["groups"][own]["split"]
                return "function_leaks"
    raise AssertionError("bộ dữ liệu giả cần một bản hàm trùng ở tập khác bản được giữ")


def corrupt_contract_in_two_groups(m, corpus):
    g1, g2 = list(m["groups"])[:2]
    m["groups"][g2]["contracts"].append(m["groups"][g1]["contracts"][0])
    return "group_leaks"


@pytest.mark.parametrize("corrupt", [corrupt_sample_split, corrupt_near_dup_into_other_split,
                                     corrupt_function_kept_twice, corrupt_contract_in_two_groups])
@pytest.mark.parametrize("exhaustive_limit", [D.EXHAUSTIVE_LIMIT, 0], ids=["moi-cap", "ung-vien-lsh"])
def test_check_catches_corrupted_manifest(result, corpus, corrupt, exhaustive_limit):
    m = copy.deepcopy(result.manifest)
    field = corrupt(m, corpus)
    c = check(m, corpus, result.fingerprints, exhaustive_limit=exhaustive_limit)
    assert getattr(c, field) and not c.ok


# ---------------------------------------------------------------------------
# Thuật toán chia
# ---------------------------------------------------------------------------

def test_assign_splits_hits_ratios_and_puts_large_groups_first():
    groups = {f"g{i:04d}": {"statements": 10, "positives": 0} for i in range(1000)}
    groups["huge"] = {"statements": 3000, "positives": 0}
    out = D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, seed=0, large_group=0.05)
    assert out["huge"] == "train"
    load = {s: sum(groups[g]["statements"] for g in out if out[g] == s) for s in D.SPLITS}
    assert load == {"train": 10400, "val": 1300, "test": 1300}  # đúng 80/10/10 của 13.000
    assert D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, 0, 0.05) == out


@pytest.mark.parametrize("seed", range(10))
def test_large_groups_placed_first_keep_ratios(seed):
    """Hai nhóm lớn (mỗi nhóm 40%): xếp chúng trước thì train vừa đủ 80%, val/test lệch không quá một nhóm nhỏ."""
    groups = {"big1": {"statements": 400, "positives": 0}, "big2": {"statements": 400, "positives": 0}}
    groups.update({f"s{i:02d}": {"statements": 10, "positives": 0} for i in range(20)})
    out = D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, seed=seed, large_group=0.05)
    load = {s: sum(groups[g]["statements"] for g in out if out[g] == s) for s in D.SPLITS}
    assert out["big1"] == out["big2"] == "train"
    assert load == {"train": 800, "val": 100, "test": 100}


def test_assign_splits_balances_positives_not_statements_in_positive_stratum():
    """Tầng dương cân theo số nhãn 1: nhóm nhiều câu lệnh nhưng ít nhãn 1 không được làm lệch phần nhãn 1 của val/test."""
    groups = {f"a{i:03d}": {"statements": 1000, "positives": 1} for i in range(8)}
    groups.update({f"b{i:03d}": {"statements": 10, "positives": 10} for i in range(80)})
    out = D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, seed=3, large_group=0.05)
    total = sum(g["positives"] for g in groups.values())
    for s, r in (("train", 0.8), ("val", 0.1), ("test", 0.1)):
        load = sum(groups[g]["positives"] for g in out if out[g] == s)
        assert abs(load - r * total) <= 10  # lệch không quá một nhóm


def test_assign_splits_stratifies_by_positive_groups():
    groups = {f"p{i:03d}": {"statements": 50, "positives": 2} for i in range(100)}
    groups.update({f"n{i:03d}": {"statements": 5, "positives": 0} for i in range(400)})
    out = D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, seed=7, large_group=0.05)
    for prefix, n in (("p", 100), ("n", 400)):
        counts = {s: sum(1 for g in out if g.startswith(prefix) and out[g] == s) for s in D.SPLITS}
        assert counts == {"train": n * 8 // 10, "val": n // 10, "test": n // 10}


# ---------------------------------------------------------------------------
# Đầu ra dùng tiếp: đồ thị theo tập, M-03, báo cáo
# ---------------------------------------------------------------------------

def test_split_graph_files_hold_exactly_the_kept_samples(result, corpus, tmp_path):
    counts = D.write_split_graphs(result.manifest, [corpus.graphs], tmp_path)
    original = {json.loads(line)["sample_id"]: line for line in corpus.graphs.read_text(encoding="utf-8").splitlines()}
    for s in D.SPLITS:
        lines = (tmp_path / f"{s}.jsonl").read_text(encoding="utf-8").splitlines()
        sids = [json.loads(line)["sample_id"] for line in lines]
        assert counts[s] == len(lines) == result.manifest["splits"][s]["samples"]
        assert sorted(sids) == sorted(k for k, v in result.manifest["samples"].items() if v == s)
        assert all(original[sid] == line for sid, line in zip(sids, lines))


def test_manifest_works_with_m03_split_guard(result, corpus, tmp_path):
    pytest.importorskip("torch", reason='cần nhóm ml cho M-03')
    from sbpvd.train import train as TR

    path = tmp_path / "manifest.json"
    path.write_text(D.dumps_manifest(result.manifest), encoding="utf-8")
    D.write_split_graphs(result.manifest, [corpus.graphs], tmp_path)
    split_map, _ = TR.load_split_manifest(path)
    train = TR.read_graphs(tmp_path / "train.jsonl")
    assert TR.check_split(train, "train", split_map) == result.manifest["splits"]["train"]["samples"]
    with pytest.raises(TR.SplitLeakError):
        TR.check_split(TR.read_graphs(tmp_path / "test.jsonl"), "train", split_map)


def test_report_shows_ratios_and_checks(result, corpus):
    c = check(result.manifest, corpus, result.fingerprints)
    text = D.render_report(result.manifest, c, "abc123")
    assert "| train |" in text and "| val |" in text and "| test |" in text
    assert text.count("| Đạt |") == 3 and "KHÔNG ĐẠT" not in text
    assert "Tỷ lệ nhãn 1" in text and "abc123" in text


# ---------------------------------------------------------------------------
# Lỗi đầu vào và cấu hình
# ---------------------------------------------------------------------------

def test_graph_without_sample_is_rejected(corpus, tmp_path):
    lines = corpus.graphs.read_text(encoding="utf-8").splitlines()
    g = json.loads(lines[0])
    g["sample_id"] = g["graph_id"] = "mk-9999__X__f__orig"
    bad = tmp_path / "graphs.jsonl"
    bad.write_text("\n".join(lines + [json.dumps(g)]) + "\n", encoding="utf-8")
    with pytest.raises(D.SplitError, match="không có trong samples"):
        D.build_split([corpus.samples], [bad], corpus.sources, base=corpus.root, cfg=D.load_config())


def test_changed_source_file_is_rejected(corpus, tmp_path):
    rows = D.read_sources(corpus.sources)
    uid = sorted(rows)[3]
    src = corpus.root / rows[uid][0]["local_path"]
    original = src.read_bytes()
    try:
        src.write_bytes(original + "\n// sửa sau D-01\n".encode("utf-8"))
        with pytest.raises(D.SplitError, match="sha256 khác manifest nguồn"):
            build(corpus)
    finally:
        src.write_bytes(original)


@pytest.mark.parametrize("change, message", [
    ({"ratios": {"train": 0.8, "val": 0.1, "test": 0.2}}, "tổng tỷ lệ"),
    ({"near_dup": {"num_perm": 128, "shingle": 5, "bands": 30, "threshold": 0.8}}, "chia hết"),
    ({"seed": -1}, "seed"),
    ({"extra": 1}, "khóa lạ"),
])
def test_bad_config_is_rejected(change, message):
    cfg = D.load_config()
    cfg.update(change)
    with pytest.raises(D.SplitError, match=message):
        D.check_config(cfg)


def test_cli_check_fails_on_corrupted_manifest(result, corpus, tmp_path, capsys):
    m = copy.deepcopy(result.manifest)
    corrupt_near_dup_into_other_split(m, corpus)
    path = tmp_path / "manifest.json"
    path.write_text(D.dumps_manifest(m), encoding="utf-8")
    args = ["check", "--manifest", str(path), "--graphs", str(corpus.graphs), "--sources", str(corpus.sources),
            "--base", str(corpus.root)]
    assert D.main(args) == 1
    assert "KHÔNG ĐẠT" in capsys.readouterr().out
    path.write_text(D.dumps_manifest(result.manifest), encoding="utf-8")
    assert D.main(args) == 0


# ---------------------------------------------------------------------------
# Tối ưu cho dữ liệu thật: nhóm và kiểm tra rò rỉ không đổi so với cách làm đơn giản
# ---------------------------------------------------------------------------

def _clustered_signatures(seed=0, n=300, num_perm=128):
    """Chữ ký giả có các cụm gần trùng lớn (như token ERC20 lặp lại) lẫn hợp đồng khác xa."""
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 2**32, size=(12, num_perm), dtype=np.uint64)
    sigs = np.empty((n, num_perm), dtype=np.uint64)
    for i in range(n):
        s = base[i % 12].copy()
        flip = rng.random(num_perm) < rng.choice([0.02, 0.1, 0.3, 0.9])
        s[flip] = rng.integers(0, 2**32, size=int(flip.sum()), dtype=np.uint64)
        sigs[i] = s
    return sigs, np.ones(n, dtype=bool)


def _components(n, pairs):
    uf = D.UnionFind(n)
    for i, j, _ in pairs:
        uf.union(i, j)
    return [uf.find(i) for i in range(n)]


def test_spanning_forest_pairs_give_same_groups_as_all_pairs():
    sigs, valid = _clustered_signatures()
    all_pairs = D.near_dup_pairs(sigs, valid, 32, 0.8)
    uf = D.UnionFind(len(sigs))
    forest = D.near_dup_pairs(sigs, valid, 32, 0.8, uf)
    assert [uf.find(i) for i in range(len(sigs))] == _components(len(sigs), all_pairs)
    assert len(forest) < len(all_pairs)  # có cụm lớn: rừng khung ít cạnh hơn hẳn
    assert set((i, j) for i, j, _ in forest) <= set((i, j) for i, j, _ in all_pairs)
    assert len(forest) == len(sigs) - len(set(_components(len(sigs), all_pairs)))


def test_lsh_leak_check_matches_pairwise_reference():
    sigs, valid = _clustered_signatures(seed=1, n=200)
    uids = [f"c{i:03d}" for i in range(len(sigs))]
    rng = np.random.default_rng(5)
    split_of = {u: D.SPLITS[int(rng.integers(0, 3))] for u in uids}
    fps = {u: D.Fingerprint("d" + u, sigs[i], 10) for i, u in enumerate(uids)}
    cfg = D.check_config({"seed": 0, "ratios": {"train": 0.8, "val": 0.1, "test": 0.1},
                          "near_dup": {"num_perm": 128, "shingle": 5, "bands": 32, "threshold": 0.8},
                          "large_group": 0.05})
    groups = {f"g-{u}": {"split": split_of[u], "contracts": [u], "samples": 1, "statements": 1, "positives": 0}
              for u in uids}
    manifest = {"config": cfg, "samples": {f"{u}__C__f__orig": split_of[u] for u in uids},
                "contracts": {u: f"g-{u}" for u in uids}, "groups": groups}
    c = D.check_split(manifest, [], fps, exhaustive_limit=0)
    # Bản tham chiếu: vòng lặp từng cặp như trước khi tối ưu.
    idx = {u: D.SPLITS.index(split_of[u]) for u in uids}
    seen, best, leaks = set(), 0, []
    for members in D._candidate_buckets(sigs, valid, 32):
        for a in members:
            for b in members:
                if a < b and idx[uids[a]] != idx[uids[b]] and (a, b) not in seen:
                    seen.add((a, b))
                    agree = int((sigs[a] == sigs[b]).sum())
                    best = max(best, agree)
                    if agree >= D.min_agree(0.8, 128):
                        leaks.append((uids[a], uids[b], round(agree / 128, 4)))
    assert c.cross_pairs_checked == len(seen) > 0
    assert c.max_cross_jaccard == round(best / 128, 4)
    assert c.near_dup_leaks == sorted(leaks) and leaks  # dữ liệu cố ý có cặp gần trùng ở hai tập


def test_lock_and_verify_lock(tmp_path, result, corpus):
    out = tmp_path / "splits"
    out.mkdir()
    text = D.dumps_manifest(result.manifest)
    (out / "manifest.json").write_text(text, encoding="utf-8", newline="\n")
    D.write_split_graphs(result.manifest, [corpus.graphs], out)
    lock = D.make_lock(out, "data-test")
    assert lock["manifest"]["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert D.verify_lock(lock, out) == []
    with open(out / "val.jsonl", "a", encoding="utf-8") as f:
        f.write("\n")  # một byte thừa cũng bị phát hiện
    assert any("val.jsonl" in p for p in D.verify_lock(lock, out))


# ---------------------------------------------------------------------------
# Ràng buộc với lần chia cũ (--forced-from, X-04, overflow-label-spec.md mục 9)
# ---------------------------------------------------------------------------

def test_assign_splits_with_fixed_groups_keeps_them_and_ratios():
    groups = {f"g{i:04d}": {"statements": 10, "positives": 0} for i in range(1000)}
    fixed = {f"g{i:04d}": "test" for i in range(50)}          # 500 câu lệnh đã ở test
    out = D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, 0, 0.05, fixed)
    assert all(out[g] == "test" for g in fixed)
    load = {s: sum(groups[g]["statements"] for g in out if out[g] == s) for s in D.SPLITS}
    assert load == {"train": 8000, "val": 1000, "test": 1000}
    assert D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, 0, 0.05, None) == \
        D.assign_splits(groups, {"train": 0.8, "val": 0.1, "test": 0.1}, 0, 0.05)


def test_forced_split_follows_old_split_with_priority(result, corpus, tmp_path):
    m = result.manifest
    old_path = tmp_path / "old.json"
    old_path.write_text(D.dumps_manifest(m), encoding="utf-8")
    forced = D.forced_splits(old_path)
    assert set(m["contracts"]) <= set(forced)
    # Đảo tập cũ của mọi hợp đồng: lần chia mới phải theo đúng tập đã ép.
    flip = {"train": "test", "val": "train", "test": "val"}
    forced2 = {u: flip[s] for u, s in forced.items()}
    new = D.build_split([corpus.samples], [corpus.graphs], corpus.sources, base=corpus.root, cfg=D.load_config(),
                        forced=forced2, forced_source={"source": "old.json"})
    nm = new.manifest
    for u, g in nm["contracts"].items():
        assert nm["groups"][g]["split"] == forced2[u]
    assert nm["forced"]["groups_forced"] == len(nm["groups"]) and nm["forced"]["groups_conflict"] == 0
    assert D.check_split(nm, [corpus.graphs], new.fingerprints).ok
    # Một nhóm có hai hợp đồng ở hai tập cũ khác nhau: lấy test trước val, val trước train.
    g, v = next((g, v) for g, v in nm["groups"].items() if len(v["contracts"]) > 1)
    a, b = v["contracts"][:2]
    mixed = {**forced2, a: "train", b: "val"}
    for u in v["contracts"][2:]:
        mixed[u] = "train"
    nm2 = D.build_split([corpus.samples], [corpus.graphs], corpus.sources, base=corpus.root, cfg=D.load_config(),
                        forced=mixed).manifest
    assert nm2["groups"][g]["split"] == "val" and nm2["forced"]["groups_conflict"] >= 1
    # Bộ kiểm tra bắt hợp đồng test cũ rơi vào train.
    bad = copy.deepcopy(nm)
    u = next(iter(bad["forced"]["contracts"]))
    bad["forced"]["contracts"][u] = "test"
    gid = bad["contracts"][u]
    bad["groups"][gid]["split"] = "train"
    for sid in bad["samples"]:
        if D.contract_of(sid) in bad["groups"][gid]["contracts"]:
            bad["samples"][sid] = "train"
    assert any("lần chia cũ" in x for x in D.check_split(bad, [corpus.graphs], new.fingerprints).group_leaks)


def test_no_forced_option_keeps_manifest_identical(result, corpus):
    again = build(corpus)
    assert "forced" not in again.manifest
    assert D.dumps_manifest(again.manifest) == D.dumps_manifest(result.manifest)
