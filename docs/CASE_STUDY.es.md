[← README](../README.es.md) &nbsp;·&nbsp; [In English](CASE_STUDY.md)

# Lo que dice una oferta y lo que quiere decir

Una búsqueda por palabras encuentra *Madrid*, *remote* y *French* en una oferta. No sabe si Madrid es el sitio o uno de siete, si *remote* es remoto desde aquí, ni si el francés es obligatorio o un plus. La nota depende de saberlo, así que estas son las cosas que las reglas tuvieron que aprender.

Los ejemplos son para la [persona de la demo](../profile.example.yaml): vive en Madrid, puede trabajar en toda la UE y habla español e inglés. Una [prueba](../tests/test_case_study.py) lee esta página y comprueba cada línea.

## 1. Un sitio es más que su nombre

| Dice | Qué es |
|---|---|
| `Remote - EU` | **Posible.** Desde casa |
| `US-Remote` | **Pide visado.** En remoto, pero no desde aquí |
| `San Francisco, CA` | **Pide visado.** CA es California |
| `Toronto, ON, CA` | **Pide visado.** Y aquí CA es Canadá |
| `Tres Cantos` | **Posible.** Está en España, aunque no lo diga |
| `Lisbon or Madrid` | **Madrid.** Una de dos sí es poder elegir |
| `London, Madrid, Montreal, Bangalore, Singapore, Hong Kong, Warsaw` | **Posible,** pero no Madrid: siete sitios son ninguno en concreto |
| `Hybrid; Austin, TX` | **Pide visado.** *Hybrid* es cómo se trabaja, no dónde |
| `Remote; New York, NY; Seattle, WA` | **Pide visado.** En remoto, desde Estados Unidos |

## 2. Un idioma se exige, o no

| Dice | Exige |
|---|---|
| `Sales Intern, French Market (6 months)` | **Francés,** y nadie ha escrito *fluent* |
| `We are the leader in the German market` | **Nada.** En el título un mercado es el trabajo; aquí es donde vende la empresa |
| `Bilingual French/German` | **Francés, alemán** |
| `Fluent in French, Spanish, or German` | **Francés o español o alemán.** Con uno basta, y esta persona habla español |
| `French is mandatory at a fluent level` | **Francés** |
| `You are fluent in English (no French required)` | **Inglés** |
| `Fluent in English and Danish, other languages are a plus` | **Inglés, danés** |
| `Native speakers of French are preferred. German a bonus.` | **Nada** |
| `Se valora el francés` | **Nada** |
| `We are a cloud native company based in the French Quarter of the story` | **Nada,** aunque lleva *native* y *French* |

## 3. Un puesto tiene parientes

Buscando *software engineer*:

| El título | ¿Lo es? |
|---|---|
| `Software Engineering Intern` | **Sí** |
| `Hardware Engineer Intern` | **No** |
| `Engine Room Technician` | **No,** y empieza por las mismas letras |

## 4. Una oferta tiene muchas fechas, y una es la del trabajo

| Dice | Cuándo es el trabajo |
|---|---|
| `Summer Analyst Program 2027` | **De junio a septiembre de 2027** |
| `2026 Summer Internship` | **De junio a septiembre de 2026.** Ya ha pasado, así que se va fuera |
| `It starts in January or July 2027` | **Enero de 2027 o julio de 2027** |
| `Starting January 2027, six months (until June 2027)` | **Enero de 2027.** La otra es cuándo acaba |
| `Applications close on 31 January 2027` | **No lo dice.** Ese es el plazo |
| `You will graduate in June 2028` | **No lo dice.** Esos son los estudios |
| `Founded in June 2015, we have offices in five cities` | **No lo dice** |
| `You will make an immediate impact` | **No lo dice.** Nadie empieza ya |

De qué es una fecha lo decide la palabra más cercana: *start*, *internship* y *programme* a un lado; *deadline*, *graduate* y *founded* al otro.

Hasta diciembre de 2026 valía cualquier fecha, y nadie se dio cuenta, porque lo que hacía era esconder ofertas. Unas prácticas en Madrid sacaban **89.** Con una frase más, `Applications close on 31 January 2027`, sacaban 40: el plazo se tomaba por el comienzo, y en enero esta persona solo puede trabajar desde casa. *An immediate impact* hacía lo mismo. Ninguna oferta lo delató. Salió al releer las reglas con frases inventadas, porque una oferta que no aparece no se echa de menos.

## 5. Hay datos que no dan puntos

Deciden. La persona de la demo estudia hasta finales de mayo, y hasta entonces solo puede trabajar desde casa. Estas son unas prácticas reales en Madrid que empiezan en febrero:

| Las mismas prácticas | Nota |
|---|---|
| En remoto | **85** |
| Presenciales | **40,** lo máximo que pueden sacar |

Presenciales no son una opción peor: no son una opción. Quitarles puntos las dejaría casi en lo alto de la lista, así que lo que reciben es un tope, y el motivo por escrito. Un idioma que no hablas y un tipo de contrato que no buscas funcionan igual.

## 6. Lo que cambiaron doce ofertas reales

Las primeras reglas, del 7 de octubre de 2026, se probaron con ofertas inventadas, y esas dicen lo que esperas que digan. Al día siguiente se encontraron con las de verdad, de los tablones públicos. Casi toda esta página sale de ahí: las listas largas de sitios, los idiomas, los parientes de un puesto y el tope. Doce de esas ofertas son ahora [parte de las pruebas](../tests/test_scoring_real.py).

También enseñaron que el sitio pesaba demasiado poco. En unas mismas prácticas, Madrid valía más o menos un 5 % más que Ámsterdam. Ahora es así:

| Las mismas prácticas en | Nota |
|---|---|
| Madrid | **100** |
| Barcelona | **88** |
| Remoto desde España | **82** |
| Ámsterdam | **71** |

Y que iba lento: puntuar 13.000 ofertas llevaba unos veinte minutos, porque les quitaba los acentos a las mismas palabras una y otra vez. Ahora se acuerda de ellas.

Al escribir esta página apareció una más. Hong Kong está en la lista de países y, junto a una lista de ciudades, se tomaba por el país de todas: una oferta con Madrid entre siete sitios se leía como una de Asia. Ya tiene su prueba.

## 7. Lo que cambiaron doce mil ofertas reales

Doce ofertas son pocas. El 29 de diciembre de 2026 las reglas leyeron todo lo que 95 empresas tenían ese día en sus tablones, **12.539 ofertas,** y cada respuesta que sonaba rara se comparó con su oferta.

De las 25 que la persona de la demo habría leído primero, **6 pedían visado,** y la nota no lo sabía:

| Lo que dice el tablón | Lo que se entendió | Dónde es |
|---|---|---|
| `In-Office` y `Austin, TX` | Un sitio que se llama In-Office | Austin |
| `São Paulo, Brazil` y `Remote` | Remoto desde cualquier parte | Remoto desde Brasil |
| `Intern - London`, y cuatro oficinas con Varsovia entre ellas | Varsovia, en la UE | Londres |

En todo el montón había 889 como esas. Otras 541 pedían un idioma que esta persona no habla y había pasado inadvertido, casi siempre porque la propia oferta está escrita en él. Y tres prácticas que acaban en junio o en septiembre se tomaban por unas que empiezan entonces.

También funciona al revés: 22 ofertas ya no dicen que hace falta un idioma que solo suma, o que es uno entre varios. En total se movieron 408 notas y 12.131 son las mismas que antes.

Leerlas todas llevaba más de un minuto y medio, y ahora lleva 26 segundos: la mayoría de las palabras no están en una oferta, y eso se ve antes que dónde están. La versión rápida y la lenta dan las mismas 12.539 notas.

Siete de los 102 tablones habían cerrado o estaban vacíos. Cuatro de esas empresas solo habían cambiado de proveedor, así que ahora [`check-boards`](usage.md#2-discover-offers-and-keep-the-company-list-healthy) las busca en los otros y da su línea nueva.

## 8. Los borradores también hay que leerlos

Las cartas solo se habían escrito para la docena de ofertas de la demo, y parecían bien. Así que la misma persona escribió a todo el mundo: **17.870 ofertas de 154 tablones,** en inglés y en español. Son 35.740 cartas, y algunas decían cosas que no eran verdad:

| Lo que decía la carta | En cuántas | Lo que era |
|---|---|---|
| «Anteriormente, como…» | 4.967 | El trabajo que tiene ahora |
| «Disponible desde octubre de 2026» | 5.364 | Octubre ya había pasado |
| Las clases de matemáticas, y no el trabajo de ingeniería | 15.018 | La oferta pedía «comunicación», como casi todas |

Ahora «anteriormente» es solo para lo que fue antes, y un periodo que ya ha empezado empieza «ahora». La carta cuenta la última experiencia, salvo que otra diga claramente más a ese puesto, y una habilidad blanda cuenta la cuarta parte que una como Python. En las mismas cartas, las dos primeras son cero y las clases salen en 568.

El CV también tenía una promesa que cumplir. «Una página» era verdad para la persona de la demo y mentira para cualquiera con dos trabajos y tres proyectos que contar. Ahora manda la página: se quedan fuera las líneas que menos importan, y se dice cuáles.

## Lo que todavía no sabe

- **Ciudades que no están en su lista.** Dice que no las conoce, en vez de adivinar, salvo si todo lo de alrededor pide visado.
- **Quién ayuda con el visado.** Los calcula por país. Si una empresa se ofrece a tramitarlo, no se entera.
- **Formas raras de decir las cosas.** Las reglas buscan frases, y siempre habrá quien escriba otra.

La nota decide qué leer primero, no qué pensar. [Más límites](limitations-and-ethics.md), en inglés.
