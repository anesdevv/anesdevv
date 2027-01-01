"""Generate Lebenslauf.html, Lebenslauf.md, and 1-page DIN-A4 Lebenslauf.pdf from tools/cv_data.json.

Usage:
  python tools/build_cv.py             # Public GitHub CV (no unfinished placeholder boxes)
  python tools/build_cv.py --private   # Includes private_application_fields from cv_data.json
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "cv_data.json"
HTML_OUT = ROOT / "Lebenslauf.html"
MD_OUT = ROOT / "Lebenslauf.md"
PDF_OUT = ROOT / "Lebenslauf.pdf"


def e(val: str) -> str:
    return html.escape(val, quote=True)


def find_browser() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "chromium", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found
    sys.exit("No Chrome/Edge executable found to print Lebenslauf.pdf")


def render_html(d: dict, include_private: bool) -> str:
    priv = d.get("private_application_fields", {}) if include_private else {}
    address = priv.get("address", "").strip()
    phone = priv.get("phone", "").strip()
    birth = priv.get("birthdate_and_place", "").strip()
    nationality = priv.get("nationality", "").strip()
    photo_path = priv.get("photo_path", "").strip()

    photo_html = ""
    if photo_path and Path(photo_path).is_file():
        uri = Path(photo_path).resolve().as_uri()
        photo_html = f'<img class="photo" src="{e(uri)}" alt="Bewerbungsfoto {e(d["name"])}" />'

    contact_rows = [
        ("Wohnort", address or d["location_public"]),
    ]
    if phone:
        contact_rows.append(("Telefon", phone))
    if birth:
        contact_rows.append(("Geboren", birth))
    if nationality and include_private:
        contact_rows.append(("Nationalität", nationality))
    contact_rows.extend([
        ("E-Mail", f'<a href="mailto:{e(d["email"])}">{e(d["email"])}</a>'),
        ("GitHub", f'<a href="https://{e(d["github"])}">{e(d["github"])}</a>'),
        ("LinkedIn", f'<a href="https://{e(d["linkedin"])}">{e(d["linkedin"])}</a>'),
        ("Portfolio", f'<a href="https://{e(d["portfolio"])}">{e(d["portfolio"])}</a>'),
    ])

    contact_html = "".join(
        f'<div class="kv"><span class="k">{e(k)}</span><span class="v">{v if "<a " in v else e(v)}</span></div>'
        for k, v in contact_rows
    )

    lang_html = "".join(
        f'<div class="lang">'
        f'<div class="lang-head"><strong>{e(l["name"])}</strong><span class="badge">{e(l["level"])}</span></div>'
        + (f'<div class="lang-note">{e(l["note"])}</div>' if l.get("note") else "")
        + f'</div>'
        for l in d["languages"]
    )

    skills_html = "".join(
        f'<div class="skill"><div class="skill-label">{e(s["label"])}</div><div class="skill-items">{e(s["items"])}</div></div>'
        for s in d["skills"]
    )

    def entry_block(item: dict) -> str:
        sub = item.get("org") or item.get("meta") or item.get("sub") or ""
        repo = item.get("repo", "").strip()
        sub_html = e(sub)
        if repo:
            sub_html += f' · <a href="https://{e(repo)}">GitHub</a>'
        bullets = item.get("bullets") or []
        note = item.get("note", "")
        b_html = (
            "<ul>" + "".join(f"<li>{e(b)}</li>" for b in bullets) + "</ul>"
            if bullets
            else (f'<p class="note">{e(note)}</p>' if note else "")
        )
        return (
            f'<div class="entry">'
            f'<div class="entry-head">'
            f'<span class="entry-title">{e(item["title"])}</span>'
            f'<span class="entry-date">{e(item["date"])}</span>'
            f'</div>'
            f'<div class="entry-sub">{sub_html}</div>'
            f'{b_html}'
            f'</div>'
        )

    exp_html = "".join(entry_block(x) for x in d["experience"])
    proj_html = "".join(entry_block(x) for x in d["projects"])

    edu_items = []
    for idx, x in enumerate(d["education"]):
        item = dict(x)
        if idx == 0 and priv.get("ts_school"):
            item["sub"] = f"{priv['ts_school']} · {x['sub']}"
        if idx == 1:
            if priv.get("bac_year"):
                item["date"] = priv["bac_year"]
            if priv.get("bac_school"):
                item["sub"] = f"{priv['bac_school']} · {x['sub']}"
        edu_items.append(item)
    edu_html = "".join(entry_block(x) for x in edu_items)

    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8" />
<title>Lebenslauf – {e(d["name"])}</title>
<style>
  @page {{ size: A4; margin: 12mm 14mm; }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    font-family: "Segoe UI", Arial, "Helvetica Neue", Helvetica, sans-serif;
    font-size: 9pt;
    line-height: 1.38;
    color: #1E293B;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  a {{ color: #0D7180; text-decoration: none; }}
  .page {{ width: 100%; }}

  /* Header */
  header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8mm;
    padding-bottom: 3.2mm;
    margin-bottom: 3.6mm;
    border-bottom: 2px solid #0D7180;
  }}
  .head-text {{ flex: 1; }}
  .eyebrow {{
    font-size: 7.5pt;
    font-weight: 700;
    letter-spacing: 1.1pt;
    text-transform: uppercase;
    color: #0D7180;
    margin-bottom: 0.8mm;
  }}
  h1 {{
    font-size: 20pt;
    line-height: 1.08;
    margin: 0 0 1mm 0;
    color: #0B1B33;
    letter-spacing: -0.3pt;
  }}
  .headline {{
    font-size: 10pt;
    font-weight: 700;
    color: #0B1B33;
    margin: 0 0 0.6mm 0;
  }}
  .subheadline {{
    font-size: 8.3pt;
    color: #475569;
    margin: 0 0 1.4mm 0;
  }}
  .avail {{
    display: inline-block;
    font-size: 8pt;
    font-weight: 600;
    color: #0B1B33;
    background: #EFF6F8;
    border: 1px solid #BFE0E5;
    border-radius: 3px;
    padding: 0.9mm 2.4mm;
  }}
  .photo {{
    width: 28mm;
    height: 36mm;
    object-fit: cover;
    border-radius: 3px;
    border: 1px solid #CBD5E1;
    flex: none;
  }}

  /* Two-column DIN grid */
  .grid {{
    display: flex;
    gap: 6mm;
    align-items: flex-start;
  }}
  .side {{
    width: 33%;
    flex: none;
    background: #F6F9FC;
    border: 1px solid #E2E8F0;
    border-radius: 4px;
    padding: 3.2mm 3.6mm;
  }}
  .main {{
    flex: 1;
    min-width: 0;
  }}

  h2 {{
    font-size: 8.5pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.85pt;
    color: #0D7180;
    border-bottom: 1px solid #CBD5E1;
    padding-bottom: 0.8mm;
    margin: 0 0 2mm 0;
  }}
  .side section, .main section {{
    margin-bottom: 3.4mm;
  }}
  .side section:last-child, .main section:last-child {{
    margin-bottom: 0;
  }}

  /* Sidebar items */
  .kv {{ margin-bottom: 1.5mm; }}
  .kv:last-child {{ margin-bottom: 0; }}
  .kv .k {{
    display: block;
    font-size: 7.3pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.4pt;
    color: #64748B;
  }}
  .kv .v {{
    display: block;
    font-size: 8.2pt;
    color: #0F172A;
    word-break: break-word;
  }}

  .lang {{ margin-bottom: 1.8mm; }}
  .lang:last-child {{ margin-bottom: 0; }}
  .lang-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .badge {{
    font-size: 7.6pt;
    font-weight: 700;
    color: #0B1B33;
    background: #E2EEF2;
    padding: 0.2mm 1.8mm;
    border-radius: 3px;
  }}
  .lang-note {{
    font-size: 7.7pt;
    color: #475569;
    margin-top: 0.3mm;
  }}

  .skill {{ margin-bottom: 1.9mm; }}
  .skill:last-child {{ margin-bottom: 0; }}
  .skill-label {{
    font-size: 8pt;
    font-weight: 700;
    color: #0B1B33;
  }}
  .skill-items {{
    font-size: 8pt;
    color: #334155;
  }}
  .interests {{
    font-size: 8pt;
    color: #334155;
  }}

  /* Main entries */
  .entry {{ margin-bottom: 2.6mm; }}
  .entry:last-child {{ margin-bottom: 0; }}
  .entry-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 3mm;
  }}
  .entry-title {{
    font-size: 9.1pt;
    font-weight: 700;
    color: #0B1B33;
  }}
  .entry-date {{
    font-size: 7.9pt;
    font-weight: 600;
    color: #0D7180;
    white-space: nowrap;
  }}
  .entry-sub {{
    font-size: 8pt;
    color: #475569;
    margin: 0.2mm 0 0.8mm 0;
  }}
  ul {{
    margin: 0;
    padding-left: 3.8mm;
  }}
  li {{
    margin-bottom: 0.65mm;
    font-size: 8.4pt;
    color: #1E293B;
  }}
  li:last-child {{ margin-bottom: 0; }}
  .note {{
    margin: 0;
    font-size: 8.3pt;
    color: #334155;
  }}

  footer {{
    margin-top: 3.5mm;
    padding-top: 1.6mm;
    border-top: 1px solid #CBD5E1;
    display: flex;
    justify-content: space-between;
    font-size: 7.4pt;
    color: #64748B;
  }}
</style>
</head>
<body>
<div class="page">
  <header>
    <div class="head-text">
      <div class="eyebrow">Tabellarischer Lebenslauf</div>
      <h1>{e(d["name"])}</h1>
      <p class="headline">{e(d["headline"])}</p>
      <p class="subheadline">{e(d["subheadline"])}</p>
      <div class="avail">{e(d["availability"])}</div>
    </div>
    {photo_html}
  </header>

  <div class="grid">
    <aside class="side">
      <section>
        <h2>Kontakt</h2>
        {contact_html}
      </section>
      <section>
        <h2>Sprachen</h2>
        {lang_html}
      </section>
      <section>
        <h2>Kenntnisse</h2>
        {skills_html}
      </section>
      <section>
        <h2>Arbeitsweise</h2>
        <div class="interests">{e(d["strengths"])}</div>
      </section>
      <section>
        <h2>Interessen</h2>
        <div class="interests">{e(d["interests"])}</div>
      </section>
    </aside>

    <main class="main">
      <section>
        <h2>Kurzprofil</h2>
        <p class="note">{e(d["profile_summary"])}</p>
      </section>
      <section>
        <h2>Berufserfahrung &amp; Praktikum</h2>
        {exp_html}
      </section>
      <section>
        <h2>Ausgewählte Softwareprojekte</h2>
        {proj_html}
      </section>
      <section>
        <h2>Bildungsweg</h2>
        {edu_html}
      </section>
    </main>
  </div>

  <footer>
    <span>{e(d["name"])} · {e(d["footer_date"])}</span>
    <span>{e(d["footer_note"])}</span>
  </footer>
</div>
</body>
</html>
"""


def render_markdown(d: dict) -> str:
    lines = [
        f"# Lebenslauf — {d['name']}",
        "",
        f"**{d['headline']}**  ",
        f"*{d['subheadline']}*",
        "",
        f"{d['availability']}",
        "",
        f"- **Wohnort:** {d['location_public']}",
        f"- **E-Mail:** {d['email']}",
        f"- **GitHub:** https://{d['github']}",
        f"- **LinkedIn:** https://{d['linkedin']}",
        f"- **Portfolio:** https://{d['portfolio']}",
        f"- **PDF-Version:** [Lebenslauf.pdf](Lebenslauf.pdf)",
        "",
        "---",
        "",
        "## Kurzprofil",
        "",
        d["profile_summary"],
        "",
        "---",
        "",
        "## Berufserfahrung & Praktikum",
        "",
    ]
    for x in d["experience"]:
        lines.append(f"### {x['title']} · {x['date']}")
        lines.append(f"*{x['org']}*")
        lines.append("")
        for b in x["bullets"]:
            lines.append(f"- {b}")
        lines.append("")

    lines.extend(["---", "", "## Ausgewählte Softwareprojekte", ""])
    for x in d["projects"]:
        lines.append(f"### {x['title']} · {x['date']}")
        repo_part = f" · https://{x['repo']}" if x.get("repo") else ""
        lines.append(f"*{x['meta']}{repo_part}*")
        lines.append("")
        for b in x["bullets"]:
            lines.append(f"- {b}")
        lines.append("")

    lines.extend(["---", "", "## Bildungsweg", ""])
    for x in d["education"]:
        lines.append(f"### {x['title']} · {x['date']}")
        lines.append(f"*{x['sub']}*")
        if x.get("note"):
            lines.append(f"{x['note']}")
        lines.append("")

    lines.extend(["---", "", "## Kenntnisse", "", "| Bereich | Kenntnisse |", "|---|---|"])
    for s in d["skills"]:
        lines.append(f"| **{s['label']}** | {s['items']} |")

    lines.extend(["", "---", "", "## Sprachen", "", "| Sprache | Niveau | Hinweis |", "|---|---|---|"])
    for l in d["languages"]:
        lines.append(f"| {l['name']} | **{l['level']}** | {l['note']} |")

    lines.extend([
        "",
        "---",
        "",
        "## Arbeitsweise",
        "",
        d["strengths"],
        "",
        "---",
        "",
        "## Interessen",
        "",
        d["interests"],
        "",
        f"<sub>{d['name']} · {d['footer_date']} · {d['footer_note']}</sub>",
        "",
    ])
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true", help="Include private_application_fields in HTML/PDF")
    args = ap.parse_args()

    d = json.loads(DATA.read_text("utf-8"))
    HTML_OUT.write_text(render_html(d, args.private), "utf-8", newline="\n")
    MD_OUT.write_text(render_markdown(d), "utf-8", newline="\n")

    browser = find_browser()
    if PDF_OUT.exists():
        PDF_OUT.unlink()
    profile = ROOT.parent / "work" / "chrome-cv-profile"
    profile.mkdir(parents=True, exist_ok=True)

    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        f"--user-data-dir={profile}",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_OUT}",
        HTML_OUT.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if not PDF_OUT.exists():
        print("FAILED to produce PDF")
        print(res.stdout, res.stderr)
        sys.exit(1)

    data = PDF_OUT.read_bytes()
    pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
    print(f"OK {PDF_OUT.name}  {len(data)//1024}KB  pages={pages}")
    sys.exit(0 if pages == 1 else 1)


if __name__ == "__main__":
    main()
