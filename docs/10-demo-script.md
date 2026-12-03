# 10 · Client demo script (about 10 minutes)

**Before the meeting:** start the service, open http://localhost:8100/demo in Chrome, test the mic once, and check the
badge (Live AI if Ollama runs; offline also works). Optionally delete `data/leaptutor.db` for fresh demo data.

## 1. The problem (30 s)
"LMS platforms deliver content. Their AI chatbots answer questions and forget the student. Our tutor **remembers how each
student learns** and uses the institute's own material."

## 2. Grounded tutor (2 min), as **Priya (new learner)**
1. Click the suggestion **"When do I use sein in the Perfekt?"**
   → point at the **S1 citation** and the *Course material used* panel: "It answers from Frau Schmidt's notes, not the internet."
2. Type **"What is the capital of France?"**
   → "It knows this isn't in the course and says so." Press **Ask my teacher** (we answer it as the teacher in step 6).

## 3. Instant correction and memory (2 min), still as Priya
1. Type **"Gestern ich habe nach Berlin gefahren und ich möchte ein Kaffee."**
   → three correction cards appear *before* the reply finishes, each tagged *Saved to Learner Memory*.
2. Open **Learner Memory**: Priya's Error DNA was just created from that one sentence.

## 4. The memory over time (2 min), switch to **Aarav (2 weeks)**
1. Headline: *#1 pattern to fix: Perfekt with sein, slips across chat and speaking.*
2. Show the trend, the channels (chat + speaking) and real example sentences.
3. Click **Start practice**: the first drill is *"You wrote: … write it correctly."*
   "His own sentence from last week. That's the difference." Answer it correctly and watch mastery rise.

## 5. Speaking Room (2.5 min)
1. **Speaking Room → At the bakery.** The AI greets you in German out loud.
2. Tap the mic: **"Guten Morgen!"** → **"Ich möchte ein Kaffee und zwei Brötchen, bitte."**
   → the baker answers *"Aha, einen Kaffee!"* (a natural recast), a correction card appears, and goals tick off.
3. **"Was kostet das?"** → **"Das ist alles, tschüss!"** → **End & get report**.
4. In the report press **Say it** on the correction → word-level pronunciation feedback.
5. "This mistake is now in the same memory as the chat mistakes."

## 6. Teacher view (1.5 min), switch to **Teacher · Anna**
1. **Tutor Studio:** persona, instructions, *allow general knowledge*. Upload a file live (e.g. a PDF worksheet), then
   use the **retrieval tester** to show the tutor can find it.
2. **Questions for you:** answer Priya's escalated question; it appears in her chat.
3. **Class Insights:** "Three students struggle with Perfekt + sein, so that's tomorrow's lesson."

## 7. Close (30 s)
"Runs on free local AI, plugs into your web and mobile apps through a documented API, and the same memory works for
IELTS English or any language pack next."
