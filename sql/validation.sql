SELECT split,COUNT(*) members,SUM(flag) selected,SUM(actual) events,
SUM(CASE WHEN outcome='FP' THEN 1 ELSE 0 END) fp,
SUM(CASE WHEN outcome='FN' THEN 1 ELSE 0 END) fn
FROM cases GROUP BY split ORDER BY split
