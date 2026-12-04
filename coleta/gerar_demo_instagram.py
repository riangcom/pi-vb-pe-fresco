"""Gera uma base SINTÉTICA de posts/comentários do Instagram, marcada com origem='demonstracao'.

Serve apenas para testar o pipeline antes de existir o token da API. Esses dados NÃO
representam a Pé Fresco e nunca se misturam com os reais: o dashboard e o relatório
filtram por origem='real'.
"""
import random
from datetime import timedelta

from comum import agora_utc, gravar_bronze

random.seed(42)
TEMAS = ["Tênis Olympikus", "Chinelo Havaianas", "Sandália Moleca", "Tênis infantil Klin",
         "Sapatilha Beira Rio", "Usaflex conforto", "Tênis Nike", "Pé com Pé infantil",
         "Volta às aulas", "Natal Pé Fresco", "Rasteirinha Modare", "Under Armour corrida"]
COMENT = ["Quanto custa?", "Tem no 37?", "Lindo!", "Tem numeração 28?", "Vocês entregam?",
          "Amei", "Qual o valor?", "Ainda tem disponível?", "Onde fica a loja?", "Perfeito"]


def main() -> None:
    hoje, posts, coment = agora_utc(), [], []
    for i in range(120):
        quando = hoje - timedelta(days=random.randint(1, 240), hours=random.randint(0, 23))
        tema = random.choice(TEMAS)
        likes = int(random.lognormvariate(3.3, 0.6))
        n_c = random.randint(0, 8)
        pid = f"demo{i:04d}"
        posts.append({"id": pid, "legenda": f"{tema} na Pé Fresco! #pefresco #calcados",
                      "media_type": random.choice(["IMAGE", "VIDEO", "CAROUSEL_ALBUM"]),
                      "media_product_type": "FEED", "timestamp": quando.strftime("%Y-%m-%dT%H:%M:%S+0000"),
                      "like_count": likes, "comments_count": n_c, "reach": likes * random.randint(8, 20),
                      "saved": random.randint(0, 15), "views": None, "shares": random.randint(0, 10),
                      "total_interactions": None})
        for j in range(n_c):
            coment.append({"id": f"{pid}c{j}", "post_id": pid, "texto": random.choice(COMENT),
                           "criado_em": (quando + timedelta(hours=random.randint(1, 48))).strftime("%Y-%m-%dT%H:%M:%S+0000"),
                           "curtidas": random.randint(0, 3)})
    print(gravar_bronze("instagram", "posts", posts, origem="demonstracao"))
    print(gravar_bronze("instagram", "comentarios", coment, origem="demonstracao"))


if __name__ == "__main__":
    main()
