SELECT split,market,count(*) members,sum(actual) events,sum(flag) flagged,
sum(actual*flag) true_positive,sum((1-actual)*flag) false_positive,
sum(actual*(1-flag)) missed,sum(future_cost) paid_usd
FROM cases GROUP BY split,market ORDER BY split,market
