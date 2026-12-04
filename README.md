# PI V-B · Pé Fresco Calçados: inteligência de mercado com mídias sociais

Projeto Integrador V-B, curso de Big Data e Inteligência Artificial da PUC Goiás.
Aluno: **Rian Godinho Caixeta Oliveira Martins** · Organização parceira: **Pé Fresco Calçados (CL Distribuidora Ltda.)**, Aparecida de Goiânia-GO.

O projeto coleta dados públicos de mídias sociais com Python, guarda tudo no **Hadoop HDFS**, analisa com **Hive (HiveQL)** e mostra os resultados num **dashboard Streamlit**. O objetivo é responder a perguntas de negócio da loja: quais marcas e tipos de calçado o público comenta, quais datas puxam conversa e que tipo de post da loja engaja mais.

> Este repositório **não contém datasets brutos**. A pasta `dados/` fica fora do Git. Só vão para o repositório os indicadores agregados da camada Gold (`dashboard/dados/*.csv`), que o painel usa.

## Arquitetura

```
Bluesky (API pública)  ─┐
                        ├─ Python (coleta/) ─► dados/bronze/*.jsonl ─► HDFS /datalake/bronze
Instagram @pefresco ────┘                                                │
 (API oficial, token no .env)                                            ▼
                                       Hive: Bronze (JSON) ─► Silver (Parquet) ─► Gold (Parquet)
                                                                                     │
                                               scripts/pipeline.py exportar ─► dashboard/dados/*.csv
                                                                                     │
                                                                    Streamlit (dashboard/app.py)
```

| Camada | O que tem | Arquivo |
|---|---|---|
| Bronze | Posts e comentários como chegaram da API, particionados por data de coleta (`dt=`) | `hive/sql/01_bronze.sql` |
| Silver | Deduplicação, fuso de Brasília, só português, marcação de anúncios, termos identificados por regex | `hive/sql/02_silver.sql` |
| Gold | 9 consultas analíticas (C1 a C9) | `hive/sql/03_gold_consultas.sql` |

### Consultas analíticas (HiveQL)

| # | Pergunta | Recursos de HiveQL |
|---|---|---|
| C1 | Quais marcas da loja o público mais comenta (conversa espontânea × anúncio)? | `GROUP BY`, `COUNT(DISTINCT … CASE)`, janela `SUM() OVER ()` |
| C2 | Quais categorias crescem semana a semana? | `LAG() OVER (PARTITION BY … ORDER BY …)` |
| C3 | Quais datas comemorativas puxam conversa? | agregação por semana |
| C4 | Posts da loja de quais marcas e categorias engajam mais? | `JOIN`, `HAVING` |
| C5 | Melhor dia da semana e faixa de horário para postar | `dayofweek`, `CASE` |
| C6 | Marcas comentadas no mercado × divulgadas pela loja | subconsultas, `LEFT JOIN`, janela |
| C7 | O que os clientes perguntam nos comentários | `RLIKE`, percentual |
| C8 | Hashtags que aparecem junto com calçados | `LATERAL VIEW explode` |
| C9 | Resumo das fontes | `UNION ALL` |

## Como executar (Windows 10/11)

Pré-requisitos: **Docker Desktop** (com WSL2), **Python 3.11+** e **Git**.

```powershell
git clone https://github.com/<usuario>/pi-vb-pe-fresco.git
cd pi-vb-pe-fresco
python -m venv .venv ; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # depois edite o .env (token e sal)

# 1) Coleta
python coleta/coletar_bluesky.py --dias 120 --paginas 15
python coleta/coletar_instagram.py          # precisa do IG_ACCESS_TOKEN no .env
#   (opcional, só para testar sem token) python coleta/gerar_demo_instagram.py

# 2) Sobe HDFS + Hive, carrega no HDFS, roda Bronze/Silver/Gold e exporta
python scripts/pipeline.py tudo

# 3) Dashboard
streamlit run dashboard/app.py
```

Se o Hive não subir depois de reiniciar o computador ("HiveServer2 running as process"), rode `docker compose rm -sf hive` e depois `python scripts/pipeline.py subir`.

Comandos avulsos: `python scripts/pipeline.py subir | carregar | processar | exportar | consultar "SELECT …"`.
Interfaces: HDFS em http://localhost:9870 e HiveServer2 em http://localhost:10002.

Para publicar no **Streamlit Cloud**, aponte para `dashboard/app.py` (o painel lê só os CSVs agregados).

## Dados de demonstração

Para testar o pipeline sem token, `gerar_demo_instagram.py` cria posts e comentários **sintéticos**, gravados com `origem='demonstracao'`. Todas as tabelas carregam a coluna `origem`, e o painel avisa quando está mostrando dados de demonstração. Os dados de demonstração não entram nas conclusões do relatório.

## Ética e LGPD

- Só dados públicos (Bluesky) ou da própria loja, com autorização dela (Instagram @pefresco).
- O autor é pseudonimizado (SHA-256 com sal secreto, 16 caracteres). Nomes de quem comenta não são gravados.
- O painel mostra apenas números agregados, sem textos de posts nem nomes de usuários.
- Credenciais ficam no `.env`, que não vai para o Git.

## Limitações

- Instagram: coleta pela Graph API do Facebook (`graph.facebook.com/v21.0/{IG_USER_ID}`), com token de usuário do sistema do Gerenciador de Negócios (`instagram_basic`, `instagram_manage_insights`). A API só dá acesso aos dados da própria conta: os 300 posts mais recentes (dez/2024 a dez/2026), com alcance, salvamentos, compartilhamentos e comentários. A busca por hashtags exige revisão do app pela Meta e não coube no prazo. Por isso o "mercado" vem do Bluesky.
- O público do Bluesky é menor e diferente do da loja. Os números indicam tendência, não representam todos os clientes.
- A busca do Bluesky devolve resultados aproximados. Por isso a Silver confirma cada termo no texto com regex. Exemplo: a busca por "Pé com Pé" retornou 1.487 posts, mas nenhum citava a marca de fato.
- Posts de sorteio (marcados por palavras-chave) geram comentários em massa e ficam fora das médias de engajamento da C4 e da C5.
- Muitos posts com marcas são anúncios de afiliados. Eles são separados por regras de palavras-chave, que podem errar em alguns casos.

## Estrutura

```
coleta/            coletores Python (Bluesky, Instagram, demonstração)
config/            termos.csv (marcas, categorias, datas) e configuração do Hive
hive/sql/          scripts HiveQL: Bronze, Silver, Gold
scripts/           pipeline.py (orquestra Docker, HDFS e Hive)
dashboard/         app Streamlit + CSVs agregados da Gold
docker-compose.yml Hadoop 3.4.1 (NameNode + DataNode) e Hive 4.0.1
```
