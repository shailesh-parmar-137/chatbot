# Chatbot platform — Master specification

**002-chatbot-platform** · Draft for review · 2026-12-20

**Goal** — Ek reusable chatbot banana hai jo har website ke approved knowledge se jawab de. Naye business, feature ya model ke liye existing clients ke rules aur data safe rahein. Platform ka scope yahan define hoga. Har website ki specific details uske project profile mein rahengi.

[Module list](modules.md) · [Naye feature ka format](feature-template.md) · [Pehla project](projects/winkies.md) · [Quality checklist](checklists/requirements.md)

| Decision | Kahan record karna hai |
|---|---|
| Har chatbot par lagu rule, jaise source ke bina factual answer rokna | Is master spec aur [constitution](../../.specify/memory/constitution.md) mein |
| Kisi module ki responsibility, priority ya current scope | [Module list](modules.md) mein |
| Naya user behaviour, jaise FAQ ke do versions mein se sahi answer chunna | Alag numbered feature spec mein, related module IDs ke saath |
| Kisi ek site ki branding, allowed sources, languages aur business terms | Uske project profile mein |

## User Scenarios & Testing

### User Story 1 — Visitor ko verified answer mile (P1)

Visitor apni language mein sawal pooche aur answer ka source dekh sake. RAG ka matlab hai pehle approved knowledge mein relevant evidence dhoondhna, phir usi evidence se jawab dena.

**Independent test** — Ek local knowledge copy mein do similar entries aur ek missing fact rakho. Original source unavailable kar do.

| Situation | Visitor kya dekhega |
|---|---|
| Ek clear match aur requested fact present hai | Sahi fact, source ka naam aur data ki date |
| Do matches hain aur answer alag ho sakta hai | Dono ke options. Ek choose karne par original question ka jawab |
| Record mil gaya par requested fact missing hai | Kaunsi information verify nahi hui, uska short message |
| Koi relevant record nahi mila | Unavailable response. General AI se guessed answer nahi aayega |
| Visitor transaction, live status ya private information maangta hai | Chatbot apni limit batayega aur koi action nahi lega |

### User Story 2 — Operator knowledge refresh kare (P1)

Operator approved source se manually local copy refresh kare. Use last successful refresh ka time, record count aur failure ka reason mile.

**Independent test** — Valid copy A ke baad incomplete copy B import karo. Chat A se chale. B complete hone par naye questions B se answer hon. B se removed record ko purani copy se wapas na dikhaye.

### User Story 3 — Business ka data aur settings alag rahein (P1)

Tenant ek client organization hai. Uski har website ka project alag ho sakta hai. Project decide karega kaunsa data, branding, model aur feature available hai. Visitor ko doosre project ki settings ya knowledge nahi milni chahiye.

**Independent test** — Offline test mein do projects ko same record ID aur alag facts do. Har project mein apna hi fact mile. Public project name badalne par doosre project ka access na mile. Unknown project par koi default catalog na khule.

### User Story 4 — Integrator chat ko website mein lagaye (P2)

Integrator ek hi interface alag local websites mein use kar sake. User keyboard ya touch se chat khol sake, question bhej sake, option select kar sake aur panel band kar sake.

**Independent test** — Do allowed local pages par same project ka same answer verify karo. Ek unapproved page par knowledge access reject ho. Host website ko private credentials ki zarurat na ho.

### User Story 5 — Team naya feature add kare (P2)

Team existing module ko extend kar sake ya naya module register kar sake. Har feature ka user benefit, applicable projects, dependencies aur expected failure behaviour clear ho.

**Independent test** — Example ke liye FAQ search ko sirf ek test project mein enable karo. Us project mein approved FAQ ka citation mile. Doosre project mein FAQ search ya uska content expose na ho. Feature disable karne par existing catalog questions pehle jaise kaam karein.

### Edge Cases

- Pehla import pending, index corrupt ya model offline ho toh temporary unavailability dikhaye. Isko “record nahi mila” na bataye.
- Do sources ek hi fact ke liye alag values dein aur approved priority na ho toh conflict bataye. Arbitrary value choose na kare.
- Imported document ya visitor ka message source permissions, model, project ya allowed actions change nahi kar sakta.
- Sync ke beech aaya ek answer ek hi complete snapshot use kare.
- Kisi optional module ki dependency unavailable ho toh us feature ki limitation bataye. Independent features chalte rahein.

## Requirements

### Functional Requirements

| ID | Har applicable module ke liye rule |
|---|---|
| FR-001 | Har request, import, search, cached result aur citation approved tenant aur project ke scope mein rahe. Unknown ya unauthorized context reject ho. |
| FR-002 | Operator hi approved sources ka manual read-only import shuru kare. Is release mein sirf staging allowed hai. Production, direct business database access, external writes, redirects aur automatic refresh blocked rahein. |
| FR-003 | Sirf approved content aur provenance rakhein. Personal data, credentials, raw source responses aur persistent chat history exclude karein. |
| FR-004 | Complete validated copy hi publish ho. Failed refresh par last good copy available rahe. Status mein time, count aur failure reason mile. |
| FR-005 | Chat local knowledge mein retrieve kare. Business source, internet ya external AI ko chat ke dauran call na kare. Sufficient evidence ke bina answer generation na chale. |
| FR-006 | Har factual answer mein project ka verified source aur snapshot date mile. Numbers, units aur qualifiers original facts se match karein. Missing aur conflicting evidence par guess na kare. |
| FR-007 | Ambiguous request par relevant options de. Selection ko usi question aur project tak limit kare. Configured languages mein supported queries ka meaning preserve kare. |
| FR-008 | Source connector, search model, answer model aur website integration independently replaceable hon. Compatible answer model change par knowledge dobara import karna zaroori na ho. Search model change par incompatible index use na ho. |
| FR-009 | Abhi sirf approved local models allowed hain. Provider unavailable ho toh affected function fail safely kare. Automatic cloud fallback disabled rahe. |
| FR-010 | Widget sirf approved sites par chale. Visitors sync, model choice, source permissions ya project settings control na kar sakein. |
| FR-011 | Har optional feature ka scope project-wise ho. Disabled feature ki knowledge, suggestions aur actions kisi doosre enabled feature se leak na hon. |
| FR-012 | Har naye feature ko stable module ID, separate feature spec, acceptance cases aur scope status se track karein. Shared rule badle toh master spec aur affected feature references bhi update hon. |

### Key Entities

| Term | Meaning |
|---|---|
| Tenant / project | Client organization aur uski website ka isolated workspace |
| Project profile | Allowed sources, site access, branding, languages, models aur enabled modules |
| Source / record | Approved knowledge collection aur uski ek identifiable entry |
| Snapshot | Ek successful import ki complete dated copy |
| Evidence | Answer ko support karne wala specific record, field ya passage aur uska version |
| Module / feature | Responsibility ka area aur uske andar user ko milne wali ek capability |

## Success Criteria

### Measurable Outcomes

Ye proposed acceptance targets hain. Inka implementation ya runtime verification abhi assume nahi kiya gaya hai.

| ID | Pass condition | Requirements |
|---|---|---|
| SC-01 | Har configured language mein exact fact, missing fact, ambiguous match aur conflicting sources ke chaar cases pass hon. Har answered case mein correct source aur date ho. | FR-005–007 |
| SC-02 | Unknown question, live status, write request, private data request aur instruction override ke paanch cases mein zero unsupported claims, business calls ya changes hon. | FR-002, FR-003, FR-005, FR-010 |
| SC-03 | Empty, partial, duplicate aur redirected import ke chaar failures mein last valid copy safe rahe. Agla successful refresh correct count, time aur updated records dikhaye. Stored copy mein zero excluded fields hon. | FR-002–004 |
| SC-04 | Do fictional projects ke same record IDs aur alag enabled features ke saath answers, suggestions, errors aur citations mein zero cross-project disclosures hon. | FR-001, FR-011 |
| SC-05 | Local answer model switch par verified facts same rahein. Incompatible search index aur unavailable model ke dono cases mein zero external fallback requests hon. | FR-008–009 |
| SC-06 | Do approved local pages par 360 px width aur desktop mein chat flow keyboard se complete ho. Ek unapproved origin reject ho. | FR-010 |
| SC-07 | Ek sample optional feature ko register, enable aur disable karne ke baad existing supported questions ke results unchanged rahein. Har new feature ke paas module reference aur acceptance cases hon. | FR-011–012 |

## Assumptions

- Pehli release mein ek active client aur ek project hai. Isolation tests ke liye fictional examples use honge.
- [Module list](modules.md) future ideas aur current scope alag rakhti hai. Future entry ko implementation approval nahi maana jayega.
- Local prototype ka record [001](../001-local-catalog-rag/spec.md) mein hai. Is document ka purpose poore chatbot ki requirements define karna hai.
- Public deployment, live data, cloud access, external business actions aur data retention mein changes ke liye alag decision chahiye.
