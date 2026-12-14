# Ajedrez: ¿se pueden armar partidas parejas antes de la primera jugada?

**Para:** equipo de producto · **De:** [Tu nombre] · **Fecha:** 15 de diciembre de 2026
**Tablero en vivo:** [enlace público de Streamlit: pendiente de desplegar]

## Qué recomiendo

Ofrecer una partida solo si el puntaje esperado de las blancas está entre 0,45 y 0,55 (δ = 0,05), calculado con el Elo de los dos jugadores y el control de tiempo. El puntaje es P(gana blancas) + 0,5 · P(tablas), así que 0,5 es una partida pareja. Con el control más común (60+0) y Elo medio de 1500, equivale a emparejar con una diferencia de Elo (blancas menos negras) de −50 a +30 puntos. En las partidas de prueba esa regla ofrece el 18,6 % y las blancas puntúan 0,489 en promedio.

## Por qué

- **Casi todo lo que se sabe antes de empezar es el Elo.** Con solo el Elo se acierta el 64,1 % de las partidas de prueba; el mejor modelo también (diferencia −0,01 puntos, intervalo de −0,30 a +0,27). El modelo no mejora en exactitud a «gana el de mayor Elo».
- **Lo que aporta el modelo son probabilidades.** Su pérdida logarítmica en validación es 0,731 contra 0,811 de las frecuencias de clase. Con ellas se puede decidir cuánta desigualdad se tolera y vigilar si las probabilidades siguen siendo correctas.
- **El control de tiempo pesa muy poco.** La diferencia de Elo pesa unas 80 veces más que el control de tiempo.
- **Las primeras jugadas no ayudan.** Conocer la apertura cambia la exactitud en −0,09 puntos (de −0,40 a +0,20). Por eso la regla no las usa: además no existen al emparejar.
- **Una regla simple casi iguala a la del modelo.** Con el mismo volumen de partidas, una diferencia fija de Elo (±41) deja a las blancas en 0,512; la del modelo, en 0,489. Las dos dejan partidas parejas. El modelo corrige la ventaja de mover primero y entrega probabilidades verificables.

## Qué tan seguro estoy

Muy seguro de que la diferencia de Elo domina. Poco seguro de que el modelo aporte algo más que la regla simple: los intervalos incluyen el cero. Solo hay un mes de datos (enero de 2013) y no se midió retención: no sé si las partidas parejas hacen que los jugadores se queden.

## Riesgos y qué vigilar

- **Jugadores nuevos:** su Elo (Glicko-2) todavía se mueve mucho y el modelo lo trata como exacto. En la subprueba de 1.078 partidas con ambos jugadores nuevos, el modelo queda 0,74 puntos por debajo de «mayor Elo» (de −1,86 a +0,28).
- **Cada mes:** calibración (pérdida logarítmica y curva de calibración), proporción de cuentas nuevas, deriva del Elo y mezcla de controles de tiempo.
- **Lo que decide producto:** el valor de δ. Menos δ, partidas más parejas pero menos ofertas y más espera; más δ, más ofertas pero más partidas ganadas por el de más Elo.

## Cómo reproducirlo desde un clon limpio

```bash
git clone <este repositorio> && cd <carpeta>
pip install -r tablero/requirements.txt   # y los requisitos del curso para correr el cuaderno
python congelar_datos.py                  # congela el dato: tablero/datos/ajedrez_congelado.csv.gz y procedencia.json
# Abrir p09_ajedrez_solucion.ipynb en Colab y ejecutar todo. La celda 4.4 guarda tablero/resultados_cuaderno.json
streamlit run tablero/tablero.py
```

| Archivo | Para qué |
|---|---|
| `p09_ajedrez_solucion.ipynb` | Cuaderno: formulación, datos, modelado y comunicación |
| `congelar_datos.py` | Baja y congela el dato con su MD5 |
| `tablero/tablero.py` | Tablero de Streamlit: reentrena el mismo modelo y lee las cifras del cuaderno |
| `tablero/resultados_cuaderno.json` | Cifras que guarda el cuaderno; el tablero verifica en vivo que coinciden |

**Fuente:** Lichess open database, partidas clasificadas de enero de 2013, <https://database.lichess.org> (CC0).
