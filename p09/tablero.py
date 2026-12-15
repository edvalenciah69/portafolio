"""Tablero del proyecto final: ajedrez 60+0, ventana de emparejamiento por Elo.

Para verlo en tu computador:   streamlit run tablero.py
El tablero no descarga ni modela nada. Lee `resultados_cuaderno.json`, el archivo que tu
cuaderno guarda al final (debe estar junto a este archivo; si no está, se lee del repositorio).
Así el tablero y el cuaderno siempre dicen lo mismo.

Lo que debes cambiar está marcado con CAMBIA.
"""
import json
from pathlib import Path
from urllib.request import urlopen

import pandas as pd
import streamlit as st

# CAMBIA: el título, a quién le hablas y tu decisión en tres frases.
TITULO = "Ajedrez 60+0: ¿qué tan ancha debe ser la ventana de emparejamiento?"
PARA_QUIEN = "Para quien decide las reglas de emparejamiento de la plataforma."
FUENTE = "Resultados del cuaderno p09 (resultados_cuaderno.json). Elaboración propia."  # CAMBIA: cita tu base de datos
DELTA_RECOMENDADO = "δ = 0.1"  # CAMBIA: la ventana que recomiendas (debe existir en la tabla de costos)

ARCHIVO = "resultados_cuaderno.json"
URL = "https://github.com/edvalenciah69/portafolio/raw/refs/heads/main/p09/resultados_cuaderno.json"

st.set_page_config(page_title=TITULO, layout="wide")


def n(x, d=1):
    """Número con formato en español: 1.234,5"""
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data
def cargar():
    local = Path(__file__).parent / ARCHIVO
    if local.exists():
        return json.loads(local.read_text(encoding="utf-8"))
    with urlopen(URL, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


R = cargar()
meta = R["meta"]
costos = pd.DataFrame(R["costos"]).set_index("delta")
prueba = pd.DataFrame(R["prueba"])
difs = pd.DataFrame(R["diferencias"])
importancia = pd.DataFrame(R["importancia"]).set_index("grupo")
ventana = pd.DataFrame(R["ventana"]).set_index("elo_medio")
validacion = pd.DataFrame(R["validacion"]).set_index("modelo")
ablacion = pd.Series(R["ablacion"], name="log_loss (menor es mejor)")
ingenua = R["regla_ingenua"]

st.title(TITULO)
st.caption(f"{PARA_QUIEN} Control de tiempo: {meta['control_de_la_ventana']}. "
           f"Partidas limpias: {n(meta['filas_limpias'], 0)}.")

# La barra lateral es donde quien decide cambia las opciones.
st.sidebar.header("Opciones")
opciones_delta = list(costos.index)
delta = st.sidebar.selectbox(
    "Ventana de emparejamiento (δ)", opciones_delta,
    index=opciones_delta.index(DELTA_RECOMENDADO) if DELTA_RECOMENDADO in opciones_delta else 0,
    help="δ más grande = se ofrecen más partidas, pero menos parejas.",
)
parte = st.sidebar.selectbox("Partidas de prueba a mirar", list(prueba["parte"].unique()))
conteo = st.sidebar.radio("Qué partidas cuentan en la exactitud", ["todas", "solo decisivas"], horizontal=True)

fila = costos.loc[delta]

# Tres cifras arriba: lo que cuesta la ventana elegida.
a, b, c = st.columns(3)
a.metric("Partidas que se ofrecen", f"{n(fila['% de partidas que se ofrecen'])} %")
b.metric("Puntaje real de las blancas", n(fila["puntaje real de las blancas"], 3),
         delta=f"{n(fila['puntaje real de las blancas'] - 0.5, 3)} frente a 0,5 (parejo)", delta_color="off")
c.metric("Ventaja del jugador de más Elo",
         f"{n(fila['% gana el de más Elo'] - fila['% gana el de menos Elo'])} puntos",
         delta=f"gana {n(fila['% gana el de más Elo'])} % contra {n(fila['% gana el de menos Elo'])} %", delta_color="off")

# 1. Costos de cada ventana
st.subheader("Lo que cuesta cada ventana")
izq, der = st.columns(2)
with izq:
    st.markdown("**% de partidas que se ofrecen**")
    st.bar_chart(costos[["% de partidas que se ofrecen"]])
with der:
    st.markdown("**¿Quién gana? (% de partidas)**")
    st.bar_chart(costos[["% gana el de más Elo", "% gana el de menos Elo"]], stack=False)
st.caption("Más ventana ofrece más partidas, pero el de más Elo gana cada vez más: las partidas dejan de ser parejas.")

# 2. ¿Sirve un modelo?
st.subheader(f"¿Un modelo le gana a la regla simple? ({parte})")
vista = prueba[prueba["parte"] == parte].set_index("modelo")
izq, der = st.columns([3, 2])
with izq:
    st.bar_chart(vista[[conteo]], horizontal=True)
    st.caption(f"Exactitud (%), {conteo}. Los modelos usan Elo y control de tiempo; el de apertura agrega la apertura.")
with der:
    d = difs[difs["parte"] == parte][["modelo", "dif", "ic_inf", "ic_sup"]].rename(columns={
        "dif": "Diferencia frente a mayor Elo (puntos)", "ic_inf": "Intervalo, límite inferior", "ic_sup": "Intervalo, límite superior"})
    st.markdown("**Diferencia de exactitud frente a la regla «gana el de mayor Elo»**")
    st.dataframe(d.set_index("modelo"), use_container_width=True)
    st.caption("Si el intervalo incluye 0, no se puede afirmar que el modelo sea mejor ni peor que la regla.")

# 3. Qué pesa
st.subheader("Qué información pesa en la predicción")
izq, der = st.columns(2)
with izq:
    st.markdown("**Aumento de log_loss al desordenar cada grupo**")
    st.bar_chart(importancia[["aumento de log_loss"]], horizontal=True)
with der:
    st.markdown("**Prueba de ablación: log_loss con cada grupo de variables**")
    st.bar_chart(ablacion, horizontal=True)
st.caption("Casi todo lo aporta la diferencia de Elo; el control de tiempo y el nivel medio aportan muy poco.")

# 4. Ventana por nivel
st.subheader("Ventana de diferencia de Elo por nivel medio")
st.dataframe(ventana, use_container_width=True)
st.caption("Diferencia de Elo (blancas − negras, supuesto) en la que se ofrece la partida; la última columna es donde las blancas puntúan 0,5.")

# La decisión en tres frases: se arman con las cifras del cuaderno.
rec = costos.loc[DELTA_RECOMENDADO] if DELTA_RECOMENDADO in costos.index else fila
amplia = costos.iloc[-1]
gb = difs[(difs["parte"] == "prueba") & (difs["modelo"] == meta["modelo_elegido"])].iloc[0]
nv = difs[(difs["parte"] == "prueba, solo jugadores nuevos") & (difs["modelo"] == meta["modelo_elegido"])].iloc[0]

DECISION = [
    f"Qué recomiendo: ofrecer las partidas con la ventana {DELTA_RECOMENDADO.replace('.', ',')} y emparejar solo por diferencia de Elo, "
    "sin un modelo más complejo.",
    f"Por qué: con esa ventana se ofrece {n(rec['% de partidas que se ofrecen'])} % de las partidas y las blancas puntúan "
    f"{n(rec['puntaje real de las blancas'], 3)}. Con {costos.index[-1].replace('.', ',')} se ofrece {n(amplia['% de partidas que se ofrecen'])} %, "
    f"pero el de más Elo gana {n(amplia['% gana el de más Elo'])} % contra {n(amplia['% gana el de menos Elo'])} %. "
    f"Además, el modelo elegido no mejora la regla de mayor Elo ({n(gb['dif'], 2)} puntos de exactitud, intervalo de {n(gb['ic_inf'], 2)} a {n(gb['ic_sup'], 2)}).",
    f"Qué tan seguro estoy y qué lo cambiaría: la prueba tiene {n(meta['partidas']['prueba'], 0)} partidas, pero solo vale para el control {meta['control_de_la_ventana']}. "
    f"Con jugadores nuevos ({n(meta['partidas']['prueba, solo jugadores nuevos'], 0)} partidas) el modelo queda {n(abs(nv['dif']), 2)} puntos por debajo de la regla, "
    f"con un intervalo de {n(nv['ic_inf'], 2)} a {n(nv['ic_sup'], 2)}: no es concluyente. Cambiaría mi recomendación si otro control de tiempo o más partidas de jugadores nuevos mostraran que el modelo gana.",
]

st.subheader("La decisión en tres frases")
for frase in DECISION:
    st.markdown(f"- {frase}")

with st.expander("Regla ingenua frente al modelo"):
    st.markdown(
        f"Con la regla ingenua (umbral de {n(ingenua['umbral_dif_elo'], 0)} puntos de diferencia de Elo) quedan {n(ingenua['partidas'], 0)} partidas "
        f"y las blancas puntúan {n(ingenua['puntaje_real_blancas'], 3)}. Con la ventana del modelo quedan {n(ingenua['partidas_modelo'], 0)} partidas "
        f"y las blancas puntúan {n(ingenua['puntaje_real_blancas_modelo'], 3)}."
    )

with st.expander("Ver las tablas"):
    st.markdown("**Costos por ventana**")
    st.dataframe(costos)
    st.markdown("**Validación (todos los modelos)**")
    st.dataframe(validacion)
    st.markdown("**Prueba**")
    st.dataframe(prueba.set_index("parte"))

st.caption(f"Fuente: {FUENTE} Generado el {meta['generado']}.")
