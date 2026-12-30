"""Turning whatsapp exports into one table
"""
import argparse, csv, re, zipfile
from datetime import datetime
from pathlib import Path

LINE = re.compile(r"^[\u200e\u200f\ufeff]*\[(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}),? "
                  r"(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?: ?[AaPp]\.?[Mm]\.?)?)\] ([^:]+): ?(.*)$")
INVISIBLE = re.compile(r"[\u200e\u200f\u202a-\u202e\ufeff]")
MENTION = re.compile(r"@\u2068.*?\u2069|@\d{7,}")
EDITED = re.compile(r"\s*<This message was edited>")
URL = re.compile(r"https?://\S+")
DOC = re.compile(r"^.*\bdocument omitted[ \t]*$", re.I | re.M)
MEDIA = re.compile(r"\b(?:image|video|video note|audio|sticker|GIF|contact card) omitted\b", re.I)
DELETED = re.compile(r"^(?:This message was deleted|You deleted this message)\.?$", re.I)


def read_export(path):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.endswith(".txt"))
            return z.read(name).decode("utf-8-sig")
    return path.read_text(encoding="utf-8-sig")


def to_datetime(date, time, order):
    d = re.sub(r"[.-]", "/", date)
    t = time.replace(".", ":") if not re.search(r"[AaPp]", time) else \
        re.sub(r" ?([AaPp])\.?[Mm]\.?", r" \1M", time).upper()
    fmt_t = ("%I" if t.endswith("M") else "%H") + ":%M" + (":%S" if t.count(":") == 2 else "")
    fmt_t += " %p" if t.endswith("M") else ""
    a, b, c = d.split("/")
    if len(a) == 4:
        fmt_d = "%Y/%m/%d"
    else:
        fmt_d = ("%d/%m/" if order == "dmy" else "%m/%d/") + ("%Y" if len(c) == 4 else "%y")
    return datetime.strptime(f"{d} {t}", f"{fmt_d} {fmt_t}")


def parse(text):
    msgs = []
    for line in text.splitlines():
        line = line.replace("\u202f", " ").replace("\u00a0", " ")
        m = LINE.match(line)
        if m:
            msgs.append(list(m.groups()))
        elif msgs:
            msgs[-1][3] += "\n" + line      
    return msgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--me", required=True)
    ap.add_argument("--date-order", choices=["dmy", "mdy"], default="dmy")
    args = ap.parse_args()
    files = sorted(p for p in Path("raw").iterdir() if p.suffix in {".zip", ".txt"})
    if not files:
        raise SystemExit("No .zip or .txt exports found in raw/")

    ids, rows = {args.me: "me"}, []
    for path in files:
        msgs, kept = parse(read_export(path)), 0
        for date, time, sender, text in msgs:
            if text.startswith("\u200e"):   # system notices, "image omitted", etc.
                continue
            text = EDITED.sub("", INVISIBLE.sub("", text))
            text = DELETED.sub("", MEDIA.sub("", DOC.sub("", text)).strip())
            text = URL.sub("<url>", MENTION.sub("@user", text)).strip()
            if not text:
                continue
            sender = INVISIBLE.sub("", sender).strip().lstrip("~ ")
            sid = ids.setdefault(sender, f"P{len(ids):02d}")
            rows.append([path.stem, to_datetime(date, time, args.date_order).isoformat(" "), sid, text])
            kept += 1
        print(f"{path.name}: {kept} text messages kept, {len(msgs) - kept} system/media dropped")

    if not any(r[2] == "me" for r in rows):
        print(f"WARNING: no messages from '{args.me}'. Check the name in private/sender_key.csv")
    rows.sort(key=lambda r: (r[0], r[1]))
    Path("private").mkdir(exist_ok=True)
    for name, head, data in [("messages.csv", ["group", "datetime", "sender", "message"], rows),
                             ("sender_key.csv", ["name", "id"], ids.items())]:
        with open(Path("private") / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(head); w.writerows(data)
    print(f"Saved {len(rows)} messages to private/messages.csv")


if __name__ == "__main__":
    main()
