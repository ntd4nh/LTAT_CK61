"""Trình bày kết quả demo (việc I-03): văn bản, JSON, HTML tĩnh tô sáng dòng."""

from __future__ import annotations

import html
import json

from sbpvd.demo.pipeline import DemoReport

LIMITATION = ("Mô hình chỉ thấy thân hàm: modifier (ví dụ nonReentrant) không có trong đồ thị, "
              "nên câu lệnh trong hàm đã được khóa vẫn có thể bị báo (đặc tả P-03 mục 1).")
MOCK_NOTE = ("CẢNH BÁO: đang dùng checkpoint mock của I-01 (huấn luyện trên dữ liệu giả); điểm không có ý nghĩa. "
             "Dùng --checkpoint hoặc chạy run_full để có checkpoint final.")


def _notes(r: DemoReport) -> list[str]:
    return ([MOCK_NOTE] if r.model.get("mock") else []) + [LIMITATION]


def to_text(r: DemoReport) -> str:
    lines = [f"Tệp: {r.file} · solc {r.solc_version} · ngưỡng {r.threshold}",
             f"Hàm đã phân tích: {len(r.functions)} · câu lệnh nghi ngờ: {len(r.findings)}", ""]
    if r.findings:
        lines.append(f"{'Dòng:cột':<12} {'Điểm':>6}  {'Hợp đồng.hàm':<28} Đoạn mã")
        for f in r.findings:
            where = f"{f.start_line}:{f.start_col}" + (f"–{f.end_line}" if f.end_line != f.start_line else "")
            lines.append(f"{where:<12} {f.score:>6.3f}  {f.contract + '.' + f.function:<28} {f.code}")
    else:
        lines.append("Không có câu lệnh nào có điểm vượt ngưỡng.")
    for s in r.skipped:
        lines.append(f"Bỏ qua {s['contract']}.{s['function']}: {s['reason']}")
    lines += ["", *_notes(r)]
    return "\n".join(lines) + "\n"


def to_json(r: DemoReport) -> str:
    return json.dumps(r.as_json(), ensure_ascii=False, indent=2) + "\n"


def to_html(r: DemoReport) -> str:
    """Trang HTML tự chứa: mã nguồn có số dòng, tô sáng mọi dòng của câu lệnh nghi ngờ, bảng tóm tắt."""
    marks: dict[int, list] = {}
    for f in r.findings:
        for line in range(f.start_line, f.end_line + 1):
            marks.setdefault(line, []).append(f)
    source = r.source.decode("utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    rows = []
    for i, text in enumerate(source, start=1):
        hits = marks.get(i, [])
        title = "; ".join(f"{f.contract}.{f.function}: điểm {f.score:.3f}" for f in hits)
        cls = ' class="hit"' if hits else ""
        tip = f' title="{html.escape(title)}"' if hits else ""
        rows.append(f'<tr{cls}{tip}><td class="n">{i}</td><td><code>{html.escape(text) or "&nbsp;"}</code></td></tr>')
    table = "".join(
        f"<tr><td>{f.start_line}:{f.start_col}</td><td>{f.score:.3f}</td><td>{html.escape(f.contract)}.{html.escape(f.function)}</td>"
        f"<td><code>{html.escape(f.code)}</code></td></tr>" for f in r.findings) or '<tr><td colspan="4">Không có câu lệnh nào vượt ngưỡng.</td></tr>'
    return f"""<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Câu lệnh nghi ngờ reentrancy — {html.escape(r.file)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;color:#1b1b1b}} h1{{font-size:20px}}
table{{border-collapse:collapse}} .summary td,.summary th{{border:1px solid #ccc;padding:4px 8px;text-align:left}}
.src{{font-family:ui-monospace,Consolas,monospace;font-size:13px;margin-top:16px}} .src td{{padding:0 8px;white-space:pre}}
.n{{color:#888;text-align:right;user-select:none}} tr.hit{{background:#ffe3a3}} .note{{color:#555;font-size:13px}}
</style></head><body>
<h1>Câu lệnh nghi ngờ reentrancy — {html.escape(r.file)}</h1>
<p>solc {html.escape(r.solc_version)} · ngưỡng {r.threshold} · {len(r.functions)} hàm · {len(r.findings)} câu lệnh nghi ngờ</p>
<table class="summary"><tr><th>Dòng:cột</th><th>Điểm</th><th>Hợp đồng.hàm</th><th>Đoạn mã</th></tr>{table}</table>
{"".join(f'<p class="note">{html.escape(n)}</p>' for n in _notes(r))}
<table class="src">{"".join(rows)}</table>
</body></html>
"""


RENDERERS = {"text": to_text, "json": to_json, "html": to_html}
