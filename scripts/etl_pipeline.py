import pandas as pd
import mysql.connector
from datetime import datetime


# ------------------------------------------------
# 1. DATA CONFIGURATION
# ------------------------------------------------

db_config = {
    "host" : "localhost",
    "user" : "root",
    "password" : "[YOUR PASSWORD]",
    "database" : "banking_dw_db"
}


def run_etl_batch(csv_path):
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary = True) #returns the query result in dictionary

    #start audit log entry
    cursor.execute(
        "Insert into etl_job_logs (batch_file_name, job_status) VALUES (%s, 'RUNNING')", (csv_path, )
    )

    job_id = cursor.lastrowid
    conn.commit()
    try:
        # ----------------------------------------------------------------------------------------------------
        # STEP A: EXTRACT
        # ----------------------------------------------------------------------------------------------------

        df_raw = pd.read_csv(csv_path)
        rows_extracted = len(df_raw)

        # ----------------------------------------------------------------------------------------------------
        # STEP B: TRANSFORM & DATA QUALITY VALIDATION
        # ----------------------------------------------------------------------------------------------------
        
        # drop exact duplicate transaction IDs within the batch
        df_clean = df_raw.drop_duplicates(subset = ["txn_id"]).copy()

        # reject invalid records (missing required ids or negative/zero amounts)
        df_clean = df_clean.dropna(subset = ["txn_id", "customer_id", "account_id", "amount"])
        df_clean = df_clean[df_clean["amount"] > 0]

        #fill missing merchant categories with 'uncategorized'
        df_clean["merchant_category"] = df_clean["merchant_category"].fillna("Uncategorized")
        
        # create new columns - business flags & warehouse keys
        df_clean["is_high_value_flag"] = df_clean["amount"] >= 50000
        df_clean["txn_date_dt"] = pd.to_datetime(df_clean["txn_date"])
        df_clean["date_key"] = df_clean["txn_date_dt"].dt.strftime("%Y%m%d").astype(int)

        rows_rejected = rows_extracted - len(df_clean)
        rows_loaded = 0

       # ----------------------------------------------------------------------------------------------------
        # STEP C: LOAD DIMENSIONS & FACTS (Incremental , SCD type 2)
        # ----------------------------------------------------------------------------------------------------

        for _, row in df_clean.iterrows(): #iterates each row
            txn_date_str = row["txn_date_dt"].strftime("%Y-%m-%d")

            # ------- 1. UPSERT dim_date -------
            
            cursor.execute("""
                INSERT IGNORE INTO dim_date
                (date_key, full_date, day_of_week, month_num, month_name, quarter_num, year_num, is_weekend)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                int(row["date_key"]),
                txn_date_str,
                row["txn_date_dt"].strftime("%A"),
                int(row["txn_date_dt"].month),
                row["txn_date_dt"].strftime("%B"),
                int((row["txn_date_dt"].month - 1) // 3 + 1),
                int(row["txn_date_dt"].year),
                bool(row["txn_date_dt"].weekday() >= 5)
                )
            )

            
            # ------- 2. scd type 2 - historization logic for dim_customers -------
            
            cursor.execute("""
                select customer_sk, city, kyc_tier from dim_customers
                where customer_id = %s and is_current = TRUE
                """, (row["customer_id"],))

            # fetch the data from dim_customers and store in existing_cust
            existing_cust = cursor.fetchone() 

            # if existing cust is blank then look at the df clean and store those values in dim customers
            if existing_cust is None:
                # brand new customer -> insert initial active record
                cursor.execute("""
                    insert into dim_customers (customer_id, full_name, city, kyc_tier, effective_start_date, is_current)
                    values (%s, %s, %s, %s, %s, TRUE)
                    """, (row["customer_id"], row["full_name"], row["city"], row["kyc_tier"], txn_date_str)
                )

                customer_sk = cursor.lastrowid

            # if existing_cust has a customer, then check if city or kyc are different, 
            # if yes update the effective_end_date in dim_cust to txn_date_str from df_clean and change is_current to false to expire this customer
            elif existing_cust["city"] != row["city"] or existing_cust["kyc_tier"] != row["kyc_tier"]:
                #attribute changed, expire old record and insert new active version
                cursor.execute("""
                    update dim_customers
                    set effective_end_date = %s, is_current = FALSE
                    where customer_sk = %s
                    """, (txn_date_str, existing_cust["customer_sk"]))
                
               # add with new city and new kyc 
                cursor.execute("""
                    insert into dim_customers (customer_id, full_name, city, kyc_tier, effective_start_date, is_current)
                    values (%s, %s, %s, %s, %s, TRUE)
                    """,  (row["customer_id"], row["full_name"], row["city"], row["kyc_tier"], txn_date_str))

                customer_sk = cursor.lastrowid

            else:
                # no change -> reuse exsisting active surrogate key
                customer_sk = existing_cust["customer_sk"]



            # ------- 3. scd type 1 - overwriting logic for dim_accounts -------
            
            cursor.execute("""
                insert ignore into dim_accounts (account_id, customer_id, account_type, opened_date)
                values (%s, %s, %s, %s)
                """, (row["account_id"], row["customer_id"], row["account_type"], txn_date_str))

            cursor.execute("select account_sk from dim_accounts where account_id = %s", (row["account_id"],))
            account_sk = cursor.fetchone()["account_sk"] 


            # ------- 4. incremental load into fact_transactions -------

            cursor.execute("""
                insert ignore into fact_transactions (
                    txn_id, date_key, customer_sk, account_sk, txn_type, 
                    channel, merchant_category, amount, is_high_value_flag
                ) values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                row["txn_id"], 
                int(row["date_key"]), 
                customer_sk, 
                account_sk,
                row["txn_type"], 
                row["channel"], 
                row["merchant_category"],
                float(row["amount"]), 
                bool(row["is_high_value_flag"])
                )
            )

            rows_loaded += cursor.rowcount

        # UPDATE audit log success
        cursor.execute("""
            update etl_job_logs
            set rows_extracted = %s, rows_rejected = %s, rows_loaded = %s,
            job_status = 'SUCCESS', completed_at = CURRENT_TIMESTAMP
            where job_id = %s
            """, (rows_extracted, rows_rejected, rows_loaded, job_id))

        conn.commit()

        print(f"[{csv_path}] SUCCESS -> Extracted: {rows_extracted} | Rejected: {rows_rejected} | Loaded: {rows_loaded}")

    except Exception as e:
        conn.rollback()
        cursor.execute("""
            update etl_job_logs
            set job_status = 'FAILED', error_message = %s, completed_at = CURRENT_TIMESTAMP
            where job_id = %s
            """, (str(e), job_id))

        conn.commit()

        print(f"[{csv_path}] FAILED -> Error: {e}")

    finally:
        cursor.close()
        conn.close()

# execute pipeline for day one and day two batches

if __name__ == "__main__":
    run_etl_batch("C:/pj/banking etl pipeline and dim warehouse project/raw_data/day1_batch.csv")
    run_etl_batch("C:/pj/banking etl pipeline and dim warehouse project/raw_data/day2_batch.csv")
