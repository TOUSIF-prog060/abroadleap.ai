"""Roleplay scenarios for the Speaking Room.

Goals are detected deterministically so progress tracking is reliable with any model (see roleplay.py):
`triggers` is a regex matched on umlaut-folded, number-normalised text and on every recognition alternative;
`QUESTION` as a trigger means "the learner asked any question" (speech recognition rarely writes a "?").
`ask` = how the AI elicits the goal; `react` = reply once achieved (offline mode; `{x}` = the words that matched);
`say` = an example the learner could use, offered when they are stuck or switch to English.
A real LLM improvises around the same goals. Scenarios will become teacher-editable (roadmap)."""
from __future__ import annotations

from dataclasses import dataclass, field

QUESTION = "QUESTION"


@dataclass(frozen=True)
class Goal:
    id: str
    text: str
    triggers: str          # regex, case-insensitive, on folded text (ä->a, ö->o, ü->u, ß->ss); or QUESTION
    ask: str
    react: str
    say: str = ""


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    level: str
    language: str
    speech_lang: str       # BCP-47 for browser speech recognition / synthesis
    setting: str
    persona: str
    opening: str
    closing: str
    goals: tuple[Goal, ...] = field(default_factory=tuple)
    tips: tuple[str, ...] = field(default_factory=tuple)
    mode: str = "roleplay"          # roleplay: speaks only German | teacher: explains in English (speaking/teacher.py)
    target_lang: str = "de-DE"      # BCP-47 of the language being learned (German parts, repeat-after-me)
    icon: str = "chat"              # UI icon name
    minutes: int = 5                # typical length

    def public(self) -> dict:
        return {
            "id": self.id, "title": self.title, "level": self.level, "language": self.language,
            "speech_lang": self.speech_lang, "target_lang": self.target_lang, "mode": self.mode,
            "setting": self.setting, "persona": self.persona, "icon": self.icon, "minutes": self.minutes,
            "goals": [{"id": g.id, "text": g.text, "say": g.say} for g in self.goals], "tips": list(self.tips),
        }


_DAYS = r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|wochenende"
_TIME = rf"\b({_DAYS}|heute|morgen|ubermorgen|nachste woche|um \d{{1,2}}|\d{{1,2}} uhr|vormittag|nachmittag|abend|fruh)\b"
_CITIES = r"berlin|hamburg|munchen|koln|frankfurt|stuttgart|dusseldorf|leipzig|dresden|hannover|nurnberg|bremen|bonn|wien|zurich|mainz|heidelberg"

SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    Scenario(
        id="teacher", title="Learn with your teacher (English)", level="A1-A2", language="de", speech_lang="en-US",
        mode="teacher", icon="teacher", minutes=10,
        setting="A one-to-one lesson. Ask in English how to say anything, then repeat it and get corrected.",
        persona="Anna, a patient German teacher who explains in English.",
        opening="Hi, I'm Anna, your German teacher. Ask me how to say anything in German, for example: "
                "how do I say hello? I'll say it, you repeat it, and I'll help with your pronunciation.",
        closing="Great work today. <de>Bis bald!</de>",
        tips=("How do I say hello in German?", "How do I say thank you?", "How do I order a coffee?",
              "How do I say excuse me?"),
    ),
    Scenario(
        id="baeckerei", title="At the bakery", level="A1", language="de", speech_lang="de-DE", icon="bakery", minutes=4,
        setting="A small bakery in Munich on a Saturday morning.",
        persona="Frau Weber, a friendly baker who speaks slowly and clearly.",
        opening="Guten Morgen! Willkommen in der Bäckerei Weber. Was darf es sein?",
        closing="Danke schön! Einen schönen Tag noch. Tschüss!",
        goals=(
            Goal("greet", "Greet the baker", r"\b(hallo|hi|hey|guten (morgen|tag)|morgen|moin|servus|gruss gott|gruß gott)\b",
                 "Sagen Sie zuerst Hallo!", "Hallo! Schön, dass Sie da sind.", "Guten Morgen!"),
            Goal("order", "Order something to eat or drink",
                 r"\b(brotchen\w*|brezel\w*|breze|kuchen|apfelkuchen|brot|croissant\w*|kaffee|tee|semmel\w*|krapfen|berliner|torte|baguette|cappuccino|kakao)\b",
                 "Wir haben heute frische Brötchen, Brezeln und Apfelkuchen. Was möchten Sie?",
                 "{x}, sehr gern! Möchten Sie noch etwas?", "Ich möchte zwei Brötchen, bitte."),
            Goal("price", "Ask how much it costs",
                 r"\b(was kostet|wie ?viel kostet|kostet|wie teuer|wie ?viel macht|was macht das|wie ?viel ist|preis|wie ?viel (bekommen|kriegen) sie)\b",
                 "Möchten Sie wissen, was das kostet?", "Das macht zusammen vier Euro zwanzig.", "Was kostet das?"),
            Goal("bye", "Say goodbye politely",
                 r"\b(tschuss|auf wiedersehen|schonen tag|ciao|bis bald|das ist alles|das wars|das war's|nichts mehr|nein danke)\b",
                 "Brauchen Sie sonst noch etwas, oder ist das alles?", "Gern geschehen!", "Das ist alles, danke. Tschüss!"),
        ),
        tips=("Ich möchte zwei Brötchen, bitte.", "Was kostet das?", "Das ist alles, danke!"),
    ),
    Scenario(
        id="restaurant", title="Ordering at a restaurant", level="A1", language="de", speech_lang="de-DE",
        icon="restaurant", minutes=6,
        setting="A cosy restaurant in Cologne in the evening.",
        persona="Herr Schulz, a friendly waiter who is happy to explain the menu.",
        opening="Guten Abend! Herzlich willkommen. Haben Sie schon gewählt?",
        closing="Vielen Dank und einen schönen Abend noch! Auf Wiedersehen!",
        goals=(
            Goal("drink", "Order a drink",
                 r"\b(wasser|mineralwasser|cola|saft|apfelsaft|orangensaft|tee|kaffee|bier|wein|weisswein|rotwein|apfelschorle|schorle|limo|limonade|milch|sprite|fanta)\b",
                 "Was möchten Sie trinken?", "{x}, sehr gern. Kommt sofort.", "Ich hätte gern ein Wasser, bitte."),
            Goal("food", "Order a dish",
                 r"\b(schnitzel|salat|suppe|gemusesuppe|pizza|pasta|nudeln|curry|reis|fisch|fleisch|steak|burger|pommes|hahnchen|bratwurst|wurst|kartoffel\w*|gemuse|vegetarisch|vegan|gericht|menu|nehme|hatte gern .*(essen|das)|mochte .*essen)\b",
                 "Und was möchten Sie essen? Heute empfehle ich die Gemüsesuppe.", "Gute Wahl!",
                 "Ich nehme das Schnitzel, bitte."),
            Goal("ask", "Ask a question about the food", QUESTION,
                 "Haben Sie noch Fragen zur Speisekarte?", "Gute Frage! Das Gericht ist vegetarisch und nicht scharf.",
                 "Ist das Gericht vegetarisch?"),
            Goal("pay", "Ask for the bill",
                 r"\b(rechnung|bezahlen|zahlen|zusammen|getrennt|mit karte|kartenzahlung|bar)\b",
                 "Möchten Sie noch einen Nachtisch, oder möchten Sie bezahlen?", "Gern. Das macht 18 Euro 50.",
                 "Die Rechnung, bitte!"),
        ),
        tips=("Ich hätte gern ein Wasser, bitte.", "Ist das Gericht vegetarisch?", "Die Rechnung, bitte!"),
    ),
    Scenario(
        id="bahnhof", title="Buying a train ticket", level="A1", language="de", speech_lang="de-DE",
        icon="train", minutes=5,
        setting="The ticket office at Frankfurt main station (Hauptbahnhof).",
        persona="Frau Becker, a calm ticket agent at the railway service centre.",
        opening="Guten Tag! Wohin möchten Sie fahren?",
        closing="Gute Reise und auf Wiedersehen!",
        goals=(
            Goal("destination", "Say where you want to go", rf"\b((nach|bis) \w+|{_CITIES})\b",
                 "Wohin möchten Sie fahren?", "{x}, alles klar.", "Ich möchte nach Berlin fahren."),
            Goal("when", "Say when you want to travel", _TIME,
                 "Wann möchten Sie fahren?", "Da gibt es einen Zug um 10 Uhr 15.", "Morgen um 10 Uhr, bitte."),
            Goal("ticket", "Choose single or return",
                 r"\b(hin und zuruck|einfach|einfache fahrt|nur hin|ruckfahrt\w*|hinfahrt|ruckfahrkarte)\b",
                 "Möchten Sie eine einfache Fahrt oder hin und zurück?", "Gut, das kostet 49 Euro 90.",
                 "Hin und zurück, bitte."),
            Goal("platform", "Ask about the platform or time",
                 r"\b(gleis|bahnsteig|wann fahrt|abfahrt|umsteigen|welchem gleis|verspatung|wie lange dauert)\b",
                 "Haben Sie noch eine Frage zur Verbindung?", "Der Zug fährt von Gleis 7 ab. Sie müssen nicht umsteigen.",
                 "Von welchem Gleis fährt der Zug ab?"),
        ),
        tips=("Ich möchte nach Berlin fahren.", "Hin und zurück, bitte.", "Von welchem Gleis fährt der Zug ab?"),
    ),
    Scenario(
        id="hotel", title="Checking in at a hotel", level="A1", language="de", speech_lang="de-DE",
        icon="hotel", minutes=5,
        setting="The reception of a small hotel in Dresden, late afternoon.",
        persona="Herr Neumann, a polite receptionist who speaks clearly.",
        opening="Guten Tag und willkommen im Hotel Elbblick! Wie kann ich Ihnen helfen?",
        closing="Hier ist Ihr Schlüssel, Zimmer 214. Einen schönen Aufenthalt!",
        goals=(
            Goal("booking", "Say you have a reservation",
                 r"\b(reservierung|reserviert|gebucht|buchung|ich habe ein zimmer|mein name ist|ich heisse|einchecken|check ?in)\b",
                 "Haben Sie eine Reservierung?", "Ja, ich habe Ihre Reservierung gefunden.",
                 "Ich habe ein Zimmer reserviert. Mein Name ist Patel."),
            Goal("nights", "Say how long you are staying",
                 r"\b(\d+ nachte?|eine nacht|zwei nachte|nachte|bis (montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)|woche)\b",
                 "Wie viele Nächte bleiben Sie?", "Gut, dann bis Sonntag.", "Ich bleibe drei Nächte."),
            Goal("breakfast", "Ask about breakfast",
                 r"\b(fruhstuck\w*|wann .*essen|restaurant)\b",
                 "Möchten Sie etwas zum Frühstück wissen?", "Frühstück gibt es von 7 bis 10 Uhr im ersten Stock.",
                 "Wann gibt es Frühstück?"),
            Goal("wifi", "Ask about the Wi-Fi",
                 r"\b(wlan|w-lan|wifi|wi-fi|internet|passwort)\b",
                 "Brauchen Sie noch etwas, zum Beispiel das WLAN?", "Das WLAN-Passwort steht auf Ihrer Karte.",
                 "Wie ist das WLAN-Passwort?"),
        ),
        tips=("Ich habe ein Zimmer reserviert.", "Ich bleibe drei Nächte.", "Wann gibt es Frühstück?"),
    ),
    Scenario(
        id="weg", title="Asking for directions", level="A1", language="de", speech_lang="de-DE",
        icon="map", minutes=4,
        setting="A busy street in Hamburg. You are looking for the train station.",
        persona="Frau Lange, a friendly local who is in no hurry.",
        opening="Hallo! Sie sehen ein bisschen verloren aus. Kann ich Ihnen helfen?",
        closing="Gern geschehen! Viel Spaß in Hamburg. Tschüss!",
        goals=(
            Goal("polite", "Start politely",
                 r"\b(entschuldigung|entschuldigen sie|ja bitte|ja gern|das ware nett|hallo)\b",
                 "Sagen Sie einfach, was Sie suchen.", "Kein Problem!", "Entschuldigung, können Sie mir helfen?"),
            Goal("where", "Ask where a place is",
                 r"\b(wo ist|wo sind|wie komme ich|wo finde ich|ich suche|wo gibt es|weg zum|weg zur)\b",
                 "Was suchen Sie denn?",
                 "Zum Bahnhof gehen Sie hier geradeaus und dann die zweite Straße links.",
                 "Wo ist der Bahnhof, bitte?"),
            Goal("distance", "Ask how far it is",
                 r"\b(wie weit|weit|zu fuss|laufen|minuten|nah|bus|u-bahn|ubahn|wie lange)\b",
                 "Möchten Sie wissen, wie weit es ist?", "Zu Fuß sind es ungefähr zehn Minuten.",
                 "Wie weit ist es zu Fuß?"),
            Goal("thanks", "Thank her", r"\b(danke|vielen dank|dankeschon|danke schon|sehr nett)\b",
                 "Ist alles klar?", "Bitte schön!", "Vielen Dank für Ihre Hilfe!"),
        ),
        tips=("Entschuldigung, wo ist der Bahnhof?", "Wie weit ist es zu Fuß?", "Vielen Dank!"),
    ),
    Scenario(
        id="arzttermin", title="Booking a doctor's appointment", level="A2", language="de", speech_lang="de-DE",
        icon="doctor", minutes=6,
        setting="A phone call to the practice of Dr. Klein in Stuttgart.",
        persona="Herr Braun, the receptionist. Polite, a bit busy, asks clear questions.",
        opening="Praxis Dr. Klein, Braun am Apparat. Guten Tag, was kann ich für Sie tun?",
        closing="Alles klar, dann bis dann. Gute Besserung! Auf Wiederhören.",
        goals=(
            Goal("name", "Say your name", r"\b(ich heisse|mein name ist|mein name|hier ist|hier spricht|name ist)\b",
                 "Wie ist Ihr Name, bitte?", "Danke. Ich habe Sie im System gefunden.", "Mein Name ist Aarav Sharma."),
            Goal("reason", "Explain what is wrong",
                 r"\b(\w*schmerzen|fieber|husten|schnupfen|erkaltet|erkaltung|grippe|krank|tut .*weh|weh|mir ist (ubel|schlecht|schwindlig)|ubel|allergie|verletzt|untersuchung|rezept|impfung|check)\b",
                 "Was fehlt Ihnen denn? Welche Beschwerden haben Sie?", "Oh, das tut mir leid. Dann sollten Sie bald kommen.",
                 "Ich habe seit zwei Tagen Fieber."),
            Goal("time", "Agree on a day and time", rf"{_TIME}|\b(passt|geht gut|geht|einverstanden|gerne)\b",
                 "Ich habe morgen um 9 Uhr oder am Donnerstag um 15 Uhr einen Termin frei. Was passt Ihnen?",
                 "Gut, ich trage den Termin ein.", "Donnerstag um 15 Uhr passt mir gut."),
            Goal("insurance", "Say how you are insured",
                 r"\b(versichert|versicherung|krankenkasse|aok|tk|barmer|dak|krankenkassenkarte|karte|gesetzlich|privat)\b",
                 "Und wie sind Sie versichert?", "Danke. Bitte bringen Sie Ihre Karte mit.", "Ich bin bei der TK versichert."),
        ),
        tips=("Ich hätte gern einen Termin.", "Ich habe seit zwei Tagen Fieber.", "Donnerstag um 15 Uhr passt mir gut."),
    ),
    Scenario(
        id="apotheke", title="At the pharmacy", level="A2", language="de", speech_lang="de-DE",
        icon="pharmacy", minutes=5,
        setting="A pharmacy (Apotheke) in Leipzig. You have a cold and need something for it.",
        persona="Herr Yilmaz, a careful pharmacist who asks about symptoms and explains doses.",
        opening="Guten Tag! Was kann ich für Sie tun?",
        closing="Gute Besserung! Und bei Fieber über drei Tagen gehen Sie bitte zum Arzt. Auf Wiedersehen!",
        goals=(
            Goal("symptom", "Describe your symptoms",
                 r"\b(\w*schmerzen|fieber|husten|schnupfen|erkaltet|erkaltung|halsweh|tut .*weh|weh|mude|krank|allergie|nase)\b",
                 "Welche Beschwerden haben Sie denn?", "Oh, das klingt nach einer Erkältung.",
                 "Ich habe Halsschmerzen und Schnupfen."),
            Goal("medicine", "Ask for a medicine",
                 r"\b(haben sie etwas|etwas gegen|ich brauche|tabletten|medikament\w*|salbe|tropfen|spray|hustensaft|rezept|mittel)\b",
                 "Möchten Sie etwas dagegen?", "Ich empfehle Ihnen diese Lutschtabletten und ein Nasenspray.",
                 "Haben Sie etwas gegen Halsschmerzen?"),
            Goal("dose", "Ask how to take it",
                 r"\b(wie oft|wie viele|einnehmen|nehmen|dosierung|pro tag|am tag|nach dem essen|vor dem essen|wie lange)\b",
                 "Haben Sie Fragen, wie Sie das nehmen?", "Nehmen Sie drei Mal am Tag eine Tablette, nach dem Essen.",
                 "Wie oft muss ich die Tabletten nehmen?"),
            Goal("pay", "Pay and say goodbye",
                 r"\b(was kostet|kostet|bezahlen|zahlen|karte|bar|tschuss|auf wiedersehen|danke)\b",
                 "Brauchen Sie sonst noch etwas?", "Das macht 12 Euro 80.", "Was kostet das zusammen?"),
        ),
        tips=("Ich habe Halsschmerzen.", "Haben Sie etwas gegen Schnupfen?", "Wie oft muss ich das nehmen?"),
    ),
    Scenario(
        id="wohnung", title="Viewing a shared flat (WG)", level="A2", language="de", speech_lang="de-DE",
        icon="home", minutes=6,
        setting="Viewing a room in a shared flat (WG) in Berlin-Neukölln.",
        persona="Jonas, a relaxed student who lives in the WG and shows you the room.",
        opening="Hi, komm rein! Ich bin Jonas. Du interessierst dich für das Zimmer, oder?",
        closing="Cool, war nett dich kennenzulernen! Wir melden uns bis Freitag. Tschüss!",
        goals=(
            Goal("intro", "Introduce yourself",
                 r"\b(ich heisse|mein name ist|ich bin \w+|ich komme aus|ich studiere|ich arbeite|ich mache)\b",
                 "Erzähl mal ein bisschen von dir!", "Schön, freut mich!", "Ich heiße Priya und ich studiere Informatik."),
            Goal("rent", "Ask about the rent and costs",
                 r"\b(miete|kosten|kostet|nebenkosten|warm|kalt|kaution|euro|wie teuer|wie ?viel)\b",
                 "Hast du Fragen zur Miete?", "Das Zimmer kostet 520 Euro warm, die Kaution ist eine Monatsmiete.",
                 "Wie hoch ist die Miete?"),
            Goal("date", "Ask when the room is free",
                 r"\b(ab wann|wann .*frei|frei ab|einziehen|einzug|ab (dem )?\w+ (marz|april|mai|juni)|wann kann ich)\b",
                 "Willst du wissen, ab wann das Zimmer frei ist?", "Es ist ab dem ersten März frei.",
                 "Ab wann ist das Zimmer frei?"),
            Goal("life", "Ask about life in the WG",
                 r"\b(putzplan|kuche|kochen|mitbewohner\w*|ruhig|party|partys|gemeinsam|zusammen|bad|regeln|haustier|rauchen|internet|wlan)\b",
                 "Möchtest du noch etwas über das WG-Leben wissen?",
                 "Wir kochen manchmal zusammen, und wir haben einen Putzplan.", "Kocht ihr manchmal zusammen?"),
        ),
        tips=("Wie hoch ist die Miete?", "Ab wann ist das Zimmer frei?", "Gibt es einen Putzplan?"),
    ),
    Scenario(
        id="anmeldung", title="Registering your address", level="A2", language="de", speech_lang="de-DE",
        icon="building", minutes=6,
        setting="Your appointment at the Bürgeramt in Munich to register your new address.",
        persona="Frau Wagner, an official who is formal but helpful and speaks clearly.",
        opening="Guten Morgen. Nehmen Sie bitte Platz. Was kann ich für Sie tun?",
        closing="So, Sie sind jetzt angemeldet. Hier ist Ihre Meldebestätigung. Auf Wiedersehen!",
        goals=(
            Goal("purpose", "Say why you are here",
                 r"\b(anmelden|anmeldung|registrieren|neue adresse|umgezogen|wohnung|termin)\b",
                 "Möchten Sie sich anmelden?", "Gut, dann brauche ich ein paar Dokumente.", "Ich möchte mich anmelden."),
            Goal("documents", "Give your documents",
                 r"\b(pass|reisepass|ausweis|bestatigung|wohnungsgeber\w*|vertrag|mietvertrag|dokument\w*|hier ist|hier sind|unterlagen)\b",
                 "Haben Sie Ihren Reisepass und die Wohnungsgeberbestätigung dabei?", "Danke, das sieht gut aus.",
                 "Hier ist mein Reisepass."),
            Goal("address", "Say your new address",
                 r"\b(\w*strasse|\w*weg|\w*platz|\w*allee|hausnummer|\d{5}|wohne in|wohne jetzt)\b",
                 "Wie ist Ihre neue Adresse?", "Danke, ich trage das ein.", "Ich wohne jetzt in der Lindenstraße 12."),
            Goal("clarify", "Ask her to repeat or speak slowly",
                 r"\b(langsamer|wiederholen|noch einmal|nochmal|nicht verstanden|verstehe (das )?nicht|wie bitte)\b",
                 "Ist alles klar, oder soll ich etwas wiederholen?", "Natürlich, gern noch einmal langsam.",
                 "Können Sie das bitte langsamer sagen?"),
        ),
        tips=("Ich möchte mich anmelden.", "Hier ist mein Reisepass.", "Können Sie das bitte langsamer sagen?"),
    ),
    Scenario(
        id="ausbildung_interview", title="Ausbildung job interview (Pflege)", level="B1", language="de",
        speech_lang="de-DE", icon="briefcase", minutes=8,
        setting="Video interview for a nursing apprenticeship (Ausbildung zur Pflegefachkraft) at a hospital in Hamburg.",
        persona="Frau Hoffmann, HR manager. Professional, warm, asks follow-up questions.",
        opening="Guten Tag und herzlich willkommen! Schön, dass es geklappt hat. Stellen Sie sich doch bitte kurz vor.",
        closing="Vielen Dank für das Gespräch. Wir melden uns nächste Woche bei Ihnen. Auf Wiedersehen!",
        goals=(
            Goal("intro", "Introduce yourself",
                 r"\b(ich heisse|mein name ist|ich bin \d+|ich bin \w+ jahre|ich komme aus|ich wohne|ich lebe)\b",
                 "Erzählen Sie mir bitte etwas über sich.", "Danke, das ist interessant.",
                 "Ich heiße Aarav, ich bin 24 Jahre alt und komme aus Indien."),
            Goal("motivation", "Explain why you want this Ausbildung",
                 r"\b(weil|ich mochte .*(helfen|pflege|arbeiten)|interessiere mich|mein traum|motiviert|gern mit menschen|menschen helfen|spass|wichtig)\b",
                 "Warum möchten Sie die Ausbildung in der Pflege machen?", "Das ist eine gute Motivation.",
                 "Ich möchte in der Pflege arbeiten, weil ich gern Menschen helfe."),
            Goal("experience", "Talk about your experience",
                 r"\b(erfahrung|praktikum|gearbeitet|habe .* gemacht|ehrenamt\w*|krankenhaus|altenheim|gepflegt|jahre lang|studium)\b",
                 "Haben Sie schon Erfahrung in der Pflege oder mit Menschen?", "Sehr schön, das hilft Ihnen sicher.",
                 "Ich habe ein Praktikum im Krankenhaus gemacht."),
            Goal("question", "Ask the employer a question", QUESTION,
                 "Haben Sie noch Fragen an uns?", "Gute Frage! Die Ausbildung dauert drei Jahre und beginnt im Oktober.",
                 "Wann beginnt die Ausbildung?"),
        ),
        tips=("Ich interessiere mich für die Pflege, weil ...", "Ich habe ein Praktikum gemacht.", "Wann beginnt die Ausbildung?"),
    ),
    Scenario(
        id="kollegen", title="Small talk with a colleague", level="B1", language="de", speech_lang="de-DE",
        icon="coffee", minutes=6,
        setting="The coffee kitchen at your new job in Düsseldorf, Monday morning.",
        persona="Mehmet, a chatty colleague from the IT team who likes football and cooking.",
        opening="Morgen! Du bist neu hier, oder? Ich bin Mehmet. Wie war dein Wochenende?",
        closing="Okay, ich muss los, mein Meeting fängt an. Bis später in der Kantine!",
        goals=(
            Goal("weekend", "Tell him about your weekend",
                 r"\b(wochenende|samstag|sonntag|war (gut|schon|toll|ruhig|anstrengend)|habe .*(gemacht|besucht|gesehen|gekocht)|bin .*(gegangen|gefahren))\b",
                 "Und, was hast du am Wochenende gemacht?", "Klingt gut! Ich war beim Fußball.",
                 "Am Samstag bin ich mit Freunden ins Kino gegangen."),
            Goal("job", "Say what you do in the company",
                 r"\b(ich arbeite|ich bin (in der|im|der neue|die neue)|abteilung|team|marketing|vertrieb|buchhaltung|it|pflege|entwickl\w*|projekt)\b",
                 "In welchem Team arbeitest du?", "Ah, cool, dann sehen wir uns bestimmt öfter.",
                 "Ich arbeite im Marketing-Team."),
            Goal("opinion", "Give your opinion about something",
                 r"\b(ich finde|meiner meinung|ich denke|ich glaube|mir gefallt|gefallt mir|ich mag|nicht so gern)\b",
                 "Und wie findest du es bisher hier?", "Das sehe ich genauso.", "Ich finde das Team sehr nett."),
            Goal("lunch", "Suggest lunch or a coffee together",
                 r"\b(mittag\w*|kantine|pause|essen gehen|zusammen essen|kaffee trinken|zusammen|treffen|lust)\b",
                 "Was machst du eigentlich in der Mittagspause?", "Gern! Um zwölf in der Kantine?",
                 "Wollen wir zusammen Mittag essen?"),
        ),
        tips=("Am Wochenende war ich in ...", "Ich finde das Team sehr nett.", "Wollen wir zusammen Mittag essen?"),
    ),
    Scenario(
        id="free_talk", title="Free conversation", level="A1-B1", language="de", speech_lang="de-DE",
        icon="chat", minutes=10,
        setting="A relaxed chat with a conversation partner about everyday life.",
        persona="Lena, a friendly student from Berlin who loves talking about daily life, food and travel.",
        opening="Hallo! Ich bin Lena. Wie geht's dir heute?",
        closing="Das hat Spaß gemacht! Bis zum nächsten Mal. Tschüss!",
        goals=(),
        tips=("Mir geht es gut, danke!", "Am Wochenende bin ich ...", "Was machst du gern?"),
    ),
]}

FREE_TALK_QUESTIONS = [
    "Was hast du gestern gemacht?",
    "Was isst du gern?",
    "Wohin möchtest du gern reisen?",
    "Was machst du am Wochenende?",
    "Warum lernst du Deutsch?",
    "Wie ist das Wetter bei dir?",
    "Was ist dein Hobby?",
]
