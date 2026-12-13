#!/usr/bin/env python3
"""Máy chủ cục bộ cho trang chấm bài nhiều nhóm.

  python3 review-site/serve.py            # mở http://localhost:8765
  python3 review-site/serve.py --port 9000

- Mỗi thư mục con trong review-data/ là một nhóm. Thả thêm thư mục (hoặc file .zip) vào đó
  rồi tải lại trang là thấy nhóm mới; không cần chạy lại gì.
- Kết quả chấm của mỗi nhóm được lưu riêng ở review-results/<tên nhóm>/:
    cham_bai.json   trạng thái chấm (cờ, ghi chú, điểm) — trang tự đọc lại khi mở nhóm
    bao_cao.md      báo cáo kiểm tra đọc được ngay
    co_loi.csv      danh sách mẫu gắn cờ (mở bằng Excel)
Chỉ dùng thư viện chuẩn.
"""
import argparse
import json
import mimetypes
import shutil
import sys
import threading
import webbrowser
import zipfile
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
DATA = PROJECT / "review-data"
RESULTS = PROJECT / "review-results"
CACHE = HERE / ".cache"
sys.path.insert(0, str(HERE))
import build_data  # noqa: E402

_lock = threading.Lock()
_mem = {}  # tên nhóm -> (fingerprint, bytes json)


def groups():
    DATA.mkdir(exist_ok=True)
    # file .zip đặt thẳng trong review-data/ -> giải nén thành thư mục cùng tên
    for z in DATA.glob("*.zip"):
        if not (DATA / z.stem).exists():
            try:
                print(f"  giải nén {z.name} …", flush=True)
                build_data.extract_zip(z, DATA / z.stem)
            except (zipfile.BadZipFile, OSError) as e:
                print(f"  không giải nén được {z.name}: {e}", flush=True)
    out = []
    for d in sorted(p for p in DATA.iterdir() if p.is_dir() and not p.name.startswith(".")):
        res = RESULTS / d.name / "cham_bai.json"
        info = {"id": d.name, "reviewed": res.exists()}
        if res.exists():
            try:
                g = json.loads(res.read_text(encoding="utf-8"))
                info["flags"] = sum(len(v.get("flags", {})) for ds in ("d1", "d2") for v in g.get(ds, {}).values())
                info["saved"] = g.get("savedAt")
                info["score"] = {k: (g.get("meta", {}).get(k) or {}).get("score", "") for k in ("d1", "d2")}
            except (OSError, json.JSONDecodeError):
                pass
        out.append(info)
    return out


def group_dir(gid):
    d = (DATA / gid).resolve()
    if d.parent != DATA.resolve() or not d.is_dir():
        return None
    return d


def group_json(gid):
    d = group_dir(gid)
    if d is None:
        return None
    with _lock:
        build_data.extract_zips(d)
        fp = build_data.fingerprint(d)
        hit = _mem.get(gid)
        if hit and hit[0] == fp:
            return hit[1]
        CACHE.mkdir(exist_ok=True)
        cf = CACHE / f"{gid}.json"
        if cf.exists():
            raw = cf.read_bytes()
            head = raw[:200].decode("utf-8", "ignore")
            if f'"fp":"{fp}"' in head:
                _mem[gid] = (fp, raw)
                return raw
        print(f"  đọc bài nhóm {gid} …", flush=True)
        data = build_data.build_group(d)
        raw = json.dumps({"fp": fp, **data}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        cf.write_bytes(raw)
        _mem[gid] = (fp, raw)
        return raw


# ---------- báo cáo theo nhóm ----------
def flag_sample_id(key):
    sample = key[2:]
    if key.startswith("i:"):
        return unquote(sample)
    if key.startswith("b:"):
        image, separator, box = sample.rpartition(":")
        if separator and box.isascii() and box.isdecimal():
            return f"{unquote(image)} · BBox {int(box) + 1}"
    return sample


def bbox_counts(dataset, review):
    total = failed = 0
    for unit in dataset:
        flags = review.get(unit["code"], {}).get("flags", {})
        for image in unit["images"]:
            name = quote(image["path"] or image["name"], safe="~()*!.'-")
            count = len(image["boxes"])
            total += count
            failed += sum(f"b:{name}:{i}" in flags for i in range(count))
    return total - failed, failed


def write_report(gid, g):
    data = json.loads(group_json(gid))
    passed_boxes, failed_boxes = bbox_counts(data["d1"], g.get("d1") or {})
    out = RESULTS / gid
    out.mkdir(parents=True, exist_ok=True)
    g["savedAt"] = datetime.now().isoformat(timespec="seconds")
    (out / "cham_bai.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")

    names = {"d1": "Dataset 1 · OCR", "d2": "Dataset 2 · Dịch nghĩa"}
    kinds = {
        "p": "Patch OCR", "b": "BBox không đạt", "i": "Ảnh không đạt", "q": "Record chưa đủ điều kiện chấm",
        "a": "Gióng hàng âm", "n": "Câu song song",
    }
    rows = [["dataset", "don_vi", "loai_mau", "ma_mau", "noi_dung_mau", "ghi_loi"]]
    md = [f"# Báo cáo chấm bài: {gid}", "", f"Cập nhật: {g['savedAt'].replace('T', ' ')}", ""]
    for ds in ("d1", "d2"):
        meta = (g.get("meta") or {}).get(ds) or {}
        units = g.get(ds) or {}
        fl = [(u, k, v) for u, r in units.items() for k, v in (r.get("flags") or {}).items()]
        md += [f"## {names[ds]}", ""]
        md.append(f"- Điểm: **{meta.get('score') or '–'}**")
        if meta.get("note"):
            md.append(f"- Nhận xét: {meta['note']}")
        if ds == "d1":
            md.append(f"- Ảnh không đạt: {sum(k.startswith('i:') for _, k, _ in fl)}")
            md.append(f"- BBox đạt: {passed_boxes}")
            md.append(f"- BBox không đạt: {failed_boxes}")
            md.append(f"- Record chưa đủ điều kiện chấm: {sum(k.startswith('q:') for _, k, _ in fl)}")
            md.append(f"- Record đủ điều kiện chấm: {sum(len(r.get('eligible') or []) for r in units.values())}")
        md.append(f"- Số cờ: {len(fl)} ở {len({u for u, _, _ in fl})} đơn vị")
        md.append("")
        if fl:
            md += ["| Đơn vị | Loại | Mã mẫu | Nội dung | Ghi lỗi |", "|---|---|---|---|---|"]
            what = (g.get("what") or {}).get(ds) or {}
            for u, k, v in fl:
                w = what.get(f"{u}|{k}", "")
                cell = lambda s: str(s or "").replace("|", "\\|").replace("\n", " ")
                sample = flag_sample_id(k)
                md.append(f"| {cell(u)} | {kinds.get(k[0], k[0])} | {cell(sample)} | {cell(w)} | {cell(v)} |")
                rows.append([names[ds], u, kinds.get(k[0], k[0]), sample, w, v])
            md.append("")
    (out / "bao_cao.md").write_text("\n".join(md), encoding="utf-8")
    q = lambda v: '"' + str(v or "").replace('"', '""') + '"'
    (out / "co_loi.csv").write_text("\ufeff" + "\n".join(",".join(map(q, r)) for r in rows), encoding="utf-8")
    return g["savedAt"]


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if args and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def send_json(self, obj, raw=None, status=200):
        body = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        ctype = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        st = path.stat()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(st.st_size))
        self.send_header("Cache-Control", "max-age=3600")
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self):
        path = unquote(urlparse(self.path).path)
        parts = [p for p in path.split("/") if p]
        try:
            if not parts:
                return self.send_file(HERE / "index.html")
            if parts == ["api", "groups"]:
                return self.send_json(groups())
            if parts == ["api", "summary"]:
                out = []
                for g in groups():
                    raw = group_json(g["id"])
                    s = json.loads(raw) if raw else {}
                    out.append({**g, "stats": s.get("stats"), "pdfs": s.get("pdfs", [])})
                return self.send_json(out)
            if len(parts) == 3 and parts[:2] == ["api", "group"]:
                raw = group_json(parts[2])
                return self.send_json(None, raw) if raw else self.send_error(404, "Không có nhóm này")
            if len(parts) == 3 and parts[:2] == ["api", "review"]:
                f = RESULTS / parts[2] / "cham_bai.json"
                if group_dir(parts[2]) is None:
                    return self.send_error(404)
                return self.send_json(None, f.read_bytes()) if f.exists() else self.send_json({})
            if len(parts) >= 3 and parts[0] == "files":
                d = group_dir(parts[1])
                if d is None:
                    return self.send_error(404)
                f = (d / "/".join(parts[2:])).resolve()
                if d not in f.parents or not f.is_file():
                    return self.send_error(404)
                return self.send_file(f)
            if len(parts) == 1 and (HERE / parts[0]).is_file() and parts[0].endswith((".html", ".js", ".css")):
                return self.send_file(HERE / parts[0])
            self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_PUT(self):
        parts = [p for p in unquote(urlparse(self.path).path).split("/") if p]
        if len(parts) != 3 or parts[:2] != ["api", "review"] or group_dir(parts[2]) is None:
            return self.send_error(404)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            g = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(g, dict):
                raise ValueError
        except ValueError:
            return self.send_error(400, "JSON không hợp lệ")
        saved = write_report(parts[2], g)
        self.send_json({"ok": True, "savedAt": saved, "dir": f"review-results/{parts[2]}"})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://localhost:{a.port}/"
    print(f"Trang chấm bài: {url}\nNhóm lấy từ: {DATA}\nKết quả lưu ở: {RESULTS}\nCtrl+C để dừng.")
    if not a.no_open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
