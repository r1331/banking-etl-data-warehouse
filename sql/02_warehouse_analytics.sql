use banking_dw_db;

-- 1. net cash flow and channel breakdown
select
	channel,
    sum(case when txn_type = 'Credit' then amount else 0 end) as total_credits,
    sum(case when txn_type = 'Debit' then amount else 0 end) as total_debits,
    sum(case when txn_type = 'Credit' then amount else -amount end) as net_cash_flow,
    count(*) as transaction_count
from fact_transactions
group by channel
order by transaction_count DESC;

-- 2. point-in-time city spend analysis
-- aarav mehta day 1 spend stays attributed to mumbai, while day 2 spend goes to hyderabad!

select
	c.city as customer_city,
    c.kyc_tier as customer_kyc_tier,
    count(f.txn_sk) as total_txns,
    sum(f.amount) as total_volume
from fact_transactions f
join dim_customers c on f.customer_sk = c.customer_sk
group by c.city, c.kyc_tier
order by total_volume DESC;

-- 3. high value transaction compliance audit (>= 50,000 flag)

select 
	f.txn_id,
    d.full_date,
    c.full_name,
    c.kyc_tier,
    a.account_type,
    f.txn_type,
    f.channel,
    f.amount
from fact_transactions f
join dim_customers c on f.customer_sk = c.customer_sk
join dim_accounts a on f.account_sk = a.account_sk
join dim_date d on f.date_key = d.date_key
where f.is_high_value_flag = TRUE
order by f.amount DESC;
