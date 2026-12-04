"""Funções comuns aos coletores: configuração, pseudonimização e gravação na camada Bronze."""
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def carregar_env() -> None:
    """Lê o arquivo .env da raiz do projeto (sem dependências externas)."""
    env = RAIZ / ".env"
    if not env.exists():
        return
    for linha in env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip())


def agora_utc() -> datetime:
    return datetime.now(timezone.utc)


def pseudonimizar(identificador: str) -> str:
    """Troca o identificador de uma pessoa por um hash com sal (LGPD: minimização)."""
    sal = os.environ.get("PSEUDONYM_SALT", "troque-este-sal")
    return hashlib.sha256((sal + identificador).encode("utf-8")).hexdigest()[:16]


def ler_termos() -> list[dict]:
    with open(RAIZ / "config" / "termos.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def gravar_bronze(fonte: str, tabela: str, registros: list[dict], origem: str = "real") -> Path | None:
    """Grava os registros em JSON Lines: dados/bronze/<fonte>/<tabela>/dt=AAAA-MM-DD/."""
    if not registros:
        return None
    momento = agora_utc()
    pasta = RAIZ / "dados" / "bronze" / fonte / tabela / f"dt={momento:%Y-%m-%d}"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f"part-{origem}-{momento:%H%M%S}.jsonl"
    with open(arquivo, "w", encoding="utf-8", newline="\n") as f:
        for r in registros:
            r.setdefault("coletado_em", momento.isoformat())
            r.setdefault("origem", origem)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return arquivo
