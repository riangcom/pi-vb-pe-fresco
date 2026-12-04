-- =====================================================================
-- 02 - SILVER: dados limpos, sem duplicatas, com fuso de Brasília, em Parquet.
-- Os termos (marcas/categorias/datas) são identificados com expressões regulares.
-- =====================================================================
USE pefresco;

-- Posts do Bluesky: dedup por URI (fica a coleta mais recente, com métricas atualizadas)
DROP TABLE IF EXISTS silver_bsky_posts;
CREATE TABLE silver_bsky_posts STORED AS PARQUET AS
SELECT uri, autor_hash, texto, lower(texto) AS texto_min, ts,
       to_date(ts) AS data_post, hour(ts) AS hora,
       dayofweek(ts) AS dia_semana_num,
       hashtags, curtidas, reposts, respostas, citacoes,
       curtidas + reposts + respostas + citacoes AS engajamento,
       -- anúncio/afiliado: separa propaganda da conversa espontânea do público
       CASE WHEN lower(texto) RLIKE 'publi|achadinho|cupom|desconto|oferta|promo[cç]|shopee|amazon|mercado ?livre|magalu|aliexpress|link na bio|compre aqui|r\\$ ?[0-9]'
            THEN 1 ELSE 0 END AS eh_anuncio,
       origem
FROM (
  SELECT b.*, from_utc_timestamp(cast(regexp_replace(substr(criado_em, 1, 19), 'T', ' ') AS TIMESTAMP),
                                 'America/Sao_Paulo') AS ts,
         row_number() OVER (PARTITION BY uri ORDER BY coletado_em DESC) AS rn
  FROM bronze_bsky_posts b
  WHERE uri IS NOT NULL AND length(trim(texto)) > 0 AND criado_em >= '2023-01-01'
    AND array_contains(idiomas, 'pt')
) t
WHERE rn = 1 AND ts <= current_timestamp();

-- Menções: cada post x cada termo (marca, categoria, sazonal) que aparece no texto
DROP TABLE IF EXISTS silver_bsky_mencoes;
CREATE TABLE silver_bsky_mencoes STORED AS PARQUET AS
SELECT p.uri, p.autor_hash, p.data_post, p.hora, p.engajamento, p.eh_anuncio, p.origem, r.tipo, r.termo
FROM silver_bsky_posts p
CROSS JOIN ref_termos r
WHERE r.tipo IN ('marca', 'categoria', 'sazonal') AND p.texto_min RLIKE r.padrao;

-- Posts do Instagram da loja
DROP TABLE IF EXISTS silver_ig_posts;
CREATE TABLE silver_ig_posts STORED AS PARQUET AS
SELECT id, legenda, lower(legenda) AS legenda_min, media_type AS tipo_midia, ts,
       to_date(ts) AS data_post, hour(ts) AS hora, dayofweek(ts) AS dia_semana_num,
       coalesce(like_count, 0) AS curtidas, coalesce(comments_count, 0) AS comentarios,
       reach AS alcance, saved AS salvamentos, shares AS compartilhamentos,
       coalesce(like_count, 0) + coalesce(comments_count, 0) + coalesce(saved, 0) + coalesce(shares, 0) AS engajamento,
       -- sorteios geram comentários em massa ("marque amigos") e distorcem as médias
       CASE WHEN lower(legenda) RLIKE 'sorteio|sortear|giveaway' THEN 1 ELSE 0 END AS eh_sorteio,
       origem
FROM (
  SELECT b.*, from_utc_timestamp(cast(regexp_replace(substr(`timestamp`, 1, 19), 'T', ' ') AS TIMESTAMP),
                                 'America/Sao_Paulo') AS ts,
         row_number() OVER (PARTITION BY id ORDER BY coletado_em DESC) AS rn
  FROM bronze_ig_posts b WHERE id IS NOT NULL
) t WHERE rn = 1;

DROP TABLE IF EXISTS silver_ig_posts_termos;
CREATE TABLE silver_ig_posts_termos STORED AS PARQUET AS
SELECT p.id, p.data_post, p.engajamento, p.curtidas, p.comentarios, p.alcance, p.eh_sorteio, p.origem, r.tipo, r.termo
FROM silver_ig_posts p CROSS JOIN ref_termos r
WHERE r.tipo IN ('marca', 'categoria', 'sazonal') AND p.legenda_min RLIKE r.padrao;

-- Comentários do Instagram (sem nome de quem comentou) e sinais de intenção de compra
DROP TABLE IF EXISTS silver_ig_comentarios;
CREATE TABLE silver_ig_comentarios STORED AS PARQUET AS
SELECT c.id, c.post_id, c.texto, lower(c.texto) AS texto_min,
       from_utc_timestamp(cast(regexp_replace(substr(c.criado_em, 1, 19), 'T', ' ') AS TIMESTAMP),
                          'America/Sao_Paulo') AS ts, coalesce(c.curtidas, 0) AS curtidas, c.origem
FROM (SELECT b.*, row_number() OVER (PARTITION BY id ORDER BY coletado_em DESC) AS rn
      FROM bronze_ig_comentarios b WHERE id IS NOT NULL) c
WHERE c.rn = 1;
