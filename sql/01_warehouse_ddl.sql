drop database if exists banking_dw_db;
create database banking_dw_db;
use banking_dw_db;

-- 1. dimension: customers (scd type 2 for history tracking)
create table dim_customers (
	customer_sk int auto_increment primary key, -- warehouse surrogate key
    customer_id varchar(20) not null,
    full_name varchar(100) not null,
    city varchar(50) not null,
    kyc_tier enum('Basic', 'Standard', 'Premium') not null,
    effective_start_date date not null,
    effective_end_date date default '9999-12-31',
    is_current boolean default true,
    index idx_cust_natural_current (customer_id, is_current)
);

-- 2. dimension: bank accounts (scd type 1 - overwrite in place)
create table dim_accounts (
	account_sk int auto_increment primary key,
    account_id varchar(20) unique not null,
    customer_id varchar(20) not null,
    account_type enum('Savings', 'Current', 'Salary') not null,
    account_status enum('Active', 'Frozen', 'Closed') default 'Active',
    opened_date date not null
);

-- 3. dimension: date (standard data warehouse calendar table)
create table dim_date (
	date_key int primary key,
    full_date date not null,
    day_of_week varchar(15) not null,
    month_num int not null,
    month_name varchar(15) not null,
    quarter_num int not null,
    year_num int not null,
    is_weekend boolean not null
);

-- 4. fact table: financial transactions
create table fact_transactions (
	txn_sk bigint auto_increment primary key,
    txn_id varchar(30) unique not null,
    date_key int not null,
    customer_sk int not null,
    account_sk int not null,
    txn_type enum ('Credit', 'Debit') not null,
    channel enum ('UPI', 'NEFT', 'IMPS', 'Card', 'ATM') not null,
    merchant_category varchar(50) not null,
    amount decimal(12, 2) not null check (amount > 0),
    is_high_value_flag boolean default false,
    loaded_at timestamp default current_timestamp,
    foreign key (date_key) references dim_date (date_key),
    foreign key (customer_sk) references dim_customers (customer_sk),
    foreign key (account_sk) references dim_accounts (account_sk)
);

-- 5. data engineering pipeline audit log
create table etl_job_logs (
	job_id int auto_increment primary key,
    batch_file_name varchar(100) not null,
    rows_extracted int default 0,
    rows_rejected int default 0,
    rows_loaded int default 0,
    job_status enum('RUNNING', 'SUCCESS', 'FAILED') not null,
    error_message text,
    started_at timestamp default current_timestamp,
    completed_at timestamp null
);
