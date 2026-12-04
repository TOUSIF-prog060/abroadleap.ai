# Documentation index

Read in this order. Each document says where its feature lives in the code.

| # | Document | For whom |
|---|---|---|
| 00 | [Project charter](00-project-charter.md): goal, scope, team split, success criteria | Everyone, client |
| 01 | [Feature catalogue](01-feature-catalogue.md): every AI feature, status, code location | Everyone |
| 02 | [Architecture](02-architecture.md): components, request flow, providers | AI + backend |
| 03 | [API contract](03-api-contract.md): headers, endpoints, streaming, errors | **Backend + frontend** |
| 04 | [Data model](04-data-model.md): tables, PostgreSQL migration | AI + backend |
| 05 | [RAG pipeline](05-rag-pipeline.md): ingestion, chunking, hybrid retrieval, grounding | AI |
| 06 | [Learner Memory](06-learner-memory.md): signature feature design | AI, client |
| 07 | [Speaking Room](07-speaking-room.md): voice roleplay design + production upgrade path | AI + frontend |
| 08 | [Setup and run](08-setup-and-run.md): Windows/macOS steps, OpenAI key, model choice, cost, tests | Everyone |
| 09 | [Safety and governance](09-safety-and-governance.md) | AI, client |
| 10 | [Client demo script](10-demo-script.md): a 10-minute walkthrough | Presenter |
| 11 | [Roadmap](11-roadmap.md): from prototype to production | Everyone |
| 12 | [Integration guide](12-integration-guide.md): web app, student app, staff app, backend proxy, deployment | **All teams** |
| 13 | [Performance and scale](13-performance-and-scale.md): latency budget, measurements, scaling to thousands | AI + backend |
| 14 | [Client requirements traceability](14-requirements-traceability.md): every client AI requirement → status → next | Everyone |
| ★ | [Client AI requirements (skill)](client-requirements/SKILL.md): source of truth distilled from the 5 client documents | **Read first** |
| ADR | [Architecture decision records](adr/) | AI + backend |

**Documentation rule for the team:** every new feature adds or updates a row in `01-feature-catalogue.md`, updates the
relevant design doc, adds an entry to `CHANGELOG.md`, and, if it changes a design choice, gets a new ADR.
