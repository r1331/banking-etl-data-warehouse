# Banking Transaction ETL Pipeline & Star Schema Data Warehouse

## Project Overview
An end-to-end **Data Engineering ETL pipeline and Kimball Star Schema Data Warehouse** built with **Python (Pandas + MySQL Connector)** and **MySQL**. 

The pipeline ingests raw daily banking transaction batches, enforces data quality validation rules, tracks customer attribute history using **Slowly Changing Dimensions (SCD Type 2)**, performs **idempotent incremental loads**, and logs batch execution metrics to an automated audit table.

---

## Tech Stack & Data Engineering Concepts
* **Programming & ETL:** Python 3 (`pandas`, `mysql-connector-python`), Jupyter Notebook
* **Data Warehouse:** MySQL 8.0+ (Kimball Star Schema Modeling)
* **Core DE Patterns:** Surrogate Keys vs. Natural Keys, SCD Type 2 (`effective_start_date`, `effective_end_date`, `is_current`), SCD Type 1 (`INSERT IGNORE`), Idempotent Incremental Fact Loading, and ETL Job Audit Logging (`etl_job_logs`)

---

## Star Schema Architecture
![Banking Star Schema ERD](assets/erd_star_schema.png)

* **`fact_transactions` (Fact Table):** Stores atomic financial ledger events (`Credit`/`Debit`), payment channels (`UPI`, `NEFT`, `IMPS`, `Card`, `ATM`), amounts, and compliance flags (`is_high_value_flag`), linked via warehouse surrogate keys.
* **`dim_customers` (SCD Type 2 Dimension):** Tracks customer city and KYC tier changes over time without overwriting historical records, ensuring point-in-time reporting accuracy.
* **`dim_accounts` (SCD Type 1 Dimension):** Maintains current bank account metadata (`Savings`, `Current`, `Salary`).
* **`dim_date` (Date Dimension):** Pre-structured calendar dimension (`YYYYMMDD` integer keys) enabling fast time-series slicing.
* **`etl_job_logs` (Operational Metadata):** Records `rows_extracted`, `rows_rejected`, `rows_loaded`, execution status (`SUCCESS`/`FAILED`), and error tracebacks for every batch run.

---

## Repository Structure
```text
banking-etl-data-warehouse/
├── assets/
│   ├── erd_star_schema.png
│   └── etl_audit_and_scd2_proof.png
├── raw_data/
│   ├── day1_batch.csv
│   └── day2_batch.csv
├── scripts/
│   ├── generate_raw_data.py
│   └── etl_pipeline.py
├── sql/
│   ├── 01_warehouse_ddl.sql
│   └── 02_warehouse_analytics.sql
└── README.md
```

---

## How to Reproduce Locally
1. Run `sql/01_warehouse_ddl.sql` in **MySQL Workbench** to create `banking_dw_db` and the Star Schema tables.
2. Install dependencies: `pip install pandas mysql-connector-python`.
3. Run `python scripts/generate_raw_data.py` to generate the Day 1 and Day 2 raw CSV batches.
4. Update your MySQL credentials in `scripts/etl_pipeline.py` and run `python scripts/etl_pipeline.py` to execute both incremental batches.
5. Run `sql/02_warehouse_analytics.sql` in MySQL Workbench to inspect cash flows, SCD Type 2 historical attribution, and high-value compliance flags.
