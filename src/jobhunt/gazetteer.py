"""The names of places that ``location.py`` looks for in a posting, one line per country.

Folded (lowercase, no accents), in English, in Spanish and as each country writes its own. Checked
against the 2,362 different places of 12,539 real postings (98 boards, December 2026): with a
country missing here, a job in it does not say that it needs a visa.

A name shared by two countries goes with the one a posting is likely to mean ("Cambridge" is the
one in England, and "Cambridge, MA" says otherwise by itself), or is left out ("Guadalajara",
"Cartagena", "Victoria").
"""

from __future__ import annotations


def _table(text: str) -> dict[str, str]:
    """'ES: spain, espana' -> {'spain': 'ES', 'espana': 'ES'}"""
    return {
        name.strip(): line[:2]
        for line in text.strip().splitlines()
        for name in line[3:].split(",")
        if name.strip()
    }


COUNTRIES = _table("""
ES: spain, espana, espanya, espagne, spanien, spagna
AT: austria, osterreich, autriche
BE: belgium, belgica, belgie, belgique, belgien
BG: bulgaria
CH: switzerland, suiza, schweiz, suisse, svizzera
CY: cyprus, chipre
CZ: czech republic, czechia, republica checa, chequia
DE: germany, alemania, deutschland, allemagne, germania
DK: denmark, dinamarca, danmark
EE: estonia
FI: finland, finlandia, suomi
FR: france, francia, frankreich
GR: greece, grecia
HR: croatia, croacia, hrvatska
HU: hungary, hungria
IE: ireland, irlanda, republic of ireland
IS: iceland, islandia
IT: italy, italia, italie, italien
LI: liechtenstein
LT: lithuania, lituania
LU: luxembourg, luxemburgo
LV: latvia, letonia
MT: malta
NL: netherlands, the netherlands, paises bajos, holland, holanda, nederland, pays-bas
NO: norway, noruega, norge
PL: poland, polonia, polska, pologne
PT: portugal
RO: romania, rumania
SE: sweden, suecia, sverige
SI: slovenia, eslovenia
SK: slovakia, eslovaquia
GB: united kingdom, reino unido, great britain, gran bretana, england, inglaterra, scotland
GB: escocia, wales, gales, northern ireland, irlanda del norte
US: united states, united states of america, estados unidos, usa, puerto rico
AD: andorra
AE: united arab emirates, uae, emiratos arabes unidos
AF: afghanistan, afganistan
AL: albania
AM: armenia
AO: angola
AR: argentina
AU: australia
AZ: azerbaijan, azerbaiyan
BA: bosnia and herzegovina, bosnia & herzegovina, bosnia
BB: barbados
BD: bangladesh
BF: burkina faso
BH: bahrain, bahrein
BJ: benin
BM: bermuda
BN: brunei
BO: bolivia
BR: brazil, brasil
BS: bahamas
BW: botswana
BY: belarus, bielorrusia
CA: canada
CD: democratic republic of the congo, dr congo, congo
CI: ivory coast, cote d'ivoire, costa de marfil
CL: chile
CM: cameroon, camerun
CN: china
CO: colombia
CR: costa rica
CU: cuba
CV: cape verde, cabo verde
DO: dominican republic, republica dominicana
DZ: algeria, argelia
EC: ecuador
EG: egypt, egipto
ET: ethiopia, etiopia
GH: ghana
GI: gibraltar
GT: guatemala
HK: hong kong
HN: honduras
HT: haiti
ID: indonesia
IL: israel
IM: isle of man
IN: india
IQ: iraq
IR: iran
JM: jamaica
JO: jordan, jordania
JP: japan, japon
KE: kenya, kenia
KG: kyrgyzstan
KH: cambodia, camboya
KR: south korea, republic of korea, korea, corea del sur
KW: kuwait
KY: cayman islands, grand cayman
KZ: kazakhstan, kazajistan
LA: laos
LB: lebanon, libano
LK: sri lanka
LY: libya, libia
MA: morocco, marruecos
MC: monaco
MD: moldova, moldavia
ME: montenegro
MG: madagascar
MK: north macedonia, macedonia
MM: myanmar
MN: mongolia
MO: macau, macao
MU: mauritius, mauricio
MV: maldives
MX: mexico
MY: malaysia, malasia
MZ: mozambique
NA: namibia
NG: nigeria
NI: nicaragua
NP: nepal
NZ: new zealand, nueva zelanda
OM: oman
PA: panama
PE: peru
PH: philippines, filipinas
PK: pakistan
PY: paraguay
QA: qatar
RS: serbia
RU: russia, rusia
RW: rwanda, ruanda
SA: saudi arabia, arabia saudi, arabia saudita
SC: seychelles
SG: singapore, singapur
SN: senegal
SV: el salvador
TH: thailand, tailandia
TN: tunisia, tunez
TR: turkey, turkiye, turquia
TT: trinidad and tobago
TW: taiwan
TZ: tanzania
UA: ukraine, ucrania
UG: uganda
UY: uruguay
UZ: uzbekistan
VE: venezuela
VN: vietnam
XK: kosovo
ZA: south africa, sudafrica
ZM: zambia
ZW: zimbabwe
""")

# States and provinces: they say the country as well as its name does.
STATES = _table("""
US: alabama, alaska, arizona, arkansas, california, colorado, connecticut, delaware, florida
US: georgia, hawaii, idaho, illinois, indiana, iowa, kansas, kentucky, louisiana, maine
US: maryland, massachusetts, michigan, minnesota, mississippi, missouri, montana, nebraska
US: nevada, new hampshire, new jersey, new mexico, new york state, north carolina, north dakota
US: ohio, oklahoma, oregon, pennsylvania, rhode island, south carolina, south dakota, tennessee
US: texas, utah, vermont, virginia, washington state, west virginia, wisconsin, wyoming
CA: ontario, quebec, british columbia, alberta, manitoba, saskatchewan, nova scotia
CA: new brunswick, newfoundland
""")

CITIES = _table("""
ES: madrid, barcelona, valencia, sevilla, seville, malaga, bilbao, zaragoza, alicante, murcia
ES: palma, palma de mallorca, mallorca, las palmas, las palmas de gran canaria, gran canaria
ES: tenerife, santa cruz de tenerife, la laguna, lanzarote, fuerteventura, menorca, ibiza
ES: granada, cordoba, cadiz, jerez, jerez de la frontera, algeciras, almeria, huelva, jaen
ES: marbella, fuengirola, estepona, dos hermanas, badajoz, caceres, toledo, talavera de la reina
ES: ciudad real, albacete, cuenca, segovia, avila, salamanca, valladolid, burgos, palencia, leon
ES: ponferrada, zamora, soria, logrono, pamplona, vitoria, vitoria-gasteiz, donostia
ES: san sebastian, irun, barakaldo, getxo, zamudio, mondragon, santander, torrelavega, oviedo
ES: gijon, aviles, vigo, a coruna, la coruna, coruna, santiago de compostela, lugo, ourense
ES: orense, pontevedra, ferrol, huesca, teruel, tarragona, reus, girona, lleida, lerida, manresa
ES: terrassa, sabadell, badalona, mataro, granollers, sant cugat, sant cugat del valles
ES: l'hospitalet de llobregat, hospitalet, cornella, el prat de llobregat, esplugues, rubi
ES: viladecans, castelldefels, sitges, castellon, castello, sagunto, paterna, gandia, elche
ES: alcoy, benidorm, torrevieja, orihuela, lorca, tres cantos, alcobendas, getafe, leganes
ES: pozuelo de alarcon, las rozas, majadahonda, boadilla del monte, san sebastian de los reyes
ES: mostoles, alcorcon, fuenlabrada, parla, alcala de henares, torrejon de ardoz, coslada
ES: rivas-vaciamadrid, collado villalba, aranjuez, ceuta, melilla
PT: lisbon, lisboa, porto, oporto, braga, coimbra, aveiro, leiria, setubal, faro, funchal
FR: paris, lyon, marseille, toulouse, nice, bordeaux, lille, nantes, sophia antipolis
FR: montpellier, strasbourg, rennes, reims, grenoble, dijon, toulon, angers, le mans, brest
FR: clermont-ferrand, aix-en-provence, aix en provence, tours, limoges, amiens, metz, nancy
FR: rouen, caen, le havre, orleans, perpignan, besancon, mulhouse, avignon, annecy, cannes
FR: antibes, pau, bayonne, biarritz, la rochelle, poitiers, saint-etienne, saint-nazaire, nimes
FR: villeurbanne, boulogne-billancourt, levallois-perret, neuilly-sur-seine, montreuil
FR: saint-denis, versailles, courbevoie, nanterre, massy, saclay, la defense, corsica
DE: berlin, munich, munchen, hamburg, frankfurt, cologne, koln, stuttgart, dusseldorf, leipzig
DE: dortmund, essen, bremen, dresden, hanover, hannover, nuremberg, nurnberg, duisburg, bochum
DE: wuppertal, bielefeld, bonn, munster, mannheim, karlsruhe, augsburg, wiesbaden, aachen, kiel
DE: braunschweig, magdeburg, freiburg, mainz, lubeck, erfurt, rostock, kassel, potsdam, darmstadt
DE: heidelberg, regensburg, ingolstadt, wolfsburg, ulm, heilbronn, wurzburg, erlangen, walldorf
DE: osnabruck, oldenburg, paderborn, saarbrucken, chemnitz, jena, gottingen, koblenz, trier
DE: flensburg
IT: milan, milano, rome, roma, turin, torino, naples, napoli, bologna, florence, firenze, genoa
IT: genova, venice, venezia, verona, padua, padova, trieste, trento, bolzano, brescia, bergamo
IT: parma, modena, reggio emilia, ravenna, rimini, ferrara, pisa, livorno, siena, perugia, ancona
IT: pescara, bari, lecce, taranto, salerno, caserta, palermo, catania, messina, cagliari, monza
IT: udine, treviso, vicenza, novara, cuneo, frosinone, sardinia, sicily
NL: amsterdam, rotterdam, the hague, den haag, utrecht, eindhoven, groningen, tilburg, breda
NL: nijmegen, haarlem, arnhem, enschede, maastricht, leiden, delft, zwolle, hoofddorp, almere
BE: brussels, bruxelles, brussel, antwerp, antwerpen, ghent, gent, bruges, brugge, leuven, liege
BE: charleroi, namur, mechelen
IE: dublin, cork, galway, limerick, waterford, kilkenny
AT: vienna, wien, graz, linz, salzburg, innsbruck
CH: zurich, geneva, geneve, basel, lausanne, bern, zug, lugano, lucerne, luzern, winterthur
CH: pfaffikon
PL: warsaw, warszawa, krakow, cracow, wroclaw, gdansk, gdynia, poznan, lodz, katowice, szczecin
PL: lublin, rzeszow, bialystok
CZ: prague, praha, brno, ostrava, pilsen
DK: copenhagen, kobenhavn, aarhus, odense, aalborg
SE: stockholm, gothenburg, goteborg, malmo, uppsala, lund, linkoping, vasteras
NO: oslo, bergen, trondheim, stavanger
FI: helsinki, espoo, tampere, turku, oulu, vantaa
GR: athens, thessaloniki, heraklion, patras
HU: budapest, debrecen, szeged
RO: bucharest, cluj-napoca, cluj, timisoara, iasi, brasov, sibiu, constanta
BG: sofia, plovdiv, varna, burgas
HR: zagreb, rijeka, osijek
SK: bratislava, kosice
SI: ljubljana, maribor
EE: tallinn, tartu
LV: riga
LT: vilnius, kaunas, klaipeda
MT: valletta, sliema, st. julian's, st julian's
CY: limassol, nicosia, larnaca, paphos
LU: luxembourg city
IS: reykjavik
LI: vaduz
GB: london, manchester, edinburgh, cambridge, oxford, bristol, glasgow, belfast, birmingham, leeds
GB: liverpool, sheffield, nottingham, leicester, coventry, bradford, cardiff, swansea, newcastle
GB: newcastle upon tyne, sunderland, bishop auckland, southampton, portsmouth, plymouth, exeter
GB: bath, brighton, reading, milton keynes, luton, northampton, norwich, ipswich, cheltenham
GB: swindon, derby, stoke-on-trent, wolverhampton, aberdeen, dundee, inverness, slough, watford
GB: guildford, croydon, bournemouth
US: new york, new york city, nyc, san francisco, sf, bay area, silicon valley, chicago, boston
US: seattle, austin, los angeles, miami, palo alto, mountain view, menlo park, sunnyvale, san jose
US: santa clara, san mateo, redwood city, cupertino, oakland, sacramento, san diego, irvine
US: santa monica, denver, boulder, atlanta, dallas, fort worth, houston, san antonio, washington
US: philadelphia, pittsburgh, princeton, stamford, greenwich, jersey city, hoboken, brooklyn
US: salt lake city, phoenix, scottsdale, tucson, las vegas, portland, minneapolis, milwaukee
US: detroit, ann arbor, cleveland, columbus, cincinnati, indianapolis, kansas city, st. louis
US: st louis, nashville, memphis, charlotte, raleigh, durham, orlando, tampa, west palm beach
US: jacksonville, new orleans, baltimore, omaha, honolulu, san juan
CA: toronto, montreal, vancouver, waterloo, ottawa, calgary, edmonton, winnipeg, halifax
CA: mississauga, oakville, burnaby, kitchener, quebec city
MX: mexico city, ciudad de mexico, cdmx, monterrey, tijuana, queretaro
BR: sao paulo, rio de janeiro, belo horizonte, brasilia, curitiba, porto alegre, florianopolis
BR: recife, campinas
AR: buenos aires
CL: santiago
CO: bogota, medellin, cali
PE: lima
UY: montevideo
EC: quito, guayaquil
VE: caracas
PA: panama city
GT: guatemala city
DO: santo domingo
SG: singapore
JP: tokyo, osaka, yokohama, nagoya, kyoto, fukuoka
CN: shanghai, beijing, shenzhen, guangzhou, hangzhou, chengdu, nanjing, wuhan, xi'an, suzhou
KR: seoul, busan
TW: taipei, taichung, hsinchu, kaohsiung
IN: bangalore, bengaluru, mumbai, hyderabad, pune, delhi, new delhi, gurgaon, gurugram, noida
IN: chennai, kolkata, ahmedabad, gift city
AU: sydney, melbourne, brisbane, perth, adelaide, canberra
NZ: auckland, wellington, christchurch
TH: bangkok
VN: ho chi minh city, hanoi
MY: kuala lumpur
ID: jakarta, bali
PH: manila, makati, cebu
PK: karachi, lahore, islamabad
BD: dhaka
LK: colombo
AE: dubai, abu dhabi, sharjah
SA: riyadh, jeddah
QA: doha
KW: kuwait city
BH: manama
OM: muscat
IL: tel aviv, jerusalem, haifa, herzliya, ramat gan, raanana
JO: amman
LB: beirut
TR: istanbul, ankara, izmir
EG: cairo, alexandria
MA: casablanca, rabat, marrakesh, tangier
TN: tunis
ZA: cape town, johannesburg, pretoria, durban
NG: lagos, abuja
KE: nairobi
GH: accra
CI: abidjan
SN: dakar
RW: kigali
UA: kyiv, kiev, lviv, kharkiv, odesa
RS: belgrade, novi sad
BA: sarajevo
AL: tirana
MK: skopje
ME: podgorica
MD: chisinau
XK: pristina
BY: minsk
RU: moscow, saint petersburg, st petersburg
GE: tbilisi
AM: yerevan
AZ: baku
KZ: almaty, astana
UZ: tashkent
""")

EU_COUNTRIES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE",
    "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}  # fmt: skip
# EU citizens can also work without a visa in the EEA and Switzerland.
FREE_MOVEMENT = EU_COUNTRIES | {"NO", "IS", "LI", "CH"}
EUROPE = FREE_MOVEMENT | {"GB", "UA", "RS", "BA", "AL", "MK", "ME", "MD", "TR"}
_NORTH_AMERICA = {"US", "CA", "MX"}
_LATAM = {"MX", "BR", "AR", "CL", "CO", "PE", "UY"}
_ASIA = {"SG", "HK", "JP", "CN", "IN", "KR", "TW", "PH"}
_GULF = {"AE", "SA", "QA", "KW", "BH", "OM"}
_AFRICA = {"ZA", "NG", "KE", "EG", "MA", "GH"}

# region -> set of countries it can be satisfied in ("*" = anywhere)
REGIONS: dict[str, set[str]] = {
    "eu": EU_COUNTRIES, "ue": EU_COUNTRIES, "european union": EU_COUNTRIES,
    "union europea": EU_COUNTRIES, "europe": EUROPE, "europa": EUROPE, "emea": EUROPE,
    "eea": FREE_MOVEMENT, "dach": {"DE", "AT", "CH"}, "benelux": {"BE", "NL", "LU"},
    "nordics": {"DK", "SE", "NO", "FI", "IS"}, "scandinavia": {"DK", "SE", "NO"},
    "baltics": {"EE", "LV", "LT"}, "iberia": {"ES", "PT"}, "cet": EUROPE, "cest": EUROPE,
    "latam": _LATAM, "latin america": _LATAM, "south america": _LATAM - {"MX"},
    "north america": _NORTH_AMERICA, "americas": _NORTH_AMERICA | _LATAM,
    "amer": _NORTH_AMERICA | _LATAM, "apac": _ASIA | {"AU", "NZ"}, "apj": _ASIA | {"AU", "NZ"},
    "apjc": _ASIA | {"AU", "NZ"}, "anz": {"AU", "NZ"}, "asia": _ASIA,
    "middle east": _GULF | {"IL", "JO", "LB"}, "gcc": _GULF, "mena": _GULF | {"EG", "MA"},
    "africa": _AFRICA,
    "worldwide": {"*"}, "anywhere": {"*"}, "global": {"*"}, "international": {"*"},
}  # fmt: skip

# Case-sensitive abbreviations (only matched in UPPER CASE to avoid "us", "in", "or"...). Of the
# states, the ones whose code is not an everyday word (IN, ME, OR, ID, LA, AR, DE are left out).
ABBREVIATIONS = _table("""
US: US, USA, U.S., U.S.A., U.S.A, NY, CA, MA, IL, TX, WA, NJ, CO, GA, PA, FL, DC, CT, VA, NC, MN
US: OH, MI, UT, AZ, OR, MD, HI, KS, KY, NM, NV, OK, TN, WI, WV, SC, SD, ND, MT, MO, IA, AL, AK, MS
US: NH, VT, WY, RI, NE
GB: UK, U.K., GBR
AE: UAE
CA: CAN
MX: MEX
ES: ESP
""")
# The code of a country, where it cannot be the one of a state: "DE-Berlin", "Pontevedra, ES".
CODES = set(COUNTRIES.values())
CODES_AT_THE_END = CODES - set(ABBREVIATIONS) - {"IN", "ME", "ID", "LA", "AR", "DE"}
CODES_AT_THE_START = CODES - set(ABBREVIATIONS)
