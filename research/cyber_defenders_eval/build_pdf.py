#!/usr/bin/env python3
"""Render research/cyber_defenders_eval/REPORT.md to a publication-grade REPORT.pdf
using headless Chrome/Edge CSS Paged Media. Zero third-party Python dependencies.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "REPORT.md"
PDF_PATH = ROOT / "REPORT.pdf"


def inline_md(text: str) -> str:
    # Preserve inline code spans first
    codes: list[str] = []
    def _save_code(m):
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{len(codes)-1}\x00"

    text = re.sub(r"`([^`]+)`", _save_code, text)
    text = html.escape(text)
    # Links [label](url)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    # Bold **...**
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    # Restore code spans
    for i, c in enumerate(codes):
        text = text.replace(f"\x00CODE{i}\x00", c)
    return text


def md_to_html(md_text: str, base_dir: Path) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]

        # Code fence
        if line.strip().startswith("```"):
            lang = line.strip()[3:].strip()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            out.append(f'<pre class="code-block"><code>{html.escape(chr(10).join(code_lines))}</code></pre>')
            continue

        # Horizontal rule
        if line.strip() == "---":
            out.append("<hr/>")
            i += 1
            continue

        # Image on its own line
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", line.strip())
        if m_img:
            alt, rel = m_img.group(1), m_img.group(2)
            img_path = base_dir / rel
            b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
            out.append(
                f'<figure class="fig-block">'
                f'<img src="data:image/png;base64,{b64}" alt="{html.escape(alt)}"/>'
                f'<figcaption>{html.escape(alt)}</figcaption>'
                f"</figure>"
            )
            i += 1
            continue

        # Headings
        m_h = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m_h:
            lvl = len(m_h.group(1))
            cls = ' class="title"' if lvl == 1 else ""
            out.append(f"<h{lvl}{cls}>{inline_md(m_h.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        # GFM Table
        if line.strip().startswith("|") and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in line.strip().strip("|").split("|")]
            aligns_raw = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
            aligns = []
            for a in aligns_raw:
                if a.endswith(":") and a.startswith(":"):
                    aligns.append("center")
                elif a.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            compact = " compact-table" if len(headers) >= 6 or len(rows) >= 14 else ""
            t_html = [f'<div class="table-wrap"><table class="data-table{compact}"><thead><tr>']
            for idx, hcell in enumerate(headers):
                al = aligns[idx] if idx < len(aligns) else "left"
                t_html.append(f'<th style="text-align:{al}">{inline_md(hcell)}</th>')
            t_html.append("</tr></thead><tbody>")
            for r in rows:
                t_html.append("<tr>")
                for idx, cell in enumerate(r):
                    al = aligns[idx] if idx < len(aligns) else "left"
                    t_html.append(f'<td style="text-align:{al}">{inline_md(cell)}</td>')
                t_html.append("</tr>")
            t_html.append("</tbody></table></div>")
            out.append("".join(t_html))
            continue

        # Unordered / Ordered list
        if re.match(r"^(\s*)([-*]|\d+\.)\s+", line):
            is_ol = bool(re.match(r"^\s*\d+\.\s+", line))
            tag = "ol" if is_ol else "ul"
            items = []
            while i < n and re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[i]):
                item_txt = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", lines[i])
                items.append(f"<li>{inline_md(item_txt)}</li>")
                i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        # Blank line
        if not line.strip():
            i += 1
            continue

        # Paragraph
        para = [line.strip()]
        i += 1
        while i < n and lines[i].strip() and not lines[i].strip().startswith(("#", "|", "---", "```", "![", "- ", "* ")) and not re.match(r"^\d+\.\s+", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline_md(' '.join(para))}</p>")

    return "\n".join(out)


CSS = """
@page {
  size: letter portrait;
  margin: 0.46in 0.48in 0.50in 0.48in;
}
* { box-sizing: border-box; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  font-size: 9.2pt;
  line-height: 1.44;
  color: #0f172a;
  margin: 0;
}
h1.title {
  font-size: 17.5pt;
  line-height: 1.2;
  color: #0f172a;
  border-bottom: 2.2px solid #1e3a8a;
  padding-bottom: 6px;
  margin: 0 0 8px 0;
}
h2 {
  font-size: 12.2pt;
  color: #1e3a8a;
  border-bottom: 1px solid #cbd5e1;
  padding-bottom: 3px;
  margin: 14px 0 6px 0;
  break-after: avoid;
}
h3 {
  font-size: 10.2pt;
  color: #1e293b;
  margin: 11px 0 4px 0;
  break-after: avoid;
}
p { margin: 4px 0 7px 0; }
ul, ol { margin: 4px 0 8px 0; padding-left: 18px; }
li { margin-bottom: 3px; }
hr { border: none; border-top: 1px solid #e2e8f0; margin: 10px 0; }
a { color: #1d4ed8; text-decoration: none; }
code {
  font-family: Consolas, "Cascadia Code", "Courier New", monospace;
  font-size: 8.1pt;
  background: #f1f5f9;
  padding: 0.5px 3px;
  border-radius: 3px;
  color: #0f172a;
}
pre.code-block {
  background: #0f172a;
  color: #e2e8f0;
  padding: 8px 10px;
  border-radius: 5px;
  font-size: 7.8pt;
  line-height: 1.38;
  overflow-x: hidden;
  white-space: pre-wrap;
  break-inside: avoid;
}
pre.code-block code {
  background: transparent;
  color: inherit;
  padding: 0;
  font-size: inherit;
}
.table-wrap {
  margin: 6px 0 10px 0;
  width: 100%;
}
table.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 7.9pt;
  line-height: 1.3;
  table-layout: auto;
}
table.data-table.compact-table {
  font-size: 7.2pt;
  line-height: 1.24;
}
table.data-table thead { display: table-header-group; }
table.data-table tr { break-inside: avoid; }
table.data-table th {
  background: #1e293b;
  color: #ffffff;
  font-weight: 600;
  padding: 3.5px 5px;
  border: 1px solid #334155;
}
table.data-table th code {
  background: rgba(255, 255, 255, 0.16);
  color: #f8fafc;
}
table.data-table td {
  padding: 2.8px 5px;
  border: 1px solid #cbd5e1;
  vertical-align: top;
  word-break: break-word;
}
table.data-table tbody tr:nth-child(even) {
  background: #f8fafc;
}
figure.fig-block {
  margin: 8px 0 10px 0;
  text-align: center;
  break-inside: avoid;
}
figure.fig-block img {
  max-width: 100%;
  max-height: 6.4in;
  object-fit: contain;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
}
figure.fig-block figcaption {
  font-size: 8.2pt;
  color: #475569;
  margin-top: 3px;
  font-style: italic;
}
"""


def find_browser() -> str:
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("msedge") or "",
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    raise FileNotFoundError("No Chrome/Edge browser found for headless PDF rendering")


def main() -> None:
    body = md_to_html(MD_PATH.read_text(encoding="utf-8"), ROOT)
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>CryptoSwarmArena Conference Threat Suite Evaluation Report</title>
<style>{CSS}</style>
</head>
<body>
{body}
</body>
</html>
"""
    browser = find_browser()
    with tempfile.TemporaryDirectory() as td:
        html_path = Path(td) / "report.html"
        html_path.write_text(doc, encoding="utf-8")
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--no-pdf-header-footer",
            f"--print-to-pdf={PDF_PATH}",
            html_path.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Rendered {PDF_PATH} ({PDF_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
