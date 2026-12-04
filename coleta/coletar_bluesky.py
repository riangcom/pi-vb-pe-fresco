"""Coleta posts públicos do Bluesky em português sobre as marcas e categorias da Pé Fresco.

Usa o endpoint público app.bsky.feed.searchPosts (sem chave de API). O autor é
pseudonimizado antes de gravar; nome, handle e avatar não são guardados.

Uso:  python coleta/coletar_bluesky.py [--dias 120] [--paginas 10]
"""
import argparse
import re
import sys
import time
from datetime import timedelta

import requests

from comum import agora_utc, carregar_env, gravar_bronze, ler_termos, pseudonimizar

API = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"


def buscar(consulta: str, desde: str, paginas: int) -> list[dict]:
    """Busca andando para trás no tempo: cada lote usa 'until' = post mais antigo do lote anterior.

    (A paginação por cursor exige login; a janela de datas não.)
    """
    posts, ate = [], None
    for _ in range(paginas):
        params = {"q": consulta, "lang": "pt", "sort": "latest", "limit": 100, "since": desde}
        if ate:
            params["until"] = ate
        r = None
        for tentativa in range(5):
            try:
                r = requests.get(API, params=params, timeout=30)
            except requests.exceptions.RequestException as e:
                # falha de rede/SSL passageira: espera e tenta de novo
                print(f"  ! '{consulta}': {type(e).__name__}, nova tentativa em {2 ** tentativa * 3}s", file=sys.stderr)
                r = None
                time.sleep(2 ** tentativa * 3)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** tentativa * 3)
                continue
            break
        if r is None:
            print(f"  ! '{consulta}': sem conexão após várias tentativas, seguindo com o que já veio", file=sys.stderr)
            break
        if r.status_code != 200:
            print(f"  ! '{consulta}': HTTP {r.status_code}, parando este termo", file=sys.stderr)
            break
        lote = r.json().get("posts", [])
        if not lote:
            break
        posts.extend(lote)
        mais_antigo = min(p.get("indexedAt") or p["record"].get("createdAt", "") for p in lote)
        if ate == mais_antigo or len(lote) < 90:
            break
        ate = mais_antigo
        time.sleep(0.5)
    return posts


def normalizar(post: dict, consulta: str) -> dict:
    rec = post.get("record", {})
    texto = rec.get("text", "")
    hashtags = sorted({t.lower() for t in re.findall(r"#(\w+)", texto)} | {t.lower() for t in rec.get("tags", [])})
    return {
        "uri": post.get("uri"),
        "autor_hash": pseudonimizar(post.get("author", {}).get("did", "")),
        "texto": texto,
        "criado_em": rec.get("createdAt"),
        "idiomas": rec.get("langs", []),
        "hashtags": hashtags,
        "curtidas": post.get("likeCount", 0),
        "reposts": post.get("repostCount", 0),
        "respostas": post.get("replyCount", 0),
        "citacoes": post.get("quoteCount", 0),
        "termo_busca": consulta,
    }


def main() -> None:
    carregar_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=120, help="janela de busca para trás")
    ap.add_argument("--paginas", type=int, default=10, help="páginas de 100 posts por termo")
    ap.add_argument("--termos", nargs="*", help="buscar só estes termos (ex.: --termos Mizuno Sapatênis)")
    args = ap.parse_args()

    desde = (agora_utc() - timedelta(days=args.dias)).strftime("%Y-%m-%dT00:00:00Z")
    termos = [t["termo"] for t in ler_termos() if t["buscar_bluesky"] == "1"]
    if args.termos:
        termos = [t for t in termos if t in args.termos]
    vistos, registros = set(), []
    try:
        for termo in termos:
            achados = buscar(termo, desde, args.paginas)
            novos = [normalizar(p, termo) for p in achados if p.get("uri") not in vistos]
            vistos.update(p.get("uri") for p in achados)
            registros.extend(novos)
            print(f"{termo:<20} {len(achados):>5} encontrados, {len(novos):>5} novos")
    finally:
        # grava o que já foi coletado, mesmo se a coleta for interrompida
        if registros:
            arq = gravar_bronze("bluesky", "posts", registros)
            print(f"\nTotal: {len(registros)} posts gravados em {arq}")


if __name__ == "__main__":
    main()
