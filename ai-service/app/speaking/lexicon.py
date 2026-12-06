"""Small German grammar layer for the offline teacher.

The phrasebook has fixed sentences. Learners ask for many more ("how do I say I want an apple", "where is the
bank", "what is key in German"), so this module builds correct sentences from a noun dictionary with gender and
plural, using the handful of frames A1/A2 learners need:

    I want / I would like X      -> Ich möchte einen Apfel          (accusative)
    I need X                     -> Ich brauche ein Taxi
    I am looking for X           -> Ich suche eine Wohnung
    I want to buy X              -> Ich möchte eine Jacke kaufen
    I have X                     -> Ich habe einen Hund
    do you have X                -> Haben Sie Milch?                 (mass nouns without article)
    can I have X                 -> Kann ich einen Kaffee haben?
    where is X                   -> Wo ist die Bank?                 (nominative)
    is there X (nearby)          -> Gibt es hier einen Supermarkt?
    how do I get to X            -> Wie komme ich zum Bahnhof?       (zu + dative: zum / zur)
    how much is X                -> Was kostet das Kleid?
    order X / X please           -> Einen Kaffee, bitte
    my X hurts                   -> Mein Rücken tut weh
    a single word                -> der Apfel

Every built sentence comes with a one-line English explanation of the grammar, like a teacher would give."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Noun:
    de: str            # singular, capitalised
    g: str             # m / f / n / pl (plural-only word)
    pl: str | None     # plural form
    mass: bool = False  # water, milk, money: no "ein" outside ordering
    order: bool = False  # can be ordered as "ein(en) X, bitte" (drinks, dishes)
    weak: str | None = None  # weak masculine nouns change outside the nominative: den Kollegen, einen Geldautomaten


# English (and common alternatives) -> noun. Keep entries correct; add freely.
_N: dict[str, Noun] = {}


def _add(names: str, de: str, g: str, pl: str | None = None, mass: bool = False, order: bool = False,
         weak: str | None = None) -> None:
    n = Noun(de, g, pl, mass, order, weak)
    for name in names.split("|"):
        _N[name] = n


# food and drink
_add("coffee", "Kaffee", "m", "Kaffee", order=True)
_add("tea", "Tee", "m", "Tees", order=True)
_add("water", "Wasser", "n", "Wasser", mass=True, order=True)
_add("sparkling water|mineral water", "Mineralwasser", "n", None, mass=True, order=True)
_add("beer", "Bier", "n", "Biere", order=True)
_add("wine|glass of wine", "Wein", "m", "Weine", order=True)
_add("red wine", "Rotwein", "m", "Rotweine", order=True)
_add("white wine", "Weißwein", "m", "Weißweine", order=True)
_add("juice", "Saft", "m", "Säfte", order=True)
_add("orange juice", "Orangensaft", "m", "Orangensäfte", order=True)
_add("apple juice", "Apfelsaft", "m", "Apfelsäfte", order=True)
_add("milk", "Milch", "f", None, mass=True)
_add("cola|coke", "Cola", "f", "Colas", order=True)
_add("hot chocolate", "heiße Schokolade", "f", None, order=True)
_add("cappuccino", "Cappuccino", "m", "Cappuccinos", order=True)
_add("espresso", "Espresso", "m", "Espressos", order=True)
_add("bread", "Brot", "n", "Brote", mass=True)
_add("bread roll|roll", "Brötchen", "n", "Brötchen", order=True)
_add("pretzel", "Brezel", "f", "Brezeln", order=True)
_add("cake|piece of cake", "Kuchen", "m", "Kuchen", order=True)
_add("croissant", "Croissant", "n", "Croissants", order=True)
_add("sandwich", "Sandwich", "n", "Sandwiches", order=True)
_add("pizza", "Pizza", "f", "Pizzen", order=True)
_add("salad", "Salat", "m", "Salate", order=True)
_add("soup", "Suppe", "f", "Suppen", order=True)
_add("ice cream", "Eis", "n", "Eis", order=True)
_add("apple", "Apfel", "m", "Äpfel")
_add("banana", "Banane", "f", "Bananen")
_add("orange", "Orange", "f", "Orangen")
_add("egg", "Ei", "n", "Eier")
_add("cheese", "Käse", "m", "Käse", mass=True)
_add("butter", "Butter", "f", None, mass=True)
_add("fish", "Fisch", "m", "Fische")
_add("chicken", "Hähnchen", "n", "Hähnchen")
_add("meat", "Fleisch", "n", None, mass=True)
_add("rice", "Reis", "m", None, mass=True)
_add("potato", "Kartoffel", "f", "Kartoffeln")
_add("sugar", "Zucker", "m", None, mass=True)
_add("salt", "Salz", "n", None, mass=True)
_add("fruit", "Obst", "n", None, mass=True)
_add("vegetables", "Gemüse", "n", None, mass=True)
_add("breakfast", "Frühstück", "n", "Frühstücke")
_add("lunch", "Mittagessen", "n", "Mittagessen")
_add("dinner", "Abendessen", "n", "Abendessen")
_add("food", "Essen", "n", None, mass=True)
_add("glass", "Glas", "n", "Gläser")
_add("cup", "Tasse", "f", "Tassen")
_add("bottle", "Flasche", "f", "Flaschen")
_add("spoon", "Löffel", "m", "Löffel")
_add("fork", "Gabel", "f", "Gabeln")
_add("knife", "Messer", "n", "Messer")
_add("plate", "Teller", "m", "Teller")
_add("menu", "Speisekarte", "f", "Speisekarten")
_add("bill|check", "Rechnung", "f", "Rechnungen")
_add("receipt", "Quittung", "f", "Quittungen")
_add("table", "Tisch", "m", "Tische")
# places
_add("station|train station|railway station", "Bahnhof", "m", "Bahnhöfe")
_add("main station|central station", "Hauptbahnhof", "m", "Hauptbahnhöfe")
_add("airport", "Flughafen", "m", "Flughäfen")
_add("bus stop", "Bushaltestelle", "f", "Bushaltestellen")
_add("subway station|metro station|underground station", "U-Bahn-Station", "f", "U-Bahn-Stationen")
_add("toilet|bathroom|restroom|washroom|loo", "Toilette", "f", "Toiletten")
_add("pharmacy|chemist|drugstore", "Apotheke", "f", "Apotheken")
_add("supermarket|grocery store", "Supermarkt", "m", "Supermärkte")
_add("hospital", "Krankenhaus", "n", "Krankenhäuser")
_add("bank", "Bank", "f", "Banken")
_add("hotel", "Hotel", "n", "Hotels")
_add("restaurant", "Restaurant", "n", "Restaurants")
_add("cafe|café|coffee shop", "Café", "n", "Cafés")
_add("bakery", "Bäckerei", "f", "Bäckereien")
_add("post office", "Post", "f", None)
_add("exit|way out", "Ausgang", "m", "Ausgänge")
_add("entrance", "Eingang", "m", "Eingänge")
_add("museum", "Museum", "n", "Museen")
_add("park", "Park", "m", "Parks")
_add("church", "Kirche", "f", "Kirchen")
_add("school", "Schule", "f", "Schulen")
_add("university", "Universität", "f", "Universitäten")
_add("library", "Bibliothek", "f", "Bibliotheken")
_add("police station", "Polizei", "f", None)
_add("city centre|city center|town centre|center|centre", "Zentrum", "n", "Zentren")
_add("beach", "Strand", "m", "Strände")
_add("market", "Markt", "m", "Märkte")
_add("shop|store", "Geschäft", "n", "Geschäfte")
_add("office", "Büro", "n", "Büros")
_add("embassy", "Botschaft", "f", "Botschaften")
_add("town hall|citizens office|registration office", "Bürgeramt", "n", "Bürgerämter")
_add("doctor's office|practice|doctors office", "Arztpraxis", "f", "Arztpraxen")
_add("gym", "Fitnessstudio", "n", "Fitnessstudios")
_add("cinema|movie theater", "Kino", "n", "Kinos")
_add("atm|cash machine|cash point", "Geldautomat", "m", "Geldautomaten", weak="Geldautomaten")
_add("petrol station|gas station", "Tankstelle", "f", "Tankstellen")
_add("street", "Straße", "f", "Straßen")
_add("city|town", "Stadt", "f", "Städte")
_add("kitchen", "Küche", "f", "Küchen")
_add("room", "Zimmer", "n", "Zimmer")
_add("single room", "Einzelzimmer", "n", "Einzelzimmer")
_add("double room", "Doppelzimmer", "n", "Doppelzimmer")
_add("apartment|flat", "Wohnung", "f", "Wohnungen")
_add("house", "Haus", "n", "Häuser")
_add("garden", "Garten", "m", "Gärten")
_add("lift|elevator", "Aufzug", "m", "Aufzüge")
_add("platform", "Gleis", "n", "Gleise")
# transport and things
_add("taxi|cab", "Taxi", "n", "Taxis")
_add("ticket", "Fahrkarte", "f", "Fahrkarten")
_add("train", "Zug", "m", "Züge")
_add("bus", "Bus", "m", "Busse")
_add("car", "Auto", "n", "Autos")
_add("bike|bicycle", "Fahrrad", "n", "Fahrräder")
_add("plane|airplane", "Flugzeug", "n", "Flugzeuge")
_add("map", "Karte", "f", "Karten")
_add("key", "Schlüssel", "m", "Schlüssel")
_add("passport", "Reisepass", "m", "Reisepässe")
_add("visa", "Visum", "n", "Visa")
_add("phone|mobile phone|mobile|cell phone|handy", "Handy", "n", "Handys")
_add("telephone", "Telefon", "n", "Telefone")
_add("charger", "Ladegerät", "n", "Ladegeräte")
_add("computer", "Computer", "m", "Computer")
_add("laptop", "Laptop", "m", "Laptops")
_add("book", "Buch", "n", "Bücher")
_add("pen", "Kugelschreiber", "m", "Kugelschreiber")
_add("bag|handbag", "Tasche", "f", "Taschen")
_add("plastic bag|carrier bag", "Tüte", "f", "Tüten")
_add("suitcase", "Koffer", "m", "Koffer")
_add("umbrella", "Regenschirm", "m", "Regenschirme")
_add("money", "Geld", "n", None, mass=True)
_add("cash", "Bargeld", "n", None, mass=True)
_add("card|credit card|bank card", "Karte", "f", "Karten")
_add("bank account|account", "Konto", "n", "Konten")
_add("job", "Job", "m", "Jobs")
_add("work", "Arbeit", "f", None, mass=True)
_add("appointment", "Termin", "m", "Termine")
_add("reservation|booking", "Reservierung", "f", "Reservierungen")
_add("medicine|medication", "Medikament", "n", "Medikamente")
_add("painkiller|pain killer|painkillers", "Schmerzmittel", "n", "Schmerzmittel")
_add("prescription", "Rezept", "n", "Rezepte")
_add("doctor", "Arzt", "m", "Ärzte")
_add("dentist", "Zahnarzt", "m", "Zahnärzte")
_add("help", "Hilfe", "f", None, mass=True)
_add("information", "Information", "f", "Informationen")
_add("wifi|wi fi|wlan|internet", "WLAN", "n", None, mass=True)
_add("password", "Passwort", "n", "Passwörter")
_add("towel", "Handtuch", "n", "Handtücher")
_add("blanket", "Decke", "f", "Decken")
_add("pillow", "Kissen", "n", "Kissen")
_add("bed", "Bett", "n", "Betten")
_add("chair", "Stuhl", "m", "Stühle")
_add("window", "Fenster", "n", "Fenster")
_add("door", "Tür", "f", "Türen")
_add("clock|watch", "Uhr", "f", "Uhren")
# clothes
_add("dress", "Kleid", "n", "Kleider")
_add("shirt", "Hemd", "n", "Hemden")
_add("t shirt|tshirt|t-shirt", "T-Shirt", "n", "T-Shirts")
_add("jacket", "Jacke", "f", "Jacken")
_add("coat", "Mantel", "m", "Mäntel")
_add("trousers|pants", "Hose", "f", "Hosen")
_add("jeans", "Jeans", "f", "Jeans")
_add("skirt", "Rock", "m", "Röcke")
_add("sweater|pullover|jumper", "Pullover", "m", "Pullover")
_add("hat", "Hut", "m", "Hüte")
_add("shoes", "Schuhe", "pl", "Schuhe")
_add("shoe", "Schuh", "m", "Schuhe")
_add("socks", "Socken", "pl", "Socken")
_add("gloves", "Handschuhe", "pl", "Handschuhe")
_add("glasses", "Brille", "f", "Brillen")
# people and animals
_add("friend", "Freund", "m", "Freunde")
_add("girlfriend", "Freundin", "f", "Freundinnen")
_add("family", "Familie", "f", "Familien")
_add("mother|mom|mum", "Mutter", "f", "Mütter")
_add("father|dad", "Vater", "m", "Väter")
_add("brother", "Bruder", "m", "Brüder")
_add("sister", "Schwester", "f", "Schwestern")
_add("son", "Sohn", "m", "Söhne")
_add("daughter", "Tochter", "f", "Töchter")
_add("child|kid", "Kind", "n", "Kinder")
_add("children|kids", "Kinder", "pl", "Kinder")
_add("baby", "Baby", "n", "Babys")
_add("husband", "Mann", "m", "Männer")
_add("wife", "Frau", "f", "Frauen")
_add("man", "Mann", "m", "Männer")
_add("woman", "Frau", "f", "Frauen")
_add("boss", "Chef", "m", "Chefs")
_add("colleague", "Kollege", "m", "Kollegen", weak="Kollegen")
_add("neighbour|neighbor", "Nachbar", "m", "Nachbarn", weak="Nachbarn")
_add("dog", "Hund", "m", "Hunde")
_add("cat", "Katze", "f", "Katzen")
# time and others
_add("time", "Zeit", "f", None, mass=True)
_add("day", "Tag", "m", "Tage")
_add("week", "Woche", "f", "Wochen")
_add("month", "Monat", "m", "Monate")
_add("year", "Jahr", "n", "Jahre")
_add("morning", "Morgen", "m", "Morgen")
_add("evening", "Abend", "m", "Abende")
_add("night", "Nacht", "f", "Nächte")
_add("weekend", "Wochenende", "n", "Wochenenden")
_add("holiday|vacation", "Urlaub", "m", "Urlaube")
_add("birthday", "Geburtstag", "m", "Geburtstage")
_add("question", "Frage", "f", "Fragen")
_add("problem", "Problem", "n", "Probleme")
_add("idea", "Idee", "f", "Ideen")
_add("love", "Liebe", "f", None, mass=True)
_add("weather", "Wetter", "n", None, mass=True)
_add("rain", "Regen", "m", None, mass=True)
_add("sun", "Sonne", "f", None)
_add("snow", "Schnee", "m", None, mass=True)
_add("music", "Musik", "f", None, mass=True)
_add("language", "Sprache", "f", "Sprachen")
_add("word", "Wort", "n", "Wörter")
_add("name", "Name", "m", "Namen", weak="Namen")
_add("address", "Adresse", "f", "Adressen")
_add("number|phone number", "Nummer", "f", "Nummern")
_add("size", "Größe", "f", "Größen")
_add("price", "Preis", "m", "Preise")
_add("rent", "Miete", "f", "Mieten")
_add("contract", "Vertrag", "m", "Verträge")
_add("form", "Formular", "n", "Formulare")
_add("head", "Kopf", "m", "Köpfe")
_add("back", "Rücken", "m", "Rücken")
_add("stomach|belly|tummy", "Bauch", "m", "Bäuche")
_add("tooth", "Zahn", "m", "Zähne")
_add("teeth", "Zähne", "pl", "Zähne")
_add("throat", "Hals", "m", "Hälse")
_add("leg", "Bein", "n", "Beine")
_add("arm", "Arm", "m", "Arme")
_add("foot", "Fuß", "m", "Füße")
_add("hand", "Hand", "f", "Hände")
_add("eye", "Auge", "n", "Augen")
_add("ear", "Ohr", "n", "Ohren")
_add("fever", "Fieber", "n", None, mass=True)
_add("cold", "Erkältung", "f", "Erkältungen")

NOUNS = _N
_PLURAL_EN = {}
for _en, _n in list(_N.items()):
    if _n.pl and _n.g != "pl":
        _PLURAL_EN.setdefault(_en + "s", _n)
        if _en.endswith(("s", "sh", "ch", "x")):
            _PLURAL_EN.setdefault(_en + "es", _n)
        if _en.endswith("y") and _en[-2:-1] not in "aeiou":
            _PLURAL_EN.setdefault(_en[:-1] + "ies", _n)
for _a, _b in [("children", "child"), ("men", "man"), ("women", "woman"), ("feet", "foot"), ("knives", "knife"),
               ("glasses of water", "water"), ("cups of coffee", "coffee"), ("potatoes", "potato")]:
    if _b in _N:
        _PLURAL_EN.setdefault(_a, _N[_b])

# words that are not nouns but are often asked for on their own
WORDS: dict[str, str] = {
    "red": "rot", "blue": "blau", "green": "grün", "yellow": "gelb", "black": "schwarz", "white": "weiß",
    "big": "groß", "small": "klein", "good": "gut", "bad": "schlecht", "beautiful": "schön", "nice": "schön",
    "cheap": "billig", "expensive": "teuer", "hot": "heiß", "cold": "kalt", "warm": "warm", "new": "neu",
    "old": "alt", "fast": "schnell", "slow": "langsam", "happy": "glücklich", "sad": "traurig", "tired": "müde",
    "hungry": "hungrig", "easy": "einfach", "difficult": "schwierig", "here": "hier", "there": "da",
    "now": "jetzt", "later": "später", "always": "immer", "never": "nie", "often": "oft", "sometimes": "manchmal",
    "why": "warum", "what": "was", "where": "wo", "when": "wann", "who": "wer", "how": "wie",
    "with": "mit", "without": "ohne", "and": "und", "but": "aber", "because": "weil", "very": "sehr",
    "left": "links", "right": "rechts", "straight on": "geradeaus", "open": "geöffnet", "closed": "geschlossen",
    "to eat": "essen", "eat": "essen", "to drink": "trinken", "drink": "trinken", "to go": "gehen", "go": "gehen",
    "to come": "kommen", "come": "kommen", "to sleep": "schlafen", "sleep": "schlafen", "to work": "arbeiten",
    "to speak": "sprechen", "speak": "sprechen", "to learn": "lernen", "learn": "lernen", "to read": "lesen",
    "read": "lesen", "to write": "schreiben", "write": "schreiben", "to buy": "kaufen", "buy": "kaufen",
    "to pay": "zahlen", "to live": "wohnen", "to see": "sehen", "to understand": "verstehen",
    "to wait": "warten", "wait": "warten", "to help": "helfen", "to love": "lieben", "to like": "mögen",
    "today": "heute", "tomorrow": "morgen", "yesterday": "gestern",
}

_DEF = {"m": "der", "f": "die", "n": "das", "pl": "die"}
_ACC_INDEF = {"m": "einen", "f": "eine", "n": "ein"}
_ACC_DEF = {"m": "den", "f": "die", "n": "das", "pl": "die"}
_NUM = {"one": 1, "a": 1, "an": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "2": 2, "3": 3, "4": 4, "5": 5}
_NUM_DE = {2: "zwei", 3: "drei", 4: "vier", 5: "fünf", 6: "sechs"}
_GENDER_EN = {"m": "masculine (der)", "f": "feminine (die)", "n": "neuter (das)", "pl": "plural (die)"}


def _np(n: Noun, case: str, definite: bool = False, count: int = 1, ordering: bool = False) -> str:
    """Noun phrase: 'einen Kaffee', 'die Toilette', 'Milch', 'zwei Kaffee'."""
    if count > 1:
        # ordering drinks: "zwei Kaffee" (the unit is implied); otherwise the real plural
        return f"{_NUM_DE.get(count, str(count))} {n.de if ordering and n.order and n.g == 'm' and n.de == 'Kaffee' else (n.pl or n.de)}"
    if n.g == "pl":
        return (_DEF["pl"] + " " + n.de) if definite else n.de
    form = n.weak if (n.weak and case != "nom") else n.de
    if definite:
        return (_DEF[n.g] if case == "nom" else _ACC_DEF[n.g]) + " " + form
    if n.mass and not ordering:
        return n.de
    if case == "nom":
        return {"m": "ein", "f": "eine", "n": "ein"}[n.g] + " " + n.de
    return _ACC_INDEF[n.g] + " " + form


_POSS_ACC = {"m": "meinen", "f": "meine", "n": "mein", "pl": "meine"}


def _np_list(rest: str, case: str, ordering: bool = False) -> tuple[str, list[Noun]] | None:
    """'a son and a daughter' -> 'einen Sohn und eine Tochter' (every part must be a known noun)."""
    parts = re.split(r"\s+and\s+|\s*,\s*", rest)
    if len(parts) < 2:
        return None
    out, nouns = [], []
    for part in parts:
        n, count, en, after = _noun_after(part.strip())
        if not n or not _whole(after):
            return None
        the = count == 1 and re.match(r"(?:the|this|that) ", part.strip()) is not None
        out.append(_np(n, case, definite=the, count=count, ordering=ordering))
        nouns.append(n)
    return (", ".join(out[:-1]) + " und " + out[-1]), nouns


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


# ------------------------------------------------------------------------------------------- parsing
_ART = r"(?:(?P<num>a|an|one|two|three|four|five|2|3|4|5|some|the|my|this|that|any|nearest|closest)\s+)?(?:(?:nearest|closest|cup of|glass of|bottle of|piece of|new|big|small|good|cheap)\s+)?"


def find_noun(text: str) -> tuple[Noun | None, int, str]:
    """Longest known noun at the start of `text` (after an article/number). Returns (noun, count, english)."""
    m = re.match(_ART, text)
    count = _NUM.get(m.group("num") or "", 1) if m else 1
    rest = text[m.end():] if m else text
    words = rest.split()
    for k in range(min(4, len(words)), 0, -1):
        cand = " ".join(words[:k])
        if cand in _N:
            return _N[cand], count, cand
        if cand in _PLURAL_EN:
            n = _PLURAL_EN[cand]
            return n, max(count, 2), cand
    return None, 1, ""


TAIL = r"(?:\s+(?:please|in german|in germany|here|nearby|near here|around here|close by|in the city|thank you|thanks|now|today))*\s*$"


@dataclass(frozen=True)
class Built:
    de: str
    explain: str      # English sentence that introduces the German


def _noun_after(rest: str) -> tuple[Noun | None, int, str, str]:
    """Noun at the start of `rest` that runs to the end (allowing a polite tail)."""
    n, count, en = find_noun(rest)
    if not n:
        return None, 1, "", ""
    after = rest[rest.find(en) + len(en):] if en in rest else ""
    return n, count, en, after


def _whole(after: str) -> bool:
    return re.fullmatch(TAIL, after) is not None


def build(content: str) -> Built | None:
    """German for an English request like 'i want an apple' / 'where is the bank' / 'order two coffees'."""
    t = " " + content.strip() + " "
    t = re.sub(r"\s+", " ", t).strip()

    frames = [
        # (regex for the frame, builder)
        (r"^(?:i )?(?:would like|want|wanna|would love|like) (?:to have |to get |to order |to eat |to drink )?(?P<r>.+)$", "want"),
        (r"^(?:i )?(?:want|would like|need|wanna) to buy (?P<r>.+)$", "buy"),
        (r"^(?:i )?(?:need|require) (?P<r>.+)$", "need"),
        (r"^(?:i am|i m|im) looking for (?P<r>.+)$", "look"),
        (r"^(?:looking for|search for|find) (?P<r>.+)$", "look"),
        (r"^(?:i )?(?:have|have got|got) (?P<r>.+)$", "have"),
        (r"^(?:do|does) (?:you|they) have (?P<r>.+)$", "do_you_have"),
        (r"^(?:have you got|are there|is there any) (?P<r>.+)$", "do_you_have"),
        (r"^(?:can|could|may) i (?:have|get|please have|please get) (?P<r>.+)$", "can_i_have"),
        (r"^(?:where is|where s|wheres|where are|where can i find|where do i find|where is there) (?P<r>.+)$", "where"),
        (r"^(?:is there|are there) (?P<r>.+)$", "is_there"),
        (r"^(?:how do i get to|how can i get to|how to get to|the way to|way to|how do i go to|how do i reach|get to|go to) (?P<r>.+)$", "get_to"),
        (r"^(?:how much is|how much are|how much does|how much do|what does|what is the price of|price of|cost of) (?P<r>.+?)(?: cost| costs)?$", "price"),
        (r"^(?:buy|purchase) (?P<r>.+)$", "buy"),
        (r"^(?:order|ask for|get|request) (?P<r>.+)$", "order"),
        (r"^(?:my) (?P<r>.+?) (?:hurts|hurt|is hurting|are hurting|aches|is paining|pains)$", "hurts"),
        (r"^i (?:have )?lost my (?P<r>.+)$", "lost"),
        (r"^i (?:have )?(?:forgot|forgotten) my (?P<r>.+)$", "forgot"),
        (r"^(?P<r>.+)$", "bare"),
    ]
    for rx, kind in frames:
        m = re.match(rx, t)
        if not m:
            continue
        rest = m.group("r")
        if kind == "hurts":
            n, count, en = find_noun(rest)
            if n and en == rest.strip():
                plural = n.g == "pl" or count > 1           # "my feet hurt" -> Meine Füße tun weh
                word_ = (n.pl or n.de) if count > 1 else n.de
                poss = "Meine" if (n.g == "f" or plural) else "Mein"
                verb = "tun" if plural else "tut"
                return Built(f"{poss} {word_} {verb} weh",
                             f"For pain you say mein or meine, the body part, then {verb} weh.")
            continue
        if kind in ("lost", "forgot"):
            n, count, en = find_noun(rest)
            if n and en == rest.strip():
                verb = "verloren" if kind == "lost" else "vergessen"
                g = "pl" if (n.g == "pl" or count > 1) else n.g
                thing = (n.pl or n.de) if count > 1 else (n.weak or n.de)
                return Built(f"Ich habe {_POSS_ACC[g]} {thing} {verb}",
                             f"For something that happened, German uses Ich habe, and {verb} goes to the end.")
            continue
        # several things: "i have a son and a daughter"
        if " and " in rest and kind in ("want", "need", "have", "do_you_have", "look", "buy", "order", "can_i_have"):
            lst = _np_list(re.sub(TAIL, "", rest), "acc", ordering=kind in ("want", "order", "can_i_have"))
            if lst:
                np_ = lst[0]
                head = {"want": "Ich möchte {}", "need": "Ich brauche {}", "have": "Ich habe {}",
                        "do_you_have": "Haben Sie {}?", "look": "Ich suche {}", "buy": "Ich möchte {} kaufen",
                        "order": "{}, bitte", "can_i_have": "Kann ich {} haben?"}[kind].format(np_)
                return Built(_cap(head), "Each thing keeps its own article: einen for der words, eine for die, ein for das.")
        n, count, en, after = _noun_after(rest)
        the = count == 1 and re.match(r"(?:the|this|that) ", rest) is not None   # "can i have the bill" -> die Rechnung
        if not n or not _whole(after):
            continue
        if kind == "want":
            np_ = _np(n, "acc", definite=the, count=count, ordering=True)
            return Built(f"Ich möchte {np_}",
                         f"To say what you want, use Ich möchte. {n.de} is {_GENDER_EN[n.g]}, so it becomes {np_}.")
        if kind == "buy":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Ich möchte {np_} kaufen",
                         "In a shop you say Ich möchte, the thing, and kaufen goes to the very end.")
        if kind == "need":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Ich brauche {np_}", f"Need is brauchen: Ich brauche {np_}.")
        if kind == "look":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Ich suche {np_}", "Looking for something is suchen, with no extra word for 'for'.")
        if kind == "have":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Ich habe {np_}", f"I have is Ich habe. {n.de} is {_GENDER_EN[n.g]}, so: {np_}.")
        if kind == "do_you_have":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Haben Sie {np_}?", "To ask a shop or a waiter, start with Haben Sie, the polite you.")
        if kind == "can_i_have":
            np_ = _np(n, "acc", definite=the, count=count, ordering=True)
            return Built(f"Kann ich {np_} haben?", "A polite request: Kann ich, the thing, and haben at the end.")
        if kind == "where":
            np_ = _np(n, "nom", definite=True)
            verb = "sind" if n.g == "pl" else "ist"
            return Built(f"Wo {verb} {np_}?", f"Where is is Wo ist. {n.de} is {_GENDER_EN[n.g]}.")
        if kind == "is_there":
            np_ = _np(n, "acc", definite=the, count=count)
            return Built(f"Gibt es hier {np_}?", "Is there ... here is Gibt es hier, and the thing takes einen, eine or ein.")
        if kind == "get_to":
            if n.g == "pl":
                continue
            prep = "zur" if n.g == "f" else "zum"
            return Built(f"Wie komme ich {prep} {n.de}?",
                         f"To ask the way, say Wie komme ich, then zum for der and das words, zur for die words.")
        if kind == "price":
            if count > 1 or n.g == "pl":
                return Built(f"Was kosten {_np(n, 'nom', definite=True) if n.g == 'pl' else 'die ' + (n.pl or n.de)}?",
                             "For the price of several things you say Was kosten.")
            return Built(f"Was kostet {_np(n, 'nom', definite=True)}?", "To ask the price, say Was kostet and the thing.")
        if kind == "order":
            if not n.order and not the:   # "X, bitte" is for food and drink ("ask for help" is not "eine Hilfe, bitte")
                continue
            if count > 1:
                return Built(f"{_cap(_np(n, 'acc', count=count, ordering=True))}, bitte",
                             "To order, just say the number, the thing and bitte.")
            np_ = _np(n, "acc", definite=the, ordering=True)
            return Built(f"{_cap(np_)}, bitte", f"To order, say the thing and bitte. {n.de} is {_GENDER_EN[n.g]}, so: {np_}.")
        if kind == "bare":
            if count > 1:
                if n.order:
                    return Built(f"{_cap(_np(n, 'acc', count=count, ordering=True))}, bitte",
                                 "To order, just say the number, the thing and bitte.")
                return Built(f"{_NUM_DE.get(count, str(count))} {n.pl or n.de}", f"The plural of {n.de} is {n.pl or n.de}.")
            return None   # a lone noun is handled by word()
    return None


def word(text: str) -> Built | None:
    """'apple' -> 'der Apfel'; 'red' -> 'rot'."""
    t = re.sub(r"^(?:the word|a|an|the|word)\s+", "", text.strip())
    t = re.sub(TAIL, "", t).strip()
    if t in _N:
        n = _N[t]
        if n.g == "pl":
            return Built(f"die {n.de}", f"{_cap(t)} is {n.de}, a plural word, so it takes die.")
        pl = f" The plural is die {n.pl}." if n.pl and n.pl != n.de else ""
        return Built(f"{_DEF[n.g]} {n.de}", f"{_cap(t)} is {n.de}, and it is {_GENDER_EN[n.g]}. Always learn it with its article.{pl}")
    if t in _PLURAL_EN:
        n = _PLURAL_EN[t]
        return Built(f"die {n.pl or n.de}", f"{_cap(t)} is die {n.pl or n.de}. One is {_DEF[n.g]} {n.de}.")
    if t in WORDS:
        return Built(WORDS[t], f"{_cap(t)} is {WORDS[t]}.")
    return None
