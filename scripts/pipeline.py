"""Orquestra o pipeline: sobe o Docker, carrega a Bronze no HDFS, roda o HiveQL e exporta a Gold.

Uso (PowerShell, Git Bash ou Linux), na raiz do projeto:
  python scripts/pipeline.py subir       # inicia HDFS e Hive (aguarda ficarem prontos)
  python scripts/pipeline.py carregar    # envia dados/bronze e config/termos.csv ao HDFS
  python scripts/pipeline.py processar   # executa hive/sql/01, 02 e 03
  python scripts/pipeline.py exportar    # grava as tabelas Gold em dashboard/dados/*.csv
  python scripts/pipeline.py tudo        # subir + carregar + processar + exportar
  python scripts/pipeline.py consultar "SELECT ..."   # consulta livre no Hive
"""
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BEELINE = ["docker", "compose", "exec", "-T", "hive", "beeline", "-u", "jdbc:hive2://localhost:10000/default",
           "-n", "hive", "--silent=true", "--showWarnings=false"]
GOLD = ["gold_c1_marcas_mercado", "gold_c2_categorias_semana", "gold_c3_sazonalidade",
        "gold_c4_ig_desempenho_termos", "gold_c5_ig_horarios", "gold_c6_oportunidades",
        "gold_c7_ig_intencao", "gold_c8_hashtags", "gold_c9_resumo"]


def run(cmd: list[str], capturar: bool = False) -> str:
    r = subprocess.run(cmd, cwd=RAIZ, capture_output=capturar, text=True, encoding="utf-8")
    if r.returncode != 0:
        if capturar:
            print(r.stderr[-3000:], file=sys.stderr)
        sys.exit(f"Falhou: {' '.join(cmd[:6])} ...")
    return r.stdout if capturar else ""


def hdfs(*args: str) -> None:
    run(["docker", "compose", "exec", "-T", "namenode", "hdfs", "dfs", *args])


def subir() -> None:
    run(["docker", "compose", "up", "-d"])
    print("Aguardando o Hive ficar pronto (a 1ª vez leva alguns minutos)...")
    for _ in range(60):
        r = subprocess.run(["docker", "compose", "ps", "hive", "--format", "{{.Health}}"],
                           cwd=RAIZ, capture_output=True, text=True)
        if "healthy" in r.stdout and "unhealthy" not in r.stdout:
            print("Pronto. HDFS: http://localhost:9870 · Hive: http://localhost:10002")
            return
        time.sleep(10)
    sys.exit("O Hive não ficou pronto. Veja: docker compose logs hive")


def carregar() -> None:
    hdfs("-mkdir", "-p", "/datalake/bronze", "/datalake/ref/termos")
    # Copia cada partição dt=AAAA-MM-DD mantendo a estrutura bronze/<fonte>/<tabela>/dt=...
    for particao in sorted((RAIZ / "dados" / "bronze").glob("*/*/dt=*")):
        rel = particao.relative_to(RAIZ / "dados" / "bronze").as_posix()
        arquivos = [f"/dados_locais/bronze/{rel}/{a.name}" for a in sorted(particao.glob("*.jsonl"))]
        if arquivos:
            hdfs("-mkdir", "-p", f"/datalake/bronze/{rel}")
            hdfs("-put", "-f", *arquivos, f"/datalake/bronze/{rel}/")
            print(f"  {rel}: {len(arquivos)} arquivo(s)")
    hdfs("-put", "-f", "/config_local/termos.csv", "/datalake/ref/termos/termos.csv")
    run(["docker", "compose", "exec", "-T", "namenode", "hdfs", "dfs", "-count", "-h", "/datalake"])
    print("Bronze carregada no HDFS em /datalake")


def processar() -> None:
    for sql in ["01_bronze.sql", "02_silver.sql", "03_gold_consultas.sql"]:
        print(f"Executando {sql}...")
        run(BEELINE + ["-f", f"/opt/sql/{sql}"], capturar=True)
    print("Camadas Silver e Gold atualizadas.")


def consultar(sql: str) -> str:
    return run(BEELINE + ["--outputformat=csv2", "-e", sql], capturar=True)


def exportar() -> None:
    destino = RAIZ / "dashboard" / "dados"
    destino.mkdir(parents=True, exist_ok=True)
    for t in GOLD:
        csv = consultar(f"SELECT * FROM pefresco.{t}")
        linhas = [l for l in csv.splitlines() if l.strip()]
        cab = [c.split(".", 1)[-1] for c in linhas[0].split(",")] if linhas else []
        (destino / f"{t}.csv").write_text("\n".join([",".join(cab)] + linhas[1:]) + "\n", encoding="utf-8")
        print(f"  {t}: {max(len(linhas) - 1, 0)} linhas")
    print(f"Gold exportada para {destino}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "tudo"
    if cmd == "subir":
        subir()
    elif cmd == "carregar":
        carregar()
    elif cmd == "processar":
        processar()
    elif cmd == "exportar":
        exportar()
    elif cmd == "consultar":
        print(consultar(sys.argv[2]))
    elif cmd == "tudo":
        subir(); carregar(); processar(); exportar()
    else:
        sys.exit(__doc__)
