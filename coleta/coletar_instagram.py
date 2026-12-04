"""Coleta os posts, comentários e métricas do @pefresco pela API oficial do Instagram.

Dois caminhos, escolhidos pelo .env:
- IG_USER_ID preenchido -> Graph API do Facebook (graph.facebook.com/{versão}/{IG_USER_ID}),
  com token do Gerenciador de Negócios (instagram_basic + instagram_manage_insights);
- IG_USER_ID vazio      -> API com login do Instagram (graph.instagram.com/{versão}/me).

O token fica SOMENTE no arquivo .env (IG_ACCESS_TOKEN). O nome de quem comenta não é
guardado: só o texto, a data e as curtidas do comentário.

Uso:  python coleta/coletar_instagram.py [--max-posts 300]
"""
import argparse
import os
import sys
import time

import requests

from comum import carregar_env, gravar_bronze

CAMPOS_POST = "id,caption,media_type,media_product_type,timestamp,like_count,comments_count,permalink"
METRICAS = ["reach", "saved", "views", "shares", "total_interactions"]


def get(url: str, params: dict) -> dict:
    for tentativa in range(4):
        r = requests.get(url, params=params, timeout=30)
        if r.status_code in (429, 500, 502, 503):
            time.sleep(2 ** tentativa * 3)
            continue
        if r.status_code != 200:
            erro = r.json().get("error", {}) if r.headers.get("content-type", "").startswith("application/json") else {}
            raise RuntimeError(f"HTTP {r.status_code}: {erro.get('message', r.text[:200])}")
        return r.json()
    raise RuntimeError("API indisponível após várias tentativas")


def metricas(base: str, token: str, media_id: str) -> dict:
    """Tenta todas as métricas numa chamada; se o tipo de mídia recusar alguma, pede uma a uma."""
    try:
        d = get(f"{base}/{media_id}/insights", {"metric": ",".join(METRICAS), "access_token": token})
        valores = {m: None for m in METRICAS}
        valores.update({x["name"]: x["values"][0]["value"] for x in d.get("data", [])})
        return valores
    except Exception:
        pass
    valores = {}
    for m in METRICAS:
        try:
            d = get(f"{base}/{media_id}/insights", {"metric": m, "access_token": token})
            valores[m] = d["data"][0]["values"][0]["value"]
        except Exception:
            valores[m] = None
    return valores


def main() -> None:
    carregar_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-posts", type=int, default=300)
    args = ap.parse_args()

    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not token or token.startswith("cole"):
        sys.exit("Falta o IG_ACCESS_TOKEN no arquivo .env (veja o README, seção Instagram).")
    ig_id = os.environ.get("IG_USER_ID", "").strip()
    if ig_id:
        base = f"https://graph.facebook.com/{os.environ.get('IG_API_VERSION', 'v21.0')}"
        no = ig_id
    else:
        base = f"https://graph.instagram.com/{os.environ.get('IG_API_VERSION', 'v23.0')}"
        no = "me"

    perfil = get(f"{base}/{no}", {"fields": "id,username,followers_count,media_count", "access_token": token})
    print(f"Conta: @{perfil.get('username')} · {perfil.get('media_count')} posts · {perfil.get('followers_count')} seguidores")

    posts, url, params = [], f"{base}/{no}/media", {"fields": CAMPOS_POST, "limit": 50, "access_token": token}
    while url and len(posts) < args.max_posts:
        d = get(url, params)
        posts.extend(d.get("data", []))
        url, params = d.get("paging", {}).get("next"), {}
    posts = posts[: args.max_posts]

    reg_posts, reg_coment = [], []
    for i, p in enumerate(posts, 1):
        p.update(metricas(base, token, p["id"]))
        p["legenda"] = p.pop("caption", "") or ""
        reg_posts.append(p)
        if p.get("comments_count"):
            d = get(f"{base}/{p['id']}/comments", {"fields": "id,text,timestamp,like_count", "limit": 50, "access_token": token})
            for c in d.get("data", []):
                reg_coment.append({"id": c["id"], "post_id": p["id"], "texto": c.get("text", ""),
                                   "criado_em": c.get("timestamp"), "curtidas": c.get("like_count", 0)})
        if i % 25 == 0:
            print(f"  {i}/{len(posts)} posts processados")

    gravar_bronze("instagram", "perfil", [{"username": perfil.get("username"),
                                           "seguidores": perfil.get("followers_count"),
                                           "total_posts": perfil.get("media_count")}])
    a = gravar_bronze("instagram", "posts", reg_posts)
    b = gravar_bronze("instagram", "comentarios", reg_coment)
    print(f"\n{len(reg_posts)} posts -> {a}\n{len(reg_coment)} comentários -> {b}")


if __name__ == "__main__":
    main()
