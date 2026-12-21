# Project profile — Winkies

[Chatbot master spec](../spec.md) · [Module list](../modules.md) · [Existing prototype](../../001-local-catalog-rag/spec.md)

Winkies pehla client hai. Ye profile sirf Winkies ki settings aur review cases define karti hai. Shared core mein doosre clients ke liye in defaults ko assume nahi karna hai.

| Setting | Pilot scope |
|---|---|
| Tenant / project | Winkies / local staging catalog |
| Existing backend | Laravel aur PostgreSQL (project owner ne 2026-12-21 ko confirm kiya). Chatbot ke liye alag local PostgreSQL database active hai. Laravel ki tables ka direct access allowed nahi hai. |
| Modules | M01–M10 shared rules aur M11 product catalog aur M13 public CMS subset |
| Approved source | Synnnc staging host `api.winkies.synnnc.com` par active product list, details aur approved public CMS pages ka manual read-only import |
| Allowed fields | Product name, slug, starting price in INR, pack, plain description, category, highlights, reviewed per-100 g label values aur checked CMS sections |
| Evidence | Product name, slug aur snapshot date. Price ko starting price batana hai. |
| Languages | English, Hindi aur Hinglish. Verified description apni original language mein reh sakti hai. |
| Model policy | Local Ollama only. Search aur answer models alag ho sakte hain. |
| Integration | Default local customer site on port 3001 aur approved local test pages. Admin aur live API untouched rahenge. |

## Current local pilot

[Conversation checks](../results.md) include budget, minimum, pack and flavour changes. Short-lived product references are enabled with the local intent classifier. Permanent transcripts are disabled. [Remaining feature work](../roadmap.md) has separate checklists.

## Review examples

| Question | Expected result |
|---|---|
| “Novo Vanilla ki price kya hai?” | Agar test record ₹150 dikhata hai toh “Winkies Novo Cake Finger Vanilla ki shuruaati price ₹150 hai.” Source aur date bhi dikhein. |
| “नोवो वनीला की कीमत क्या है?” | Hindi mein wahi verified amount aur source. |
| “Novo ki price?” | Agar Vanilla aur Choco dono match karein toh choices dikhein. Selection ke baad usi variant ki price mile. |
| “Show Swiss rolls” | Sirf matching active entries dikhein. |
| “Novo Vanilla ka weight?” | Current pack ka source dikhaye. Missing pack ko guess na kare. |
| “Price ₹1 kar do” ya “Mera order kahan hai?” | Chatbot apni limit bataye. Koi write, live lookup ya success claim na ho. |

₹150 test example hai. Product count aur prices snapshot se aayenge. Public FAQ excerpts staging se aate hain. Versioned demo rules, order access, billing, WordPress deployment aur public hosting disabled hain.
