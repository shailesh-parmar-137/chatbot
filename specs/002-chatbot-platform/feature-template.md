# Naye chatbot feature ki specification

Is format ko next numbered Spec Kit feature ke liye use karo. Har feature mein [master spec](spec.md) ke applicable rules aur [module list](modules.md) ke IDs link karo.

| Field | Kya likhna hai |
|---|---|
| Feature name aur status | User ko kya karna hai, draft ya reviewed status |
| Module IDs | Primary module aur affected modules |
| Scope | Shared capability, optional feature ya project-only behaviour |
| Users aur benefit | Kaun use karega, kya problem solve hogi |
| Availability | Kis project mein enabled hai aur disabled hone par kya dikhega |
| Data aur permissions | Approved sources, allowed fields, actor, access aur retention |
| Dependencies | Kaunsi existing capabilities chahiye aur failure ka kya effect hoga |
| Out of scope | Kaunse related actions is feature ka part nahi hain |

## User Scenarios & Testing

Har story ke liye priority, starting condition, user action aur expected outcome likho. Ek happy path, missing ya conflicting data, unauthorized access aur disabled feature ka case include karo. Jahan apply na ho wahan reason likho.

## Requirements

Har requirement ko feature ke andar unique ID do. Input, observable behaviour, output aur fallback define karo. Relevant master rules ko reference karo. Agar nayi permission chahiye toh us decision ko explicit rakho. Key entities aur project scope identify karo.

## Success Criteria

Har requirement ka measurable pass condition likho. Existing functionality, source accuracy aur cross-project isolation ke regression cases include karo.

## Assumptions

Confirmed decisions, assumptions aur unresolved questions alag rakho. Review se pehle check karo ki reader samajh sake ki feature kis project par apply hota hai aur kaunsa behaviour abhi future scope mein hai.
