"""SS-GNN theo bài báo (E-04): Tree-LSTM → GCN với attention theo loại câu lệnh (có v_fun, v_loop) → MLP([h_syn |
h_sem]); B2, B3 bỏ đúng một thành phần; các GNN của X-01 (RQ3); huấn luyện Adamax + warmup; nạp lại, chạy tiếp; giữ
định danh cấu hình GGNN cũ. Kiểm tra bằng cấu hình, danh sách tham số, hành vi, và phép tính tay trên đồ thị nhỏ."""

from __future__ import annotations

import copy
import json

import pytest
import yaml

torch = pytest.importorskip("torch", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')
pytest.importorskip("torch_geometric", reason='cần nhóm ml: xem README, mục "Cài thêm khi cần"')

from sbpvd.features import stmt_types as ST  # noqa: E402
from sbpvd.features import tensorize as T  # noqa: E402
from sbpvd.features.vocab import build_vocabs  # noqa: E402
from sbpvd.graph import mock  # noqa: E402
from sbpvd.models import ssgnn as S  # noqa: E402
from sbpvd.train import train as TR  # noqa: E402

MODEL_DIR = S.ROOT / "configs" / "model"
CONFIGS = {v: MODEL_DIR / f"{v}.yaml" for v in S.VARIANTS}
RQ3 = {g: MODEL_DIR / f"rq3-{g}.yaml" for g in S.GNN_TYPES}
SMALL = {"d_x": 16, "d_h": 20}
# config_hash của cấu hình GGNN cũ, đo trước khi thêm kiến trúc theo bài báo: không được đổi
LEGACY_HASHES = {"ssgnn": "3e51ece130c323f9", "b2": "4bdb05e7a14d8825", "b3": "a2c8ba322ee8858f"}


@pytest.fixture(scope="module")
def graphs():
    return mock.generate(24, seed=7)


@pytest.fixture(scope="module")
def data(graphs):
    vocabs = build_vocabs(graphs, split="train")
    return vocabs, T.collate(T.tensorize(graphs, vocabs))


def make(variant, vocabs, seed=0, path=None, **over):
    cfg = {**S.load_config(path or CONFIGS[variant])["model"], **SMALL, **over}
    torch.manual_seed(seed)
    return S.build_model(cfg, vocabs).eval()


# ---------------------------------------------------------------------------
# Lớp attention theo loại câu lệnh: tính tay trên đồ thị 3 nút
# ---------------------------------------------------------------------------

def test_type_attention_matches_hand_computation():
    torch.manual_seed(0)
    conv = S.TypeAttentionConv(d_in=3, d_out=2, d_type=4, heads=2)
    h = torch.randn(3, 3)
    t = torch.randn(3, 4)
    ei = torch.tensor([[0, 1, 2, 0], [2, 2, 2, 1]])  # 0→2, 1→2, 2→2 (vòng tự thân), 0→1; nút 0 không có cạnh vào
    out = conv(h, t, ei)
    u = conv.type_proj(t).view(3, 2, 2)
    msg = torch.relu(conv.lin(h))
    want = torch.zeros(3, 2)
    for i in range(3):
        src = [s for s, d in ei.t().tolist() if d == i]
        if not src:
            continue
        phis = []
        for k in range(2):
            e = torch.stack([torch.nn.functional.leaky_relu(
                torch.dot(conv.att_dst[k], u[i, k]) + torch.dot(conv.att_src[k], u[j, k]), 0.2) for j in src])
            phis.append(torch.softmax(e, 0))
        phi = torch.stack(phis).mean(0)
        want[i] = sum(p * msg[j] for p, j in zip(phi, src))
    assert torch.allclose(out, want, atol=1e-6)
    assert torch.equal(out[0], torch.zeros(2))  # không có cạnh vào: vector 0


def test_attention_is_normalized_and_depends_only_on_types():
    torch.manual_seed(1)
    conv = S.TypeAttentionConv(d_in=5, d_out=4, d_type=6, heads=3)
    ei = torch.tensor([[0, 1, 2, 3, 3, 1], [1, 1, 1, 0, 2, 3]])
    t = torch.randn(4, 6)
    phi = conv.attention(t, ei)
    sums = torch.zeros(4).index_add_(0, ei[1], phi)
    assert torch.allclose(sums[[0, 1, 2, 3]], torch.ones(4), atol=1e-6)  # mỗi nút nhận: tổng φ = 1
    # đổi nội dung nút (h) không đổi φ; đổi loại câu lệnh thì đổi
    assert torch.equal(conv.attention(t, ei), phi)
    t2 = t.clone()
    t2[0] += 1.0
    assert not torch.allclose(conv.attention(t2, ei), phi)


# ---------------------------------------------------------------------------
# Mô hình: forward/backward, nút ảo, gộp batch
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("gnn_type", S.PAPER_GNN_TYPES)
@pytest.mark.parametrize("variant", S.VARIANTS)
def test_forward_backward_logits_only_for_statement_nodes(data, variant, gnn_type):
    vocabs, b = data
    model = make(variant, vocabs, gnn_type=gnn_type).train()
    logits = model(b)
    assert b.virt_type.numel() > 0  # batch có nút ảo, nhưng không có logit cho chúng
    assert logits.shape == (b.num_nodes,) and torch.isfinite(logits).all()
    loss = torch.nn.functional.binary_cross_entropy_with_logits(logits[b.stmt_mask], b.y[b.stmt_mask].float())
    loss.backward()
    for name, p in model.named_parameters():
        assert p.grad is not None and torch.isfinite(p.grad).all(), name


@pytest.mark.parametrize("path", [CONFIGS["ssgnn"], CONFIGS["b2"], CONFIGS["b3"], RQ3["gat"], RQ3["ggnn"]])
def test_batch_logits_equal_per_graph_logits(graphs, data, path):
    """Độ dời của virt_src/virt_dst khi gộp batch đúng: logit của batch bằng logit tính riêng từng đồ thị."""
    vocabs, b = data
    model = make(None, vocabs, path=path)
    items = T.tensorize(graphs, vocabs)
    with torch.no_grad():
        whole = model(b)
        parts = torch.cat([model(T.collate([d])) for d in items])
    assert torch.allclose(whole, parts, atol=1e-5)


def test_v_fun_needs_reverse_edges_to_reach_statements(data):
    """Với cạnh đúng chiều bài báo (nút → v_fun/v_loop), nút câu lệnh không nhận được gì từ nút ảo: bật hay tắt nút
    ảo cho cùng logit. ``edge_direction: both`` (mặc định) thì nút ảo trả ngữ cảnh về sau 2 lớp."""
    vocabs, b = data
    with torch.no_grad():
        fwd = make("ssgnn", vocabs, edge_direction="forward")
        fwd_nv = make("ssgnn", vocabs, edge_direction="forward", virtual_nodes=False)
        assert torch.allclose(fwd(b), fwd_nv(b), atol=1e-6)
        both = make("ssgnn", vocabs)
        both_nv = make("ssgnn", vocabs, virtual_nodes=False)
        assert not torch.allclose(both(b), both_nv(b), atol=1e-4)


def test_statement_type_changes_ssgnn_but_not_b3(data):
    vocabs, b = data
    nb = copy.copy(b)
    nb.stmt_type = torch.full_like(b.stmt_type, ST.STMT_TYPE_ID["IfStatement"])
    with torch.no_grad():
        ss, b3 = make("ssgnn", vocabs), make("b3", vocabs)
        assert not torch.allclose(ss(b), ss(nb), atol=1e-4)
        assert torch.equal(b3(b), b3(nb))


# ---------------------------------------------------------------------------
# B2, B3 bỏ đúng một thành phần; RQ3 chỉ đổi lớp GNN
# ---------------------------------------------------------------------------

def test_config_files_differ_only_in_the_removed_component():
    raw = {v: yaml.safe_load(p.read_text(encoding="utf-8")) for v, p in CONFIGS.items()}
    diff = lambda a, b: {k for k in a["model"] if a["model"][k] != b["model"][k]}  # noqa: E731
    for v in ("b2", "b3"):
        assert raw[v]["train"] == raw["ssgnn"]["train"]
    assert diff(raw["b2"], raw["ssgnn"]) == {"variant"}
    assert diff(raw["b3"], raw["ssgnn"]) == {"variant", "num_layers"} and raw["b3"]["model"]["num_layers"] == 0
    for g, p in RQ3.items():  # X-01: B2 với lớp GNN khác, mọi thứ khác giữ nguyên
        r = yaml.safe_load(p.read_text(encoding="utf-8"))
        assert r["train"] == raw["b2"]["train"] and diff(r, raw["b2"]) == {"gnn_type"} and r["model"]["gnn_type"] == g


def test_parameter_sets_differ_only_in_the_removed_component(data):
    vocabs, _ = data
    shapes = {v: {k: tuple(t.shape) for k, t in make(v, vocabs).state_dict().items()} for v in S.VARIANTS}
    full = shapes["ssgnn"]
    tree = {k for k in full if k.startswith("tree.")}
    graph = {k for k in full if k.startswith(("convs.", "emb_stmt."))}
    assert tree and graph and any(k.startswith("emb_stmt.") for k in graph)
    assert set(shapes["b2"]) == (set(full) - tree) | {"bag_proj.weight", "bag_proj.bias"}
    assert set(shapes["b3"]) == set(full) - graph
    for k in set(shapes["b2"]) & set(full):
        assert shapes["b2"][k] == full[k], k
    # B3 không có h_sem: lớp đầu của MLP nhận d_h thay vì 2·d_h; mọi tham số khác cùng cỡ
    d_h = SMALL["d_h"]
    assert full["head.0.weight"] == (d_h, 2 * d_h) and shapes["b3"]["head.0.weight"] == (d_h, d_h)
    for k in set(shapes["b3"]) - {"head.0.weight"}:
        assert shapes["b3"][k] == full[k], k


def _without_graph_edges(b):
    nb = copy.copy(b)
    nb.edge_index = torch.empty(2, 0, dtype=torch.long)
    nb.virt_src = torch.empty(0, dtype=torch.long)
    nb.virt_dst = torch.empty(0, dtype=torch.long)
    return nb


def _star_trees(b):
    nb = copy.copy(b)
    t = b.x_type.size(0)
    is_root = torch.zeros(t, dtype=torch.bool)
    is_root[b.tree_root] = True
    child = (~is_root).nonzero(as_tuple=True)[0]
    nb.tree_edge_index = torch.stack([child, b.tree_root[b.tree_owner[child]]])
    sizes = torch.zeros(t, dtype=torch.long).index_add(0, b.tree_owner, torch.ones(t, dtype=torch.long))
    nb.tree_height = is_root.long() * (sizes[b.tree_owner] > 1).long()
    return nb


def test_b3_ignores_graph_but_ssgnn_does_not(data):
    vocabs, b = data
    with torch.no_grad():
        b3, ss = make("b3", vocabs), make("ssgnn", vocabs)
        assert torch.equal(b3(b), b3(_without_graph_edges(b)))
        assert not torch.allclose(ss(b), ss(_without_graph_edges(b)), atol=1e-4)


def test_b2_ignores_tree_shape_but_ssgnn_does_not(data):
    vocabs, b = data
    star = _star_trees(b)
    assert not torch.equal(star.tree_edge_index, b.tree_edge_index)
    with torch.no_grad():
        b2, ss = make("b2", vocabs), make("ssgnn", vocabs)
        assert torch.allclose(b2(b), b2(star), atol=1e-6)
        assert not torch.allclose(ss(b), ss(star), atol=1e-4)


# ---------------------------------------------------------------------------
# Cấu hình, định danh kiến trúc, cấu hình cũ
# ---------------------------------------------------------------------------

def test_legacy_configs_keep_their_identity():
    for v, want in LEGACY_HASHES.items():
        cfg = TR.resolve_config(S.load_config(MODEL_DIR / "legacy" / f"{v}.yaml"))
        assert "arch" not in cfg["model"] and "optimizer" not in cfg["train"]
        assert TR.config_hash(cfg) == want, v
        assert S.architecture_id(cfg["model"]) == "legacy/ggnn"


def test_architecture_ids():
    ids = {v: S.architecture_id(S.load_config(p)["model"]) for v, p in CONFIGS.items()}
    assert ids == {"ssgnn": f"paper/typeattn/{ST.STMT_TYPES_VERSION}", "b2": f"paper/typeattn/{ST.STMT_TYPES_VERSION}",
                   "b3": f"paper/none/{ST.STMT_TYPES_VERSION}"}
    assert S.architecture_id(S.load_config(RQ3["gatv2"])["model"]) == f"paper/gatv2/{ST.STMT_TYPES_VERSION}"


@pytest.mark.parametrize("bad", [
    {"arch": "legacy"}, {"arch": "paper", "bidirectional_edges": True}, {"gnn_type": "typeattn"},
    {"arch": "paper", "heads": 0}, {"arch": "paper", "edge_direction": "backward"},
    {"arch": "paper", "virtual_nodes": "yes"}, {"arch": "paper", "variant": "b3"},
    {"arch": "paper", "num_layers": 0}, {"arch": "paper", "dropout": 1.0},
])
def test_invalid_configs_are_rejected(bad):
    with pytest.raises(S.ConfigError):
        S.resolve_model_config(bad)


@pytest.mark.parametrize("bad", [{"optimizer": "sgd"}, {"warmup_epochs": -1}, {"warmup": 1}])
def test_invalid_train_options_are_rejected(bad):
    with pytest.raises(S.ConfigError):
        TR.check_train_config(bad)


def test_paper_train_config_and_warmup_schedule():
    t = TR.check_train_config(yaml.safe_load(CONFIGS["ssgnn"].read_text(encoding="utf-8"))["train"])
    assert t["optimizer"] == "adamax" and t["batch_size"] == 1024 and t["warmup_epochs"] == 1
    assert TR.warmup_steps(t, 104_283) == 102  # 1 epoch của data-v1 với lô 1024
    assert TR.warmup_steps({**t, "warmup_epochs": 0}, 10) == 0
    w = 4
    assert [TR.lr_at(t, s, w) for s in range(6)] == pytest.approx([t["lr"] * k / 4 for k in (1, 2, 3, 4)] + [t["lr"]] * 2)
    assert isinstance(TR.make_optimizer([torch.nn.Parameter(torch.zeros(1))], t), torch.optim.Adamax)
    assert isinstance(TR.make_optimizer([torch.nn.Parameter(torch.zeros(1))], {"lr": 0.1}), torch.optim.Adam)


# ---------------------------------------------------------------------------
# Huấn luyện: học thuộc mẫu nhỏ, nạp lại, chạy tiếp với warmup
# ---------------------------------------------------------------------------

PAPER_SMALL = {"model": {"arch": "paper", "d_x": 16, "d_h": 16, "dropout": 0.2},
               "train": {"optimizer": "adamax", "lr": 0.01, "warmup_epochs": 1.5, "batch_size": 8, "max_epochs": 4,
                         "patience": 4, "seed": 1}}


def test_paper_model_overfits_a_small_sample():
    graphs = mock.generate(12, seed=2)
    vocabs = build_vocabs(graphs, split="train")
    b = T.collate(T.tensorize(graphs, vocabs))
    torch.manual_seed(0)
    model = S.build_model(S.resolve_model_config({"arch": "paper", "d_x": 16, "d_h": 32, "dropout": 0.0}), vocabs)
    opt = torch.optim.Adamax(model.parameters(), lr=0.02)
    y = b.y[b.stmt_mask].float()
    assert y.sum() > 0
    for _ in range(200):
        opt.zero_grad()
        loss = torch.nn.functional.binary_cross_entropy_with_logits(model(b)[b.stmt_mask], y)
        loss.backward()
        opt.step()
    with torch.no_grad():
        pred = (model(b)[b.stmt_mask] > 0).float()
    assert loss.item() < 0.05 and torch.equal(pred, y)


def test_checkpoint_reload_gives_same_scores_and_records_architecture(tmp_path):
    graphs = mock.generate(30, seed=4)
    summary = TR.train_run(PAPER_SMALL, graphs[:22], graphs[22:], tmp_path / "run", split_manifest=None, run_id="p",
                           method="ssgnn")
    assert summary["architecture"] == f"paper/typeattn/{ST.STMT_TYPES_VERSION}"
    model, vocabs, meta = TR.load_checkpoint(tmp_path / "run" / "checkpoint.pt")
    assert meta["schema_versions"]["stmt_types"] == ST.STMT_TYPES_VERSION
    assert meta["schema_versions"]["tensor"] == T.TENSOR_FORMAT and meta["optimizer_steps"] > 0
    data = TR.GraphSet.build(graphs[22:], vocabs)
    again, _, _ = TR.load_checkpoint(tmp_path / "run" / "checkpoint.pt")
    a = TR.score_items(model, data.items, 8)
    b = TR.score_items(again, data.items, 8)
    assert all(torch.equal(x, y) for x, y in zip(a, b))
    assert TR.evaluate(model, data, 8, "cpu")["f1"] == pytest.approx(meta["val"]["f1"])


def test_checkpoint_with_other_statement_type_table_is_refused(tmp_path):
    graphs = mock.generate(30, seed=4)
    TR.train_run({**PAPER_SMALL, "train": {**PAPER_SMALL["train"], "max_epochs": 1}}, graphs[:22], graphs[22:],
                 tmp_path / "run", split_manifest=None, run_id="p")
    ckpt = torch.load(tmp_path / "run" / "checkpoint.pt", weights_only=True)
    ckpt["schema_versions"]["stmt_types"] = "stmt-types-v0"
    torch.save(ckpt, tmp_path / "bad.pt")
    with pytest.raises(TR.CheckpointError, match="loại câu lệnh"):
        TR.load_checkpoint(tmp_path / "bad.pt")


class Stop(Exception):
    pass


def test_resume_inside_warmup_is_identical(tmp_path):
    """Ngắt sau epoch 1 khi warmup còn dở (1,5 epoch), chạy tiếp: trọng số, nhật ký, số bước giống hệt chạy liền."""
    graphs = mock.generate(40, seed=5)
    ref = tmp_path / "ref"
    TR.train_run(PAPER_SMALL, graphs[:30], graphs[30:], ref, split_manifest=None, run_id="r")
    run = tmp_path / "run"

    def stop(row):
        if row["epoch"] == 1:
            raise Stop

    with pytest.raises(Stop):
        TR.train_run(PAPER_SMALL, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r", on_epoch=stop)
    TR.train_run(PAPER_SMALL, graphs[:30], graphs[30:], run, split_manifest=None, run_id="r")
    a = torch.load(ref / "checkpoint.pt", weights_only=True)
    b = torch.load(run / "checkpoint.pt", weights_only=True)
    for k in a["model_state"]:
        assert torch.equal(a["model_state"][k], b["model_state"][k]), k
    for k in ("threshold", "best_epoch", "epochs_run", "val", "optimizer_steps", "config_hash"):
        assert a[k] == b[k], k
    assert b["resumes"] == 1
    strip = lambda p: [{k: v for k, v in json.loads(x).items() if k != "seconds"}  # noqa: E731
                       for x in (p / "train_log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert strip(ref) == strip(run)


def test_gradients_are_bitwise_deterministic_on_a_large_batch():
    """Trên CPU nhiều luồng, đạo hàm của ``x[idx]`` (chỉ số lặp lại) cộng dồn không tất định; mô hình dùng
    ``index_select`` nên hai lần tính cho cùng đạo hàm đến từng bit (điều kiện để I-04 tái lập trùng khớp trên CPU).
    Batch đủ lớn (cỡ một lô 1024 đồ thị của dữ liệu thật tính theo số nút cây) để phép cộng chạy song song."""
    graphs = mock.generate(600, seed=1)
    vocabs = build_vocabs(graphs, split="train")
    b = T.collate(T.tensorize(graphs, vocabs))

    def grads(cfg):
        torch.manual_seed(0)
        model = S.build_model(S.resolve_model_config(cfg), vocabs)
        out = model(b)
        torch.nn.functional.binary_cross_entropy_with_logits(out[b.stmt_mask], b.y[b.stmt_mask].float()).backward()
        return {k: p.grad.clone() for k, p in model.named_parameters()}

    for cfg in ({"arch": "paper"}, {"arch": "paper", "variant": "b2", "gnn_type": "gat"}):
        a, c = grads(cfg), grads(cfg)
        assert all(torch.equal(a[k], c[k]) for k in a), cfg
