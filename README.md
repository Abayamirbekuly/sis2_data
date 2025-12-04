# Kaspi.kz Smartphones Scraper Pipeline

This project scrapes smartphone product data from Kaspi.kz, cleans it, and stores results in a SQLite database. It also provides an Airflow DAG to automate the pipeline: scrape → clean → load.

Website: https://kaspi.kz/shop/c/smartphones%20and%20gadgets/?source=kaspikz

Contents
- `project/` - project root
  - `README.md` - this file
  - `requirements.txt` - Python dependencies
  - `airflow_dag.py` - Airflow DAG definition
  - `src/` - Python modules
    - `scraper.py` - Selenium infinite-scroll scraper
    - `cleaner.py` - pandas cleaning script
    - `loader.py` - SQLite loader
  - `data/` - runtime data (contains `output.db` after loader runs)

Overview
- Scraper: uses Selenium + webdriver-manager to open Kaspi, perform scrolling and/or visit product pages to collect: name, price, rating, reviews_count, link. Saves raw JSON to `data/raw_products.json`.
- Cleaner: loads raw JSON, normalizes text, removes duplicates, converts prices to integers, handles missing values, writes cleaned CSV `data/clean_products.csv`.
- Loader: reads cleaned CSV and writes rows into SQLite database `data/output.db` with table `products(id, name, price, rating, reviews_count, link)`.
- Airflow: DAG `kaspi_pipeline` with tasks `scrape -> clean -> load` scheduled once every 24 hours.

Quick prerequisites
- Python 3.8+ installed
- On Windows, use PowerShell for the commands below
- Chrome browser installed (for ChromeDriver)

Install dependencies
```powershell
python -m pip install -r requirements.txt
```

Run scraper manually
```powershell
python -m src.scraper --min 100
```
This writes raw results to `project/data/raw_products.json`.

Run cleaner manually
```powershell
python -m src.cleaner
```
This reads `raw_products.json` and writes `project/data/clean_products.csv`.

Run loader manually
```powershell
python -m src.loader
```
This creates (or updates) `project/data/output.db` and inserts the cleaned rows into the `products` table.

Inspect `output.db`
- Using `sqlite3` CLI (Windows PowerShell):
```powershell
python -c "import sqlite3; c=sqlite3.connect('project/data/output.db'); cur=c.cursor(); print(list(cur.execute('SELECT id,name,price, rating, reviews_count, link FROM products LIMIT 5'))); c.close()"
```
- Or use DB Browser for SQLite to open `project/data/output.db`.

Run the Airflow DAG (basic local setup)
1. Initialize a local Airflow (example, use a temporary AIRFLOW_HOME):
```powershell
$env:AIRFLOW_HOME = "${PWD}\project\airflow_home"
python -m pip install apache-airflow --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-2.7.1/constraints-3.8.txt"
airflow db init
```
2. Copy `project/airflow_dag.py` to `$env:AIRFLOW_HOME\dags` or set `dags_folder` accordingly.
3. Start the scheduler and webserver in separate terminals:
```powershell
airflow scheduler
airflow webserver --port 8080
```
4. Open `http://localhost:8080` to view the DAG `kaspi_pipeline` and trigger it manually.

Expected output example (one row):
```
{
  "name": "Apple iPhone 13 128GB",
  "price": 299990,
  "rating": 4.8,
  "reviews_count": 1234,
  "link": "https://kaspi.kz/shop/p/...?"
}
```

Notes & caveats
- The Kaspi site is dynamic and may change layout; the scraper tries multiple fallbacks to extract product details but may need selector tweaks in the future.
- The scraper navigates to individual product pages for reliable extraction. This is slower but more stable.
- Airflow setup on Windows can be involved; the README above gives minimal guidance. For classroom evaluation, running the scripts manually is acceptable.

If you want, I can now run a quick smoke-check of the project files or help guide you through running the pipeline locally.
