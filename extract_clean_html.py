#!/usr/bin/env python3
# extract_clean_html.py
# pip install beautifulsoup4 lxml

import html as htmllib
from pathlib import Path
from bs4 import BeautifulSoup
import argparse
import csv

def extract_from_file(in_path: Path):
    text = in_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(text, "lxml")

    # primary: input hidden with id P122_LAWCONTENT
    inp = soup.find("input", id="P122_LAWCONTENT")
    raw = None
    source = None

    if inp and inp.has_attr("value") and inp["value"].strip():
        raw = inp["value"]
        source = "input#P122_LAWCONTENT"
    else:
        # fallback: sometimes content is in the display span (escaped HTML inside)
        span = soup.find(id="P122_LAWCONTENT_DISPLAY")
        if span:
            # get_text will return the escaped HTML as plain text; unescape will convert entities
            raw = span.get_text(separator="", strip=True)
            source = "span#P122_LAWCONTENT_DISPLAY"
        else:
            # another fallback: look for any input whose name is P122_LAWCONTENT
            alt = soup.find("input", {"name": "P122_LAWCONTENT"})
            if alt and alt.has_attr("value"):
                raw = alt["value"]
                source = "input[name=P122_LAWCONTENT]"

    if raw is None:
        return None  # nothing found

    # unescape HTML entities (turn &lt; &gt; &quot; etc back to < > " )
    cleaned = htmllib.unescape(raw)

    # try to get p122 code for stable filename
    code_el = soup.find("input", id="P122_CODE") or soup.find("input", {"name": "P122_CODE"})
    code = code_el["value"].strip() if (code_el and code_el.has_attr("value")) else None

    # if cleaned looks like it is wrapped (e.g., missing <html>), we just save raw fragment.
    return {"cleaned_html": cleaned, "p122_code": code, "source": source}

def sanitize_name(s: str) -> str:
    # simple sanitizer: keep alnum and few safe chars
    s = s or ""
    s = "".join(c if (c.isalnum() or c in "-_.") else "_" for c in s)
    return s[:120]

def main(input_dir: str, output_dir: str, manifest: str):
    in_dir = Path(input_dir)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    html_files = sorted(in_dir.glob("*.html"))

    for f in html_files:
        rec = {"source_file": str(f), "found": False, "p122_code": "", "out_file": "", "source_element": ""}
        try:
            res = extract_from_file(f)
            if res is None:
                rec["found"] = False
                manifest_rows.append(rec)
                continue

            rec["found"] = True
            rec["p122_code"] = res.get("p122_code") or ""
            rec["source_element"] = res.get("source") or ""

            if rec["p122_code"]:
                out_name = f"p122_{sanitize_name(rec['p122_code'])}.html"
            else:
                out_name = f"{sanitize_name(f.stem)}_clean.html"

            out_path = out_dir / out_name
            out_path.write_text(res["cleaned_html"], encoding="utf-8")
            rec["out_file"] = str(out_path)

        except Exception as e:
            rec["error"] = str(e)
        manifest_rows.append(rec)

    # write manifest CSV
    with open(manifest, "w", newline="", encoding="utf-8") as mf:
        writer = csv.DictWriter(mf, fieldnames=["source_file","found","p122_code","source_element","out_file","error"])
        writer.writeheader()
        for r in manifest_rows:
            # ensure all keys exist
            for k in ["source_file","found","p122_code","source_element","out_file","error"]:
                if k not in r:
                    r[k] = ""
            writer.writerow(r)

    print(f"پردازش تمام شد. فایل manifest: {manifest}")
    print(f"خروجی‌ها در: {out_dir.resolve()}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract P122_LAWCONTENT from html files and save clean HTML.")
    parser.add_argument("--input", "-i", default="htmls", help="input folder with .html files (default: htmls)")
    parser.add_argument("--output", "-o", default="cleanhtml", help="output folder for cleaned HTML (default: cleanhtml)")
    parser.add_argument("--manifest", "-m", default="clean_manifest.csv", help="CSV manifest file (default: clean_manifest.csv)")
    args = parser.parse_args()
    main(args.input, args.output, args.manifest)

