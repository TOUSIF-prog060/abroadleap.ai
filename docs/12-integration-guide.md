# 12 · Integration guide: web app, 2 mobile apps, backend

How the AI service plugs into the rest of LeapOS / AbroadLeap One. Owners: **backend** (proxy, auth, events),
**frontend** (screens), **AI** (this service). The API reference is at `/docs`; the rules are in [03-api-contract.md](03-api-contract.md).

## 1. The shape of the integration

```
 Web app (Next.js)          Student app (Flutter)        Staff panel (web, role areas)
        │                           │                            │
        └──────── HTTPS + user JWT ─┴────────────────────────────┘
                                    │
                     LeapOS backend  /api/ai/*   (thin proxy, ~60 lines)
                      1. verify JWT → user, tenant, role, enrolled courses
                      2. add X-Service-Key, X-Tenant-Id, X-User-Id, X-User-Role
                      3. stream the response straight through (no buffering)
                                    │
                     LeapTutor AI service  /v1/*   (private network only)
                                    ▲
                     LMS events → POST /v1/memory/{student}/analyse   (homework, test answers)
```

**Rules:** the apps never call the AI service directly and never hold `SERVICE_KEY`. The AI service is not exposed
to the internet. Streaming endpoints (`chat`, `turns/stream`, `memory/.../stream`) must not be buffered by the
proxy, load balancer or CDN (set `X-Accel-Buffering: no`, disable response compression for `text/event-stream`).

## 2. Backend team: the proxy (NestJS example)

```ts
// ai-proxy.controller.ts — forwards /api/ai/* to the AI service, streaming-safe
@Controller('api/ai')
@UseGuards(JwtAuthGuard)
export class AiProxyController {
  constructor(private cfg: ConfigService) {}

  @All('*')
  async proxy(@Req() req: Request, @Res() res: Response, @CurrentUser() user: User) {
    const path = req.url.replace(/^\/api\/ai/, '/v1');
    // Optional hardening: block paths a role should never reach (e.g. students -> /v1/admin)
    if (user.role === 'student' && path.startsWith('/v1/admin')) throw new ForbiddenException();

    const upstream = await fetch(this.cfg.get('AI_URL') + path, {
      method: req.method,
      headers: {
        'content-type': req.headers['content-type'] ?? 'application/json',
        'x-service-key': this.cfg.get('AI_SERVICE_KEY'),
        'x-tenant-id': user.tenantId,
        'x-user-id': user.id,
        'x-user-role': user.role,            // student | teacher | admin
      },
      body: ['GET', 'HEAD'].includes(req.method) ? undefined : (req as any).rawBody ?? JSON.stringify(req.body),
      // @ts-ignore Node 18+ fetch streaming upload
      duplex: 'half',
    });
    res.status(upstream.status);
    upstream.headers.forEach((v, k) => k !== 'content-encoding' && res.setHeader(k, v));
    res.setHeader('X-Accel-Buffering', 'no');
    Readable.fromWeb(upstream.body as any).pipe(res);   // streams SSE token by token
  }
}
```
Multipart uploads (`/sources`) need the raw body: use `rawBody: true` in Nest or forward the request stream.

**Enrolment check (backend):** before forwarding `/tutors/{id}/chat`, check the student is enrolled in the tutor's
course (`GET /v1/tutors/{id}` returns `course_id`). Cache the tutor→course mapping.

**LMS → memory hook:** when a student submits homework or a written test answer in German, call
`POST /v1/memory/{student_id}/analyse` with `{ text, channel: "writing" | "test", ref_id: submissionId }`
(as `teacher`/`admin` role, server-to-server). The mistakes then appear in the student's Error DNA, drills and the
tutor's next reply. Fire-and-forget from a queue job.

**Users and tenants:** no sync needed. The AI service creates learner memory lazily on first use, keyed by the
backend's own ids. To delete a student's AI data (GDPR/DPDP request), call the planned
`DELETE /v1/memory/{student_id}` (roadmap) from the backend's deletion flow.

## 3. Web app (Next.js): what to build

| Screen | Endpoints | Notes |
|---|---|---|
| Tutor chat | `POST /chat` (SSE), `GET /conversations`, `GET /conversations/{id}/messages`, `POST /ask-teacher`, `POST /messages/{id}/feedback` | Render `meta.detected_errors` as cards before the reply finishes; `[S1]` → citation chips; on `done` replace text with `answer` |
| Learner Memory | `GET /memory/{id}/profile`, `/journey`, `/timeline`, `GET /memory/{id}/stream` (SSE) | Subscribe once per page; on `memory` events refetch the profile (debounce 300 ms) |
| Drills | `POST /memory/{id}/drills`, `POST .../answer` | Show `personal: true` drills with a ⭐ "your own sentence" badge |
| Practice tests | `GET /assessments`, `POST /assessments/start`, `POST /attempts/{id}/submit` | Show `categories[].mastery_before → mastery_after` |
| Speaking Room | `GET /speaking/scenarios`, `POST /sessions`, `POST /sessions/{id}/turns/stream`, `POST /end` | Reuse `demo/voice.js` (framework-free) or port it to a React hook |
| Teacher studio | `/tutors` CRUD, `/sources`, `/search`, `/escalations`, `/memory/class-overview`, `/admin/usage` | Teacher role only |

SSE from a POST is not possible with the browser's `EventSource`; use `fetch` + `ReadableStream` (see
`demo/app.js → sendMessage`) or `@microsoft/fetch-event-source`.

## 4. Student mobile app (Flutter, per the client's Master Blueprint)

| Need | Library | How |
|---|---|---|
| Streaming chat (SSE over POST) | `http` package (`client.send` + `stream.transform(utf8.decoder).transform(LineSplitter())`) | Parse `event:`/`data:` lines for `meta`, `token`, `done` |
| Speech-to-text (continuous, partial results, sound level) | `speech_to_text` | `listen(partialResults: true, localeId: 'de_DE')`, `onSoundLevelChange` drives the orb |
| Text-to-speech | `flutter_tts` | `setLanguage('de-DE')`, `setSpeechRate`, `awaitSpeakCompletion(true)`, queue per `sentence` event |
| Orb animation | `CustomPainter` + `AnimationController` | Same blob math as `demo/voice.js → Orb.draw` |
| Live memory | same SSE reader on `/memory/{id}/stream` | Only while the Memory screen is open (battery) |

The conversation logic of `demo/voice.js` (states, endpointing, barge-in, nudges) is framework-independent: port
the `VoiceConversation` class to Dart and swap the three browser APIs for the Flutter packages above (validate on real
low-end Android phones with Indian-accented German, as the client requires). Endpointing thresholds stay the
same (`800 ms`, `1100 ms` for A1–A2).

## 5. Staff app / panels (Teacher, Counsellor, Admin are role areas of the one web app per the Master Blueprint)

Teachers need three things on the phone: **escalation inbox** (`GET /escalations`, `POST /escalations/{id}/resolve`),
**class insights** (`/memory/class-overview`), and a **student's memory** before a 1:1 (`/memory/{id}/profile`).
Push notifications for new escalations: the backend polls `GET /escalations` every minute, or (roadmap) receives a
webhook from the AI service.

## 6. Environments and deployment

```
docker compose up --build        # ai-service; needs OPENAI_API_KEY in .env (see docker-compose.yml)
```
| Env | AI service | Model | Notes |
|---|---|---|---|
| Local dev | `start.bat` / `start.sh` | OpenAI (dev key) or offline | SQLite, seed data |
| Staging | Docker, 1 container | OpenAI (separate project/key) | `SERVICE_KEY` on, `SEED_DEMO_DATA=false` |
| Production | ≥2 containers behind the private LB | OpenAI (production key, budget limits) | PostgreSQL + pgvector, Redis, see [13-performance-and-scale.md](13-performance-and-scale.md) |

## 7. Integration checklist
- [ ] Backend proxy with JWT → identity headers; streaming passthrough verified with `curl -N`
- [ ] `SERVICE_KEY` set in both services; AI service on a private network
- [ ] Enrolment check before chat
- [ ] LMS homework/test → `/memory/{id}/analyse` job
- [ ] Web: chat, memory (with live stream), drills, tests, speaking, teacher studio
- [ ] Student app: chat, voice orb, memory, drills, tests
- [ ] Staff app: escalations, class insights, student memory
- [ ] Load test (see doc 13) before launch
