-- A-Q2: customers whose AVERAGE gap between consecutive Completed bookings is under 30 days
WITH gaps AS (
    SELECT customer_id,
           julianday(checkin_date)
             - julianday(LAG(checkin_date) OVER (PARTITION BY customer_id ORDER BY checkin_date, booking_id))
             AS gap_days
    FROM bookings
    WHERE booking_status = 'Completed'
),
avg_gap AS (
    SELECT customer_id, AVG(gap_days) AS avg_gap_days
    FROM gaps
    WHERE gap_days IS NOT NULL                    -- customers with a single booking have no gap
    GROUP BY customer_id
)
SELECT COUNT(*) AS customers_with_avg_gap_under_30
FROM avg_gap
WHERE avg_gap_days < 30;
