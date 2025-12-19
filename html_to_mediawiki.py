#!/usr/bin/env python3
# html_to_mediawiki_improved.py
# pip install beautifulsoup4 lxml pypandoc   (pypandoc + pandoc optional)

import os
import csv
import argparse
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag
import html as htmllib

# try pypandoc
PANDOC_AVAILABLE = False
try:
    import pypandoc
    try:
        pypandoc.get_pandoc_version()
        PANDOC_AVAILABLE = True
    except Exception:
        PANDOC_AVAILABLE = False
except Exception:
    PANDOC_AVAILABLE = False

print(PANDOC_AVAILABLE)

def convert_with_pandoc(html_text):
    return pypandoc.convert_text(html_text, to='mediawiki', format='html')

# ---------- Preprocessing ----------
def preprocess_and_get_main_soup(html_text):
    """
    - اگر صفحه شامل <input id="P122_LAWCONTENT" value="&lt;...&gt;"> بود،
      مقدار value را unescape و به عنوان HTML جدید parse می‌کند.
    - سپس spanها را unwrap، div->p تبدیل می‌شوند، br->newline
    - حذف script/style و کامنت‌ها.
    - خروجی: BeautifulSoup object برای ادامه تبدیل.
    """
    soup = BeautifulSoup(html_text, 'lxml')

    # اگر محتوا داخل input hidden است -> unescape و parse دوباره
    inp = soup.find("input", id="P122_LAWCONTENT")
    if inp and inp.has_attr("value") and inp["value"].strip():
        inner = htmllib.unescape(inp["value"])
        soup = BeautifulSoup(inner, 'lxml')

    # fallback: اگر نمایشگر با id P122_LAWCONTENT_DISPLAY هست و حاوی متن escape شده
    else:
        disp = soup.find(id="P122_LAWCONTENT_DISPLAY")
        if disp and disp.get_text(strip=True):
            # ممکنه متن داخل escape شده باشه
            text = disp.get_text()
            # try unescape if content contains &lt;
            if "&lt;" in text or "&gt;" in text:
                inner = htmllib.unescape(text)
                soup = BeautifulSoup(inner, 'lxml')
            # otherwise keep original soup (may already be good)

    # Remove scripts/styles
    for tag in soup(['script', 'style', 'noscript']):
        tag.decompose()

    # unwrap all spans (remove tag but keep inner)
    for sp in soup.find_all('span'):
        sp.unwrap()

    # convert div -> p (makes block handling consistent)
    for dv in soup.find_all('div'):
        # if div already contains block-level children, just replace name with p may be bad;
        # safer: if div has single block child, unwrap; else change name to p
        dv.name = 'p'

    # convert br to newline text nodes
    for br in soup.find_all('br'):
        br.replace_with(NavigableString('\n'))

    # remove empty tags that remain (optional)
    for tag in list(soup.find_all()):
        # if tag has no text and no non-empty children and not an img/table etc, unwrap
        if tag.name not in ('img','table','tr','td','th','ul','ol','li','pre'):
            if not tag.get_text(strip=True) and not tag.find(['img','table','pre']):
                tag.unwrap()

    return soup

# ---------- Improved table conversion ----------
def table_to_wiki(table_tag):
    """
    Convert a BeautifulSoup <table> to MediaWiki table wikitext.
    - Handles thead/tbody/tfoot and nested structure by iterating tr in document order.
    - If first meaningful row has th cells, treat as header.
    """
    rows = table_tag.find_all('tr')
    if not rows:
        return ''

    out = []
    out.append('{| class="wikitable"')
    header_written = False

    for idx, tr in enumerate(rows):
        # skip entirely-empty rows
        if not tr.get_text(strip=True) and not tr.find(['td','th']):
            continue
        out.append("|-")
        ths = tr.find_all('th', recursive=False)
        tds = tr.find_all('td', recursive=False)
        # if there are no direct children th/td (cells may be nested), fallback to any
        if not ths and not tds:
            ths = tr.find_all('th')
            tds = tr.find_all('td')

        if ths:
            # header row: output each header cell with '!' 
            header_cells = []
            for th in ths:
                # convert cell contents recursively to wiki
                txt = node_to_wiki(th)
                txt = txt.strip().replace('\n', ' ')  # inline header
                header_cells.append('! ' + txt)
            out.append(' '.join(header_cells))
            header_written = True
        elif tds:
            data_cells = []
            for td in tds:
                txt = node_to_wiki(td)
                # keep newlines inside cell as <br> or as literal newlines (MediaWiki supports them)
                txt = txt.strip()
                data_cells.append('| ' + txt)
            out.append(' '.join(data_cells))
        else:
            # no cells - fallback to plain text row
            text = tr.get_text(" ", strip=True)
            if text:
                out.append('| ' + text)
    out.append('|}')
    # ensure blank line after table
    return '\n'.join(out) + '\n\n'

# ---------- Node conversion (improved) ----------
def node_to_wiki(node, list_stack=None):
    if list_stack is None:
        list_stack = []

    if isinstance(node, NavigableString):
        txt = str(node)
        return htmllib.unescape(txt)

    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()

    if name in ('script','style','meta','link'):
        return ""

    if name in ('h1','h2','h3','h4','h5','h6'):
        level = int(name[1])
        equals = '=' * level
        text = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        return f"\n{equals} {text} {equals}\n\n"

    if name == 'p':
        text = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        return (text + '\n\n') if text else '\n'

    if name == 'br':
        return '\n'

    if name in ('strong','b'):
        inner = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        return f"'''{inner}'''"

    if name in ('em','i'):
        inner = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        return f"''{inner}''"

    if name == 'a':
        href = node.get('href','').strip()
        inner = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip() or href
        if not href:
            return inner
        if href.startswith('http://') or href.startswith('https://'):
            # external
            return f"[{href} {inner}]" if inner and inner != href else f"[{href}]"
        else:
            # relative/internal
            title = href.lstrip('/').split('?')[0].replace('/', ' ')
            return f"[[{title}|{inner}]]"

    if name == 'img':
        src = node.get('src','').strip()
        alt = node.get('alt','').strip()
        if not src:
            return ''
        if src.startswith('http://') or src.startswith('https://'):
            return f"[{src} {alt}]" if alt else f"[{src}]"
        else:
            fname = src.split('/')[-1]
            return f"[[File:{fname}|{alt}]]" if alt else f"[[File:{fname}]]"

    if name in ('ul','ol'):
        list_stack.append(name)
        out = []
        for li in node.find_all('li', recursive=False):
            out.append(node_to_wiki(li, list_stack))
        list_stack.pop()
        return ''.join(out) + ('\n' if out else '')

    if name == 'li':
        depth = len(list_stack) if list_stack else 1
        if list_stack and list_stack[-1] == 'ul':
            prefix = '*' * depth + ' '
        else:
            prefix = '#' * depth + ' '
        inner = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        inner = inner.replace('\n', '\n' + prefix)
        return f"{prefix}{inner}\n"

    if name == 'table':
        return table_to_wiki(node)

    if name in ('pre','code'):
        txt = ''.join(str(c) for c in node.strings)
        txt = txt.rstrip('\n')
        # use pre block so wiki preserves formatting
        return f"<pre>\n{txt}\n</pre>\n\n"

    if name == 'blockquote':
        inner = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        inner = '\n'.join(':'+line for line in inner.splitlines())
        return inner + '\n\n'

    # For div/span/other tags: recurse but try to keep block semantics for some tags
    if name in ('div','section','article'):
        text = ''.join(node_to_wiki(c, list_stack) for c in node.children).strip()
        return (text + '\n\n') if text else '\n'

    # default recursion
    out = []
    for child in node.children:
        out.append(node_to_wiki(child, list_stack))
    return ''.join(out)

# ---------- Higher level conversion ----------
def html_to_mediawiki(html_text, use_pandoc_if_possible=True):
    # attempt pandoc first
    if use_pandoc_if_possible and PANDOC_AVAILABLE:
        try:
            return convert_with_pandoc(html_text)
        except Exception:
            pass

    soup = preprocess_and_get_main_soup(html_text)
    # if top-level is just a fragment, we convert the full soup
    wiki = node_to_wiki(soup)
    # normalize blank lines
    while '\n\n\n' in wiki:
        wiki = wiki.replace('\n\n\n', '\n\n')
    return wiki.strip() + '\n'

def title_from_html(html_text, fallback_name):
    soup = BeautifulSoup(html_text, 'lxml')
    if soup.title and soup.title.string:
        return soup.title.string.strip()
    h1 = soup.find('h1')
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)
    return fallback_name

def sanitize_filename(s: str) -> str:
    s = s or "page"
    valid = "-_.() abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789\u0600-\u06FF"
    out = []
    for ch in s:
        if ch in valid:
            out.append(ch)
        else:
            out.append('_')
    out = ''.join(out).strip().replace(' ', '_')
    return out[:150]

def process_folder(input_dir='cleanhtml', output_dir='mediawiki', manifest='manifest_mediawiki.csv', use_pandoc=True):
    inp = Path(input_dir)
    outp = Path(output_dir)
    outp.mkdir(parents=True, exist_ok=True)

    rows = []
    html_files = sorted(inp.glob('*.html'))

    for f in html_files:
        status = 'ok'
        out_file = ''
        try:
            text = f.read_text(encoding='utf-8', errors='replace')
            title = title_from_html(text, f.stem)
            wiki_text = html_to_mediawiki(text, use_pandoc_if_possible=use_pandoc)
            # add top heading if missing
            if title and (not wiki_text.lstrip().startswith('=')):
                wiki_text = f"= {title} =\n\n" + wiki_text
            outname = sanitize_filename(f.stem) + '.wiki'
            outpath = outp / outname
            outpath.write_text(wiki_text, encoding='utf-8')
            out_file = str(outpath)
        except Exception as e:
            status = f'error: {e}'

        rows.append({'source': str(f), 'title': title, 'out': out_file, 'status': status})

    # write manifest
    with open(manifest, 'w', newline='', encoding='utf-8') as mf:
        writer = csv.DictWriter(mf, fieldnames=['source','title','out','status'])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    print(f"Processed {len(html_files)} files. Manifest: {manifest}. Output dir: {output_dir}")

# ---------- CLI ----------
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Convert cleanhtml/*.html -> mediawiki/*.wiki (improved)")
    parser.add_argument('--input', '-i', default='cleanhtml', help='input folder (default: cleanhtml)')
    parser.add_argument('--output', '-o', default='mediawiki', help='output folder (default: mediawiki)')
    parser.add_argument('--manifest', '-m', default='manifest_mediawiki.csv', help='manifest CSV (default: manifest_mediawiki.csv)')
    parser.add_argument('--no-pandoc', action='store_true', help='do not try pandoc even if available')
    args = parser.parse_args()

    use_pandoc = (not args.no_pandoc) and PANDOC_AVAILABLE
    if not PANDOC_AVAILABLE and not args.no_pandoc:
        print("Pandoc/pypandoc not available — using internal improved converter.")
    process_folder(args.input, args.output, args.manifest, use_pandoc=use_pandoc)

