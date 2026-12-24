WITH ordered AS (
 SELECT split,member,actual,flag,
 ROW_NUMBER() OVER (PARTITION BY split ORDER BY "Calibrated" DESC,member) AS pos
 FROM cases
)
SELECT split, SUM(CASE WHEN pos<=capacity THEN actual ELSE 0 END) AS hits,
SUM(CASE WHEN pos>capacity AND flag=1 THEN actual ELSE 0 END) AS overflow_hits
FROM ordered CROSS JOIN settings GROUP BY split ORDER BY split
