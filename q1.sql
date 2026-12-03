-- A-Q1: top realized-revenue property in each city (group by property_id, NOT name: Footnote 4)
WITH property_revenue AS (
    SELECT p.property_city,
           p.property_id,
           p.property_name,
           SUM(b.total_amount) AS revenue
    FROM bookings b
    JOIN properties p ON p.property_id = b.property_id
    WHERE b.booking_status = 'Completed'          -- Footnote 8: realized revenue only
    GROUP BY p.property_city, p.property_id, p.property_name
),
ranked AS (
    SELECT *,
           RANK() OVER (PARTITION BY property_city ORDER BY revenue DESC) AS rnk
    FROM property_revenue
)
SELECT property_city, property_id, property_name, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE rnk = 1
ORDER BY property_city;
