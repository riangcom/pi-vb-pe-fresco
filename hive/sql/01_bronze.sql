-- =====================================================================
-- 01 - BRONZE: tabelas externas sobre os arquivos JSON Lines no HDFS.
-- O dado fica como foi coletado (schema-on-read). Idempotente.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS pefresco COMMENT 'PI V-B - inteligência de mercado Pé Fresco';
USE pefresco;

CREATE EXTERNAL TABLE IF NOT EXISTS bronze_bsky_posts (
  uri STRING, autor_hash STRING, texto STRING, criado_em STRING,
  idiomas ARRAY<STRING>, hashtags ARRAY<STRING>,
  curtidas INT, reposts INT, respostas INT, citacoes INT,
  termo_busca STRING, coletado_em STRING, origem STRING)
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/datalake/bronze/bluesky/posts';

CREATE EXTERNAL TABLE IF NOT EXISTS bronze_ig_posts (
  id STRING, legenda STRING, media_type STRING, media_product_type STRING,
  `timestamp` STRING, like_count INT, comments_count INT, permalink STRING,
  reach INT, saved INT, views INT, shares INT, total_interactions INT,
  coletado_em STRING, origem STRING)
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/datalake/bronze/instagram/posts';

CREATE EXTERNAL TABLE IF NOT EXISTS bronze_ig_comentarios (
  id STRING, post_id STRING, texto STRING, criado_em STRING, curtidas INT,
  coletado_em STRING, origem STRING)
PARTITIONED BY (dt STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.JsonSerDe'
STORED AS TEXTFILE
LOCATION '/datalake/bronze/instagram/comentarios';

-- Dicionário de termos (marcas, categorias, datas sazonais e sinais de intenção de compra)
CREATE EXTERNAL TABLE IF NOT EXISTS ref_termos (
  tipo STRING, termo STRING, padrao STRING, buscar_bluesky STRING)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
WITH SERDEPROPERTIES ('separatorChar' = ',', 'quoteChar' = '"', 'escapeChar' = '~')
STORED AS TEXTFILE
LOCATION '/datalake/ref/termos'
TBLPROPERTIES ('skip.header.line.count' = '1');

MSCK REPAIR TABLE bronze_bsky_posts;
MSCK REPAIR TABLE bronze_ig_posts;
MSCK REPAIR TABLE bronze_ig_comentarios;
