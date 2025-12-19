#!/usr/bin/env python3
# cleanhtml_to_mediawiki_tablefix.py
# pip install beautifulsoup4 lxml

import html as htmllib
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag
import csv
import argparse
import re

# ---------- Helpers ----------
def read_text(path: Path):
    return path.read_text(encoding='utf-8', errors='replace')

def write_text(path: Path, txt: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(txt, encoding='utf-8')

def unescape_input_html(s: str):
    return htmllib.unescape(s)

def get_law_html_from_file(path: Path):
    txt = read_text(path)
    soup = BeautifulSoup(txt, 'lxml')
    # prefer hidden input value
    inp = soup.find("input", id="P122_LAWCONTENT")
    if inp and inp.get("value"):
        return unescape_input_html(inp["value"])
    # fallback: display container with escaped HTML
    disp = soup.find(id="P122_LAWCONTENT_DISPLAY")
    if disp:
        # disp may contain escaped string inside as text or inside <a-unsafe-html>
        inner = disp.get_text()
        if "&lt;" in inner or "&gt;" in inner:
            return unescape_input_html(inner)
        # else attempt to extract html child content
        return ''.join(str(c) for c in disp.contents)
    # fallback: if whole file is already the law fragment
    return txt

# ---------- Preprocess ----------
def preprocess_fragment(html_text: str):
    soup = BeautifulSoup(html_text, 'lxml')
    # remove scripts/styles
    for tag in soup(['script','style','noscript']):
        tag.decompose()

    # unwrap spans/fonts that are purely presentational
    for tagname in ('span','font','u','bdo'):
        for t in soup.find_all(tagname):
            t.unwrap()

    # convert div -> p (block semantics)
    for d in soup.find_all('div'):
        d.name = 'p'

    # convert <br> to explicit newline placeholder (we'll keep <br /> in cell content)
    for br in soup.find_all('br'):
        br.replace_with(NavigableString('\n'))

    return soup

# ---------- Node -> wiki (for inline / cell content) ----------
def inline_to_wiki(node):
    if isinstance(node, NavigableString):
        return htmllib.unescape(str(node))
    if not isinstance(node, Tag):
        return ''
    name = node.name.lower()

    if name in ('b','strong'):
        inner = ''.join(inline_to_wiki(c) for c in node.children).strip()
        return "'''{}'''".format(inner)
    if name in ('i','em'):
        inner = ''.join(inline_to_wiki(c) for c in node.children).strip()
        return "''{}''".format(inner)
    if name == 'a':
        href = node.get('href','').strip()
        text = ''.join(inline_to_wiki(c) for c in node.children).strip() or href
        if not href:
            return text
        if href.startswith('http://') or href.startswith('https://'):
            return f'[{href} {text}]' if text and text != href else f'[{href}]'
        else:
            title = href.lstrip('/').split('?')[0].replace('/', ' ')
            return f'[[{title}|{text}]]'
    if name == 'img':
        src = node.get('src','').strip()
        alt = node.get('alt','').strip() if node.get('alt') else ''
        if not src:
            return ''
        # convert relative src to filename
        fname = src.split('/')[-1]
        if src.startswith('http://') or src.startswith('https://'):
            return f'[{src} {alt}]' if alt else f'[{src}]'
        else:
            return f'[[File:{fname}|{alt}]]' if alt else f'[[File:{fname}]]'
    if name in ('br',):
        return '\n'
    if name in ('p','div','section','article'):
        inner = ''.join(inline_to_wiki(c) for c in node.children).strip()
        return inner + '\n\n' if inner else '\n'
    if name in ('ul','ol'):
        out = []
        for li in node.find_all('li', recursive=False):
            out.append(inline_to_wiki(li))
        out.append('\n')
        return ''.join(out)
    if name == 'li':
        # determine depth by counting ancestor lists
        depth = 1
        p = node
        while p:
            p = p.parent
            if getattr(p,'name',None) in ('ul','ol'):
                depth += 1
        prefix = '*' * depth if node.find_parent('ul') else '#' * depth
        inner = ''.join(inline_to_wiki(c) for c in node.children).strip()
        inner = inner.replace('\n', '\n' + prefix + ' ')
        return prefix + ' ' + inner + '\n'
    if name in ('pre','code'):
        txt = ''.join(str(s) for s in node.strings)
        return "<pre>\n" + txt.rstrip('\n') + "\n</pre>\n\n"
    # default: recurse
    return ''.join(inline_to_wiki(c) for c in node.children)

# ---------- Table conversion preserving colspan/rowspan as attributes ----------
def cell_to_wiki_attr(cell_tag):
    # prepare attributes string like colspan="2" rowspan="3"
    attrs = []
    colspan = int(cell_tag.get('colspan') or cell_tag.get('span') or 1)
    rowspan = int(cell_tag.get('rowspan') or 1)
    if colspan > 1:
        attrs.append(f'colspan="{colspan}"')
    if rowspan > 1:
        attrs.append(f'rowspan="{rowspan}"')
    attr_str = (' ' + ' '.join(attrs)) if attrs else ''
    # get inner wiki text (preserve <br/> as newline)
    inner_html = ''.join(str(c) for c in cell_tag.contents)
    inner_soup = BeautifulSoup(inner_html, 'lxml')
    # convert inner nodes using inline_to_wiki (but ensure <br> are recognized)
    # replace <br> with newline if any
    for br in inner_soup.find_all('br'):
        br.replace_with(NavigableString('\n'))
    cell_text = ''.join(inline_to_wiki(c) for c in inner_soup.children).strip()
    # collapse multiple blank lines
    cell_text = re.sub(r'\n{3,}', '\n\n', cell_text)
    return attr_str, cell_text

def table_to_wiki(table_tag):
    out = []
    out.append('{| class="wikitable"')
    # iterate over rows in document order
    trs = table_tag.find_all('tr')
    if not trs:
        return ''
    # detect header if first row contains th
    first_tr = trs[0]
    first_has_th = bool(first_tr.find_all('th'))
    for tr in trs:
        # skip empty rows
        if not tr.find_all(['th','td']) and not tr.get_text(strip=True):
            continue
        out.append('|-')
        # prefer direct children cells to avoid nested table confusion
        cells = []
        # collect both th and td in order
        for child in tr.children:
            if isinstance(child, Tag) and child.name in ('th','td'):
                cells.append(child)
        if not cells:
            # fallback: any th/td
            cells = tr.find_all(['th','td'])
        # determine if this row is header (if th present or it's the very first row and first_has_th True)
        is_header_row = any(c.name == 'th' for c in cells) or (tr is first_tr and first_has_th)
        for cell in cells:
            tag_name = '!' if (cell.name=='th' or is_header_row) else '|'
            attr_str, cell_text = cell_to_wiki_attr(cell)
            # If cell_text contains newlines, for readability indent following lines with a space
            if '\n' in cell_text:
                # MediaWiki supports multiline cell with leading space lines; keep as-is
                out.append(f'{tag_name}{attr_str} {cell_text}')
            else:
                out.append(f'{tag_name}{attr_str} {cell_text}')
    out.append('|}')
    return '\n'.join(out) + '\n\n'

# ---------- High level converter ----------
def html_fragment_to_mediawiki(html_text):
    # preprocess
    soup = preprocess_fragment(html_text)

    # if top-level contains a single <table> and many children, convert accordingly
    # Walk the tree and convert: when table encountered use table_to_wiki, else inline_to_wiki
    parts = []
    for child in soup.body.contents if soup.body else soup.contents:
        if isinstance(child, Tag) and child.name == 'table':
            parts.append(table_to_wiki(child))
        else:
            parts.append(inline_to_wiki(child) if isinstance(child, (Tag, NavigableString)) else '')
    wiki = ''.join(parts)
    # normalize blank lines
    wiki = re.sub(r'\n{3,}', '\n\n', wiki).strip() + '\n'
    return wiki

# ---------- Main processing ----------
def process_folder(input_dir='cleanhtml', output_dir='mediawiki', manifest='manifest_mediawiki.csv'):
    in_path = Path(input_dir)
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    rows = []
    files = sorted(in_path.glob('*.html'))
    for f in files:
        status = 'ok'
        out_file = ''
        try:
            fragment = get_law_html_from_file(f)
            wiki_text = html_fragment_to_mediawiki(fragment)
            # add a top title line if not present
            soup_top = BeautifulSoup(fragment, 'lxml')
            title = ''
            if soup_top.title and soup_top.title.string:
                title = soup_top.title.string.strip()
            else:
                h1 = soup_top.find('h1')
                if h1:
                    title = h1.get_text(strip=True)
            if title and not wiki_text.lstrip().startswith('='):
                wiki_text = f"= {title} =\n\n" + wiki_text
            out_name = f.stem + '.wiki'
            write_text(out_path / out_name, wiki_text)
            out_file = str(out_path / out_name)
        except Exception as e:
            status = f'error: {e}'
        rows.append({'source': str(f), 'out': out_file, 'status': status})
    # write manifest
    with open(manifest, 'w', newline='', encoding='utf-8') as mf:
        writer = csv.DictWriter(mf, fieldnames=['source','out','status'])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Processed {len(files)} files. Manifest: {manifest}. Output dir: {output_dir}")

# ---------- CLI ----------
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Convert cleanhtml/*.html -> mediawiki/*.wiki (table/colspan/rowspan friendly)')
    parser.add_argument('--input','-i', default='cleanhtml')
    parser.add_argument('--output','-o', default='mediawiki')
    parser.add_argument('--manifest','-m', default='manifest_mediawiki.csv')
    args = parser.parse_args()
    process_folder(args.input, args.output, args.manifest)

