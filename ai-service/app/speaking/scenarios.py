"""Roleplay scenarios for the Speaking Room.

Goals are detected deterministically (regex triggers) so progress tracking is reliable with any model.
`ask` = how the AI elicits the goal; `react` = what the AI says once the goal is achieved (offline mode;
a real LLM improvises around the same goals). Scenarios will become teacher-editable (roadmap)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Goal:
    id: str
    text: str
    triggers: str          # regex, case-insensitive
    ask: str
    react: str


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

    def public(self) -> dict:
        return {
            "id": self.id, "title": self.title, "level": self.level, "language": self.language,
            "speech_lang": self.speech_lang, "target_lang": self.target_lang, "mode": self.mode,
            "setting": self.setting, "persona": self.persona,
            "goals": [{"id": g.id, "text": g.text} for g in self.goals], "tips": list(self.tips),
        }


SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    Scenario(
        id="teacher", title="Learn with your teacher (English)", level="A1-A2", language="de", speech_lang="en-US",
        mode="teacher",
        setting="A one-to-one lesson. Ask in English how to say anything, then repeat it and get corrected.",
        persona="Anna, a patient German teacher who explains in English.",
        opening="Hi, I'm Anna, your German teacher. Ask me how to say anything in German, for example: "
                "how do I say hello? I'll say it, you repeat it, and I'll help with your pronunciation.",
        closing="Great work today. <de>Bis bald!</de>",
        tips=("How do I say hello in German?", "How do I say thank you?", "How do I order a coffee?",
              "How do I say excuse me?"),
    ),
    Scenario(
        id="baeckerei", title="At the bakery (Beim Bäcker)", level="A1", language="de", speech_lang="de-DE",
        setting="A small bakery in Munich on a Saturday morning.",
        persona="Frau Weber, a friendly baker who speaks slowly and clearly.",
        opening="Guten Morgen! Willkommen in der Bäckerei Weber. Was darf es sein?",
        closing="Danke schön! Einen schönen Tag noch. Tschüss!",
        goals=(
            Goal("greet", "Greet the baker", r"\b(hallo|guten (morgen|tag)|moin|servus|grüß gott)\b",
                 "Sagen Sie zuerst Hallo!", "Hallo! Schön, dass Sie da sind."),
            Goal("order", "Order something to eat or drink",
                 r"\b(ich (möchte|hätte gern|nehme|will)|bitte)\b.*\b(brötchen|brezel|brezeln|kuchen|brot|croissant|kaffee|tee|semmel)",
                 "Wir haben heute frische Brötchen, Brezeln und Apfelkuchen. Was möchten Sie?",
                 "Sehr gern! Möchten Sie noch etwas?"),
            Goal("price", "Ask how much it costs", r"\b(was kostet|wie viel kostet|wie teuer|wie viel macht|was macht das|wie viel ist)\b",
                 "Möchten Sie wissen, was das kostet?", "Das macht zusammen vier Euro zwanzig."),
            Goal("bye", "Say goodbye politely", r"\b(tschüss|auf wiedersehen|schönen tag|ciao|bis bald|das ist alles)\b",
                 "Brauchen Sie sonst noch etwas, oder ist das alles?", "Gern geschehen!"),
        ),
        tips=("Ich möchte zwei Brötchen, bitte.", "Was kostet das?", "Das ist alles, danke!"),
    ),
    Scenario(
        id="arzttermin", title="Booking a doctor's appointment", level="A2", language="de", speech_lang="de-DE",
        setting="A phone call to the practice of Dr. Klein in Stuttgart.",
        persona="Herr Braun, the receptionist. Polite, a bit busy, asks clear questions.",
        opening="Praxis Dr. Klein, Braun am Apparat. Guten Tag, was kann ich für Sie tun?",
        closing="Alles klar, dann bis dann. Gute Besserung! Auf Wiederhören.",
        goals=(
            Goal("name", "Say your name", r"\b(ich heiße|mein name ist|hier ist|hier spricht)\b",
                 "Wie ist Ihr Name, bitte?", "Danke. Ich habe Sie im System gefunden."),
            Goal("reason", "Explain what is wrong",
                 r"\b(kopfschmerzen|fieber|husten|bauchschmerzen|halsschmerzen|schnupfen|erkältet|krank|tut .* weh|mir ist (übel|schlecht))\b",
                 "Was fehlt Ihnen denn? Welche Beschwerden haben Sie?", "Oh, das tut mir leid. Dann sollten Sie bald kommen."),
            Goal("time", "Agree on a day and time",
                 r"\b(montag|dienstag|mittwoch|donnerstag|freitag|morgen|heute|um \d{1,2}|passt|geht gut|vormittag|nachmittag)\b",
                 "Ich habe morgen um 9 Uhr oder am Donnerstag um 15 Uhr einen Termin frei. Was passt Ihnen?",
                 "Gut, ich trage den Termin ein."),
            Goal("insurance", "Say how you are insured",
                 r"\b(versichert|versicherung|krankenkasse|aok|tk|barmer|krankenkassenkarte|karte)\b",
                 "Und wie sind Sie versichert?", "Danke. Bitte bringen Sie Ihre Karte mit."),
        ),
        tips=("Ich hätte gern einen Termin.", "Ich habe seit zwei Tagen Fieber.", "Donnerstag um 15 Uhr passt mir gut."),
    ),
    Scenario(
        id="ausbildung_interview", title="Ausbildung job interview (Pflege)", level="B1", language="de", speech_lang="de-DE",
        setting="Video interview for a nursing apprenticeship (Ausbildung zur Pflegefachkraft) at a hospital in Hamburg.",
        persona="Frau Hoffmann, HR manager. Professional, warm, asks follow-up questions.",
        opening="Guten Tag und herzlich willkommen! Schön, dass es geklappt hat. Stellen Sie sich doch bitte kurz vor.",
        closing="Vielen Dank für das Gespräch. Wir melden uns nächste Woche bei Ihnen. Auf Wiedersehen!",
        goals=(
            Goal("intro", "Introduce yourself", r"\b(ich heiße|mein name ist|ich bin \d+|ich komme aus|ich wohne)\b",
                 "Erzählen Sie mir bitte etwas über sich.", "Danke, das ist interessant."),
            Goal("motivation", "Explain why you want this Ausbildung",
                 r"\b(weil|ich möchte .*(helfen|pflege|arbeiten)|interessiere mich|mein traum|motiviert|gern mit menschen)\b",
                 "Warum möchten Sie die Ausbildung in der Pflege machen?", "Das ist eine gute Motivation."),
            Goal("experience", "Talk about your experience",
                 r"\b(erfahrung|praktikum|gearbeitet|habe .* gemacht|ehrenamt|krankenhaus|altenheim|gepflegt)\b",
                 "Haben Sie schon Erfahrung in der Pflege oder mit Menschen?", "Sehr schön, das hilft Ihnen sicher."),
            Goal("question", "Ask the employer a question", r"\?",
                 "Haben Sie noch Fragen an uns?", "Gute Frage! Die Ausbildung dauert drei Jahre und beginnt im Oktober."),
        ),
        tips=("Ich interessiere mich für die Pflege, weil ...", "Ich habe ein Praktikum gemacht.", "Wann beginnt die Ausbildung?"),
    ),
    Scenario(
        id="restaurant", title="Ordering at a restaurant", level="A1", language="de", speech_lang="de-DE",
        setting="A cosy restaurant in Cologne in the evening.",
        persona="Herr Schulz, a friendly waiter who is happy to explain the menu.",
        opening="Guten Abend! Herzlich willkommen. Haben Sie schon gewählt?",
        closing="Vielen Dank und einen schönen Abend noch! Auf Wiedersehen!",
        goals=(
            Goal("drink", "Order a drink", r"\b(wasser|cola|saft|tee|kaffee|bier|wein|apfelschorle|limo)",
                 "Was möchten Sie trinken?", "Sehr gern, kommt sofort."),
            Goal("food", "Order a dish", r"\b(schnitzel|salat|suppe|pizza|pasta|nudeln|curry|reis|vegetarisch|gericht|nehme|hätte gern)",
                 "Und was möchten Sie essen? Heute empfehle ich die Gemüsesuppe.", "Gute Wahl!"),
            Goal("ask", "Ask a question about the food", r"\?",
                 "Haben Sie noch Fragen zur Speisekarte?", "Ja, das Gericht ist vegetarisch und nicht scharf."),
            Goal("pay", "Ask for the bill", r"\b(rechnung|bezahlen|zahlen|zusammen|getrennt)\b",
                 "Möchten Sie noch einen Nachtisch, oder möchten Sie bezahlen?", "Das macht 18 Euro 50, bitte."),
        ),
        tips=("Ich hätte gern ein Wasser, bitte.", "Ist das Gericht vegetarisch?", "Die Rechnung, bitte!"),
    ),
    Scenario(
        id="bahnhof", title="Buying a train ticket", level="A1", language="de", speech_lang="de-DE",
        setting="The ticket office at Frankfurt main station (Hauptbahnhof).",
        persona="Frau Becker, a calm ticket agent at the railway service centre.",
        opening="Guten Tag! Wohin möchten Sie fahren?",
        closing="Gute Reise und auf Wiedersehen!",
        goals=(
            Goal("destination", "Say where you want to go", r"\b(nach|bis)\s+[A-ZÄÖÜ]?\w+",
                 "Wohin möchten Sie fahren?", "Alles klar."),
            Goal("when", "Say when you want to travel", r"\b(heute|morgen|um \d{1,2}|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|vormittag|nachmittag|abend)\b",
                 "Wann möchten Sie fahren?", "Da gibt es einen Zug um 10 Uhr 15."),
            Goal("ticket", "Choose single or return", r"\b(hin und zurück|einfach|rückfahrt|hinfahrt)\b",
                 "Möchten Sie eine einfache Fahrt oder hin und zurück?", "Gut, das kostet 49 Euro 90."),
            Goal("platform", "Ask about the platform or time", r"\b(gleis|bahnsteig|wann fährt|abfahrt|umsteigen)\b",
                 "Haben Sie noch eine Frage zur Verbindung?", "Der Zug fährt von Gleis 7 ab. Sie müssen nicht umsteigen."),
        ),
        tips=("Ich möchte nach Berlin fahren.", "Hin und zurück, bitte.", "Von welchem Gleis fährt der Zug ab?"),
    ),
    Scenario(
        id="wohnung", title="Viewing a shared flat (WG)", level="A2", language="de", speech_lang="de-DE",
        setting="Viewing a room in a shared flat (WG) in Berlin-Neukölln.",
        persona="Jonas, a relaxed student who lives in the WG and shows you the room.",
        opening="Hi, komm rein! Ich bin Jonas. Du interessierst dich für das Zimmer, oder?",
        closing="Cool, war nett dich kennenzulernen! Wir melden uns bis Freitag. Tschüss!",
        goals=(
            Goal("intro", "Introduce yourself", r"\b(ich heiße|mein name ist|ich bin \w+|ich komme aus|ich studiere|ich arbeite)\b",
                 "Erzähl mal ein bisschen von dir!", "Schön, freut mich!"),
            Goal("rent", "Ask about the rent and costs", r"\b(miete|kosten|nebenkosten|warm|kalt|kaution|euro)\b",
                 "Hast du Fragen zur Miete?", "Das Zimmer kostet 520 Euro warm, die Kaution ist eine Monatsmiete."),
            Goal("date", "Ask when the room is free", r"\b(ab wann|wann .*frei|einziehen|frei ab|ersten)\b",
                 "Willst du wissen, ab wann das Zimmer frei ist?", "Es ist ab dem ersten März frei."),
            Goal("life", "Ask about life in the WG", r"\b(putzplan|küche|kochen|mitbewohner|ruhig|party|gemeinsam|bad)\b",
                 "Möchtest du noch etwas über das WG-Leben wissen?", "Wir kochen manchmal zusammen, und wir haben einen Putzplan."),
        ),
        tips=("Wie hoch ist die Miete?", "Ab wann ist das Zimmer frei?", "Gibt es einen Putzplan?"),
    ),
    Scenario(
        id="anmeldung", title="Registering your address (Bürgeramt)", level="A2", language="de", speech_lang="de-DE",
        setting="Your appointment at the Bürgeramt in Munich to register your new address.",
        persona="Frau Wagner, an official who is formal but helpful and speaks clearly.",
        opening="Guten Morgen. Nehmen Sie bitte Platz. Was kann ich für Sie tun?",
        closing="So, Sie sind jetzt angemeldet. Hier ist Ihre Meldebestätigung. Auf Wiedersehen!",
        goals=(
            Goal("purpose", "Say why you are here", r"\b(anmelden|anmeldung|registrieren|neue adresse|umgezogen|wohnung)\b",
                 "Möchten Sie sich anmelden?", "Gut, dann brauche ich ein paar Dokumente."),
            Goal("documents", "Give your documents", r"\b(pass|reisepass|ausweis|bestätigung|wohnungsgeber|vertrag|dokument|hier ist)\b",
                 "Haben Sie Ihren Reisepass und die Wohnungsgeberbestätigung dabei?", "Danke, das sieht gut aus."),
            Goal("address", "Say your new address", r"\b(straße|strasse|weg|platz|allee|hausnummer|\d{5})\b",
                 "Wie ist Ihre neue Adresse?", "Danke, ich trage das ein."),
            Goal("clarify", "Ask her to repeat or speak slowly", r"\b(langsamer|wiederholen|noch einmal|nicht verstanden|bitte nochmal)\b",
                 "Ist alles klar, oder soll ich etwas wiederholen?", "Natürlich, gern noch einmal langsam."),
        ),
        tips=("Ich möchte mich anmelden.", "Hier ist mein Reisepass.", "Können Sie das bitte langsamer sagen?"),
    ),
    Scenario(
        id="free_talk", title="Free conversation", level="A1-B1", language="de", speech_lang="de-DE",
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
