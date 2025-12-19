#!/usr/bin/env python3
# rrk_rrk_scraper_requests_with_html.py
# Requires: requests, beautifulsoup4, lxml, pandas, tqdm
# pip install requests beautifulsoup4 lxml pandas tqdm

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs
import time, os, re
from tqdm import tqdm
import pandas as pd

BASE = "https://rrk.ir"
AJAX_LIST_URL = "https://rrk.ir/ords/wwv_flow.ajax?p_context=rrs-front/ghavanin-moghararat/14072656958826"

# دادهٔ POST از curl (در صورت نیاز مقادیر session-محور را جایگزین کن)
DEFAULT_DATA_RAW = (
    "p_flow_id=200&p_flow_step_id=67&p_instance=14072656958826&p_debug=&"
    "p_request=PLUGIN%3DUkVHSU9OIFRZUEV-fjIyOTA4ODYxNDI0ODQ4ODA1%2FPobs5BFDikOCN9ktzef-JTncOMCMbZYTOzonwJGCl4_K20_4RtaqbsNX5hhCKVS6hDNXJQ3JfkeAEgmzLVT6QQ&"
    "p_widget_name=worksheet&p_widget_mod=PULL&p_widget_num_return=20000&x01=22908922017848805&x02=22918637566849892&"
    "p_json=%7B%22pageItems%22%3A%7B%22itemsToSubmit%22%3A%5B%7B%22n%22%3A%22P67_TREE_VALUE%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_TITLE%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_HCLAWAPPROVERCODE%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_LAWCONTENT%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_NO%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_FROM_DATE%22%2C%22v%22%3A%22%22%7D%2C%7B%22n%22%3A%22P67_TO_DATE%22%2C%22v%22%3A%22%22%7D%5D%2C%22protected%22%3A%22UDBfQ1VSUkVOVF9QQUdFX0lEOlAwX09SREVSX0lEOlAwX1RPT0xUSVBfQkFOTkVS%2FEx6j5zjl4qdQFB1BMH6BHbor0G8_LwoGPxE06HpghRMJL_7lU_YIdHPL2hCI2SOwBtNO-cEpD7n0L2bwUA1TOA%22%2C%22rowVersion%22%3A%22%22%2C%22formRegionChecksums%22%3A%5B%5D%7D%2C%22salt%22%3A%22108773739251349015656130986848379368900%22%7D"
)

HEADERS_AJAX = {
    "Accept": "text/html, */*; q=0.01",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "Origin": "https://rrk.ir",
    "Referer": "https://rrk.ir/",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
}

HEADERS_GET = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Referer": "https://rrk.ir/",
    "User-Agent": HEADERS_AJAX["User-Agent"],
}

# اگر نیاز دارید کوکی‌های واقعی مرورگر را اضافه کنید، اینجا وارد کنید
COOKIES = {
     "ORA_WWV_APP_200": "ORA_WWV-_RfoRCjt3iQXzSB38kv3KX2_",
     "cookiesession1": "678ADA592924B64F1A3C26C9D50ECB7A",
}

session = requests.Session()
session.headers.update({"User-Agent": HEADERS_AJAX["User-Agent"]})
session.cookies.update(COOKIES)

# ---------- کمک‌کننده‌ها ----------
def sanitize_filename(s, max_len=120):
    """نام فایل امن بساز؛ کاراکترهای غیرمجاز را با _ جایگزین کن."""
    if not s:
        s = "item"
    s = s.strip()
    # حذف مسیرها و محدود کردن به حروف/اعداد/خط تیره/آندرلاین و فاصله
    s = re.sub(r"[\\/*?\"<>|:]+", "_", s)
    # تغییر دهی کاراکترهای غیر ASCII به underscore (برای ایمنی)
    s = re.sub(r"[^\w\u0600-\u06FF\- ]+", "_", s)
    s = re.sub(r"\s+", "_", s)
    if len(s) > max_len:
        s = s[:max_len]
    return s

def extract_p122_code_from_url(url):
    try:
        qs = parse_qs(urlparse(url).query)
        code = qs.get("p122_code") or qs.get("p122_code".upper())
        if code:
            return code[0]
    except Exception:
        pass
    return None

def ensure_dir(d):
    os.makedirs(d, exist_ok=True)

def save_html(content, filename, out_dir="htmls"):
    ensure_dir(out_dir)
    path = os.path.join(out_dir, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path

def download_pdf(pdf_url, out_dir="pdfs"):
    ensure_dir(out_dir)
    parsed = urlparse(pdf_url)
    fname = os.path.basename(parsed.path)
    if not fname:
        fname = "file.pdf"
    local = os.path.join(out_dir, fname)
    # اگر فایل از قبل هست، بازنویسی نکن
    if os.path.exists(local):
        return local
    r = session.get(pdf_url, headers=HEADERS_GET, stream=True, timeout=60)
    r.raise_for_status()
    with open(local, "wb") as f:
        for chunk in r.iter_content(1024*64):
            if not chunk:
                break
            f.write(chunk)
    return local

# ---------- فانکشن‌های اصلی ----------
def ensure_root_cookies():
    try:
        session.get(BASE, headers=HEADERS_GET, timeout=10)
    except Exception:
        pass

def fetch_list(data_raw=DEFAULT_DATA_RAW, ajax_url=AJAX_LIST_URL):
    ensure_root_cookies()
    r = session.post(ajax_url, data=data_raw, headers=HEADERS_AJAX, timeout=30)
    r.raise_for_status()
    r.encoding = r.apparent_encoding
    return r.text

def parse_list_html(html):
    soup = BeautifulSoup(html, "lxml")
    links = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        # فیلتر لینک‌های detail که با /ords/r/rrs/rrs-front شروع می‌شوند
        if "/ords/r/rrs/rrs-front/" in href or "p122_code=" in href:
            full = urljoin(BASE, href)
            links.add(full)
    return sorted(links)

def fetch_detail(url):
    r = session.get(url, headers=HEADERS_GET, timeout=30)
    r.raise_for_status()
    r.encoding = r.apparent_encoding
    return r.text

def parse_detail(html, url):
    soup = BeautifulSoup(html, "lxml")
    # عنوان
    title = ""
    for sel in ("h1", "h2", ".t-Header-title", ".rrs-title"):
        el = soup.select_one(sel)
        if el and el.get_text(strip=True):
            title = el.get_text(strip=True)
            break
    if not title and soup.title:
        title = soup.title.get_text(strip=True)

    # متن/بدنه
    body_el = None
    for sel in (".article-body", ".rrs-content", "#P122_TEXT", "main", ".t-Region-body"):
        body_el = soup.select_one(sel)
        if body_el:
            break
    body_text = body_el.get_text("\n", strip=True) if body_el else ""

    # لینک PDF (اگر باشد)
    pdf_url = None
    a_pdf = soup.find("a", href=lambda h: h and h.lower().endswith(".pdf"))
    if a_pdf:
        pdf_url = urljoin(url, a_pdf["href"])

    return {"url": url, "title": title, "body": body_text, "pdf": pdf_url, "raw_html": html}

def main(output_csv="rrk_laws_with_html.csv", download_pdfs=True, delay=0.9):
    print("گرفتن لیست از AJAX...")
    list_html = fetch_list()
    links = parse_list_html(list_html)
    print(f"تعداد لینک یافت‌شده: {len(links)}")
    rows = []
    ensure_dir("pdfs")
    ensure_dir("htmls")

    for link in tqdm(links):
        time.sleep(delay)
        try:
            detail_html = fetch_detail(link)
        except Exception as e:
            print("خطا در گرفتن جزئیات:", e)
            continue
        item = parse_detail(detail_html, link)

        # یک نام فایل امن تولید کن: اول سعی کن از p122_code استفاده کنی
        code = extract_p122_code_from_url(link)
        if code:
            base_name = f"p122_{code}"
        else:
            base_name = sanitize_filename(item.get("title") or urlparse(link).path.split("/")[-1])

        # ذخیره HTML خام صفحه
        html_fname = sanitize_filename(base_name) + ".html"
        html_local = save_html(item["raw_html"], html_fname, out_dir="htmls")
        item["html_local"] = html_local

        # اگر PDF هست دانلود کن
        item["pdf_local"] = None
        if item.get("pdf") and download_pdfs:
            try:
                item["pdf_local"] = download_pdf(item["pdf"], out_dir="pdfs")
            except Exception as e:
                print("خطا در دانلود PDF:", e)

        rows.append({
            "url": item.get("url"),
            "p122_code": code or "",
            "title": item.get("title"),
            "pdf_url": item.get("pdf") or "",
            "pdf_local": item.get("pdf_local") or "",
            "html_local": item.get("html_local") or "",
        })

    df = pd.DataFrame(rows)
    df.to_csv(output_csv, index=False)
    print("پایان. خروجی CSV:", output_csv)
    print("HTML ها در پوشه: htmls/ ، PDF ها در پوشه: pdfs/")

if __name__ == "__main__":
    main()

