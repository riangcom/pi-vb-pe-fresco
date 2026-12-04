"""Dashboard PI V-B — Pé Fresco: inteligência de mercado com dados de mídias sociais.

Lê as tabelas Gold exportadas do Hive (dashboard/dados/*.csv): apenas indicadores
agregados, sem textos nem identificação de pessoas.
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DADOS = Path(__file__).parent / "dados"
AZUL, LARANJA, CINZA = "#1f5fa8", "#e8833a", "#9aa5b1"

st.set_page_config(page_title="Pé Fresco · Redes Sociais", page_icon="👟", layout="wide")


@st.cache_data
def ler(nome: str) -> pd.DataFrame:
    arq = DADOS / f"{nome}.csv"
    if not arq.exists() or arq.stat().st_size < 5:
        return pd.DataFrame()
    df = pd.read_csv(arq)
    return df.replace("NULL", pd.NA)


resumo = ler("gold_c9_resumo")
tem_ig_real = not resumo.empty and ((resumo["fonte"] == "instagram_posts") & (resumo["origem"] == "real")).any()

with st.sidebar:
    st.header("Filtros")
    origem_ig = "real" if tem_ig_real else "demonstracao"
    if not tem_ig_real:
        st.warning("Instagram: ainda sem coleta real. A aba do Instagram mostra **dados de demonstração** "
                   "(sintéticos), só para testar o painel.")
    st.caption("Fontes: Bluesky (posts públicos em português) e Instagram @pefresco (API oficial). "
               "Processamento: Python → HDFS → Hive (HiveQL) → este painel.")

st.title("👟 Pé Fresco Calçados — o que as redes dizem")
st.caption("Projeto Integrador V-B · Big Data e IA · PUC Goiás · Rian Godinho Caixeta Oliveira Martins")

bs = resumo[(resumo["fonte"] == "bluesky") & (resumo["origem"] == "real")] if not resumo.empty else resumo
ig = resumo[(resumo["fonte"] == "instagram_posts") & (resumo["origem"] == origem_ig)] if not resumo.empty else resumo
igc = resumo[(resumo["fonte"] == "instagram_comentarios") & (resumo["origem"] == origem_ig)] if not resumo.empty else resumo
c1, c2, c3, c4 = st.columns(4)
c1.metric("Posts do mercado analisados", f"{int(bs['registros'].sum()):,}".replace(",", ".") if not bs.empty else "—")
c2.metric("Autores distintos", f"{int(bs['autores'].sum()):,}".replace(",", ".") if not bs.empty else "—")
c3.metric("Posts da loja" + ("" if tem_ig_real else " (demo)"), int(ig["registros"].sum()) if not ig.empty else "—")
c4.metric("Comentários na loja" + ("" if tem_ig_real else " (demo)"), int(igc["registros"].sum()) if not igc.empty else "—")
if not bs.empty:
    st.caption(f"Período do mercado: {bs['primeira_data'].iloc[0]} a {bs['ultima_data'].iloc[0]}")

aba1, aba2, aba3 = st.tabs(["📈 Mercado (Bluesky)", "📸 Instagram da loja", "🎯 Oportunidades"])

with aba1:
    marcas = ler("gold_c1_marcas_mercado")
    marcas = marcas[marcas["origem"] == "real"] if not marcas.empty else marcas
    st.subheader("C1 · Quais marcas da loja o público mais comenta?")
    if not marcas.empty:
        longo = marcas.melt(id_vars="marca", value_vars=["mencoes_espontaneas", "mencoes_anuncios"],
                            var_name="tipo", value_name="posts")
        longo["tipo"] = longo["tipo"].map({"mencoes_espontaneas": "Conversa espontânea", "mencoes_anuncios": "Anúncio / afiliado"})
        graf = alt.Chart(longo).mark_bar().encode(
            x=alt.X("posts:Q", title="Posts"),
            y=alt.Y("marca:N", sort="-x", title=None),
            color=alt.Color("tipo:N", scale=alt.Scale(range=[CINZA, AZUL]), title=None,
                            sort=["Anúncio / afiliado", "Conversa espontânea"]),
            tooltip=["marca", "tipo", "posts"]).properties(height=360)
        st.altair_chart(graf, width="stretch")
        tab = marcas[["marca", "mencoes", "mencoes_espontaneas", "autores", "engajamento_medio", "participacao_pct"]]
        tab = tab.sort_values("mencoes", ascending=False).rename(columns={
            "marca": "Marca", "mencoes": "Posts", "mencoes_espontaneas": "Espontâneos", "autores": "Autores",
            "engajamento_medio": "Engajamento médio", "participacao_pct": "Participação %"})
        st.dataframe(tab, hide_index=True, width="stretch")

    st.subheader("C2 · Quais tipos de calçado estão em alta? (posts por semana)")
    cat = ler("gold_c2_categorias_semana")
    if not cat.empty:
        cat = cat[cat["origem"] == "real"]
        escolha = st.multiselect("Categorias", sorted(cat["categoria"].unique()),
                                 default=[c for c in ["Tênis", "Chinelo", "Sandália", "Infantil"] if c in set(cat["categoria"])])
        cat = cat[cat["categoria"].isin(escolha)]
        st.altair_chart(alt.Chart(cat).mark_line(point=True).encode(
            x=alt.X("semana:T", title="Semana"), y=alt.Y("mencoes:Q", title="Posts"),
            color=alt.Color("categoria:N", title=None), tooltip=["categoria", "semana:T", "mencoes", "variacao_pct"]
        ).properties(height=320), width="stretch")

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("C3 · Datas que puxam conversa")
        saz = ler("gold_c3_sazonalidade")
        if not saz.empty:
            saz = saz[saz["origem"] == "real"]
            st.altair_chart(alt.Chart(saz).mark_bar().encode(
                x=alt.X("semana:T", title="Semana"), y=alt.Y("mencoes:Q", title="Posts"),
                color=alt.Color("data_comemorativa:N", title=None),
                tooltip=["data_comemorativa", "semana:T", "mencoes"]).properties(height=300), width="stretch")
    with col_b:
        st.subheader("C8 · Hashtags junto com calçados")
        hs = ler("gold_c8_hashtags")
        if not hs.empty:
            hs = hs[hs["origem"] == "real"].nlargest(15, "usos")
            st.altair_chart(alt.Chart(hs).mark_bar(color=AZUL).encode(
                x=alt.X("usos:Q", title="Usos"), y=alt.Y("hashtag:N", sort="-x", title=None),
                tooltip=["hashtag", "usos"]).properties(height=300), width="stretch")

with aba2:
    if not tem_ig_real:
        st.info("**Dados de demonstração (sintéticos).** Esta aba será preenchida com os dados reais do "
                "@pefresco assim que a coleta pela API do Instagram for executada.")
    st.subheader("C4 · Posts de quais marcas e categorias engajam mais?")
    des = ler("gold_c4_ig_desempenho_termos")
    if not des.empty:
        des = des[des["origem"] == origem_ig]
        st.altair_chart(alt.Chart(des).mark_bar().encode(
            x=alt.X("engajamento_medio:Q", title="Engajamento médio por post"),
            y=alt.Y("termo:N", sort="-x", title=None, axis=alt.Axis(labelOverlap=False)),
            color=alt.Color("tipo:N", scale=alt.Scale(range=[AZUL, LARANJA, CINZA]), title=None),
            tooltip=["termo", "tipo", "posts", "curtidas_media", "comentarios_media"]).properties(height=620),
            width="stretch")
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("C5 · Melhor dia e horário para postar")
        hor = ler("gold_c5_ig_horarios")
        if not hor.empty:
            hor = hor[hor["origem"] == origem_ig]
            ordem = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
            st.altair_chart(alt.Chart(hor).mark_rect().encode(
                x=alt.X("dia_semana:N", sort=ordem, title=None), y=alt.Y("faixa:N", title=None),
                color=alt.Color("engajamento_medio:Q", scale=alt.Scale(scheme="blues"), title="Engaj. médio"),
                tooltip=["dia_semana", "faixa", "posts", "engajamento_medio"]).properties(height=220),
                width="stretch")
    with col_b:
        st.subheader("C7 · O que os clientes perguntam")
        it = ler("gold_c7_ig_intencao")
        if not it.empty:
            it = it[it["origem"] == origem_ig]
            st.altair_chart(alt.Chart(it).mark_bar(color=LARANJA).encode(
                x=alt.X("pct_dos_comentarios:Q", title="% dos comentários"),
                y=alt.Y("intencao:N", sort="-x", title=None),
                tooltip=["intencao", "comentarios", "pct_dos_comentarios"]).properties(height=220),
                width="stretch")

with aba3:
    st.subheader("C6 · Marcas comentadas no mercado × divulgadas pela loja")
    if not tem_ig_real:
        st.info("A participação da loja usa dados de demonstração até a coleta real do Instagram.")
    op = ler("gold_c6_oportunidades")
    if not op.empty:
        base = op.melt(id_vars=["marca", "recomendacao"], value_vars=["participacao_mercado_pct", "participacao_loja_pct"],
                       var_name="onde", value_name="pct")
        base["onde"] = base["onde"].map({"participacao_mercado_pct": "Mercado (Bluesky)", "participacao_loja_pct": "Posts da loja"})
        st.altair_chart(alt.Chart(base).mark_bar().encode(
            x=alt.X("pct:Q", title="Participação %"), y=alt.Y("marca:N", title=None),
            yOffset="onde:N", color=alt.Color("onde:N", scale=alt.Scale(range=[AZUL, LARANJA]), title=None),
            tooltip=["marca", "onde", "pct", "recomendacao"]).properties(height=420), width="stretch")
        st.dataframe(op[["marca", "participacao_mercado_pct", "participacao_loja_pct", "diferenca_pp", "recomendacao"]]
                     .sort_values("diferenca_pp", ascending=False).rename(columns={
                         "marca": "Marca", "participacao_mercado_pct": "Mercado %", "participacao_loja_pct": "Loja %",
                         "diferenca_pp": "Diferença (p.p.)", "recomendacao": "Recomendação"}),
                     hide_index=True, width="stretch")

st.divider()
st.caption("Dados públicos, agregados e pseudonimizados (LGPD). Nenhum nome de usuário ou texto de post é exibido.")
