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

    def public(self) -> dict:
        return {
            "id": self.id, "title": self.title, "level": self.level, "language": self.language,
            "speech_lang": self.speech_lang, "setting": self.setting, "persona": self.persona,
            "goals": [{"id": g.id, "text": g.text} for g in self.goals], "tips": list(self.tips),
        }


SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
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
