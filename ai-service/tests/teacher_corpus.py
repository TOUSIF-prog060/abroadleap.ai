"""Evaluation corpus for the speaking teacher: >1000 learner turns the way they arrive from speech recognition.

Every case says what a good teacher must do, independently of how the teacher is implemented:
  * teach   - the phrase the learner should be asked to repeat (any of the accepted German answers;
              an entry ending in "*" accepts any phrase starting with it)
  * intent  - small talk / help: the reply must contain one of the markers and (usually) not start a drill
  * flow    - several turns: what must happen after the learner was given a phrase to repeat

Noise is added the way a browser recogniser produces it: lower case, no punctuation, fillers ("um", "okay anna"),
"how do i will say", "see" for "say", "germany" for "german", "by" for "buy". Deterministic (seeded)."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

# --------------------------------------------------------------------------------------------- what to say
# (English ways to put it, accepted German)
SAY: list[tuple[list[str], list[str]]] = [
    (["hello", "hi"], ["Hallo", "Guten Tag"]),
    (["good morning"], ["Guten Morgen"]),
    (["good evening"], ["Guten Abend"]),
    (["good night"], ["Gute Nacht"]),
    (["goodbye", "bye bye"], ["Auf Wiedersehen", "Tschüss"]),
    (["see you later", "see you soon"], ["Bis später", "Bis bald"]),
    (["see you tomorrow"], ["Bis morgen"]),
    (["how are you"], ["Wie geht es dir?", "Wie geht es Ihnen?", "Wie geht's?"]),
    (["i'm fine thanks", "i am good thank you"], ["Mir geht es gut, danke", "Gut, danke"]),
    (["thank you", "thanks"], ["Danke schön", "Danke"]),
    (["thank you very much", "thanks a lot"], ["Vielen Dank", "Danke schön"]),
    (["you're welcome"], ["Bitte schön", "Gern geschehen"]),
    (["excuse me"], ["Entschuldigung", "Entschuldigen Sie"]),
    (["i am sorry", "sorry"], ["Entschuldigung", "Es tut mir leid"]),
    (["yes"], ["Ja"]),
    (["no"], ["Nein"]),
    (["i don't understand"], ["Ich verstehe das nicht", "Ich verstehe nicht"]),
    (["can you speak slowly", "please speak more slowly"], ["Können Sie bitte langsamer sprechen?"]),
    (["can you repeat that please"], ["Können Sie das bitte wiederholen?"]),
    (["do you speak english"], ["Sprechen Sie Englisch?"]),
    (["i speak a little german"], ["Ich spreche ein bisschen Deutsch"]),
    (["what does that mean"], ["Was bedeutet das?"]),
    (["my name is"], ["Ich heiße*", "Mein Name ist*"]),
    (["what is your name"], ["Wie heißt du?", "Wie heißen Sie?"]),
    (["nice to meet you"], ["Freut mich", "Schön, Sie kennenzulernen"]),
    (["where are you from"], ["Woher kommst du?", "Woher kommen Sie?"]),
    (["i am from india", "i come from india"], ["Ich komme aus Indien"]),
    (["i live in berlin"], ["Ich wohne in Berlin"]),
    (["where do you live"], ["Wo wohnst du?", "Wo wohnen Sie?"]),
    (["how old are you"], ["Wie alt bist du?", "Wie alt sind Sie?"]),
    (["i am learning german"], ["Ich lerne Deutsch"]),
    (["i am a student"], ["Ich bin Student", "Ich bin Studentin"]),
    (["i am a teacher"], ["Ich bin Lehrer", "Ich bin Lehrerin"]),
    (["i am an engineer"], ["Ich bin Ingenieur", "Ich bin Ingenieurin"]),
    (["i am married"], ["Ich bin verheiratet"]),
    (["i have two children"], ["Ich habe zwei Kinder"]),
    (["i have a brother"], ["Ich habe einen Bruder"]),
    (["i have a sister"], ["Ich habe eine Schwester"]),
    (["i have a dog"], ["Ich habe einen Hund"]),
    (["i have a cat"], ["Ich habe eine Katze"]),
    (["what do you do for work", "what is your job"], ["Was machst du beruflich?", "Was machen Sie beruflich?"]),
    (["i don't know"], ["Ich weiß nicht", "Ich weiß es nicht"]),
    (["wait a moment", "one moment please"], ["Einen Moment, bitte", "Moment, bitte"]),
    (["i need a doctor"], ["Ich brauche einen Arzt"]),
    (["i am sick", "i am ill"], ["Ich bin krank"]),
    (["i have a headache", "my head hurts"], ["Ich habe Kopfschmerzen", "Mein Kopf tut weh"]),
    (["my stomach hurts", "i have a stomach ache"], ["Ich habe Bauchschmerzen", "Mein Bauch tut weh"]),
    (["my back hurts"], ["Ich habe Rückenschmerzen", "Mein Rücken tut weh"]),
    (["i have a fever"], ["Ich habe Fieber"]),
    (["i have a cold"], ["Ich bin erkältet", "Ich habe eine Erkältung"]),
    (["where is the toilet", "where is the bathroom"], ["Wo ist die Toilette?"]),
    (["where is the train station", "where is the station"], ["Wo ist der Bahnhof?"]),
    (["where is the pharmacy"], ["Wo ist die Apotheke?"]),
    (["where is the supermarket"], ["Wo ist der Supermarkt?"]),
    (["where is the bus stop"], ["Wo ist die Bushaltestelle?"]),
    (["where is the hospital"], ["Wo ist das Krankenhaus?"]),
    (["where is the bank"], ["Wo ist die Bank?"]),
    (["where is the hotel"], ["Wo ist das Hotel?"]),
    (["where is the restaurant"], ["Wo ist das Restaurant?"]),
    (["where is the post office"], ["Wo ist die Post?"]),
    (["where is the exit"], ["Wo ist der Ausgang?"]),
    (["where is the airport"], ["Wo ist der Flughafen?", "Wie komme ich zum Flughafen?"]),
    (["is there a supermarket nearby", "is there a supermarket near here"], ["Gibt es hier einen Supermarkt?"]),
    (["how do i get to the station"], ["Wie komme ich zum Bahnhof?"]),
    (["how do i get to the airport"], ["Wie komme ich zum Flughafen?"]),
    (["how much is this", "how much does it cost"], ["Was kostet das?"]),
    (["how much is the dress"], ["Was kostet das Kleid?"]),
    (["how much does the ticket cost"], ["Was kostet die Fahrkarte?", "Was kostet das Ticket?"]),
    (["i want a coffee", "i would like a coffee", "a coffee please"],
     ["Ich möchte einen Kaffee", "Einen Kaffee, bitte", "Ich hätte gern einen Kaffee"]),
    (["i would like a tea", "a tea please"], ["Ich möchte einen Tee", "Einen Tee, bitte", "Ich hätte gern einen Tee"]),
    (["i want water", "a glass of water please"], ["Ich möchte ein Wasser", "Ich möchte Wasser", "Ein Wasser, bitte",
                                                   "Ein Glas Wasser, bitte"]),
    (["i would like a beer"], ["Ich möchte ein Bier", "Ein Bier, bitte", "Ich hätte gern ein Bier"]),
    (["i want an apple"], ["Ich möchte einen Apfel"]),
    (["i want to buy a dress"], ["Ich möchte ein Kleid kaufen", "Ich suche ein Kleid"]),
    (["i want to buy shoes"], ["Ich möchte Schuhe kaufen", "Ich suche Schuhe"]),
    (["i want to buy a jacket"], ["Ich möchte eine Jacke kaufen"]),
    (["i need a taxi"], ["Ich brauche ein Taxi"]),
    (["i need a room"], ["Ich brauche ein Zimmer"]),
    (["i need help"], ["Ich brauche Hilfe", "Können Sie mir helfen?", "Hilfe!"]),
    (["i need a ticket"], ["Ich brauche eine Fahrkarte", "Ich brauche ein Ticket"]),
    (["a table for two please"], ["Einen Tisch für zwei, bitte"]),
    (["the bill please", "can i have the bill"], ["Ich möchte bitte zahlen", "Die Rechnung, bitte", "Kann ich die Rechnung haben?"]),
    (["the menu please"], ["Die Speisekarte, bitte"]),
    (["can i pay by card"], ["Kann ich mit Karte zahlen?"]),
    (["i will pay cash"], ["Ich zahle bar"]),
    (["it is delicious", "it tastes good"], ["Das schmeckt sehr gut", "Das ist lecker"]),
    (["i am vegetarian"], ["Ich bin Vegetarier", "Ich bin Vegetarierin"]),
    (["i am hungry"], ["Ich habe Hunger"]),
    (["i am thirsty"], ["Ich habe Durst"]),
    (["do you have milk"], ["Haben Sie Milch?"]),
    (["do you have bread"], ["Haben Sie Brot?"]),
    (["can i try it on"], ["Kann ich das anprobieren?"]),
    (["it's too expensive"], ["Das ist zu teuer"]),
    (["i'll take it"], ["Ich nehme es"]),
    (["i'm just looking"], ["Ich schaue nur"]),
    (["when do you open"], ["Wann haben Sie geöffnet?", "Wann öffnen Sie?"]),
    (["a ticket to berlin"], ["Eine Fahrkarte nach Berlin, bitte"]),
    (["a return ticket"], ["Hin und zurück, bitte"]),
    (["which platform does the train leave from"], ["Von welchem Gleis fährt der Zug?"]),
    (["when does the next train leave"], ["Wann fährt der nächste Zug?"]),
    (["the train is late"], ["Der Zug hat Verspätung"]),
    (["i am lost"], ["Ich habe mich verlaufen"]),
    (["is it far"], ["Ist es weit?"]),
    (["what time is it"], ["Wie spät ist es?"]),
    (["can you help me"], ["Können Sie mir helfen?"]),
    (["call the police"], ["Rufen Sie die Polizei!"]),
    (["i would like to make an appointment"], ["Ich möchte einen Termin machen"]),
    (["i have a job interview"], ["Ich habe ein Vorstellungsgespräch"]),
    (["i want to work in germany"], ["Ich möchte in Deutschland arbeiten"]),
    (["i want to become a nurse"], ["Ich möchte Pflegefachkraft werden"]),
    (["i work in a hospital"], ["Ich arbeite in einem Krankenhaus"]),
    (["i have two years of experience"], ["Ich habe zwei Jahre Erfahrung"]),
    (["i like it"], ["Das gefällt mir"]),
    (["i love you"], ["Ich liebe dich"]),
    (["i miss you"], ["Ich vermisse dich"]),
    (["i am tired"], ["Ich bin müde"]),
    (["i am happy"], ["Ich bin glücklich"]),
    (["no problem"], ["Kein Problem"]),
    (["of course"], ["Natürlich"]),
    (["happy birthday"], ["Alles Gute zum Geburtstag"]),
    (["good luck"], ["Viel Glück"]),
    (["have a nice day"], ["Einen schönen Tag noch"]),
    (["congratulations"], ["Herzlichen Glückwunsch"]),
    (["merry christmas"], ["Frohe Weihnachten"]),
    (["cheers"], ["Prost"]),
    (["enjoy your meal"], ["Guten Appetit"]),
    (["it's cold"], ["Es ist kalt"]),
    (["how is the weather"], ["Wie ist das Wetter?"]),
    (["i want to open a bank account"], ["Ich möchte ein Konto eröffnen"]),
    (["i am looking for an apartment"], ["Ich suche eine Wohnung"]),
    (["i am looking for a job"], ["Ich suche eine Arbeit", "Ich suche einen Job", "Ich suche eine Stelle", "Ich suche Arbeit"]),
    (["how much is the rent"], ["Wie hoch ist die Miete?", "Was kostet die Miete?"]),
    (["i have a reservation"], ["Ich habe eine Reservierung", "Ich habe ein Zimmer reserviert"]),
    (["what is this"], ["Was ist das?"]),
    (["i agree"], ["Ich bin einverstanden", "Einverstanden"]),
    (["let's go"], ["Los geht's", "Gehen wir"]),
    (["welcome"], ["Willkommen"]),
    (["good afternoon"], ["Guten Tag"]),
]

# --------------------------------------------------------------------------------------------- what to do
ACT: list[tuple[list[str], list[str]]] = [
    (["order a coffee", "ask for a coffee"], ["Einen Kaffee, bitte", "Ich möchte einen Kaffee", "Ich hätte gern einen Kaffee"]),
    (["order a beer"], ["Ein Bier, bitte", "Ich möchte ein Bier", "Ich hätte gern ein Bier"]),
    (["order tea"], ["Einen Tee, bitte", "Ich möchte einen Tee", "Ich hätte gern einen Tee"]),
    (["order two coffees"], ["Zwei Kaffee, bitte", "Ich möchte zwei Kaffee", "Ich hätte gern zwei Kaffee"]),
    (["ask for water"], ["Ein Wasser, bitte", "Ich möchte ein Wasser", "Kann ich ein Wasser haben?"]),
    (["ask for the bill", "pay the bill"], ["Ich möchte bitte zahlen", "Die Rechnung, bitte"]),
    (["ask for the menu"], ["Die Speisekarte, bitte"]),
    (["introduce myself"], ["Ich heiße*", "Mein Name ist*"]),
    (["ask someone's name", "ask someone for their name"], ["Wie heißt du?", "Wie heißen Sie?"]),
    (["say goodbye politely"], ["Auf Wiedersehen"]),
    (["ask for help"], ["Können Sie mir helfen?"]),
    (["ask the price", "ask how much something costs"], ["Was kostet das?"]),
    (["book a table"], ["Einen Tisch für zwei, bitte", "Ich möchte einen Tisch reservieren"]),
    (["book a room"], ["Ich habe ein Zimmer reserviert", "Ich möchte ein Zimmer buchen", "Ich möchte ein Zimmer reservieren"]),
    (["buy a train ticket", "buy a ticket"], ["Eine Fahrkarte nach Berlin, bitte", "Ich möchte eine Fahrkarte kaufen"]),
    (["make a doctor's appointment", "make an appointment"], ["Ich möchte einen Termin machen"]),
    (["ask where the toilet is"], ["Wo ist die Toilette?"]),
    (["apologize"], ["Entschuldigung", "Es tut mir leid"]),
    (["thank someone"], ["Danke schön", "Vielen Dank", "Danke"]),
    (["greet someone"], ["Hallo", "Guten Tag"]),
    (["pay by card"], ["Kann ich mit Karte zahlen?"]),
    (["ask someone to speak slowly"], ["Können Sie bitte langsamer sprechen?"]),
    (["tell someone i don't understand"], ["Ich verstehe das nicht", "Ich verstehe nicht"]),
    (["order food"], ["Ich hätte gern*", "Ich möchte*"]),
    (["say i am vegetarian"], ["Ich bin Vegetarier", "Ich bin Vegetarierin"]),
    (["ask what time it is"], ["Wie spät ist es?"]),
    (["call a taxi"], ["Ich brauche ein Taxi"]),
    (["ask for a bag"], ["Eine Tüte, bitte"]),
    (["wish someone happy birthday"], ["Alles Gute zum Geburtstag"]),
    (["ask for directions"], ["links, rechts, geradeaus", "Wie komme ich*", "Entschuldigung, wie komme ich*"]),
    (["ask if it is far"], ["Ist es weit?"]),
    (["say my age"], ["Ich bin zwanzig Jahre alt", "Ich bin*Jahre alt"]),
    (["buy a dress"], ["Ich möchte ein Kleid kaufen", "Ich suche ein Kleid"]),
    (["try on clothes"], ["Kann ich das anprobieren?"]),
    (["ask for a bigger size"], ["Haben Sie das eine Nummer größer?"]),
    (["ask where the station is"], ["Wo ist der Bahnhof?"]),
    (["check in at the hotel"], ["Ich habe ein Zimmer reserviert", "Ich möchte einchecken"]),
    (["say i am lost"], ["Ich habe mich verlaufen"]),
    (["ask someone how they are"], ["Wie geht es dir?", "Wie geht es Ihnen?"]),
    (["say i speak a little german"], ["Ich spreche ein bisschen Deutsch"]),
]

# --------------------------------------------------------------------------------------------- single words
WORDS: list[tuple[str, list[str]]] = [
    ("apple", ["der Apfel"]), ("book", ["das Buch"]), ("car", ["das Auto"]), ("house", ["das Haus"]),
    ("dog", ["der Hund"]), ("cat", ["die Katze"]), ("milk", ["die Milch"]), ("chair", ["der Stuhl"]),
    ("window", ["das Fenster"]), ("door", ["die Tür"]), ("friend", ["der Freund", "die Freundin"]),
    ("family", ["die Familie"]), ("money", ["das Geld"]), ("key", ["der Schlüssel"]),
    ("phone", ["das Handy", "das Telefon"]), ("city", ["die Stadt"]), ("street", ["die Straße"]),
    ("school", ["die Schule"]), ("university", ["die Universität"]), ("kitchen", ["die Küche"]),
    ("egg", ["das Ei"]), ("cheese", ["der Käse"]), ("fish", ["der Fisch"]), ("rice", ["der Reis"]),
    ("sugar", ["der Zucker"]), ("salt", ["das Salz"]), ("juice", ["der Saft"]), ("wine", ["der Wein"]),
    ("mother", ["die Mutter"]), ("father", ["der Vater"]), ("child", ["das Kind"]), ("woman", ["die Frau"]),
    ("man", ["der Mann"]), ("time", ["die Zeit"]), ("day", ["der Tag"]), ("week", ["die Woche"]),
    ("month", ["der Monat"]), ("year", ["das Jahr"]), ("red", ["rot"]), ("blue", ["blau"]), ("big", ["groß"]),
    ("small", ["klein"]), ("good", ["gut"]), ("beautiful", ["schön"]), ("cheap", ["billig", "günstig"]),
    ("table", ["der Tisch", "Einen Tisch für zwei, bitte"]), ("bread", ["das Brot", "Ein Brötchen, bitte"]),
    ("water", ["das Wasser", "Ein Wasser, bitte"]), ("coffee", ["der Kaffee", "Einen Kaffee, bitte"]),
    ("tea", ["der Tee", "Einen Tee, bitte"]), ("train", ["der Zug"]), ("bus", ["der Bus", "Wo ist die Bushaltestelle?"]),
    ("room", ["das Zimmer"]), ("bed", ["das Bett"]), ("shirt", ["das Hemd", "Ich suche ein Hemd"]),
    ("jacket", ["die Jacke"]), ("bag", ["die Tasche", "die Tüte", "Eine Tüte, bitte"]),
    ("computer", ["der Computer"]), ("work", ["die Arbeit"]), ("doctor", ["der Arzt", "die Ärztin", "Ich brauche einen Arzt"]),
]

# --------------------------------------------------------------------------------------------- templates
SAY_T = ["how do i say {x} in german", "how do i say {x}", "how to say {x} in german", "what is {x} in german",
         "{x} in german", "how can i say {x} in german", "teach me how to say {x}", "what's the german for {x}",
         "how would you say {x} in german", "tell me how to say {x} in german", "i want to know how to say {x}",
         "how do you say {x} in german", "can you teach me how to say {x}", "how do we say {x} in german",
         "what do we say for {x} in german", "translate {x}", "say {x} in german", "how to tell {x} in german"]
ACT_T = ["how do i {x} in german", "how can i {x}", "how to {x} in german", "how should i {x} in german",
         "what do i say to {x}", "i want to {x} in german", "teach me how to {x}", "how do i {x}",
         "what should i say to {x} in german", "how can i {x} in german"]
WORD_T = ["how do you say {x} in german", "what is {x} in german", "{x} in german", "german word for {x}",
          "what is the german word for {x}", "how do i say {x}", "what's {x} in german", "translate {x}"]

PREFIX = ["", "", "", "um ", "uh ", "okay ", "so ", "anna ", "okay anna ", "hey anna ", "teacher ", "please tell me ",
          "can you tell me ", "actually "]
SUFFIX = ["", "", "", "", " please", " anna", " okay"]


def noisy(text: str, rng: random.Random) -> str:
    t = text.lower()
    if rng.random() < 0.12:
        t = t.replace("how do i say", "how do i will say").replace("how do i ", "how do i will ", 1) if "how do i will" not in t else t
    if rng.random() < 0.08:
        t = t.replace(" say ", " see ", 1)
    if rng.random() < 0.15:
        t = t.replace(" german", " germany")
    if rng.random() < 0.4:
        t = t.replace(" buy ", " by ")
    t = rng.choice(PREFIX) + t + rng.choice(SUFFIX)
    if rng.random() < 0.25:   # some recognisers add punctuation / capitals
        t = t[:1].upper() + t[1:] + "?"
    return t.replace("'", "") if rng.random() < 0.3 else t


@dataclass
class Case:
    kind: str                       # teach | intent | flow
    turns: list[str]
    accept: list[str] = field(default_factory=list)   # teach: accepted practice phrase(s)
    check: str = ""                 # flow / intent: name of the check
    note: str = ""


def _intent_cases() -> list[Case]:
    out = []
    groups = {
        "greet": (["hello", "hi anna", "hey", "good morning", "hello teacher", "hi there"], ["hello", "learn"]),
        "how_are_you": (["how are you", "hi how are you", "how are you doing anna", "how are you today"], ["great", "good", "fine"]),
        "thanks": (["thank you", "thanks a lot", "thank you so much anna", "okay thanks"], ["welcome"]),
        "who": (["who are you", "what is your name", "are you a robot", "are you real"], ["anna"]),
        "help": (["what can you do", "how does this work", "what should i ask", "what can i ask you"], ["ask me", "how to say"]),
        "feeling": (["i am tired", "this is too hard", "german is difficult", "i am confused", "i give up"],
                    ["understand", "slowly", "hard", "no rush", "break"]),
        "bye": (["bye", "goodbye anna", "i have to go", "see you", "that is all for today"], ["tschüss", "see you", "next time"]),
    }
    for name, (texts, markers) in groups.items():
        for t in texts:
            out.append(Case("intent", [t], check=name, accept=markers))
    return out


def _flow_cases(rng: random.Random) -> list[Case]:
    """After the teacher gave a phrase to repeat."""
    first = ["how do i say thank you in german", "how do i order a coffee", "how do i say good morning",
             "how do i ask for the bill", "how do i say i am hungry", "how do i say where is the toilet",
             "how do i say excuse me", "how do i say i need a doctor", "how do i say how much is this",
             "how do i say i am from india"]
    new_q = ["how do i say good night", "how do i say i am tired", "what is apple in german",
             "how do i say where is the station", "how do i ask for water", "and how do i say thank you very much",
             "okay now how do i say i love you", "how do i say tea please", "how do you say water in german",
             "can you teach me how to say goodbye"]
    out = []
    for q in first:
        for nq in rng.sample(new_q, 4):
            out.append(Case("flow", [q, nq], check="new_question", note=nq))
        for r in ["again", "can you repeat that", "say it again please", "slower please", "sorry what", "one more time"]:
            out.append(Case("flow", [q, r], check="repeat"))
        for r in ["next", "skip", "something else please", "let's do another one", "i want to learn something else"]:
            out.append(Case("flow", [q, r], check="skip"))
        for r in ["what does that mean", "what does it mean", "what is the meaning"]:
            out.append(Case("flow", [q, r], check="meaning"))
        for r in ["i don't know how to say it", "it's too difficult", "i can't pronounce that"]:
            out.append(Case("flow", [q, r], check="struggle"))
        for r in ["okay", "yes", "ok let me try", "sure"]:
            out.append(Case("flow", [q, r], check="ready"))
    return out


def build(seed: int = 7) -> list[Case]:
    rng = random.Random(seed)
    cases: list[Case] = []
    for variants, accept in SAY:
        for x in variants:
            for t in rng.sample(SAY_T, 5 if len(variants) == 1 else 3):
                cases.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    for variants, accept in ACT:
        for x in variants:
            for t in rng.sample(ACT_T, 6 if len(variants) == 1 else 4):
                cases.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    for x, accept in WORDS:
        for t in rng.sample(WORD_T, 3):
            cases.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    cases += _intent_cases()
    cases += _flow_cases(rng)
    return cases


if __name__ == "__main__":
    from collections import Counter
    cs = build()
    print(len(cs), Counter(c.kind for c in cs))
    for c in cs[:15]:
        print(c.turns, c.accept[:2])
