"""YAML saves and cc.sht-compatible CSV exports. No JSON files are ever written."""
import csv
import io
import os
import hashlib
import re
import struct
import tempfile

import yaml

from .data import KPI_COLUMNS, math_dir

ROM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THEME = "vegas-bakelite"   # the one UI look (same value as engine.DEFAULT_THEME)


def saves_dir():
    d = os.environ.get("CT_SAVES_DIR", os.path.join(ROM_DIR, "saves"))
    os.makedirs(d, exist_ok=True)
    return d


def exports_dir():
    d = os.environ.get("CT_EXPORTS_DIR", os.path.join(ROM_DIR, "exports"))
    os.makedirs(d, exist_ok=True)
    return d


def art_dir():
    """Uploaded topper / belly art for modular cabinets (outside saves/; saves only keep the file name)."""
    d = os.environ.get("CT_ART_DIR", os.path.join(ROM_DIR, "custom-art"))
    os.makedirs(d, exist_ok=True)
    return d


MAX_ART_BYTES = 8 * 1024 * 1024
MAX_ART_SIDE = 8192
ART_EXT = {"png": "png", "jpeg": "jpg", "webp": "webp"}


def sniff_image(raw):
    """(kind, width, height) of a PNG, JPEG or WebP file from its header bytes; ValueError for anything else."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) < 32:
        raise ValueError("upload a PNG, JPG or WebP image")
    if len(raw) > MAX_ART_BYTES:
        raise ValueError("image is larger than 8 MB")
    kind = w = h = None
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":
        kind, (w, h) = "png", struct.unpack(">II", raw[16:24])
    elif raw[:3] == b"\xff\xd8\xff":
        i = 2
        while i + 9 < len(raw):
            if raw[i] != 0xFF:
                break
            mk = raw[i + 1]
            if mk == 0xFF:
                i += 1
                continue
            if mk in (0xD8, 0x01) or 0xD0 <= mk <= 0xD7:
                i += 2
                continue
            (ln,) = struct.unpack(">H", raw[i + 2:i + 4])
            if 0xC0 <= mk <= 0xCF and mk not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", raw[i + 5:i + 9])
                kind = "jpeg"
                break
            i += 2 + ln
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        ch = raw[12:16]
        if ch == b"VP8 " and raw[23:26] == b"\x9d\x01\x2a":
            w, h = (struct.unpack("<H", raw[26:28])[0] & 0x3FFF), (struct.unpack("<H", raw[28:30])[0] & 0x3FFF)
        elif ch == b"VP8L" and raw[20] == 0x2F:
            bits = int.from_bytes(raw[21:25], "little")
            w, h = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        elif ch == b"VP8X":
            w, h = 1 + int.from_bytes(raw[24:27], "little"), 1 + int.from_bytes(raw[27:30], "little")
        if w is not None:
            kind = "webp"
    if kind is None:
        raise ValueError("upload a PNG, JPG or WebP image")
    if not (0 < w <= MAX_ART_SIDE and 0 < h <= MAX_ART_SIDE):
        raise ValueError(f"image must be 1 to {MAX_ART_SIDE} px on each side")
    return kind, w, h


def save_art(raw):
    """Store an uploaded insert image under art_dir() by content hash; returns its file name (the ref kept in saves)."""
    kind, _, _ = sniff_image(raw)
    ref = hashlib.sha256(raw).hexdigest()[:20] + "." + ART_EXT[kind]
    path = os.path.join(art_dir(), ref)
    if not os.path.isfile(path):
        tmp = path + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(raw)
        os.replace(tmp, path)
    return ref


def _safe_slug(slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", slug or ""):
        raise ValueError("bad save name")
    return slug


class SaveNotFound(FileNotFoundError):
    pass


def save_info(slug):
    """Metadata of an existing save (for collision prompts), or None."""
    path = os.path.join(saves_dir(), _safe_slug(slug) + ".yaml")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            st = yaml.safe_load(fh) or {}
    except yaml.YAMLError:
        st = {}
    return {"slug": slug, "name": st.get("name"), "day": st.get("day"), "bankroll": st.get("bankroll"),
            "path": f"saves/{slug}.yaml"}


BACKUP_SUFFIX = ".v011-backup.yaml"


def preserve_prebank_save(slug, path):
    """Copy the exact original bytes before the first write over a save from before banks."""
    if not os.path.exists(path):
        return
    with open(path, "rb") as fh:
        original = fh.read()
    try:
        old = yaml.safe_load(original.decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError):
        old = None
    if isinstance(old, dict) and "banks" in old:
        return
    backup = os.path.join(os.path.dirname(path), slug + BACKUP_SUFFIX)
    if os.path.lexists(backup):
        return
    fd, tmp = tempfile.mkstemp(prefix=".backup-", suffix=".tmp", dir=os.path.dirname(path))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(original)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            os.link(tmp, backup)       # atomically publish, never replace an existing backup
        except FileExistsError:
            pass
        except OSError:
            # Some filesystems do not support hard links. Exclusive creation still never overwrites.
            if os.path.lexists(backup):
                return
            try:
                out = open(backup, "xb")
            except FileExistsError:
                return
            try:
                with out:
                    out.write(original)
                    out.flush()
                    os.fsync(out.fileno())
            except BaseException:
                os.unlink(backup)
                raise
    finally:
        os.unlink(tmp)


def save_state(state):
    path = os.path.join(saves_dir(), _safe_slug(state["slug"]) + ".yaml")
    preserve_prebank_save(state["slug"], path)
    text = "# Casino Tycoon — Operator Demo v1 save\n" + yaml.safe_dump(state, sort_keys=False, allow_unicode=True, width=120)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)
    return path


def load_state(slug):
    path = os.path.join(saves_dir(), _safe_slug(slug) + ".yaml")
    if not os.path.isfile(path):
        raise SaveNotFound(f"No save named '{slug}'")
    with open(path, encoding="utf-8") as fh:
        try:
            state = yaml.safe_load(fh)
        except yaml.YAMLError as e:
            raise ValueError(f"save '{slug}' is not valid YAML") from e
    if not isinstance(state, dict):
        raise ValueError(f"save '{slug}' is not a casino save")
    for key in ("name", "slug", "seed", "day", "bankroll", "machines", "history"):
        if key not in state:
            raise ValueError(f"save is missing {key}")
    for m in state["machines"]:
        m.setdefault("facing", "se")      # saves from before rotation: every cabinet faces se
        m.setdefault("history", [])       # saves from before per-machine KPIs: history starts empty
    state["ui_theme"] = THEME   # the one look; saves from before UI themes, or holding any other value, open in it
    state.setdefault("trends", [])
    state.setdefault("newsletters", [])
    state.setdefault("day_ledger", [])
    state.setdefault("returning_grandmas", 0)
    return state


def list_saves():
    out = []
    for f in sorted(os.listdir(saves_dir())):
        if f.endswith(".yaml") and not f.endswith(BACKUP_SUFFIX):
            try:
                with open(os.path.join(saves_dir(), f), encoding="utf-8") as fh:
                    st = yaml.safe_load(fh)
                out.append({"slug": f[:-5], "name": st.get("name"), "day": st.get("day"), "bankroll": st.get("bankroll"),
                            "ui_theme": THEME})
            except Exception:
                continue
    return out


def _num(v):
    if isinstance(v, float):
        s = repr(round(v, 6))
        return s[:-2] if s.endswith(".0") else s
    return str(v)


def kpi_csv(report):
    """Values-only sheet with the exact 14 casino-tycoon-kpis.csv headers, like math-tools/*.values.csv."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(KPI_COLUMNS)
    for r in list(report["rows"]) + [report["total"]]:
        w.writerow([_num(r[c]) for c in KPI_COLUMNS])
    return buf.getvalue()


def kpi_sidecar(state, day):
    """cc.sht sidecar: reuse the column front matter from math/casino-tycoon-kpis.md."""
    src = os.path.join(math_dir(), "casino-tycoon-kpis.md")
    with open(src, encoding="utf-8") as fh:
        text = fh.read()
    m = re.match(r"(---\n.*?\n---\n)", text, re.S)
    front = m.group(1) if m else "---\nsheet: cc.sht\n---\n"
    return front + f"\n{state['name']}: Day {day} KPI review exported from Casino Tycoon — Operator Demo v1. Simulated values.\n"


def export_kpis(state, report):
    base = f"{_safe_slug(state['slug'])}-day-{report['day']:02d}-kpis"
    d = exports_dir()
    csv_text = kpi_csv(report)
    with open(os.path.join(d, base + ".csv"), "w", encoding="utf-8", newline="") as fh:
        fh.write(csv_text)
    with open(os.path.join(d, base + ".md"), "w", encoding="utf-8") as fh:
        fh.write(kpi_sidecar(state, report["day"]))
    return base, csv_text
