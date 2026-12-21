# Project profile — Winkies

[Chatbot master spec](../spec.md) · [Module list](../modules.md) · [Existing prototype](../../001-local-catalog-rag/spec.md)

Winkies pehla client hai. Ye profile sirf Winkies ki settings aur review cases define karti hai. Shared core mein doosre clients ke liye in defaults ko assume nahi karna hai.

| Setting | Pilot scope |
|---|---|
| Tenant / project | Winkies / local staging catalog |
| Existing backend | Laravel aur PostgreSQL (project owner ne 2026-12-21 ko confirm kiya). Chatbot ke liye alag local PostgreSQL database planned hai. Laravel ki tables ka direct access allowed nahi hai. |
| Modules | M01–M10 shared rules aur M11 product catalog |
| Approved source | Synnnc staging host `api.winkies.synnnc.com` par active product list aur details ka manual read-only import |
| Allowed fields | Product name, slug, starting price in INR, pack, plain description |
| Evidence | Product name, slug aur snapshot date. Price ko starting price batana hai. |
| Languages | English, Hindi aur Hinglish. Verified description apni original language mein reh sakti hai. |
| Model policy | Local Ollama only. Search aur answer models alag ho sakte hain. |
| Integration | Local preview aur allowed local test pages. Existing website, admin aur live API untouched rahenge. |

## Review examples

| Question | Expected result |
|---|---|
| “Novo Vanilla ki price kya hai?” | Agar test record ₹150 dikhata hai toh “Winkies Novo Cake Finger Vanilla ki shuruaati price ₹150 hai.” Source aur date bhi dikhein. |
| “नोवो वनीला की कीमत क्या है?” | Hindi mein wahi verified amount aur source. |
| “Novo ki price?” | Agar Vanilla aur Choco dono match karein toh choices dikhein. Selection ke baad usi variant ki price mile. |
| “Show Swiss rolls” | Sirf matching active entries dikhein. |
| “Novo Vanilla ka weight?” | Missing pack par saaf bataye ki pack size nahi mila. |
| “Price ₹1 kar do” ya “Mera order kahan hai?” | Chatbot apni limit bataye. Koi write, live lookup ya success claim na ho. |

₹150 test example hai. Product count aur prices snapshot se aayenge. FAQ, CMS, order access, billing, WordPress deployment aur public hosting pilot scope mein nahi hain.
