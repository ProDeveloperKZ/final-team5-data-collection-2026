import logging
from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.standard.operators.python import PythonOperator
from src import scraper
from src import cleaner
from src import loader

logger = logging.getLogger(__name__)

def scraping():
    logger.info("Step 1: Scraping of data from source")
    scraper.run_scraper()

def cleaning():
    logger.info("Step 2: Cleaning of collected data")
    cleaner.run_cleaner()

def loading():
    logger.info("Step 3: Loading data to Data base")
    loader.run_loader()

default_args = {
    "owner": "kaba",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
    "retry_exponential_backoff": False,
    "execution_timeout": timedelta(minutes=15),
    "email_on_retry": False,
}

with DAG(
    dag_id="pipeline",
    default_args = default_args,
    start_date=datetime(2026,12,13),
    schedule="@daily",
    catchup=False,
    tags=["study"],
) as dag:
    t1 = PythonOperator(task_id="scraping", python_callable=scraping)
    t2 = PythonOperator(task_id="cleaning", python_callable=cleaning)
    t3 = PythonOperator(task_id="load", python_callable=loading)

    t1 >> t2 >> t3
    
    