"""Tablero del proyecto final de ajedrez.

Para verlo en tu computador:   streamlit run tablero.py
El tablero no entrena nada. Lee dos archivos que salen del cuaderno y deben estar junto a él:
  - resultados_cuaderno.json : las tablas del cuaderno.
  - predicciones_prueba.csv  : el puntaje esperado de cada partida de prueba, según cada modelo.
Con el segundo, cualquier δ se calcula al momento.

Lo que se puede cambiar está marcado con CAMBIA.
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

AQUI = Path(__file__).parent
TITULO = "Ajedrez: ¿qué tan ancha debe ser la ventana de emparejamiento?"   # CAMBIA
PARA_QUIEN = "Para quien decide las reglas de emparejamiento de la plataforma."
DELTA_RECOMENDADO = 0.05                                                   # CAMBIA

MODELOS = {
    "elo": {"nombre": "Elo y control de tiempo", "color": "#1D4E89", "linea": "solid"},
    "jugadas": {"nombre": "Con jugadas de apertura", "color": "#D7263D", "linea": "dash"},
}

st.set_page_config(page_title=TITULO, layout="wide")


def n(x, d=1):
    """Número con formato en español: 1.234,5"""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data
def cargar():
    R = json.loads((AQUI / "resultados_cuaderno.json").read_text(encoding="utf-8"))
    P = pd.read_csv(AQUI / "predicciones_prueba.csv")
    return R, P


def costos(P, clave, delta):
    """Lo mismo que la celda 4.1 del cuaderno, para cualquier δ."""
    s = P[(P[f"puntaje_{clave}"] - 0.5).abs() <= delta + 1e-9]
    if s.empty:
        return None
    real = (s["resultado"] == "1-0") + 0.5 * (s["resultado"] == "1/2-1/2")
    decisiva = s["resultado"] != "1/2-1/2"
    gana_mas = ((s["dif_elo"] > 0) & (s["resultado"] == "1-0")) | ((s["dif_elo"] <= 0) & (s["resultado"] == "0-1"))
    return {"partidas": len(s), "ofrece": 100 * len(s) / len(P), "real": real.mean(),
            "mas": 100 * (gana_mas & decisiva).mean(), "menos": 100 * (~gana_mas & decisiva).mean()}


@st.cache_data
def curvas(parte, clave):
    _, P = cargar()
    if parte == "prueba, solo jugadores nuevos":
        P = P[P["nuevos"] == 1]
    filas = []
    for i in range(2, 61):                      # δ de 0,01 a 0,30
        c = costos(P, clave, i / 200)
        if c:
            filas.append({"delta": i / 200, **c})
    return pd.DataFrame(filas)


R, predicciones = cargar()
meta = R["meta"]
prueba = pd.DataFrame(R["prueba"])
difs = pd.DataFrame(R["diferencias"])

# ---------------------------------------------------------------- Opciones
st.sidebar.header("Opciones")
delta = st.sidebar.slider("Ventana de emparejamiento (δ)", 0.01, 0.30, DELTA_RECOMENDADO, 0.005, format="%.3f",
                          help="Se ofrece la partida si el puntaje esperado de las blancas está en 0,5 ± δ.")
opcion = st.sidebar.radio("Qué modelo ver", ["Elo y control de tiempo", "Con jugadas de apertura", "Comparar los dos"],
                          index=2)
claves = {"Elo y control de tiempo": ["elo"], "Con jugadas de apertura": ["jugadas"],
          "Comparar los dos": ["elo", "jugadas"]}[opcion]
parte = st.sidebar.radio("Partidas de prueba", ["prueba", "prueba, solo jugadores nuevos"],
                         format_func={"prueba": "Todas", "prueba, solo jugadores nuevos": "Solo jugadores nuevos"}.get)
P = predicciones if parte == "prueba" else predicciones[predicciones["nuevos"] == 1]

st.title(TITULO)
st.caption(f"{PARA_QUIEN} Partidas de prueba en la vista: {n(len(P), 0)}. Puntaje = victorias + ½ tablas.")
if "jugadas" in claves:
    st.info("Las jugadas no existen al momento de emparejar: el modelo con apertura sirve para comparar, no para decidir.")

# ---------------------------------------------------------------- Cifras en vivo
st.subheader(f"Qué pasa con δ = {n(delta, 3)}")
for clave in claves:
    c = costos(P, clave, delta)
    st.markdown(f"**{MODELOS[clave]['nombre']}**")
    if c is None:
        st.warning("Con ese δ no se ofrece ninguna partida.")
        continue
    a, b, d, e = st.columns(4)
    a.metric("Partidas que se ofrecen", f"{n(c['ofrece'])} %")
    b.metric("Puntaje real de las blancas", n(c["real"], 3))
    d.metric("Gana el de más Elo", f"{n(c['mas'])} %")
    e.metric("Gana el de menos Elo", f"{n(c['menos'])} %")
if len(claves) == 2:
    dentro = [(P[f"puntaje_{k}"] - 0.5).abs() <= delta + 1e-9 for k in claves]
    st.markdown(f"Los dos modelos **deciden distinto en {n(100 * (dentro[0] != dentro[1]).mean())} %** de las partidas.")


def grafica(columna, titulo, formato):
    fig = go.Figure()
    for clave in claves:
        m, t = MODELOS[clave], curvas(parte, clave)
        fig.add_trace(go.Scatter(x=t["delta"], y=t[columna], name=m["nombre"], mode="lines",
                                 line={"color": m["color"], "dash": m["linea"], "width": 2},
                                 hovertemplate=f"δ %{{x:.3f}}: %{{y:{formato}}}<extra>{m['nombre']}</extra>"))
    fig.add_vline(x=delta, line_color="#9AA5B1", line_width=2)
    fig.update_layout(title=titulo, height=340, margin={"t": 50, "b": 10}, xaxis_title="δ",
                      legend={"orientation": "h", "y": -0.25})
    return fig


izq, der = st.columns(2)
izq.plotly_chart(grafica("ofrece", "% de partidas que se ofrecen", ".1f"))
fig = grafica("real", "Puntaje real de las blancas (0,5 = parejo)", ".3f")
fig.add_hline(y=0.5, line_dash="dot", line_color="#9AA5B1")
der.plotly_chart(fig)

# ---------------------------------------------------------------- Comportamiento
st.subheader("Cómo se comporta cada modelo")
muestra = P.sample(min(1500, len(P)), random_state=0)
fig = go.Figure()
fig.add_hrect(y0=0.5 - delta, y1=0.5 + delta, fillcolor="#9AA5B1", opacity=0.2, line_width=0)
for clave in claves:
    m = MODELOS[clave]
    fig.add_trace(go.Scattergl(x=muestra["dif_elo"], y=muestra[f"puntaje_{clave}"], mode="markers", name=m["nombre"],
                               marker={"color": m["color"], "size": 5, "opacity": 0.45,
                                       "symbol": "circle" if clave == "elo" else "x"}))
fig.update_layout(height=420, margin={"t": 10}, xaxis_title="Elo de blancas menos Elo de negras",
                  yaxis_title="puntaje esperado", xaxis_range=[-600, 600], legend={"orientation": "h", "y": -0.2})
st.plotly_chart(fig)
st.caption("Cada punto es una partida (muestra). La franja gris son las que se ofrecen con el δ elegido.")

# ---------------------------------------------------------------- Acierto (cifras del cuaderno)
st.subheader("¿Le gana a la regla «gana el de mayor Elo»?")
nombres = {"elo": meta["modelo_elegido"], "jugadas": meta["modelo_con_apertura"]}
filas = prueba[(prueba["parte"] == parte) & prueba["modelo"].isin(["mayor Elo"] + [nombres[k] for k in claves])]
st.dataframe(filas[["modelo", "todas", "solo decisivas", "log_loss"]].rename(columns={
    "todas": "exactitud (%)", "solo decisivas": "exactitud solo decisivas (%)", "log_loss": "pérdida logarítmica"}),
    hide_index=True)
d = difs[(difs["parte"] == parte) & difs["modelo"].isin([nombres[k] for k in claves])]
st.dataframe(d[["modelo", "dif", "ic_inf", "ic_sup"]].rename(columns={
    "dif": "diferencia frente a mayor Elo (puntos)", "ic_inf": "IC 95 % inferior", "ic_sup": "IC 95 % superior"}),
    hide_index=True)
st.caption("Si el intervalo incluye 0, no se puede afirmar que el modelo sea mejor ni peor que la regla.")

# ---------------------------------------------------------------- Qué pesa y ventana
st.subheader("Qué información pesa")
imp = pd.DataFrame(R["importancia"]).sort_values("aumento de log_loss")
fig = go.Figure(go.Bar(x=imp["aumento de log_loss"], y=imp["grupo"], orientation="h", marker_color="#1D4E89"))
fig.update_layout(height=260, margin={"t": 10}, xaxis_title="aumento de la pérdida logarítmica al barajar")
st.plotly_chart(fig)
st.subheader(f"Ventana de diferencia de Elo por nivel ({meta['control_de_la_ventana']}, δ = 0,05)")
st.dataframe(pd.DataFrame(R["ventana"]), hide_index=True)

# ---------------------------------------------------------------- Decisión (fija: no cambia con el deslizador)
base = {float(f["delta"].split("=")[1]): f for f in R["costos"]}[DELTA_RECOMENDADO]
ingenua = R["regla_ingenua"]
st.subheader("La decisión en tres frases")
st.markdown(
    f"- **Qué recomiendo:** ofrecer la partida si el puntaje esperado de las blancas está en 0,5 ± {n(DELTA_RECOMENDADO, 2)}, "
    "usando Elo y control de tiempo.\n"
    f"- **Por qué:** se ofrece {n(base['% de partidas que se ofrecen'])} % de las partidas y las blancas puntúan "
    f"{n(base['puntaje real de las blancas'], 3)}; las jugadas de apertura no mejoran el acierto.\n"
    f"- **Qué tan seguro estoy:** es un solo mes de datos y no se midió retención. Una diferencia fija de Elo "
    f"(±{ingenua['umbral_dif_elo']:.0f}) logra algo parecido ({n(ingenua['puntaje_real_blancas'], 3)}).")
st.caption(f"Fuente: Lichess open database, enero de 2013 (CC0). Cifras del cuaderno, generadas el {meta['generado']}.")
