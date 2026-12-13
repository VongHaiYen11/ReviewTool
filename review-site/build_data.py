#!/usr/bin/env python3
"""Đọc bài nộp của một nhóm (một thư mục trong review-data/) thành dữ liệu cho trang chấm.

Không giả định cấu trúc thư mục cố định. Builder tự dò:
  Dataset 1 (OCR): mọi cặp det_gt.txt + rec_gt.txt (định dạng PaddleOCR), ảnh trong images/,
                   patch trong patches/, cột OCR và SinomChar từ file xlsx theo Patch ID / ID.
  Dataset 2 (dịch): *_dich_am_parallel_color.xlsx (+ statistic.json, notes.xlsx, *_dich_nghia_parallel.tsv),
                   bảng câu Hán / Phiên âm / Dịch nghĩa (xlsx hoặc jsonl),
                   file văn bản Hán / Phiên âm / Dịch nghĩa (.txt).

Chỉ dùng thư viện chuẩn. Thường được gọi từ serve.py; chạy tay để thử:
  python3 review-site/build_data.py review-data/<tên nhóm>
"""
import json
import re
import struct
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
M = "{%s}" % NS["m"]
COLOR_NAME = {"FFFF0000": "r", "FF0000FF": "b"}  # đỏ = lệch, xanh = khớp nhờ tương đồng
SKIP_DIRS = {"review-site", "__MACOSX", ".git", "node_modules", "__pycache__"}
SPLIT_IMAGES = 8  # det_gt.txt có nhiều ảnh hơn số này thì mỗi ảnh là một đơn vị chấm


# ---------- duyệt file ----------
def walk(root):
    root = Path(root)
    out = []
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = sorted(d.iterdir())
        except OSError:
            continue
        for p in entries:
            if p.name.startswith(".") or p.name in SKIP_DIRS:
                continue
            if p.is_dir():
                stack.append(p)
            else:
                out.append(p)
    return sorted(out)


def _zip_names(zf):
    return [n for n in zf.namelist() if not n.startswith("__MACOSX/") and "/." not in "/" + n]


def extract_zip(z, target):
    """Giải nén z vào target. Nếu zip chỉ gói đúng một thư mục trùng tên target thì bỏ bớt cấp đó."""
    with zipfile.ZipFile(z) as zf:
        names = _zip_names(zf)
        tops = {n.split("/")[0] for n in names if n.split("/")[0]}
        strip = tops == {target.name} and all("/" in n for n in names)
        target.mkdir(parents=True, exist_ok=True)
        base = target.resolve()
        for n in names:
            rel = n.split("/", 1)[1] if strip else n
            if not rel:
                continue
            dest = (target / rel).resolve()
            if base not in dest.parents:
                continue  # chặn đường dẫn thoát ra ngoài
            if rel.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(n) as src, open(dest, "wb") as out:
                while True:
                    b = src.read(1 << 20)
                    if not b:
                        break
                    out.write(b)


def extract_zips(root):
    """Giải nén một lần các .zip nằm trong thư mục nhóm, vào thư mục cùng tên cạnh file zip."""
    for z in [p for p in walk(root) if p.suffix.lower() == ".zip"]:
        target = z.parent / z.stem
        try:
            with zipfile.ZipFile(z) as zf:
                tops = {n.split("/")[0] for n in _zip_names(zf) if n.split("/")[0]}
            # đã giải nén sẵn: vào thư mục cùng tên, hoặc bung thẳng cạnh file zip
            if target.exists() or (tops and all((z.parent / t).exists() for t in tops)):
                continue
            extract_zip(z, target)
        except (zipfile.BadZipFile, OSError):
            continue


# ---------- xlsx (stdlib) ----------
def _runs(node):
    if node is None:
        return ""
    rs = node.findall("m:r", NS)
    if not rs:
        return "".join(t.text or "" for t in node.iter(M + "t"))
    out = []
    for r in rs:
        text = "".join(t.text or "" for t in r.iter(M + "t"))
        col = r.find("m:rPr/m:color", NS)
        rgb = col.get("rgb") if col is not None else None
        out.append([text, COLOR_NAME.get(rgb, "")])
    return out


def _col_index(ref):
    letters = re.match(r"[A-Z]+", ref).group(0)
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def read_xlsx(path):
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            sst = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [_runs(si) for si in sst.findall("m:si", NS)]
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        first = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in sheets else sheets[0]
        sheet = ET.fromstring(z.read(first))
    rows = []
    for row in sheet.iter(M + "row"):
        cells = {}
        for c in row.findall("m:c", NS):
            t = c.get("t")
            if t == "s":
                val = shared[int(c.find("m:v", NS).text)]
            elif t == "inlineStr":
                val = _runs(c.find("m:is", NS))
            else:
                v = c.find("m:v", NS)
                val = v.text if v is not None else ""
            cells[_col_index(c.get("r"))] = val
        if cells:
            rows.append([cells.get(i, "") for i in range(max(cells) + 1)])
    return rows


def safe_xlsx(path):
    try:
        return read_xlsx(path)
    except Exception:
        return []


def plain(v):
    return "".join(t for t, _ in v) if isinstance(v, list) else (v or "")


def spans(v):
    if not isinstance(v, list):
        return [[v or "", ""]]
    out = []
    for t, c in v:
        if out and out[-1][1] == c:
            out[-1][0] += t
        else:
            out.append([t, c])
    return out


def norm(s):
    """Chuẩn hóa tiêu đề cột / tên file: bỏ dấu, chữ thường, chỉ giữ chữ và số."""
    s = unicodedata.normalize("NFD", str(s or "")).replace("đ", "d").replace("Đ", "d")
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "", s)


# ---------- kích thước ảnh ----------
def image_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(65536)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return list(struct.unpack(">II", head[16:24]))
            if head[:2] != b"\xff\xd8":
                return None
            data = head
            i = 2
            while True:
                while i + 9 > len(data):
                    more = f.read(65536)
                    if not more:
                        return None
                    data += more
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xD8, 0x01, 0xFF) or 0xD0 <= marker <= 0xD7:
                    i += 2 if marker != 0xFF else 1
                    continue
                length = struct.unpack(">H", data[i + 2:i + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return [w, h]
                i += 2 + length
    except OSError:
        return None


def read_text(p):
    try:
        return Path(p).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return ""


def nospace(s):
    return re.sub(r"\s+", "", s or "")


PID = re.compile(r"^(.*)[._-](\d+)$")


def split_pid(stem):
    m = PID.match(stem)
    return (m.group(1), int(m.group(2))) if m else (stem, None)


# ---------- Dataset 1 ----------
def ocr_index(root, files):
    """Ghép OCR thô và nhãn trong xlsx theo mã patch, ưu tiên cột OCR và SinomChar."""
    priorities = {
        "ocr": {"ocr": 2, "sinonomocr": 1, "rawocr": 1, "ocrraw": 1},
        "label": {"sinomchar": 2, "sinonomchar": 2, "sinonombook": 1, "book": 1},
    }
    idx = {}
    for p in files:
        if p.suffix.lower() != ".xlsx" or "color" in p.name or "notes" in p.name.lower():
            continue
        rows = safe_xlsx(p)
        if not rows:
            continue
        headers = [plain(h).strip() for h in rows[0]]
        head = [norm(h) for h in headers]
        idc = next((i for i, h in enumerate(head) if h in ("patchid", "id", "patch")), None)
        if idc is None:
            continue
        rel = str(p.relative_to(root))
        local = "result_dataset" not in p.name.lower()
        columns = {}
        for field, levels in priorities.items():
            matches = [(levels[h], i) for i, h in enumerate(head) if h in levels]
            if matches:
                level, col = max(matches, key=lambda item: item[0])
                columns[field] = (col, (level, local))
        if not columns:
            continue
        for r in rows[1:]:
            r = r + [""] * (len(head) + 1)
            pid = plain(r[idc]).strip()
            if not pid:
                continue
            pid = re.sub(r"\.(jpg|jpeg|png)$", "", pid, flags=re.I)
            entry = idx.setdefault(pid, {})
            for field, (col, rank) in columns.items():
                if field not in entry or rank >= entry[field]["rank"]:
                    entry[field] = {"value": plain(r[col]), "column": headers[col], "file": rel, "rank": rank}
    return idx


def find_file(rel, det_dir, sub):
    name = Path(rel).name
    for base in (det_dir, det_dir.parent, det_dir.parent.parent):
        p = base / rel
        if p.is_file():
            return p
    for p in (det_dir / sub / name, det_dir / name):
        if p.is_file():
            return p
    return None


def build_d1(root, files):
    dets = [p for p in files if p.name == "det_gt.txt"]
    if not dets:
        return []
    oidx = ocr_index(root, files)
    units, seen = [], set()
    for det in dets:
        d = det.parent
        images = []
        for line in read_text(det).splitlines():
            if not line.strip() or "\t" not in line:
                continue
            path, js = line.split("\t", 1)
            try:
                boxes = json.loads(js)
            except json.JSONDecodeError:
                boxes = []
            f = find_file(path.strip(), d, "images")
            images.append({
                "name": Path(path.strip()).name,
                "stem": Path(path.strip()).stem,
                "path": str(f.relative_to(root)) if f else None,
                "size": image_size(f) if f else None,
                "boxes": [[[round(float(x), 1) for x in pt] for pt in b.get("points", [])] for b in boxes],
                "trans": [nospace(b.get("transcription", "")) if isinstance(b.get("transcription"), str) else None for b in boxes],
            })
        stems = {im["stem"]: k for k, im in enumerate(images)}

        patches = []
        rec = d / "rec_gt.txt"
        for line in read_text(rec).splitlines():
            if not line.strip():
                continue
            path, text = (line.split("\t", 1) + [""])[:2]
            path = path.strip()
            name = Path(path).name
            pid = Path(name).stem
            istem, k = split_pid(pid)
            f = find_file(path, d, "patches")
            entry = oidx.get(pid, {})
            ocr, label = entry.get("ocr", {}), entry.get("label", {})
            patches.append({
                "id": pid, "file": str(f.relative_to(root)) if f else None,
                "text": nospace(text), "size": image_size(f) if f else None,
                "ocr": ocr.get("value"), "xgt": label.get("value"),
                "ocrColumn": ocr.get("column"), "labelColumn": label.get("column"),
                "xfile": ocr.get("file") or label.get("file"),
                "img": stems.get(istem), "n": k, "box": None,
            })

        # ghép patch với box: thử đánh số từ 0 hoặc từ 1, chọn cách khớp nhãn nhiều hơn
        for ki, im in enumerate(images):
            ps = [p for p in patches if p["img"] == ki and p["n"] is not None]
            if not ps:
                continue
            nb = len(im["boxes"])
            score = {}
            for off in (0, 1):
                score[off] = sum(1 for p in ps if 0 <= p["n"] - off < nb and im["trans"][p["n"] - off] == p["text"])
            if score[0] == score[1]:
                ns = [p["n"] for p in ps]
                off = 1 if min(ns) >= 1 and max(ns) == nb else 0
            else:
                off = max(score, key=score.get)
            for p in ps:
                if 0 <= p["n"] - off < nb:
                    p["box"] = p["n"] - off

        # đếm dòng xlsx cho mỗi ảnh (để so với số patch)
        xrows = {}
        for pid in oidx:
            s, _ = split_pid(pid)
            if s in stems:
                xrows[s] = xrows.get(s, 0) + 1

        groups = [list(range(len(images)))] if len(images) <= SPLIT_IMAGES else [[k] for k in range(len(images))]
        for g in groups:
            if not g:
                continue
            code = d.name if len(groups) == 1 else images[g[0]]["stem"]
            base, n = code, 2
            while code in seen:
                code = f"{base}~{n}"
                n += 1
            seen.add(code)
            remap = {old: new for new, old in enumerate(g)}
            ims = [images[k] for k in g]
            ps = []
            for p in patches:
                if p["img"] in remap:
                    q = dict(p)
                    q["img"] = remap[p["img"]]
                    ps.append(q)
                elif p["img"] is None and len(groups) == 1:
                    ps.append(dict(p))
            title = next((p["xgt"] for p in ps if p["xgt"] and "MASK" not in p["xgt"]), "")
            units.append({
                "code": code,
                "section": str(d.relative_to(root)),
                "title": title[:40],
                "images": ims,
                "patches": ps,
                "xlsxRows": sum(xrows.get(im["stem"], 0) for im in ims) if oidx else None,
                "hasOcr": any(p["ocr"] is not None for p in ps),
            })
    return units


# ---------- Dataset 2 ----------
def kind_of(token):
    t = norm(token)
    if "nghia" in t or t in ("quocngu", "vi", "viet"):
        return "DichNghia"
    if "phien" in t or t in ("am", "dicham", "hanviet"):
        return "PhienAm"
    if t.startswith("han") or t in ("chuhan", "hannom", "sinonom", "nom"):
        return "Han"
    return None


def strip_prefix(code):
    return re.sub(r"^CV\d+_", "", code)


def build_d2(root, files):
    units = {}

    def unit(code):
        if code not in units:
            units[code] = {"code": code, "title": "", "align": [], "colorFile": None, "summary": {},
                           "nghia": [], "sent": [], "sentFile": None, "text": {"Han": "", "PhienAm": "", "DichNghia": ""},
                           "textFiles": {}, "notes": {}, "statFile": None}
        return units[code]

    # 1) gióng hàng dịch âm (tô màu nếu có)
    COLOR, PLAIN = "_dich_am_parallel_color.xlsx", "_dich_am_parallel.tsv"
    for p in files:
        if p.name.endswith(COLOR):
            code, colored = p.name[: -len(COLOR)], True
        elif p.name.endswith(PLAIN) and not (p.parent / (p.name[: -len(PLAIN)] + COLOR)).exists():
            code, colored = p.name[: -len(PLAIN)], False
        else:
            continue
        u = unit(code)
        if colored:
            rows = safe_xlsx(p)
            rows = rows[1:] if rows and norm(plain(rows[0][0])) == "id" else rows
            for r in rows:
                r = r + ["", "", ""]
                if plain(r[0]).strip():
                    u["align"].append({"id": plain(r[0]).strip(), "han": spans(r[1]), "am": spans(r[2])})
        else:
            for i, line in enumerate(read_text(p).splitlines()):
                parts = line.split("\t") + ["", ""]
                if not line.strip() or (i == 0 and norm(parts[0]) == "id"):
                    continue
                u["align"].append({"id": parts[0].strip(), "han": [[parts[1], ""]], "am": [[parts[2], ""]]})
        u["colorFile"] = str(p.relative_to(root)) if colored else None
        u["alignFile"] = str(p.relative_to(root))
        stat = {}
        sp = p.parent / "statistic.json"
        if sp.exists():
            try:
                stat = json.loads(read_text(sp) or "{}")
            except json.JSONDecodeError:
                stat = {}
            u["statFile"] = str(sp.relative_to(root))
        u["summary"] = stat.get("summary", {}) or {}
        srows = {s.get("ID"): s for s in stat.get("rows", []) if isinstance(s, dict)}
        for a in u["align"]:
            s = srows.get(a["id"], {})
            a["err"] = s.get("hannom_error_count")
            a["sim"] = s.get("similarity_count")
            a["rate"] = s.get("match_rate")
        nf = p.parent / f"{code}_dich_nghia_parallel.tsv"
        if nf.exists():
            for line in read_text(nf).splitlines():
                if line.strip():
                    u["nghia"].append((line.split("\t") + [""])[:2])
        for npth in (p.parent / "notes.xlsx", p.parent.parent / "notes.xlsx"):
            if npth.exists() and not u["notes"]:
                nrows = safe_xlsx(npth)
                if nrows:
                    u["notes"] = {"head": [plain(x) for x in nrows[0]], "rows": [[plain(x) for x in r] for r in nrows[1:]],
                                  "file": str(npth.relative_to(root))}

    # 2) bảng câu Hán / Phiên âm / Dịch nghĩa
    def add_sent(code, sid, han, am, ng, src):
        u = unit(code)
        if u["sentFile"] not in (None, src):
            return
        u["sentFile"] = src
        u["sent"].append([sid or f"#{len(u['sent']) + 1}", han, am, ng])

    tables = [p for p in files if p.suffix.lower() == ".xlsx" and not re.search(r"parallel|notes|results?\.xlsx$|dataset1|ocr", p.name, re.I)]
    for p in tables:
        rows = safe_xlsx(p)
        if not rows:
            continue
        head = [norm(plain(h)) for h in rows[0]]
        col = {}
        for i, h in enumerate(head):
            k = kind_of(h)
            if k and k not in col:
                col[k] = i
            if h in ("lineid", "id", "pairid", "sentid", "maCau".lower()) and "id" not in col:
                col["id"] = i
            if h in ("vanban", "bia", "document", "doc", "mabia", "code") and "doc" not in col:
                col["doc"] = i
        if not {"Han", "PhienAm", "DichNghia"} <= col.keys():
            continue
        rel = str(p.relative_to(root))
        current = p.stem
        for r in rows[1:]:
            r = [plain(x).strip() for x in r] + [""] * (len(head) + 1)
            han, am, ng = r[col["Han"]], r[col["PhienAm"]], r[col["DichNghia"]]
            sid = r[col["id"]] if "id" in col else ""
            if "doc" in col and r[col["doc"]]:
                code = r[col["doc"]]
            elif sid.count(".") >= 3:
                code = ".".join(sid.split(".")[1:-2])
            else:
                if han and not am and not ng:  # dòng tiêu đề mục: Bia_xxx ...
                    if norm(han).startswith("tailieu"):
                        continue
                    current = re.split(r"[\s(（]", han, maxsplit=1)[0]
                    continue
                code = current
            if not (han or am or ng):
                continue
            if "doc" in col and "id" in col:
                sid = f"{code}#{sid}"
            add_sent(code, sid, han, am, ng, rel)

    for p in files:  # jsonl (vd. nhóm 3): chỉ dùng khi chưa có bảng câu cho văn bản đó
        if p.suffix.lower() != ".jsonl":
            continue
        rel = str(p.relative_to(root))
        for line in read_text(p).splitlines():
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(o, dict) or "han" not in o:
                continue
            code = str(o.get("van_ban") or p.stem)
            if units.get(code, {}).get("sentFile", rel) not in (None, rel):
                continue
            add_sent(code, f"{code}#{o.get('pair_id', '')}", o.get("han", ""), o.get("phien_am", ""), o.get("dich_nghia", ""), rel)

    # 3) văn bản Hán / Phiên âm / Dịch nghĩa
    txts = [p for p in files if p.suffix.lower() == ".txt"]
    txts.sort(key=lambda p: (len(p.relative_to(root).parts), str(p)))
    pending = []
    for p in txts:
        k = kind_of(p.stem)
        if k:  # Bia_x/Han.txt hoặc CV11_61/03_text_sach/han-nom.txt
            cands = [p.parent.name, p.parent.parent.name]
        else:
            k = kind_of(p.parent.name)  # Text/Han/61.txt hoặc van_ban_sach/Chu_Han/<mã>.txt
            cands = [p.stem]
        if not k:
            continue
        pending.append((k, cands, p))
    for k, cands, p in pending:
        code = next((c2 for c in cands for c2 in (c, strip_prefix(c)) if c2 in units), None)
        if code is None and not units:
            continue
        if code is None:
            continue
        u = units[code]
        if not u["text"][k]:
            u["text"][k] = read_text(p)
            u["textFiles"][k] = str(p.relative_to(root))
    if not units:  # chỉ có văn bản: mỗi văn bản là một đơn vị
        for k, cands, p in pending:
            u = unit(cands[0])
            if not u["text"][k]:
                u["text"][k] = read_text(p)
                u["textFiles"][k] = str(p.relative_to(root))

    out = []
    for code, u in units.items():
        first = (u["text"]["Han"].strip().splitlines() or [""])[0]
        if not first and u["align"]:
            first = plain(u["align"][0]["han"])
        if not first and u["sent"]:
            first = u["sent"][0][1]
        u["title"] = first.strip()[:40]
        out.append(u)

    def key(u):
        m = re.search(r"\d+", u["code"])
        return (int(m.group(0)) if m else 10**9, u["code"])
    return sorted(out, key=key)


# ---------- số liệu tổng hợp ----------
HAN_TOK = re.compile(r"\[MASK\]|MASK|\w")
OCR_TOK = re.compile(r"\[MASK\]|MASK|\S")


def han_toks(s):
    return HAN_TOK.findall(s or "")


def ocr_toks(s):
    return [
        t for t in OCR_TOK.findall(s or "")
        if t not in ("MASK", "[MASK]") and unicodedata.category(t)[0] not in ("P", "S")
    ]


def viet_words(s):
    return [w for w in (s or "").split() if re.search(r"\w", w)]


def lcs_len(a, b):
    """Độ dài dãy con chung dài nhất (thuật toán song song bit)."""
    if not a or not b:
        return 0
    masks = {}
    for i, c in enumerate(a):
        masks[c] = masks.get(c, 0) | (1 << i)
    full = (1 << len(a)) - 1
    v = full
    for c in b:
        u = v & masks.get(c, 0)
        v = ((v + u) | (v - u)) & full
    return len(a) - bin(v).count("1")


def stats(d1, d2):
    """So OCR máy với nhãn trong xlsx, bỏ qua [MASK]/MASK."""
    P = [p for u in d1 for p in u["patches"]]
    labels = [ocr_toks(p["xgt"]) for p in P]
    hit = tot = exact = cmp_n = 0
    for p, lab in zip(P, labels):
        if p["ocr"] is None or not lab:
            continue
        ocr = ocr_toks(p["ocr"])
        cmp_n += 1
        tot += len(lab)
        if ocr == lab:
            hit += len(lab)
            exact += 1
        else:
            hit += lcs_len(lab, ocr)
    s1 = {
        "units": len(d1), "images": sum(len(u["images"]) for u in d1), "patches": len(P),
        "boxes": sum(len(im["boxes"]) for u in d1 for im in u["images"]),
        "chars": sum(map(len, labels)),
        "missingLabels": sum(1 for p in P if p["xgt"] is None),
        "emptyLabels": sum(1 for p in P if p["xgt"] is not None and not p["xgt"].strip()),
        "maskOnly": sum(1 for p, lab in zip(P, labels) if (p["xgt"] or "").strip() and not lab),
        "compared": cmp_n, "ocrCharAcc": hit / tot if tot else None, "ocrExact": exact / cmp_n if cmp_n else None,
    }
    # Dataset 2: độ khớp âm tiết theo statistic.json (công cụ gióng hàng) + phép đếm chữ/âm tiết cho mọi nhóm
    mc = sum(u["summary"].get("match_count") or 0 for u in d2)
    ap = sum(u["summary"].get("alignment_positions") or 0 for u in d2)
    rows = []
    for u in d2:
        if u["align"]:
            rows += [(plain(a["han"]), plain(a["am"])) for a in u["align"]]
        else:
            rows += [(r[1], r[2]) for r in u["sent"]]
    eq = sum(1 for h, a in rows if len(han_toks(h)) == len(viet_words(a)) and h)
    s2 = {
        "docs": len(d2), "sentences": sum(len(u["sent"]) for u in d2), "alignRows": sum(len(u["align"]) for u in d2),
        "withStat": sum(1 for u in d2 if u["summary"]), "positions": ap, "matches": mc,
        "syllRate": mc / ap if ap else None,
        "errors": sum(u["summary"].get("hannom_error_count") or 0 for u in d2),
        "similar": sum(u["summary"].get("similarity_count") or 0 for u in d2),
        "countRows": len(rows), "countEqual": eq, "countRate": eq / len(rows) if rows else None,
        "emptyCells": sum(1 for u in d2 for r in u["sent"] if not (r[1] and r[2] and r[3])),
    }
    return {"d1": s1, "d2": s2}


# ---------- nhóm ----------
def build_group(group_dir):
    root = Path(group_dir).resolve()
    extract_zips(root)
    files = walk(root)
    d1 = build_d1(root, files)
    d2 = build_d2(root, files)
    pdfs = [str(p.relative_to(root)) for p in files if p.suffix.lower() == ".pdf"]
    return {"group": root.name, "stats": stats(d1, d2), "d1": d1, "d2": d2, "pdfs": pdfs}


def fingerprint(group_dir):
    """Dấu vân tay rẻ của thư mục nhóm: đổi khi thêm/sửa file."""
    n, latest, size = 0, 0.0, 0
    for p in walk(group_dir):
        try:
            st = p.stat()
        except OSError:
            continue
        n += 1
        size += st.st_size
        latest = max(latest, st.st_mtime)
    return f"xlsx-annotation-v1-{n}-{size}-{latest:.0f}"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Dùng: python3 review-site/build_data.py review-data/<tên nhóm>")
    data = build_group(sys.argv[1])
    print(f"{data['group']}: Dataset 1 = {len(data['d1'])} đơn vị, "
          f"{sum(len(u['patches']) for u in data['d1'])} patch; Dataset 2 = {len(data['d2'])} văn bản, "
          f"{sum(len(u['sent']) for u in data['d2'])} câu, {sum(len(u['align']) for u in data['d2'])} dòng gióng âm")
