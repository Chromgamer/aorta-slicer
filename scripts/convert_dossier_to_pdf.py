import sys
import re
import os
import pymupdf

def section_to_html(md_text, is_cover=False, is_synopsis=False):
    lines = md_text.split("\n")
    html_lines = []
    in_table = False
    in_list = False
    in_code = False
    code_block = []

    for line in lines:
        stripped = line.strip()

        # Handle code blocks (ASCII diagrams)
        if stripped.startswith("```"):
            if in_code:
                in_code = False
                code_content = "\n".join(code_block).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                html_lines.append(f"<pre class=\"diagram\"><code>{code_content}</code></pre>")
                code_block = []
            else:
                if in_list:
                    html_lines.append("</ul>")
                    in_list = False
                if in_table:
                    html_lines.append("</tbody></table>")
                    in_table = False
                in_code = True
                code_block = []
            continue

        if in_code:
            code_block.append(line)
            continue

        # Handle Tables
        if "|" in line and (stripped.startswith("|") or stripped.endswith("|")):
            if not in_table:
                if in_list:
                    html_lines.append("</ul>")
                    in_list = False
                in_table = True
                html_lines.append("<table><thead>")
                cells = [c.strip() for c in stripped.split("|")[1:-1]]
                html_lines.append("<tr>" + "".join(f"<th>{c}</th>" for c in cells) + "</tr></thead><tbody>")
                continue
            else:
                if re.match(r"^\|?[\s\-:|]+\|?$", stripped):
                    continue
                cells = [c.strip() for c in stripped.split("|")[1:-1]]
                html_lines.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
                continue
        else:
            if in_table:
                html_lines.append("</tbody></table>")
                in_table = False

        # Handle Lists
        if stripped.startswith("* ") or stripped.startswith("- "):
            if not in_list:
                in_list = True
                html_lines.append("<ul>")
            content = stripped[2:].strip()
            html_lines.append(f"<li>{content}</li>")
            continue
        elif re.match(r"^\d+\.\s+", stripped):
            if in_list:
                html_lines.append("</ul>")
                in_list = False
            # If inside cover TOC
            if is_cover and "[" in stripped and "]" in stripped:
                html_lines.append(f"<p class=\"toc-item\">{stripped}</p>")
                continue
            else:
                html_lines.append(f"<p>{stripped}</p>")
                continue
        else:
            if in_list:
                html_lines.append("</ul>")
                in_list = False

        if not stripped:
            continue

        # Headings
        if stripped.startswith("# "):
            html_lines.append(f"<h1>{stripped[2:].strip()}</h1>")
        elif stripped.startswith("## "):
            title = stripped[3:].strip()
            html_lines.append(f"<h2 class=\"paper-header\">{title}</h2>")
        elif stripped.startswith("### "):
            sub = stripped[4:].strip()
            if is_synopsis:
                html_lines.append(f"<h2 class=\"synopsis-header\">{sub}</h2>")
            else:
                html_lines.append(f"<h3 class=\"paper-sub\">{sub}</h3>")
        elif stripped.startswith("#### "):
            sec_title = stripped[5:].strip()
            html_lines.append(f"<h4 class=\"sec-header\">{sec_title}</h4>")
        elif stripped == "---":
            html_lines.append("<hr/>")
        else:
            html_lines.append(f"<p>{stripped}</p>")

    if in_table:
        html_lines.append("</tbody></table>")
    if in_list:
        html_lines.append("</ul>")
    if in_code:
        code_content = "\n".join(code_block).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        html_lines.append(f"<pre class=\"diagram\"><code>{code_content}</code></pre>")

    raw_html = "\n".join(html_lines)

    # Inline formatting
    raw_html = re.sub(r"\*\*\*(.*?)\*\*\*", r"<strong><em>\1</em></strong>", raw_html)
    raw_html = re.sub(r"\*\*(.*?)\*\*", r"<strong>\1</strong>", raw_html)
    raw_html = re.sub(r"\*(.*?)\*", r"<em>\1</em>", raw_html)
    raw_html = re.sub(r"\[(.*?)\]\((.*?)\)", r'<a href="\2">\1</a>', raw_html)
    raw_html = re.sub(r"`(.*?)`", r"<code>\1</code>", raw_html)
    raw_html = re.sub(r"\$(.*?)\$", r"<em>\1</em>", raw_html)

    return raw_html

def get_css(font_size=7.8, line_height=1.28):
    return f"""
    body {{
        font-family: Helvetica, Arial, sans-serif;
        font-size: {font_size:.2f}pt;
        line-height: {line_height:.2f};
        color: #1a202c;
        margin: 0;
        padding: 0;
    }}
    h1 {{
        font-size: 15pt;
        color: #0d3b66;
        text-align: center;
        margin-top: 5px;
        margin-bottom: 4px;
        font-weight: bold;
    }}
    h2.paper-header {{
        font-size: 11pt;
        color: #ffffff;
        background-color: #0d3b66;
        padding: 3px 6px;
        margin-top: 0px;
        margin-bottom: 3px;
        border-radius: 2px;
    }}
    h2.synopsis-header {{
        font-size: 13pt;
        color: #0d3b66;
        border-bottom: 2px solid #0d3b66;
        padding-bottom: 3px;
        margin-top: 5px;
        margin-bottom: 6px;
    }}
    h3.paper-sub {{
        font-size: 8.4pt;
        font-style: italic;
        color: #2b6cb0;
        margin-top: 0px;
        margin-bottom: 4px;
        padding-bottom: 2px;
        border-bottom: 0.5px solid #e2e8f0;
    }}
    h4.sec-header {{
        font-size: 8.2pt;
        color: #1a365d;
        background-color: #edf2f7;
        padding: 1.5px 4px;
        margin-top: 4px;
        margin-bottom: 2px;
        border-left: 2.5px solid #3182ce;
        font-weight: bold;
    }}
    p {{
        margin-top: 1px;
        margin-bottom: 3px;
        text-align: justify;
    }}
    p.toc-item {{
        margin-top: 2px;
        margin-bottom: 3px;
        font-size: 8.5pt;
    }}
    ul {{
        margin-top: 1px;
        margin-bottom: 3px;
        padding-left: 14px;
    }}
    li {{
        margin-bottom: 1.5px;
    }}
    a {{
        color: #2b6cb0;
        text-decoration: none;
    }}
    hr {{
        border: none;
        border-top: 0.5px solid #cbd5e0;
        margin: 4px 0;
    }}
    pre.diagram {{
        background-color: #f7fafc;
        border: 0.5px solid #cbd5e0;
        border-radius: 2px;
        padding: 3px 5px;
        font-family: monospace;
        font-size: 6.8pt;
        line-height: 1.15;
        margin: 3px 0;
    }}
    code {{
        font-family: monospace;
        font-size: 7.5pt;
        background-color: #edf2f7;
        padding: 0.5px 2px;
        border-radius: 2px;
    }}
    table {{
        width: 100%;
        border-collapse: collapse;
        margin-top: 5px;
        margin-bottom: 5px;
        font-size: 7.0pt;
        line-height: 1.2;
    }}
    th, td {{
        border: 0.5px solid #cbd5e0;
        padding: 3px 5px;
        text-align: left;
        vertical-align: top;
    }}
    th {{
        background-color: #2b6cb0;
        color: #ffffff;
        font-weight: bold;
    }}
    tr:nth-child(even) td {{
        background-color: #f7fafc;
    }}
    """

def generate_perfect_pdf(md_path, pdf_path):
    with open(md_path, "r", encoding="utf-8") as f:
        full_text = f.read()

    # Split into sections: Cover, Papers 1-12, Synopsis
    raw_sections = re.split(r'\n(?=## \d+\. |\n### Vergleichende Synopse)', full_text)
    print(f"Total sections detected: {len(raw_sections)}")

    page_rect = pymupdf.paper_rect("a4") # 595 x 842 pt
    margin_x = 32
    margin_top = 34
    margin_bottom = 32
    content_rect = pymupdf.Rect(margin_x, margin_top, page_rect.width - margin_x, page_rect.height - margin_bottom)

    temp_raw = pdf_path.replace(".pdf", "_raw.pdf")
    writer = pymupdf.DocumentWriter(temp_raw)

    page_count = 0

    for idx, sec in enumerate(raw_sections):
        is_cover = (idx == 0)
        is_synopsis = (idx == len(raw_sections) - 1)

        html_body = section_to_html(sec, is_cover=is_cover, is_synopsis=is_synopsis)

        # Start with standard font size and iteratively reduce slightly if it overflows 1 page
        best_fs = 8.2 if is_cover else 7.8
        best_lh = 1.30 if is_cover else 1.25

        if len(sec) > 4800:
            best_fs = 7.1
            best_lh = 1.18
        elif len(sec) > 4300:
            best_fs = 7.4
            best_lh = 1.22
        elif len(sec) > 3800:
            best_fs = 7.6
            best_lh = 1.24

        fitted = False
        while best_fs >= 6.4:
            css = get_css(font_size=best_fs, line_height=best_lh)
            test_story = pymupdf.Story(html=html_body, user_css=css)
            more, _ = test_story.place(content_rect)
            if not more:
                fitted = True
                break
            best_fs -= 0.2
            best_lh -= 0.02

        # Draw the fitted page
        device = writer.begin_page(page_rect)
        css = get_css(font_size=best_fs, line_height=best_lh)
        story = pymupdf.Story(html=html_body, user_css=css)
        more, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
        page_count += 1
        print(f"Rendered Page {page_count}: Section {idx} ({len(sec)} chars) with fs={best_fs:.1f}pt")

    writer.close()

    # Now add running headers and footers with page numbering
    doc = pymupdf.open(temp_raw)
    total_pages = len(doc)
    header_font = "helv"
    header_size = 7.2

    for p_idx, page in enumerate(doc):
        p_num = p_idx + 1

        # Header (Pages 2+)
        if p_num > 1:
            header_title = "Wissenschaftliches Dossier: Bildsegmentierung, Landmarken-Detektion & 3D-Druck der Aortenklappe"
            page.insert_text(
                pymupdf.Point(margin_x, 22),
                header_title,
                fontname=header_font,
                fontsize=header_size,
                color=(0.35, 0.4, 0.45)
            )
            page.draw_line(
                pymupdf.Point(margin_x, 25),
                pymupdf.Point(page_rect.width - margin_x, 25),
                color=(0.75, 0.8, 0.85),
                width=0.5
            )

        # Footer (All pages)
        footer_text = f"Seite {p_num} von {total_pages}"
        page.draw_line(
            pymupdf.Point(margin_x, page_rect.height - 22),
            pymupdf.Point(page_rect.width - margin_x, page_rect.height - 22),
            color=(0.75, 0.8, 0.85),
            width=0.5
        )
        page.insert_text(
            pymupdf.Point(margin_x, page_rect.height - 13),
            "Citavi-Bibliothek (`Citavi.ris`) | Kardiale Bildverarbeitung & Additive Fertigung",
            fontname=header_font,
            fontsize=header_size,
            color=(0.35, 0.4, 0.45)
        )
        page.insert_text(
            pymupdf.Point(page_rect.width - margin_x - 55, page_rect.height - 13),
            footer_text,
            fontname=header_font,
            fontsize=header_size,
            color=(0.2, 0.25, 0.3)
        )

    doc.save(pdf_path)
    doc.close()

    if os.path.exists(temp_raw):
        try:
            os.remove(temp_raw)
        except Exception:
            pass

    print(f"\nSUCCESS! Generated {pdf_path} with exactly {total_pages} pages (1 page per paper).")

if __name__ == "__main__":
    md_file = sys.argv[1]
    pdf_file = sys.argv[2]
    generate_perfect_pdf(md_file, pdf_file)
