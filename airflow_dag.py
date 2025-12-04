"""Airflow DAG for the Kaspi scraping pipeline.

DAG: kaspi_pipeline
Tasks: scrape -> clean -> load
"""
import os
import sys
from datetime import datetime, timedelta

# ensure src can be imported when Airflow loads this file
THIS_DIR = os.path.dirname(__file__)
SRC_DIR = os.path.join(THIS_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from airflow import DAG
from airflow.operators.python import PythonOperator

import logging

logging.basicConfig(level=logging.INFO)

# Import the callables from our package
try:
    from scraper import scrape as run_scrape
    from cleaner import clean as run_clean
    from loader import load as run_load
except Exception as e:
    # If imports fail when Airflow parses, log and let Airflow handle scheduling errors.
    logging.getLogger("kaspi_dag").warning("Could not import modules: %s", e)

default_args = {
    "owner": "kaspi_user",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="kaspi_pipeline",
    default_args=default_args,
    description="Scrape Kaspi.kz, clean data, and load into SQLite",
    schedule_interval="@daily",
    start_date=datetime(2025, 1, 1),
    catchup=False,
) as dag:

    def task_scrape(**kwargs):
        # run_scrape expects min_items parameter; choose 100
        run_scrape(min_items=100, headless=True)

    def task_clean(**kwargs):
        run_clean()

    def task_load(**kwargs):
        run_load()

    t1 = PythonOperator(task_id="scrape", python_callable=task_scrape)
    t2 = PythonOperator(task_id="clean", python_callable=task_clean)
    t3 = PythonOperator(task_id="load", python_callable=task_load)

    t1 >> t2 >> t3
