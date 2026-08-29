"""
Build a genuine two-column IEEE-formatted PDF from paper/FULL_PAPER.md.

paper/FULL_PAPER.md is the one-way pipeline's final Markdown artifact (see
scripts/build_paper.py). This script does not change what the paper says --
it only re-renders that same content through the IEEEtran LaTeX class so the
output has the actual IEEE conference visual format (two columns, Times,
numbered sections/subsections, hanging-indent references), which Markdown
and plain pandoc-to-docx cannot produce.

Requires a LaTeX install with IEEEtran, fontspec, newunicodechar, adjustbox,
amsfonts, and hyperref (xelatex engine). See README for the one-time
`tlmgr install` command.

    python3 scripts/build_ieee_pdf.py    # -> paper/FULL_PAPER_IEEE.pdf
"""
import os
import re
import shutil
import subprocess
import sys

SRC = "paper/FULL_PAPER.md"
BUILD_DIR = "paper/ieee_build"
TEX_PATH = os.path.join(BUILD_DIR, "paper.tex")
PDF_OUT = "paper/FULL_PAPER_IEEE.pdf"

FIG_PLACEHOLDER = "@@FIGURE{n}@@"
TABLE_PLACEHOLDER = "@@TABLE{n}@@"


def pandoc_latex(md_text, shift_headings=False):
    """Convert a Markdown fragment to a LaTeX fragment via pandoc.

    shift_headings=True maps ## -> \\section and ### -> \\subsection
    (pandoc's default is # -> \\section, one level too deep for this
    document, which has no top-level # headings in the body).
    """
    cmd = ["pandoc", "-f", "markdown", "-t", "latex"]
    if shift_headings:
        cmd += ["--shift-heading-level-by=-1"]
    result = subprocess.run(
        cmd, input=md_text, capture_output=True, text=True, check=True,
    )
    return result.stdout


def strip_heading_numbers(text):
    text = re.sub(r"^## [IVX]+\. (.+)$", r"## \1", text, flags=re.MULTILINE)
    text = re.sub(r"^### [A-Z]\. (.+)$", r"### \1", text, flags=re.MULTILINE)
    return text


def extract_front_matter(text):
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip()
    authors_line = next(l for l in lines[1:8] if l.strip().startswith("**"))
    authors = [a.strip(" *") for a in authors_line.split(",")]
    idx = lines.index(authors_line)
    affiliation = []
    i = idx + 1
    while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith("`"):
        affiliation.append(lines[i].strip())
        i += 1
    emails_line = lines[i] if i < len(lines) else ""
    emails = re.findall(r"`([^`]+)`", emails_line)
    return title, authors, affiliation, emails


def extract_abstract_and_keywords(text):
    m = re.search(
        r"## Abstract\n\n(.*?)\n\n\*\*Index Terms\*\*\s*—\s*(.*?)\.\n",
        text, re.DOTALL,
    )
    if not m:
        raise SystemExit("could not find Abstract / Index Terms block")
    return m.group(1).strip(), m.group(2).strip()


def extract_body(text):
    part1 = re.search(r"\n(## I\. Introduction\n.*?)\n## Figures\n", text, re.DOTALL)
    part2 = re.search(r"\n(## VIII\. Conclusion\n.*?)\n## Reproducing this paper\n", text, re.DOTALL)
    if not part1 or not part2:
        raise SystemExit("could not locate body sections (I..VII, VIII) -- has the section structure changed?")
    return part1.group(1).strip() + "\n\n" + part2.group(1).strip()


def extract_references(text):
    m = re.search(r"\n## References\n\n(.*)$", text, re.DOTALL)
    if not m:
        raise SystemExit("could not find References section")
    refs_blob = m.group(1).strip()
    entries = re.split(r"\n\n(?=\[\d+\])", refs_blob)
    out = []
    for entry in entries:
        entry = entry.strip().replace("\n", " ")
        m2 = re.match(r"^\[(\d+)\]\s*(.*)$", entry)
        if not m2:
            continue
        out.append((int(m2.group(1)), m2.group(2)))
    return out


def pull_figures(body):
    """Replace each embedded image + its duplicate italic caption line with
    a placeholder, keyed on figure number, so pandoc never sees raw images."""
    figures = {}

    def repl(m):
        num, caption, path = int(m.group(1)), m.group(2), m.group(3)
        figures[num] = (caption, path)
        return FIG_PLACEHOLDER.format(n=num)

    pattern = re.compile(
        r"!\[Fig\. (\d+)\. (.+?)\]\((.+?)\)\n\n\*Fig\. \d+\. .+?\*",
    )
    body = pattern.sub(repl, body)
    return body, figures


def pull_tables(body):
    """Replace every markdown table with a placeholder.

    Tables introduced by a **TABLE N. CAPTION** paragraph use that as the
    caption (and the paragraph is dropped, since it becomes \\caption
    instead of running text). Tables with no such paragraph (e.g. the
    Notation and Simulation Parameters tables) fall back to the nearest
    preceding subsection heading as their caption.
    """
    lines = body.split("\n")
    tables = {}
    counter = [0]
    out = []
    current_heading = None
    i, n = 0, len(lines)
    bold_caption_re = re.compile(r"^\*\*(TABLE.*)\*\*$")
    heading_re = re.compile(r"^#{2,3} (.+)$")
    row_re = re.compile(r"^\|.*\|$")

    while i < n:
        line = lines[i]
        heading_m = heading_re.match(line)
        if heading_m:
            current_heading = heading_m.group(1)
            out.append(line)
            i += 1
            continue
        if row_re.match(line):
            start = i
            while i < n and row_re.match(lines[i]):
                i += 1
            table_md = "\n".join(lines[start:i])

            j = len(out) - 1
            while j >= 0 and out[j].strip() == "":
                j -= 1
            m = bold_caption_re.match(out[j].strip()) if j >= 0 else None
            if m:
                caption = m.group(1)
                del out[j:]
            else:
                caption = current_heading or f"Table {counter[0] + 1}"

            counter[0] += 1
            tables[counter[0]] = (caption, table_md)
            out.append(TABLE_PLACEHOLDER.format(n=counter[0]))
            continue
        out.append(line)
        i += 1

    return "\n".join(out), tables


def parse_md_table(table_md):
    rows = [l for l in table_md.strip().splitlines() if l.strip()]
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    data = [[c.strip() for c in r.strip("|").split("|")] for r in rows[2:]]
    return header, data


def latex_cell(md_text):
    """Convert one table-cell (or caption) fragment to LaTeX.

    Table cells are plain text, but pandoc parses each fragment as its own
    standalone document -- a cell that happens to start with "+ ", "- ",
    "# ", ">" or "1. " would otherwise be read as a list/heading/blockquote
    marker instead of literal punctuation.
    """
    escaped = re.sub(r"^([+\-*#>])(\s)", r"\\\1\2", md_text.strip())
    escaped = re.sub(r"^(\d+)\.(\s)", r"\1\\.\2", escaped)
    tex = pandoc_latex(escaped).strip()
    return tex


def build_table_latex(n, caption, table_md):
    header, data = parse_md_table(table_md)
    ncols = len(header)
    header_tex = [latex_cell(c) for c in header]
    data_tex = [[latex_cell(c) for c in row] for row in data]
    caption_tex = latex_cell(caption)

    colspec = "l" * ncols
    header_row = " & ".join(header_tex) + r" \\"
    body_rows = "\n".join(" & ".join(row) + r" \\" for row in data_tex)

    env = "table" if ncols <= 3 else "table*"
    width = r"\linewidth" if ncols <= 3 else r"\textwidth"

    return f"""\\begin{{{env}}}[t]
\\centering
\\caption{{{caption_tex}}}
\\label{{tab:{n}}}
\\small
\\begin{{adjustbox}}{{max width={width}}}
\\begin{{tabular}}{{{colspec}}}
\\toprule
{header_row}
\\midrule
{body_rows}
\\bottomrule
\\end{{tabular}}
\\end{{adjustbox}}
\\end{{{env}}}
"""


def build_figure_latex(n, caption, path):
    caption_tex = latex_cell(caption)
    return f"""\\begin{{figure*}}[t]
\\centering
\\includegraphics[width=0.85\\textwidth]{{{path}}}
\\caption{{{caption_tex}}}
\\label{{fig:{n}}}
\\end{{figure*}}
"""


PREAMBLE = r"""\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts

\usepackage{fontspec}
\setmainfont{Times New Roman}

\usepackage{amsmath}
\usepackage{amsfonts}
\usepackage{amssymb}
\usepackage{graphicx}
\usepackage{xcolor}
\usepackage{booktabs}
\usepackage{array}
\usepackage{adjustbox}
\usepackage{caption}
\usepackage[hidelinks]{hyperref}

\providecommand{\tightlist}{%
  \setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}

\usepackage{newunicodechar}
\newunicodechar{ᵢ}{\ensuremath{_i}}
\newunicodechar{ⱼ}{\ensuremath{_j}}
\newunicodechar{ₖ}{\ensuremath{_k}}
\newunicodechar{₀}{\ensuremath{_0}}
\newunicodechar{₁}{\ensuremath{_1}}
\newunicodechar{²}{\ensuremath{^2}}
\newunicodechar{μ}{\ensuremath{\mu}}
\newunicodechar{τ}{\ensuremath{\tau}}
\newunicodechar{ρ}{\ensuremath{\rho}}
\newunicodechar{θ}{\ensuremath{\theta}}
\newunicodechar{Θ}{\ensuremath{\Theta}}
\newunicodechar{η}{\ensuremath{\eta}}
\newunicodechar{ε}{\ensuremath{\varepsilon}}
\newunicodechar{σ}{\ensuremath{\sigma}}
\newunicodechar{Δ}{\ensuremath{\Delta}}
\newunicodechar{Σ}{\ensuremath{\Sigma}}
\newunicodechar{∈}{\ensuremath{\in}}
\newunicodechar{≤}{\ensuremath{\leq}}
\newunicodechar{→}{\ensuremath{\rightarrow}}
\newunicodechar{←}{\ensuremath{\leftarrow}}
\newunicodechar{‖}{\ensuremath{\Vert}}
\newunicodechar{√}{\ensuremath{\surd}}
\newunicodechar{✓}{\ensuremath{\checkmark}}
\newunicodechar{𝒫}{\ensuremath{\mathcal{P}}}
\newunicodechar{ℛ}{\ensuremath{\mathcal{R}}}
\newunicodechar{𝒞}{\ensuremath{\mathcal{C}}}
\newunicodechar{𝒢}{\ensuremath{\mathcal{G}}}
\newunicodechar{𝒩}{\ensuremath{\mathcal{N}}}
"""


def build_tex(title, authors, affiliation, emails, abstract_tex, keywords_tex,
               body_tex, figures, tables, refs_tex):
    for n, (caption, path) in figures.items():
        body_tex = body_tex.replace(FIG_PLACEHOLDER.format(n=n), build_figure_latex(n, caption, path))
    for n, (caption, table_md) in tables.items():
        body_tex = body_tex.replace(TABLE_PLACEHOLDER.format(n=n), build_table_latex(n, caption, table_md))

    author_names = ", ".join(authors)
    affiliation_tex = " \\\\ ".join(affiliation)
    emails_tex = ", ".join(f"\\texttt{{{e}}}" for e in emails)

    bib_items = "\n".join(
        f"\\bibitem{{ref{n}}} {pandoc_latex(entry).strip()}" for n, entry in refs_tex
    )

    return f"""{PREAMBLE}

\\title{{{title}}}

\\author{{
\\IEEEauthorblockN{{{author_names}}}
\\IEEEauthorblockA{{{affiliation_tex} \\\\ {emails_tex}}}
}}

\\begin{{document}}
\\maketitle

\\begin{{abstract}}
{abstract_tex}
\\end{{abstract}}

\\begin{{IEEEkeywords}}
{keywords_tex}
\\end{{IEEEkeywords}}

{body_tex}

\\begin{{thebibliography}}{{99}}
{bib_items}
\\end{{thebibliography}}

\\end{{document}}
"""


def main():
    if not os.path.exists(SRC):
        raise SystemExit(f"{SRC} not found -- run scripts/build_paper.py first")

    text = open(SRC, encoding="utf-8").read()

    title, authors, affiliation, emails = extract_front_matter(text)
    abstract_md, keywords_md = extract_abstract_and_keywords(text)
    body_md = extract_body(text)
    refs = extract_references(text)

    body_md = strip_heading_numbers(body_md)
    body_md, figures = pull_figures(body_md)
    body_md, tables = pull_tables(body_md)

    abstract_tex = pandoc_latex(abstract_md).strip()
    keywords_tex = pandoc_latex(keywords_md).strip()
    body_tex = pandoc_latex(body_md, shift_headings=True)

    tex = build_tex(title, authors, affiliation, emails, abstract_tex,
                     keywords_tex, body_tex, figures, tables, refs)

    os.makedirs(BUILD_DIR, exist_ok=True)
    with open(TEX_PATH, "w", encoding="utf-8") as fh:
        fh.write(tex)

    for _ in range(2):
        result = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-halt-on-error",
             f"-output-directory={BUILD_DIR}", TEX_PATH],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            log_tail = "\n".join(result.stdout.splitlines()[-60:])
            print(log_tail)
            raise SystemExit("xelatex failed -- see log above")

    built_pdf = TEX_PATH.replace(".tex", ".pdf")
    shutil.copy(built_pdf, PDF_OUT)
    print(f"wrote {PDF_OUT}")


if __name__ == "__main__":
    sys.exit(main())
