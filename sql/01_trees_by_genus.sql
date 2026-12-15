SELECT
  t.genus,
  n.english,
  COUNT(*) AS n_trees,
  ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct
FROM bunter.bee_trees AS t
LEFT JOIN bunter.bee_tree_names AS n
  ON t.genus = n.genus
GROUP BY t.genus, n.english
ORDER BY n_trees DESC;