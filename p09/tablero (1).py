"""Tablero del proyecto final de ajedrez.

    streamlit run tablero.py

Lee las partidas (CSV congelado o el .pgn.zst del repositorio) y las cifras del cuaderno
(resultados_cuaderno.json). Reentrena el modelo elegido en el cuaderno para poder
responder por parejas de jugadores, y comprueba que coincide con el cuaderno.
"""
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import zstandard
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

AQUI = Path(__file__).resolve().parent
AZUL, ROJO, VERDE, GRIS = "#1D4E89", "#D7263D", "#1B998B", "#9AA5B1"
NUM = ["dif_elo", "elo_medio", "base", "incremento"]
COLS = NUM + ["ritmo"]
# Mismos modelos y parámetros que la celda 3.2 del cuaderno
MODELOS = {
    "Regresión logística": lambda: LogisticRegression(max_iter=2000),
    "Random forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=30, n_jobs=-1, random_state=0),
    "Gradient boosting": lambda: HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, random_state=0),
}

st.set_page_config(page_title="Partidas parejas", layout="wide")


@st.cache_data
def cifras_del_cuaderno():
    return json.loads((AQUI / "resultados_cuaderno.json").read_text(encoding="utf-8"))


def leer_partidas():
    """Usa la copia congelada en CSV si está; si no, lee el archivo original de Lichess del repositorio."""
    congelado = AQUI / "datos" / "ajedrez_congelado.csv.gz"
    columnas = ["evento", "fecha", "elo_blancas", "elo_negras", "control", "resultado"]
    if congelado.exists():
        return pd.read_csv(congelado, usecols=columnas)
    partidas = []
    with open(AQUI / "lichess_db_standard_rated_2013-01.pgn.zst", "rb") as archivo:
        texto = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(archivo), encoding="utf-8")
        for linea in texto:                      # solo los encabezados: las jugadas no se usan aquí
            if linea.startswith("["):
                clave, _, valor = linea.strip()[1:-2].partition(' "')
                if clave == "Event":
                    partidas.append({})
                partidas[-1][clave] = valor
    t = pd.DataFrame(partidas)
    t = t.assign(fecha=t["UTCDate"].str.replace(".", "-", regex=False), partida=t["Site"].str.rsplit("/", n=1).str[-1])
    t = t.sort_values(["fecha", "UTCTime", "partida"]).reset_index(drop=True)   # mismo orden del cuaderno
    t = t.rename(columns={"Event": "evento", "TimeControl": "control", "Result": "resultado"})
    t["elo_blancas"] = pd.to_numeric(t["WhiteElo"], errors="coerce")
    t["elo_negras"] = pd.to_numeric(t["BlackElo"], errors="coerce")
    return t[columnas]


@st.cache_data
def datos_limpios():
    """La misma limpieza de la celda 2.3 del cuaderno."""
    t = leer_partidas()
    t = t[t["resultado"].isin(["1-0", "0-1", "1/2-1/2"])].dropna(subset=["elo_blancas", "elo_negras"])
    reloj = t["control"].astype(str).str.extract(r"^(\d+)\+(\d+)$").astype(float)
    t = t.assign(base=reloj[0], incremento=reloj[1]).dropna(subset=["base"])
    t["dif_elo"] = t["elo_blancas"] - t["elo_negras"]
    t["elo_medio"] = (t["elo_blancas"] + t["elo_negras"]) / 2
    t["ritmo"] = t["evento"].str.extract(
        r"(UltraBullet|Bullet|Blitz|Rapid|Classical|Standard|Correspondence)", expand=False).fillna("otro")
    fecha = pd.to_datetime(t["fecha"])
    t["periodo"] = np.where(fecha <= "2013-01-20", "entrenamiento",
                            np.where(fecha <= "2013-01-25", "validación", "prueba"))
    return t


@st.cache_resource(show_spinner="Entrenando el modelo (solo la primera vez)...")
def entrenar(nombre):
    t = datos_limpios()
    entr = t[t["periodo"] == "entrenamiento"]
    pre = ColumnTransformer([
        ("num", StandardScaler(), NUM),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=100, sparse_output=False), ["ritmo"])])
    modelo = Pipeline([("pre", pre), ("modelo", MODELOS[nombre]())]).fit(entr[COLS], entr["resultado"])
    prueba = t[t["periodo"] == "prueba"]
    perdida = log_loss(prueba["resultado"], modelo.predict_proba(prueba[COLS]), labels=modelo.classes_)
    return modelo, perdida


def probabilidades(modelo, filas):
    return pd.DataFrame(modelo.predict_proba(filas[COLS]), columns=modelo.classes_, index=filas.index)


def es(x, decimales=1):
    return f"{x:.{decimales}f}".replace(".", ",")


R = cifras_del_cuaderno()
meta = R["meta"]
nombre_modelo = meta["modelo_elegido"].replace(" (Elo + control)", "")
modelo, perdida_viva = entrenar(nombre_modelo)
datos = datos_limpios()
entrenamiento = datos[datos["periodo"] == "entrenamiento"]
controles = entrenamiento["control"].value_counts().head(10).index.tolist()
costos = {float(f["delta"].split("=")[1]): f for f in R["costos"]}

# ---------------------------------------------------------------- Opciones
st.sidebar.header("Opciones")
delta = st.sidebar.select_slider("Desigualdad tolerada (δ)", options=sorted(costos), value=0.05,
                                 format_func=lambda d: es(d, 2),
                                 help="Se ofrece la partida si el puntaje esperado de las blancas está en 0,5 ± δ.")
control = st.sidebar.selectbox("Control de tiempo (segundos+incremento)", controles,
                               index=controles.index(meta["control_de_la_ventana"]) if meta["control_de_la_ventana"] in controles else 0)
elo_b = st.sidebar.slider("Elo de las blancas", 800, 2500, 1500, 10)
elo_n = st.sidebar.slider("Elo de las negras", 800, 2500, 1500, 10)

ejemplo = entrenamiento[entrenamiento["control"] == control].iloc[0]
reloj = {"base": ejemplo["base"], "incremento": ejemplo["incremento"], "ritmo": ejemplo["ritmo"]}

st.title("¿Se puede armar una partida pareja antes de la primera jugada?")
st.caption("Para el equipo de producto. Puntaje esperado = P(ganan blancas) + 0,5 · P(tablas); 0,5 es pareja.")

t_emparejar, t_costo, t_modelos, t_pesa = st.tabs(
    ["Emparejar", "Cuánto cuesta δ", "Qué tan bueno es el modelo", "Qué pesa"])

# ---------------------------------------------------------------- 1. Decidir
with t_emparejar:
    pareja = pd.DataFrame([{"dif_elo": elo_b - elo_n, "elo_medio": (elo_b + elo_n) / 2, **reloj}])
    p = probabilidades(modelo, pareja).iloc[0]
    puntaje = p["1-0"] + 0.5 * p["1/2-1/2"]
    if abs(puntaje - 0.5) <= delta:
        st.success(f"**Ofrecer la partida.** Puntaje esperado de las blancas: {es(puntaje, 3)}.")
    else:
        favorito = "las blancas" if puntaje > 0.5 else "las negras"
        st.error(f"**No ofrecerla.** Favorece a {favorito}: puntaje esperado de las blancas {es(puntaje, 3)}.")
    a, b, c = st.columns(3)
    a.metric("Ganan blancas", f"{es(100 * p['1-0'])} %")
    b.metric("Tablas", f"{es(100 * p['1/2-1/2'])} %")
    c.metric("Ganan negras", f"{es(100 * p['0-1'])} %")

    difs = np.arange(-300, 301, 10)
    rejilla = pd.DataFrame({"dif_elo": difs, "elo_medio": (elo_b + elo_n) / 2, **reloj})
    P = probabilidades(modelo, rejilla)
    curva = (P["1-0"] + 0.5 * P["1/2-1/2"]).values
    dentro = difs[np.abs(curva - 0.5) <= delta]
    if len(dentro):
        st.markdown(f"Con Elo medio **{(elo_b + elo_n) / 2:.0f}** y control **{control}**, se ofrecen diferencias "
                    f"(blancas menos negras) entre **{dentro.min():+d}** y **{dentro.max():+d}** puntos.")
    else:
        st.markdown("Con esas opciones ninguna diferencia de Elo entre −300 y +300 queda dentro de la banda.")

    fig = go.Figure()
    fig.add_hrect(y0=0.5 - delta, y1=0.5 + delta, fillcolor=GRIS, opacity=0.25, line_width=0,
                  annotation_text="se ofrece", annotation_position="top left")
    fig.add_trace(go.Scatter(x=difs, y=curva, mode="lines", line={"color": AZUL, "width": 2},
                             hovertemplate="diferencia %{x}<br>puntaje %{y:.3f}<extra></extra>"))
    if -300 <= elo_b - elo_n <= 300:
        fig.add_trace(go.Scatter(x=[elo_b - elo_n], y=[puntaje], mode="markers+text", text=["tu pareja"],
                                 textposition="top left", marker={"color": ROJO, "size": 11}, hoverinfo="skip"))
    fig.update_layout(showlegend=False, height=380, margin={"t": 30, "b": 10},
                      xaxis_title="Elo de blancas menos Elo de negras", yaxis_title="puntaje esperado de las blancas")
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- 2. Costos (cifras del cuaderno)
with t_costo:
    f = costos[delta]
    st.subheader(f"En las partidas de prueba, con δ = {es(delta, 2)}")
    a, b, c = st.columns(3)
    a.metric("Partidas que se ofrecen", f"{es(f['% de partidas que se ofrecen'])} %")
    b.metric("Puntaje real de las blancas", es(f["puntaje real de las blancas"], 3))
    c.metric("Gana el de más Elo", f"{es(f['% gana el de más Elo'])} %")
    st.markdown("Menos δ: partidas más parejas, pero menos ofertas y más espera. "
                "Más δ: más ofertas, pero gana más seguido el de más Elo.")
    st.dataframe(pd.DataFrame(R["costos"]), hide_index=True, width="stretch")
    r = R["regla_ingenua"]
    st.info(f"**Regla simple para comparar** (δ = 0,05): emparejar si la diferencia de Elo es de máximo "
            f"{r['umbral_dif_elo']:.0f} puntos deja a las blancas en {es(r['puntaje_real_blancas'], 3)}; "
            f"la regla del modelo, en {es(r['puntaje_real_blancas_modelo'], 3)}.")

# ---------------------------------------------------------------- 3. Modelos (cifras del cuaderno)
with t_modelos:
    st.subheader("Prueba: se mira una sola vez")
    st.dataframe(pd.DataFrame(R["prueba"]), hide_index=True, width="stretch")
    st.subheader("Diferencia de exactitud frente a «gana el de mayor Elo»")
    st.dataframe(pd.DataFrame(R["diferencias"]).rename(columns={
        "dif": "diferencia (puntos)", "ic_inf": "IC 95 % inferior", "ic_sup": "IC 95 % superior"}),
        hide_index=True, width="stretch")
    st.markdown("Si el intervalo incluye el cero, no hay evidencia de que el modelo acierte más que la regla simple.")
    st.subheader("Validación: comparación de modelos")
    st.dataframe(pd.DataFrame(R["validacion"]), hide_index=True, width="stretch")

# ---------------------------------------------------------------- 4. Explicar (cifras del cuaderno)
with t_pesa:
    st.subheader("Cuánto empeora el modelo al barajar cada grupo de variables")
    imp = pd.DataFrame(R["importancia"]).sort_values("aumento de log_loss")
    fig = go.Figure(go.Bar(x=imp["aumento de log_loss"], y=imp["grupo"], orientation="h", marker_color=AZUL,
                           text=[es(v, 4) for v in imp["aumento de log_loss"]], textposition="outside",
                           cliponaxis=False, hovertemplate="%{y}: %{x:.4f}<extra></extra>"))
    fig.update_layout(height=280, margin={"t": 10, "r": 70}, xaxis_title="aumento de la pérdida logarítmica (validación)")
    st.plotly_chart(fig, width="stretch")
    pesos = imp.set_index("grupo")["aumento de log_loss"]
    st.markdown(f"La diferencia de Elo pesa unas **{pesos['Diferencia de Elo'] / pesos['Control de tiempo']:.0f} veces** "
                "más que el control de tiempo.")

# ---------------------------------------------------------------- Comprobación
st.divider()
brecha = abs(perdida_viva - meta["log_loss_prueba"])
texto = (f"Pérdida logarítmica en prueba: tablero {es(perdida_viva, 4)}, cuaderno {es(meta['log_loss_prueba'], 4)}.")
if brecha <= 0.002:
    st.caption("✅ El modelo del tablero coincide con el del cuaderno. " + texto)
else:
    st.warning("El modelo del tablero no coincide con el del cuaderno. " + texto)
st.caption("Fuente: Lichess open database, partidas clasificadas de enero de 2013 (CC0). Elaboración propia. "
           "Un solo mes de datos; no se midió si las partidas parejas retienen jugadores.")
