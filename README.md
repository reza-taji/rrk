# 🧾 پروژهٔ استخراج و تبدیل قوانین روزنامهٔ رسمی  
## Dual-language README (فارسی / English)

---

## 🇮🇷 خلاصهٔ پروژه
این پروژه مجموعه‌ای از اسکریپت‌های پایتون است که برای استخراج **قوانین و مقررات** از سایت رسمی کشور [`rrk.ir`](https://rrk.ir) و تبدیل آن‌ها به فرمت قابل بارگذاری در **MediaWiki** طراحی شده است.

### اجزای اصلی:
1. **اسکریپر (Scraper)** — صفحات قوانین را از طریق درخواست‌های `requests` یا `Playwright` می‌گیرد.  
2. **استخراج‌کننده HTML** — از فایل‌های دریافتی، محتوای واقعی قانون (`P122_LAWCONTENT`) را استخراج کرده و در پوشهٔ `cleanhtml/` ذخیره می‌کند.  
3. **تبدیل به MediaWiki** — اسکریپت `cleanhtml_to_mediawiki_tablefix.py` HTMLهای پاک‌شده را به فرمت ویکی‌تکست تبدیل می‌کند. جدول‌ها و سلول‌های دارای `colspan` و `rowspan` به‌درستی حفظ می‌شوند.  
4. خروجی نهایی در پوشهٔ `mediawiki/` تولید می‌شود و یک فایل گزارش (manifest) از همهٔ تبدیل‌ها ایجاد می‌گردد.

---

## 🇮🇷 ساختار پیشنهادی پوشه‌ها
```
project-root/
├─ htmls/                     # HTMLهای خام دانلودشده
├─ cleanhtml/                 # HTMLهای استخراج‌شده از P122_LAWCONTENT
├─ pdfs/                      # فایل‌های PDF قوانین
├─ mediawiki/                 # خروجی‌های نهایی با پسوند .wiki
├─ scripts/
│  ├─ rrk_rrk_scraper_requests.py
│  ├─ rrk_rrk_scraper_playwright.py
│  ├─ rrk_rrk_scraper_requests_with_html.py
│  ├─ extract_clean_html.py
│  └─ cleanhtml_to_mediawiki_tablefix.py
├─ manifest_mediawiki.csv
└─ README.md
```

---

## 🇮🇷 نصب و پیش‌نیازها
- Python 3.8 یا بالاتر  
- پیشنهاد می‌شود از `virtualenv` استفاده کنید.

### نصب پکیج‌ها:
```bash
python -m venv .venv
source .venv/bin/activate     # در ویندوز: .venv\Scripts\activate
pip install -r requirements.txt
```

فایل `requirements.txt` پیشنهادی:
```
requests
beautifulsoup4
lxml
pandas
tqdm
pypandoc   # اختیاری (برای تبدیل بهتر با pandoc)
playwright # در صورت نیاز به رندر جاوااسکریپتی
```

---

## 🇮🇷 نحوهٔ اجرا
1. دریافت داده‌ها از سایت:
```bash
python scripts/rrk_rrk_scraper_requests_with_html.py
```

2. استخراج HTML پاک:
```bash
python scripts/extract_clean_html.py --input htmls --output cleanhtml
```

3. تبدیل به MediaWiki:
```bash
python scripts/cleanhtml_to_mediawiki_tablefix.py --input cleanhtml --output mediawiki
```

4. نتایج در `mediawiki/` ذخیره می‌شوند. جدول وضعیت در `manifest_mediawiki.csv` ثبت می‌شود.

---

## 🇮🇷 نکات فنی
- **کوکی‌ها و session**: برای برخی درخواست‌ها باید مقادیر session و cookie از مرورگر استخراج و در اسکریپت قرار داده شود.  
- **پشتیبانی از UTF-8**: تمام فایل‌ها با UTF-8 ذخیره می‌شوند تا متون فارسی درست نمایش داده شوند.  
- **Pandoc (اختیاری)**: برای تبدیل دقیق‌تر HTML به ویکی‌تکست می‌توانید Pandoc را نصب و فعال کنید.  
- **تبدیل جدول‌ها**: سلول‌های دارای `colspan` یا `rowspan` به صورت صریح (`| colspan="2" |`) نگه داشته می‌شوند.  
- **اخلاق و مجوز**: لطفاً مقررات استفاده از داده‌های سایت و robots.txt را رعایت کنید.

---

## 🇬🇧 Overview (English Summary)

This project provides Python scripts for scraping and converting **laws and regulations** from [`rrk.ir`](https://rrk.ir) (the Official Gazette of Iran) into **MediaWiki wikitext** format.

### Main components
1. **Scraper** — Fetches law pages (via `requests` or `Playwright`).  
2. **HTML extractor** — Extracts actual law HTML from `P122_LAWCONTENT` and saves fragments in `cleanhtml/`.  
3. **MediaWiki converter** — `cleanhtml_to_mediawiki_tablefix.py` converts cleaned HTML to MediaWiki wikitext while preserving `colspan`/`rowspan`.  
4. **Output** — Generated `.wiki` files are stored in `mediawiki/` and a CSV manifest is produced.

---

## 🇬🇧 Folder layout
```
project-root/
├─ htmls/
├─ cleanhtml/
├─ pdfs/
├─ mediawiki/
├─ scripts/
│  ├─ rrk_rrk_scraper_requests.py
│  ├─ rrk_rrk_scraper_playwright.py
│  ├─ rrk_rrk_scraper_requests_with_html.py
│  ├─ extract_clean_html.py
│  └─ cleanhtml_to_mediawiki_tablefix.py
├─ manifest_mediawiki.csv
└─ README.md
```

---

## 🇬🇧 Installation
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### requirements.txt
```
requests
beautifulsoup4
lxml
pandas
tqdm
pypandoc   # optional for better conversion (requires pandoc)
playwright # optional, if using Playwright scraper
```

If you want to use `pypandoc` install system `pandoc` too.

---

## 🇬🇧 Usage
```bash
# 1. Scrape and download pages
python scripts/rrk_rrk_scraper_requests_with_html.py

# 2. Extract clean law fragments
python scripts/extract_clean_html.py --input htmls --output cleanhtml

# 3. Convert cleaned HTML to MediaWiki wikitext
python scripts/cleanhtml_to_mediawiki_tablefix.py --input cleanhtml --output mediawiki
```

---

## 🇬🇧 Notes
- **Session & cookies** may be required for rrk.ir endpoints.  
- **UTF-8 encoding** is enforced for Persian text.  
- **Pandoc** optional for better conversion.  
- **Table conversion** preserves `colspan`/`rowspan` attributes in wikitext (`| colspan="2" |` etc).  
- **Legal & ethical use**: respect robots.txt and terms of rrk.ir.

---

## 🇮🇷 / 🇬🇧 Extras — خواستی اضافه کنم؟
- افزودن اسکریپت آپلود خودکار به MediaWiki (با `pywikibot` یا `requests` به API)  
- دانلود خودکار تصاویر و آپلود به ویکی و اصلاح `[[File:...]]`  
- expand کردن `colspan/rowspan` به ماتریس کامل  
- تولید نسخهٔ آفلاین HTML (تمام منابع محلی)  

بگو کدوم را می‌خواهی من اضافه کنم تا برایت آماده کنم.

---

### 🇮🇷 پایان / 🇬🇧 End
اگر می‌خواهی همین README را به صورت فایل `README.md` در ریشهٔ ریپوزیتوری بسازم، بگو تا فایل را تولید و لینک دانلود را فراهم کنم.
