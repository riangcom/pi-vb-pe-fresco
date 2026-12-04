-- =====================================================================
-- 03 - GOLD: consultas analíticas (HiveQL) que alimentam o dashboard.
-- Cada consulta responde a uma pergunta de negócio da Pé Fresco.
-- =====================================================================
USE pefresco;

-- ---------------------------------------------------------------------
-- C1. Quais marcas da loja o público mais comenta nas redes? (participação de mercado em conversa)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c1_marcas_mercado;
CREATE TABLE gold_c1_marcas_mercado STORED AS PARQUET AS
SELECT origem, termo AS marca,
       count(DISTINCT uri)        AS mencoes,
       count(DISTINCT autor_hash) AS autores,
       count(DISTINCT CASE WHEN eh_anuncio = 0 THEN uri END) AS mencoes_espontaneas,
       count(DISTINCT CASE WHEN eh_anuncio = 1 THEN uri END) AS mencoes_anuncios,
       sum(engajamento)           AS engajamento_total,
       round(avg(engajamento), 2) AS engajamento_medio,
       round(100 * count(DISTINCT uri) / sum(count(DISTINCT uri)) OVER (PARTITION BY origem), 1) AS participacao_pct
FROM silver_bsky_mencoes
WHERE tipo = 'marca'
GROUP BY origem, termo;

-- ---------------------------------------------------------------------
-- C2. Quais tipos de calçado estão em alta? Menções por semana e variação sobre a semana anterior
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c2_categorias_semana;
CREATE TABLE gold_c2_categorias_semana STORED AS PARQUET AS
SELECT origem, categoria, semana, mencoes,
       lag(mencoes) OVER (PARTITION BY origem, categoria ORDER BY semana) AS mencoes_semana_anterior,
       round(100 * (mencoes - lag(mencoes) OVER (PARTITION BY origem, categoria ORDER BY semana))
             / lag(mencoes) OVER (PARTITION BY origem, categoria ORDER BY semana), 1) AS variacao_pct
FROM (
  SELECT origem, termo AS categoria,
         date_sub(data_post, pmod(datediff(data_post, '1900-01-01'), 7)) AS semana,
         count(DISTINCT uri) AS mencoes
  FROM silver_bsky_mencoes
  WHERE tipo = 'categoria'
  GROUP BY origem, termo, date_sub(data_post, pmod(datediff(data_post, '1900-01-01'), 7))
) s;

-- ---------------------------------------------------------------------
-- C3. Quais datas comemorativas puxam conversa sobre calçados? (sazonalidade por semana)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c3_sazonalidade;
CREATE TABLE gold_c3_sazonalidade STORED AS PARQUET AS
SELECT origem, termo AS data_comemorativa,
       date_sub(data_post, pmod(datediff(data_post, '1900-01-01'), 7)) AS semana,
       count(DISTINCT uri) AS mencoes,
       count(DISTINCT CASE WHEN eh_anuncio = 0 THEN uri END) AS mencoes_espontaneas,
       round(avg(engajamento), 2) AS engajamento_medio
FROM silver_bsky_mencoes
WHERE tipo = 'sazonal'
GROUP BY origem, termo, date_sub(data_post, pmod(datediff(data_post, '1900-01-01'), 7));

-- ---------------------------------------------------------------------
-- C4. No Instagram da loja, posts de quais marcas/categorias engajam mais?
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c4_ig_desempenho_termos;
CREATE TABLE gold_c4_ig_desempenho_termos STORED AS PARQUET AS
SELECT origem, tipo, termo,
       count(DISTINCT id)          AS posts,
       round(avg(curtidas), 1)     AS curtidas_media,
       round(avg(comentarios), 1)  AS comentarios_media,
       round(avg(engajamento), 1)  AS engajamento_medio,
       round(avg(alcance), 0)      AS alcance_medio
FROM silver_ig_posts_termos
WHERE eh_sorteio = 0
GROUP BY origem, tipo, termo
HAVING count(DISTINCT id) >= 2;

-- ---------------------------------------------------------------------
-- C5. Qual o melhor dia e horário para a loja postar? (engajamento por dia da semana x faixa)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c5_ig_horarios;
CREATE TABLE gold_c5_ig_horarios STORED AS PARQUET AS
SELECT origem, dia_semana_num,
       CASE dia_semana_num WHEN 1 THEN 'Domingo' WHEN 2 THEN 'Segunda' WHEN 3 THEN 'Terça' WHEN 4 THEN 'Quarta'
            WHEN 5 THEN 'Quinta' WHEN 6 THEN 'Sexta' ELSE 'Sábado' END AS dia_semana,
       CASE WHEN hora < 12 THEN '1. Manhã (0h-12h)' WHEN hora < 18 THEN '2. Tarde (12h-18h)'
            ELSE '3. Noite (18h-24h)' END AS faixa,
       count(*) AS posts,
       round(avg(engajamento), 1) AS engajamento_medio,
       round(avg(alcance), 0) AS alcance_medio
FROM silver_ig_posts
WHERE eh_sorteio = 0
GROUP BY origem, dia_semana_num,
         CASE WHEN hora < 12 THEN '1. Manhã (0h-12h)' WHEN hora < 18 THEN '2. Tarde (12h-18h)'
              ELSE '3. Noite (18h-24h)' END;

-- ---------------------------------------------------------------------
-- C6. Oportunidades: marcas muito comentadas no mercado e pouco divulgadas pela loja
--      (participação no mercado x participação nos posts da loja)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c6_oportunidades;
CREATE TABLE gold_c6_oportunidades STORED AS PARQUET AS
SELECT m.marca,
       m.participacao_pct AS participacao_mercado_pct,
       coalesce(l.participacao_loja_pct, 0) AS participacao_loja_pct,
       round(m.participacao_pct - coalesce(l.participacao_loja_pct, 0), 1) AS diferenca_pp,
       CASE WHEN m.participacao_pct - coalesce(l.participacao_loja_pct, 0) >= 5 THEN 'Divulgar mais'
            WHEN m.participacao_pct - coalesce(l.participacao_loja_pct, 0) <= -5 THEN 'Já bem divulgada'
            ELSE 'Equilibrada' END AS recomendacao,
       l.origem AS origem_loja
FROM (SELECT * FROM gold_c1_marcas_mercado WHERE origem = 'real') m
LEFT JOIN (
  SELECT origem, termo AS marca,
         round(100 * count(DISTINCT id) / sum(count(DISTINCT id)) OVER (PARTITION BY origem), 1) AS participacao_loja_pct
  FROM silver_ig_posts_termos WHERE tipo = 'marca'
  GROUP BY origem, termo
) l ON lower(m.marca) = lower(l.marca);

-- ---------------------------------------------------------------------
-- C7. O que os clientes perguntam nos comentários? (intenção de compra)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c7_ig_intencao;
CREATE TABLE gold_c7_ig_intencao STORED AS PARQUET AS
SELECT c.origem, r.termo AS intencao,
       count(DISTINCT c.id) AS comentarios,
       round(100 * count(DISTINCT c.id) / max(t.total), 1) AS pct_dos_comentarios
FROM silver_ig_comentarios c
CROSS JOIN ref_termos r
JOIN (SELECT origem, count(*) AS total FROM silver_ig_comentarios GROUP BY origem) t ON t.origem = c.origem
WHERE r.tipo = 'intencao' AND c.texto_min RLIKE r.padrao
GROUP BY c.origem, r.termo;

-- ---------------------------------------------------------------------
-- C8. Hashtags mais usadas junto com calçados no Bluesky
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c8_hashtags;
CREATE TABLE gold_c8_hashtags STORED AS PARQUET AS
SELECT origem, hashtag, count(*) AS usos
FROM (SELECT DISTINCT x.uri, x.origem, x.hashtag
      FROM (SELECT p.uri, p.origem, h.hashtag
            FROM silver_bsky_posts p LATERAL VIEW explode(p.hashtags) h AS hashtag) x
      JOIN (SELECT DISTINCT uri FROM silver_bsky_mencoes) m ON m.uri = x.uri) y
GROUP BY origem, hashtag
HAVING count(*) >= 3;

-- ---------------------------------------------------------------------
-- C9. Resumo geral (indicadores do topo do dashboard)
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS gold_c9_resumo;
CREATE TABLE gold_c9_resumo STORED AS PARQUET AS
SELECT 'bluesky' AS fonte, origem, count(*) AS registros, count(DISTINCT autor_hash) AS autores,
       cast(min(data_post) AS STRING) AS primeira_data, cast(max(data_post) AS STRING) AS ultima_data
FROM silver_bsky_posts p WHERE uri IN (SELECT DISTINCT uri FROM silver_bsky_mencoes) GROUP BY origem
UNION ALL
SELECT 'instagram_posts', origem, count(*), 1, cast(min(data_post) AS STRING), cast(max(data_post) AS STRING)
FROM silver_ig_posts GROUP BY origem
UNION ALL
SELECT 'instagram_comentarios', origem, count(*), NULL, cast(to_date(min(ts)) AS STRING), cast(to_date(max(ts)) AS STRING)
FROM silver_ig_comentarios GROUP BY origem;
