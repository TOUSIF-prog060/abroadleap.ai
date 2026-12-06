"""Held-out check for the teacher: phrasings and contents NOT used while tuning (teacher_corpus.py was).
Measures how well the understanding generalises. Run: python tests/eval_teacher.py --heldout"""
from __future__ import annotations

import random

from teacher_corpus import Case, noisy

SAY = [
    (["where can i find a pharmacy", "where is a pharmacy"], ["Wo ist die Apotheke?", "Wo finde ich eine Apotheke?", "Ich suche eine Apotheke"]),
    (["i'd like two beers"], ["Ich möchte zwei Biere", "Zwei Bier, bitte", "Ich hätte gern zwei Bier"]),
    (["is there an atm around here"], ["Gibt es hier einen Geldautomaten?"]),
    (["my tooth hurts"], ["Mein Zahn tut weh", "Ich habe Zahnschmerzen"]),
    (["my feet hurt"], ["Meine Füße tun weh"]),
    (["do you have a single room"], ["Haben Sie ein Einzelzimmer?"]),
    (["i need a towel"], ["Ich brauche ein Handtuch"]),
    (["where is the lift"], ["Wo ist der Aufzug?"]),
    (["how much are the shoes"], ["Was kosten die Schuhe?"]),
    (["i'm looking for the exit"], ["Ich suche den Ausgang"]),
    (["can i have a glass of water"], ["Kann ich ein Glas Wasser haben?", "Kann ich ein Wasser haben?"]),
    (["i would like a piece of cake"], ["Ich möchte ein Stück Kuchen", "Ich möchte einen Kuchen"]),
    (["i have a son and a daughter"], ["Ich habe einen Sohn und eine Tochter"]),
    (["i have three children"], ["Ich habe drei Kinder"]),
    (["where are the toilets"], ["Wo sind die Toiletten?", "Wo ist die Toilette?"]),
    (["i need a painkiller"], ["Ich brauche ein Schmerzmittel"]),
    (["is there a bakery nearby"], ["Gibt es hier eine Bäckerei?"]),
    (["how do i get to the city centre"], ["Wie komme ich zum Zentrum?", "Wie komme ich ins Zentrum?"]),
    (["i want to buy a bike"], ["Ich möchte ein Fahrrad kaufen"]),
    (["do you have wifi"], ["Haben Sie WLAN?"]),
    (["what is the wifi password"], ["Wie ist das WLAN-Passwort?", "Was ist das WLAN-Passwort?"]),
    (["i lost my passport"], ["Ich habe meinen Reisepass verloren", "Ich habe meinen Pass verloren"]),
    (["i am a nurse"], ["Ich bin Pflegefachkraft", "Ich bin Krankenschwester", "Ich bin Krankenpfleger"]),
    (["i am a software developer"], ["Ich bin Softwareentwickler", "Ich bin Softwareentwicklerin"]),
    (["i work as a cook"], ["Ich bin Koch", "Ich bin Köchin", "Ich arbeite als Koch"]),
    (["sorry"], ["Entschuldigung", "Es tut mir leid"]),
    (["good night everyone"], ["Gute Nacht"]),
    (["thanks for your help"], ["Danke für Ihre Hilfe", "Danke für deine Hilfe", "Vielen Dank"]),
    (["i don't speak german well"], ["Ich spreche nicht gut Deutsch", "Ich spreche ein bisschen Deutsch"]),
    (["could you speak more slowly"], ["Können Sie bitte langsamer sprechen?"]),
    (["where do you come from"], ["Woher kommst du?", "Woher kommen Sie?"]),
    (["what's your job"], ["Was machst du beruflich?", "Was machen Sie beruflich?"]),
    (["see you soon"], ["Bis bald", "Bis später"]),
    (["one beer please"], ["Ein Bier, bitte"]),
    (["two teas please"], ["Zwei Tee, bitte", "Zwei Tees, bitte"]),
]
ACT = [
    (["order a pizza"], ["Eine Pizza, bitte", "Ich möchte eine Pizza", "Ich hätte gern eine Pizza"]),
    (["ask for the receipt"], ["Die Quittung, bitte", "Kann ich die Quittung haben?"]),
    (["ask where the bank is"], ["Wo ist die Bank?"]),
    (["ask for a doctor"], ["Ich brauche einen Arzt"]),
    (["say sorry"], ["Entschuldigung", "Es tut mir leid"]),
    (["say thanks"], ["Danke schön", "Danke", "Vielen Dank"]),
    (["get to the airport"], ["Wie komme ich zum Flughafen?"]),
    (["find the bus stop"], ["Wo ist die Bushaltestelle?", "Ich suche die Bushaltestelle"]),
    (["ask for a smaller size"], ["Haben Sie das eine Nummer kleiner?", "Haben Sie das eine Nummer größer?"]),
    (["buy a jacket"], ["Ich möchte eine Jacke kaufen"]),
    (["ask for the wifi password"], ["Wie ist das WLAN-Passwort?", "Was ist das WLAN-Passwort?", "Das WLAN-Passwort, bitte"]),
    (["order an orange juice"], ["Einen Orangensaft, bitte", "Ich möchte einen Orangensaft"]),
]
WORDS = [("knife", ["das Messer"]), ("spoon", ["der Löffel"]), ("passport", ["der Reisepass"]),
         ("umbrella", ["der Regenschirm"]), ("neighbour", ["der Nachbar"]), ("daughter", ["die Tochter"]),
         ("green", ["grün"]), ("expensive", ["teuer"]), ("yesterday", ["gestern"]), ("kids", ["die Kinder"]),
         ("shoes", ["die Schuhe", "Ich suche Schuhe"]), ("library", ["die Bibliothek"]), ("museum", ["das Museum"]),
         ("potatoes", ["die Kartoffeln"]), ("to eat", ["essen"]), ("slowly", ["langsam"])]

SAY_T = ["how would i say {x} in german", "could you tell me how to say {x}", "what would {x} be in german",
         "in german how do i say {x}", "how do germans say {x}", "{x} how do you say that in german",
         "how is {x} said in german", "please teach me {x}", "what's {x} in german please",
         "how do i say {x} to a german person"]
ACT_T = ["how would i {x} in german", "what do you say to {x}", "how do people {x} in germany",
         "i need to {x} how do i say it", "what can i say to {x}", "tell me how to {x} in german"]
WORD_T = ["what does {x} mean in german", "the german word {x}", "how do germans say {x}", "{x} in german please",
          "and {x}"]


def build(seed: int = 2026) -> list[Case]:
    rng = random.Random(seed)
    out = []
    for variants, accept in SAY:
        for x in variants:
            for t in rng.sample(SAY_T, 6):
                out.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    for variants, accept in ACT:
        for x in variants:
            for t in rng.sample(ACT_T, 5):
                out.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    for x, accept in WORDS:
        for t in rng.sample(WORD_T, 3):
            out.append(Case("teach", [noisy(t.format(x=x), rng)], accept))
    # control turns in new wordings
    first = ["how do i say good evening", "how do i ask for the menu", "how do i say i am thirsty"]
    for q in first:
        for r in ["could you say that again", "please repeat", "once more please", "huh"]:
            out.append(Case("flow", [q, r], check="repeat"))
        for r in ["skip this one", "give me another phrase", "move on please", "next please"]:
            out.append(Case("flow", [q, r], check="skip"))
        for r in ["what does this mean", "meaning please", "what is that in english"]:
            out.append(Case("flow", [q, r], check="meaning"))
        for r in ["this is very hard", "i cant say that", "too fast for me"]:
            out.append(Case("flow", [q, r], check="struggle"))
        for r in ["alright", "ready", "yes okay", "okay sure"]:
            out.append(Case("flow", [q, r], check="ready"))
        for r in ["how do you say beer", "and how do i say thank you", "what is dog in german"]:
            out.append(Case("flow", [q, r], check="new_question"))
    return out
