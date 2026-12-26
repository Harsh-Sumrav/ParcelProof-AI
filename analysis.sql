-- Run against audit.sqlite, a reproducible 3,000-row experiment export.
SELECT method, count(*) AS n, sum(exact) AS exact_count,
       round(100.0 * avg(exact), 1) AS exact_pct,
       sum(extra) AS packets_with_ineligible_citations
FROM predictions
GROUP BY method ORDER BY exact_pct DESC;

-- Which scenarios require correction history even after applying a cutoff?
SELECT a.scenario, count(*) AS fixed
FROM predictions AS a
JOIN predictions AS b ON a.packet = b.packet
WHERE a.method = 'Graph + cutoff' AND b.method = 'Graph + time'
  AND a.exact = 0 AND b.exact = 1
GROUP BY a.scenario ORDER BY fixed DESC, a.scenario;

-- Inspect individual counterexamples. State codes follow review.STATES.
SELECT packet, family, scenario, expected, predicted, gold_ids, cited_ids
FROM predictions WHERE method = 'Dense top 2' AND exact = 0
ORDER BY packet LIMIT 15;
