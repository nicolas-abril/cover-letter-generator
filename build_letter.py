#!/usr/bin/env python3
"""Generate PDF cover letters and motivation letters.

Usage:
  build_letter.py LETTER.txt [LETTER2.txt ...] [-o OUT.pdf] [--profile profile.json]
  build_letter.py --new LANG letters/NAME.txt      # start a new letter from a skeleton

A letter file is a header of "key: value" lines, a line "---", then the body.
See README.md for the keys. Body: paragraphs separated by blank lines,
"- " lines are bullets, **bold** and __italic__ work, and {company},
{position}, {program}... are replaced by the header values.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

from fpdf import FPDF

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.environ.get("NOTO_FONT_DIR", "/usr/share/fonts/noto")
FONT = "Noto"

INK    = (28, 28, 30)
MUTED  = (95, 95, 100)
ACCENT = (38, 52, 76)
RULE   = (190, 192, 198)
BAND   = (243, 244, 246)

ICONS = {
    "email":    ("", "fa-solid"),
    "phone":    ("", "fa-solid"),
    "location": ("", "fa-solid"),
    "github":   ("", "fa-brands"),
    "linkedin": ("", "fa-brands"),
    "web":      ("", "fa-solid"),
}

PAGE_W, PAGE_H = 210, 297
MARGIN = 22
BOTTOM = 18
MIN_SCALE = 0.88


# ── input ─────────────────────────────────────────────────────────────

def parse_letter(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    head, sep, body = text.partition("\n---")
    if not sep:
        sys.exit(f"{path}: missing the '---' line between header and body")
    fields = {"address": []}
    for line in head.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, colon, val = line.partition(":")
        if not colon:
            sys.exit(f"{path}: bad header line: {line!r}")
        key, val = key.strip().lower(), val.strip()
        if key == "address":
            fields["address"] += [p.strip() for p in val.split("|") if p.strip()]
        else:
            fields[key] = val
    body = body.split("\n", 1)[1] if "\n" in body else ""
    fields["_body"] = body
    fields["_path"] = path
    return fields


def fill(text, fields):
    return re.sub(r"\{(\w+)\}",
                  lambda m: fields.get(m.group(1), m.group(0)) if isinstance(fields.get(m.group(1)), str) else m.group(0),
                  text)


def paragraphs(body, fields):
    """[(kind, text)] with kind 'p' or 'li'."""
    out, cur = [], []

    def flush():
        if cur:
            out.append(("p", " ".join(cur)))
            cur.clear()

    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("#"):          # comment
            continue
        if not line:
            flush()
        elif line.startswith(("- ", "* ", "• ")):
            flush()
            out.append(("li", line[2:].strip()))
        elif out and out[-1][0] == "li" and not cur and raw[:1].isspace():
            out[-1] = ("li", out[-1][1] + " " + line)   # indented continuation of a bullet
        else:
            cur.append(line)
    flush()
    return [(k, fill(t, fields)) for k, t in out]


def localized(value, lang):
    if isinstance(value, dict):
        return value.get(lang) or value.get("en") or next(iter(value.values()), "")
    return value or ""


# ── the letter ────────────────────────────────────────────────────────

class Letter(FPDF):
    def __init__(self, profile, fields, T, k=1.0):
        super().__init__(format="A4")
        self.P, self.F, self.T, self.zk = profile, fields, T, k
        self.lang = fields["lang"]
        for style, name in (("", "Regular"), ("B", "Bold"), ("I", "Italic"), ("BI", "BoldItalic")):
            self.add_font(FONT, style, f"{FONT_DIR}/NotoSans-{name}.ttf")
        self.add_font("fa-solid", "", os.path.join(HERE, "fonts", "Font Awesome 7 Free-Solid-900.otf"))
        self.add_font("fa-brands", "", os.path.join(HERE, "fonts", "Font Awesome 7 Brands-Regular-400.otf"))
        self.set_margins(MARGIN, 16, MARGIN)
        self.set_auto_page_break(True, BOTTOM)
        self.c_margin = 0
        self.kind_label = T["kind"].get(fields.get("kind", "cover"), T["kind"]["cover"])
        self.set_title(f"{profile['name']} – {self.kind_label}" +
                       (f" – {fields['company']}" if fields.get("company") else ""))
        self.set_author(profile["name"])
        self.set_lang(self.lang)
        self.alias_nb_pages()

    # sizes scale with k so a long letter can shrink a little to fit one page
    def s(self, v):
        return v * self.zk

    def text_at(self, x, y, w, size, txt, style="", color=INK, align="L", lh=None, md=False):
        self.set_font(FONT, style, size)
        self.set_text_color(*color)
        self.set_xy(x, y)
        self.multi_cell(w, lh or size * 0.5, txt, align=align, markdown=md,
                        new_x="LMARGIN", new_y="NEXT")
        return self.get_y()

    def footer(self):
        if self.page_no() > 1:
            self.set_y(-12)
            self.set_font(FONT, "", 7.5)
            self.set_text_color(*MUTED)
            self.cell(0, 4, f"{self.P['name']} – {self.kind_label}  ·  {self.page_no()}/{{nb}}", align="C")

    # ── header band ──
    def lines_h(self, w, size, txt, style, lh):
        self.set_font(FONT, style, size)
        return len(self.multi_cell(w, lh, txt, dry_run=True, output="LINES")) * lh

    def draw_header(self):
        P, lang = self.P, self.lang
        right = PAGE_W - MARGIN
        contacts = P.get("contact", [])
        self.set_font(FONT, "", 8.4)
        cw = max((self.get_string_width(c["text"]) for c in contacts), default=0)
        left_w = right - cw - 6 - MARGIN - 8
        title = self.F.get("title") or localized(P.get("title"), lang)
        sub = self.F.get("subtitle") or localized(P.get("subtitle"), lang)
        # left block: (size, style, color, line height, gap before)
        block = [(22, "B", ACCENT, 10, P["name"], 0)]
        if title:
            block.append((11.5, "B", INK, 5.6, title, 0.8))
        if sub:
            block.append((9, "I", MUTED, 4.4, sub, 0.4))
        top = 14
        left_end = top + sum(g + self.lines_h(left_w, sz, t, st, lh) for sz, st, _, lh, t, g in block)
        contacts_top = 15
        band_h = max(left_end, contacts_top + 4.6 * len(contacts)) + 6

        self.set_fill_color(*BAND)
        self.rect(0, 0, PAGE_W, band_h, "F")
        self.set_draw_color(*ACCENT)
        self.set_line_width(0.8)
        self.line(0, band_h, PAGE_W, band_h)
        y = top
        for sz, st, col, lh, t, g in block:
            y = self.text_at(MARGIN, y + g, left_w, sz, t, st, col, lh=lh)
        for i, c in enumerate(contacts):
            y = contacts_top + 4.6 * i
            self.set_font(FONT, "", 8.4)
            self.set_text_color(*INK)
            w = self.get_string_width(c["text"])
            self.set_xy(right - 6 - w, y)
            self.cell(w, 4, c["text"], link=c.get("url", ""))
            icon, fam = ICONS.get(c.get("kind"), ICONS["web"])
            self.set_font(fam, "", 7.6)
            self.set_text_color(*ACCENT)
            self.set_xy(right - 4, y)
            self.cell(4, 4, icon, align="C", link=c.get("url", ""))
        return band_h

    # ── the body ──
    def letter_date(self):
        F, T = self.F, self.T
        d = dt.date.fromisoformat(F["date"]) if F.get("date") else dt.date.today()
        day1 = "1er" if d.day == 1 else str(d.day)
        return T["date"].format(day=d.day, day1=day1, month=T["months"][d.month - 1],
                                year=d.year, city=F.get("city") or self.P.get("city", ""))

    def recipient_lines(self):
        F, T = self.F, self.T
        lines = []
        if F.get("to_name"):
            h = F.get("to_honorific", "").lower()
            lines.append(T["address"].get(h if h in ("ms", "mr") else "none").format(name=F["to_name"]))
        for key in ("to_role", "department", "company"):
            if F.get(key):
                lines.append(F[key])
        return lines + F.get("address", [])

    def subject(self):
        F, T = self.F, self.T
        if F.get("subject", "").lower() == "none":
            return ""
        if F.get("subject"):
            s = F["subject"]
        elif F.get("position"):
            s = T["subject_job"].format(position=F["position"])
        elif F.get("program"):
            s = T["subject_program"].format(program=F["program"])
        else:
            return ""
        if F.get("ref"):
            s += T["ref"].format(ref=F["ref"])
        if T.get("elide"):   # French: "de Ingénieure" -> "d'Ingénieure"
            s = re.sub(r"\b([dlDL])e ([aeiouyàâéèêëîïôûAEIOUYÀÂÉÈÊËÎÏÔÛ])", r"\1’\2", s)
        return T["subject_prefix"] + s

    def greeting(self):
        F, G = self.F, self.T["greeting"]
        if F.get("greeting"):
            return F["greeting"]
        h = F.get("to_honorific", "").lower()
        name = F.get("to_name", "")
        surname = F.get("to_surname") or (name.split()[-1] if name else "")
        if name and h in ("ms", "mr"):
            return G[h].format(surname=surname, name=name)
        if name and h not in ("ms", "mr") and self.lang != "fr":
            return G["named"].format(name=name)
        return G["generic_program" if F.get("program") and not F.get("position") else "generic"]

    def closing(self, greeting):
        F = self.F
        if F.get("closing"):
            return F["closing"]
        return self.T["closing"].format(appel=greeting.rstrip(" ,:"))

    def build(self):
        F, s = self.F, self.s
        self.add_page()
        y = self.draw_header() + 11
        width = PAGE_W - 2 * MARGIN

        # recipient (left) and date (right)
        date = self.letter_date()
        self.set_font(FONT, "", s(10))
        dw = self.get_string_width(date)
        self.text_at(PAGE_W - MARGIN - dw - 1, y, dw + 1, s(10), date, "", MUTED, align="R", lh=s(5))
        ry = y
        for i, line in enumerate(self.recipient_lines()):
            ry = self.text_at(MARGIN, ry, width - dw - 12, s(10), line, "B" if i == 0 else "", INK, lh=s(4.9))
        y = max(ry, y + s(5)) + s(9)

        # title: kind label + subject
        if F.get("show_kind", "yes").lower() not in ("no", "false", "0"):
            self.set_font(FONT, "B", s(8.5))
            self.set_text_color(*ACCENT)
            self.set_char_spacing(1.2)
            self.set_xy(MARGIN, y)
            self.cell(0, s(4), self.kind_label.upper())
            self.set_char_spacing(0)
            y += s(5.2)
        subj = self.subject()
        if subj:
            y = self.text_at(MARGIN, y, width, s(11.5), subj, "B", INK, lh=s(5.8))
        self.set_draw_color(*RULE)
        self.set_line_width(0.25)
        self.line(MARGIN, y + s(2.5), MARGIN + 28, y + s(2.5))
        y += s(8)

        size, lh, gap = s(10.5), s(5.3), s(3.3)
        g = self.greeting()
        y = self.text_at(MARGIN, y, width, size, g, "", INK, lh=lh) + gap

        prev = "p"
        for kind, text in paragraphs(F["_body"], F):
            if prev == "li" and kind == "p":
                y += gap - s(1.2)
            prev = kind
            if y > PAGE_H - BOTTOM - lh:          # would start in the bottom margin
                self.add_page()
                y = 20
            if kind == "li":
                self.set_font(FONT, "", size)
                self.set_text_color(*ACCENT)
                self.set_xy(MARGIN + 2, y)
                self.cell(4, lh, "•")
                y = self.text_at(MARGIN + 6, y, width - 6, size, text, "", INK, "J", lh, md=True) + s(1.2)
            else:
                y = self.text_at(MARGIN, y, width, size, text, "", INK, "J", lh, md=True) + gap

        if prev == "li":
            y += gap - s(1.2)
        closing = self.closing(g)
        y = self.text_at(MARGIN, y, width, size, closing, "", INK, "J" if len(closing) > 40 else "L", lh) + s(3)

        sig = self.P.get("signature")
        if sig:
            path = sig if os.path.isabs(sig) else os.path.join(HERE, sig)
            if y + 18 > PAGE_H - BOTTOM:
                self.add_page()
                y = 20
            self.image(path, x=MARGIN, y=y, h=16)
            y += 17
        else:
            y += s(9)
        y = self.text_at(MARGIN, y, width, size, self.P["name"], "B", ACCENT, lh=lh)

        if F.get("enclosure"):
            self.text_at(MARGIN, y + s(7), width, s(8.8), self.T["enclosure"].format(x=F["enclosure"]),
                         "", MUTED, lh=s(4.4))
        return self


def render(profile, fields, T):
    """Largest scale in [MIN_SCALE, 1] that keeps the letter on one page."""
    pdf = Letter(profile, fields, T, 1.0).build()
    if pdf.page_no() == 1:
        return pdf, 1.0
    lo, hi = MIN_SCALE, 1.0
    if Letter(profile, fields, T, lo).build().page_no() > 1:
        return pdf, 1.0                      # really long: keep full size, use 2 pages
    for _ in range(12):
        mid = (lo + hi) / 2
        if Letter(profile, fields, T, mid).build().page_no() == 1:
            lo = mid
        else:
            hi = mid
    return Letter(profile, fields, T, lo).build(), lo


def out_name(profile, fields, T):
    if fields.get("output"):
        return os.path.join(HERE, "out", fields["output"])
    kind = T["kind"].get(fields.get("kind", "cover"), T["kind"]["cover"])
    who = fields.get("company") or fields.get("program") or os.path.splitext(os.path.basename(fields["_path"]))[0]
    name = f"{profile['name']} - {kind} - {who}.pdf"
    return os.path.join(HERE, "out", re.sub(r'[/\\:*?"<>|]', "-", name))


SKELETON = """# {lang} letter. Lines starting with # are ignored.
lang: {lang}
# cover (job) or motivation (school / program)
kind: cover
company: Company name
position: Job title
# program: Name of the master / program   (instead of position, for kind: motivation)
# ref: job reference
# to_name: Claire Dupont
# to_honorific: ms        (ms or mr; leave out if unknown, gives a neutral greeting)
# to_role: Head of Engineering
# address: 12 rue Example | 69002 Lyon
# date: 2026-12-12        (default: today)
# city: Lyon              (default: profile city)
# enclosure: CV
# greeting: / closing: / subject: override the automatic ones (subject: none hides it)
---
First paragraph: why you are writing, which position, why this company.

Second paragraph: what you bring, with one or two concrete facts.

Third paragraph: availability, interview, thanks.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("letters", nargs="*")
    ap.add_argument("-o", "--out", help="output PDF (only with one letter)")
    ap.add_argument("--profile", default=os.path.join(HERE, "profile.json"))
    ap.add_argument("--new", nargs=2, metavar=("LANG", "FILE"), help="write a new letter skeleton")
    a = ap.parse_args()

    with open(os.path.join(HERE, "i18n.json"), encoding="utf-8") as f:
        I18N = json.load(f)

    if a.new:
        lang, path = a.new
        if lang not in I18N:
            sys.exit(f"unknown language {lang}; known: {', '.join(I18N)}")
        if os.path.exists(path):
            sys.exit(f"{path} exists")
        with open(path, "w", encoding="utf-8") as f:
            f.write(SKELETON.format(lang=lang))
        print(path)
        return
    if not a.letters:
        ap.error("give a letter file (or --new LANG FILE)")
    if a.out and len(a.letters) > 1:
        ap.error("-o works with one letter only")

    with open(a.profile, encoding="utf-8") as f:
        profile = json.load(f)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)

    for path in a.letters:
        fields = parse_letter(path)
        fields.setdefault("lang", "en")
        if fields["lang"] not in I18N:
            sys.exit(f"{path}: unknown language {fields['lang']}; known: {', '.join(I18N)}")
        T = I18N[fields["lang"]]
        pdf, k = render(profile, fields, T)
        out = a.out or out_name(profile, fields, T)
        pdf.output(out)
        note = "" if k == 1.0 else f", text scaled to {k:.2f} to fit"
        print(f"{out}: {pdf.page_no()} page(s){note}")


if __name__ == "__main__":
    main()
