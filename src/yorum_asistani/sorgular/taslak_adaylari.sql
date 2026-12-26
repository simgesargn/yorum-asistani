-- Cevap taslağı hazırlanacak yorumlar: izleyiciden gelen üst düzey soru, övgü ve eleştiriler.
-- Kanal sahibinin zaten cevapladığı ya da daha önce taslağı çıkarılmış yorumlar atlanır.
SELECT y.yorum_id, y.kategori, y.metin
FROM yorumlar AS y
WHERE y.sahip_mi = 0
  AND y.ust_yorum_id IS NULL
  AND y.kategori IN ('soru', 'ovgu', 'elestiri')
  AND NOT EXISTS (SELECT 1 FROM taslaklar AS t WHERE t.yorum_id = y.yorum_id)
  AND NOT EXISTS (
      SELECT 1 FROM yorumlar AS c WHERE c.ust_yorum_id = y.yorum_id AND c.sahip_mi = 1
  )
ORDER BY CASE y.kategori WHEN 'soru' THEN 0 WHEN 'elestiri' THEN 1 ELSE 2 END,
         y.begeni DESC, y.yorum_id;
