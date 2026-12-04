"""DAG Airflow untuk ringkasan penjualan harian."""

from pathlib import Path
import pendulum
from airflow.decorators import dag, task
from src.sales_transform import load_sales, summarize_sales, total_revenue

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "sales.csv"


@dag(
    dag_id="sales_daily_summary",
    description="Ringkasan transaksi dan omzet harian dari data/sales.csv (v3)",
    schedule="@daily",
    start_date=pendulum.datetime(2026, 10, 1, tz="Asia/Jakarta"),
    catchup=False,
    tags=["sales", "cicd"],
)
def sales_daily_summary():
    @task
    def extract_sales():
        return load_sales(DATA_PATH)

    @task
    def transform_sales(rows):
        return {
            "summary": summarize_sales(rows),
            "total_revenue": total_revenue(rows),
        }

    @task
    def validate_summary(result):
        if not result["summary"]:
            raise ValueError("Dataset kosong")
        print(result)

    validate_summary(transform_sales(extract_sales()))


sales_daily_summary()
