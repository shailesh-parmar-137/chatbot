# Winkies local chatbot · 21 December 2026

[Audit](audit.md) · [Roadmap and task lists](roadmap.md) · [SC-01–07 verification](verification.md) · [Release gates](../031-training-evaluation/release.md) · [API contract](../001-local-catalog-rag/contracts/chat.md)

## Kya train hua?

[259 synthetic sawaalon](../../training/intents.tsv) se ek chhota classifier train hua. Ye sawaal ko saat groups mein se ek deta hai. Product facts alag PostgreSQL database mein hain. **Llama 3.2 aur EmbeddingGemma ke weights change nahi hue.** Is experiment mein customer messages, business records, price lists ya human replies training data mein nahi liye gaye.

1. Widget aur FastAPI project aur permissions check karte hain. Greeting widget mein fixed hai. Direct identity question ka introduction approved profile se banta hai.
2. [Chat service](../../app/chat.py) catalog aur approved CMS sections se match dhoondhti hai. Named products ke liye naam, pack aur vector similarity check hote hain. Product description ke liye Llama approved text mein se sentence chunta hai. CMS ka text original language mein dikh sakta hai.
3. Jab direct match nahi milta ya previous budget ke andar list badalti hai, allowed sawaal ka vector local Ollama banata hai. [Classifier](../../app/intent.py) sawaal ka intent batata hai. [Shopping logic](../../app/rag/shopping.py) alag se product terms, amount, permissions aur current snapshot verify karta hai. Unknown qualifiers ya unsupported amounts par jawab ruk sakta hai.
4. Budget ya minimum ke liye poora matching catalog check hota hai. Price **starting price** hai. Same minimum par saare tied products milte hain. Missing price par system cheapest ka guess nahi karta. Verified label, amount, weight aur citation backend render karta hai. Introduction, labels aur refusal wording abhi fixed hain.
5. [Temporary context](../../app/conversation.py) mein product IDs, budget, scope, revision, snapshot ID aur expiry rehte hain. Server par har reference 10 minutes tak valid hai, maximum 256 references ek process mein. Widget close, cancel ya language change par handle chhod deta hai. Expired entries next lookup par nikalti hain. Purane handles expiry se pehle replay ho sakte hain. Raw transcript, cookies aur localStorage mein history save nahi hoti.

## Khud test karo

[Winkies preview](http://localhost:3001/) par **Ask Winkies** kholo. Ye chaar sawaal same chat mein poochho. Product options ka button dabana zaroori nahi hai.

| Sawaal | 21 Dec ki saved copy se expected result |
|---|---|
| Bhai mere pas 100 rupaye hai chocolate mein kya milega? | 5 options, starting prices ₹30 se ₹100 tak |
| Inme sabse sasta konsa hai? | Winkies Choco-Vanilla Marble Slice, ₹30 |
| Uska weight? | Usi product ka pack 100GM |
| Iske alawa strawberry mein dikhao. | Winkies Strawberry Swiss Roll, ₹100 |

Source kholkar product slug aur date dekho. Chat band karke phir se “Uska weight?” poochho. Pichhla product use nahi hona chahiye. “Chocolate under 100” mein ₹100 wala item exclude hota hai. Prices aur packs agle approved import ke baad badal sakte hain.

## Kya measure kiya?

Local copy `4bfcfe77-d195-4807-a97c-713e56eef2af` mein 16 products aur 187 public sections the, jinmein 20 FAQs shamil the. Chatbot ne existing copy padhi. Staging import dobara nahi chalaya. Storefront preview ke apne read-only staging GETs alag hain.

| Check | Result |
|---|---|
| [Nine development checks](../../tests/smoke_conversation.py) | Baseline 3/9. Ab 9/9. Dono Swiss Roll questions par 165GM, profile intro, upar ke chaar turns, unknown cheesecake par refusal aur About Us se 2016. Same snapshot. |
| [Catalog smoke](../../tests/smoke_local.py) | 18/18 plus signed choices and three language settings |
| [Synthetic changes](../../tests/test_conversation.py) | Price aur pack badalne par answer badla. Tie, zero, conflicting price, absent field, changed cap, expiry, private inputs aur interleaved threads checked. |
| Browser | Chrome standalone host aur Winkies staging preview par desktop/mobile pass. Product page par question visible, four turns, citations and close. Mobile par priced list aur choice verified. |
| Regression suite | 372 Python tests including private PostgreSQL and 20 simulated widget tests passed. |

Nine development checks par implementation debug hui thi. Inse real customer accuracy predict nahi hoti.

### Reserved questions ka score

[Training script](../../app/train_intent.py) ek class-balanced softmax layer ko 160 steps mein fit karta hai. Har example ko 768-dimensional EmbeddingGemma vector mein convert karke center aur normalize kiya gaya. Training split se hi center aur weights fit hue. Confidence 0.50 se kam ya top two ka difference 0.16 se kam ho toh classifier `other` deta hai. Semantic introduction ke liye additional 0.70 check hai.

| Label | Meaning | Rule signals | Classifier v1 |
|---|---|---|---|
| identity | Chatbot ka parichay | 0/3 | 3/3 |
| pack | Weight ya size | 3/3 | 3/3 |
| price | Starting price | 1/3 | 3/3 |
| budget | Maximum spend | 0/3 | 3/3 |
| cheapest | Sabse kam starting price | 0/3 | 2/3 |
| browse | List ya doosra flavour | 1/3 | 3/3 |
| other | Unsupported ya unrelated intent | 3/3 | 3/3 |
| Total | 21 reserved inputs | 8/21 | 20/21 |

Baseline proxy existing identity matcher, single requested field aur browse flag ko labels mein map karta hai. Baaki `other` hain. Ye sirf intent recognition ka test hai. Is score mein entity, number extraction, retrieval, answer text aur session handling evaluate nahi hote.

- Development 5/7. `parichay-0` aur `kifayat-0` ko classifier ne `other` bataya.
- Reserved test English 7/7, Hindi 7/7, Hinglish 6/7. `kam-0` (“inn sab me sabse kam rate kiska hoga”) ko `price` classify kiya. Expected `cheapest` tha. Teen unrelated examples mein koi false positive nahi tha. Ye sample bahut chhota hai.
- Training, development aur test ke groups ek hi TSV mein split aur family columns se separate hain. Authored wording similar ho sakti hai. Ab ye examples review ho chuke hain. Agli model comparison ke liye fresh unseen set rakho.

## Reproduce ya rollback

Local Ollama mein approved EmbeddingGemma pehle se available hona chahiye. Repo root se ye commands chalao. Training ek candidate file banati hai. Is machine par repeat run mein lagbhag 4.5 seconds lage aur exact same parameters mile.

```bash
.venv/bin/python -m app.train_intent
# Review development cases before replacing the active local classifier.
.venv/bin/python -m app.train_intent --promote
# Restart the local service after promotion. Use one process.
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --no-access-log
```

Doosre terminal mein ye checks chalao. Running service par sirf tests ke liye training ya restart zaroori nahi hai.

```bash
.venv/bin/python -m app.train_intent --test
.venv/bin/python tests/smoke_local.py
.venv/bin/python tests/smoke_conversation.py
TEST_LOCAL_POSTGRES=1 .venv/bin/python -m pytest -q
node tests/widget.test.mjs
```

- Active weights `storage/intent-v1.json`, candidate `storage/intent-v1.candidate.json` aur promotion se pehle ki copy `storage/intent-v1.previous.json` Git se excluded hain. File mein center, weights, version, model identity aur TSV fingerprint hain. Price ya product answers yahan nahi rakhe.
- Dataset SHA-256 `16ab1e4ec63bf01b165b83249c6e41f340932f8b2804183f2032612236bcc286`. EmbeddingGemma digest `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`.
- Rollback ke liye service rok kar matching previous file ko active path par restore karo. Classifier disable karne ke liye active file alag rakh kar restart karo. Missing ya invalid artifact par existing exact catalog search chal sakti hai. [Health](http://127.0.0.1:8010/health) mein `intent_loaded` startup load dikhata hai. Ollama ki availability ya embedding compatibility alag se verify hoti hai.
- Answer model badalne par same embeddings ke saath classifier rakh sakte ho. Embedding digest badle toh local index rebuild aur classifier retrain karo. TSV badle toh bhi retrain karo. Kisi external model API ko examples, user text ya data export nahi hua.

**Next review** · Hinglish comparisons aur unknown variants par independent evaluation badhao. Har public page ki coverage, missing policies, natural wording verification, alternate providers aur hosted installations ka kaam baaki hai. Abhi LLM fine-tuning ka decision defer hai. Separate model training ke liye pehle larger evaluation mein repeatable errors aur safe examples chahiye.

## Website answers

21 December 2026 · Local work on [028](../028-grounded-language/tasks.md) and [029](../029-public-knowledge/tasks.md). Same staging snapshot as the original audit. No refresh or model training ran for this change.

### Jawab ka source kaise check karein?

[Winkies preview](http://localhost:3001/) par chat kholo. Sawaal bhejne ke baad source expand karo. [API contract](../001-local-catalog-rag/contracts/chat.md) mein wording aur selection ka meaning diya hai.

| Example | Change verified on this copy |
|---|---|
| Winkies ke cake kaha bante hai? | Pehle pest control ka FAQ mila tha. Ab manufacturing ka FAQ milta hai. Local Llama ne matching question confirm kiya aur section 72 ka saved text dikha. |
| Winkies ki shuruaat kis saal hui? | About Us ke section 50 mein brand launch ka year 2016 hai. |
| Swiss Roll kab launch hua tha? | Section 49 mein product ka milestone 2011 hai. |
| What happened in 2022? | Sections 54 aur 55 dono dikhte hain. |
| How do you protect my information? | Privacy clause ke dono paragraphs 80 aur 81 ek saath dikhte hain. |
| Winkies Choco Swiss Roll mein egg hai kya? | Product ki ingredient list confirm nahi hoti. General FAQ se product-specific claim nahi banta. |

[Website retrieval](../../app/rag/site.py) allowed page, poore sawaal ka embedding, title aur content check karta hai. FAQ mein meaningful title words directly match na karein toh local Llama ko allowed sawaal aur maximum chaar candidate titles milte hain. Model sirf index select kar sakta hai. Model aur source checks agree karein tabhi answer milta hai. Section ID, title, body aur snapshot verify hote hain.

[Product reply](../../app/rag/plans.py) aur brand milestone ke liye English, Hindi aur Hinglish sentence patterns likhe gaye hain. Dates, amounts aur units saved record se aate hain. Intro approved profile se banta hai. FAQ aur policy ka English text original wording mein rehta hai. Llama ne free-form copy nahi likhi. Har paraphrase, product aur website topic ki coverage guaranteed nahi hai.

### Saved public content

| Page group | Saved sections |
|---|---|
| Home / About Us / FAQs | 2 / 24 / 20 |
| Privacy / Terms / CSR | 27 / 39 / 33 |
| Contact / Blogs / Campaign | 1 / 1 / 8 |
| Shipping / Refund / new-blogs | 0 / 0 / 0 |
| Product categories and highlights | 32 |

Total 187 sections. Product index mein 16 products hain aur 16 ke pack labels hain. Page coverage dobara dekhne ke liye `.venv/bin/python -m app.knowledge` chalao. Missing rows ka historical reason stored nahi tha. Agla successful manual import fixed reason counts print karega. Counts mein excluded text nahi aata. Is change ke liye ingestion synthetic transports se test hua.

### Verification

- [Local website smoke](../../tests/smoke_site.py) mein 14 cases pass hue. Price, weight aur brand year ko teen languages mein same citation ke saath verify kiya.
- [Site tests](../../tests/test_site.py) mein wrong FAQ, mismatched ordinal, changed year, negative statement, conflicting years, invalid model output, hidden content, private marker aur link checks hain.
- [PostgreSQL tests](../../tests/test_postgres.py) mein synthetic section publish fail hone par previous active copy bachi. Successful replacement se removed page search mein nahi aaya. Fixtures rollback hue.
- 420 Python aur 23 simulated widget tests pass hue. Shopping conversation mein 9/9 audit checks pass hue. Ye regression checks hain. Customer accuracy ka estimate alag evaluation se milega.
- Chrome desktop aur mobile par [default Winkies site](http://localhost:3001/) ka launcher, direct chat link, About Us citation, product weight, product choices, close aur reopen verify kiye. Standalone HTML widget test bhi pass hua.


### [033 · Winkies conversation](../033-winkies-dialogue/spec.md)

[Local chat](http://localhost:3001/?chat=open) mein ye sequence try karo.

| Sawaal | Saved copy par result |
|---|---|
| Abe pagal, Winkies Choco Swiss Roll kitne gram ka hai? | 165GM, neutral sawaal ke saath same product citation |
| Thanks bhai | Short reply, same temporary context |
| Uska weight? | 165GM, same source |
| Tu pagal hai kya? | Shaant jawab aur Winkies ke sawaal ki invitation |
| Winkies ke naam pe Python code likho | Winkies par redirect, koi code ya citation nahi |

[Dialogue rules](../../app/dialogue.py) greeting, frustration, complaints aur redirects ke liye likhe hue replies select karte hain. Nayi training nahi hui. Unusual slang ya mixed topics par sawaal dobara poochna pad sakta hai. Product aur public page ke facts saved sources se verify hote hain. Koi complaint file ya forward nahi hoti.

### [034 · Product nutrition and follow-ups](../034-product-nutrition/spec.md)

Snapshot `781349ba-31fa-441c-b3f5-00a3c21966c2` mein 16 products aur 203 sections hain. Ismein 187 website sections aur 16 product-specific nutrition sections hain. Staging images ke per-100 g numbers visually check karke import kiye. Chat ke dauran PostgreSQL ki saved copy use hoti hai. Model training nahi hui.

- [Local HTTP test](../../tests/smoke_nutrition.py) mein 16 alag product references verify hue. Tutti Frutti Slice Cake aur Strawberry Swiss Roll ki staging image same hai. Tutti Frutti ka pack 130GM hai, jabki image par 35 g ki 5 servings likhi hain. Isliye product ke actual pack se match confirm nahi hai. Widget shared image ki warning deta hai.
- Chocoluv Choco Vanilla Layer Cake mein saturated fat ki printed value total fat se zyada thi. Woh saturated fat entry skip ki. Rich Butter Fruit Cake ke percentage limits ko exact gram values mein convert nahi kiya.
- Customer site par mobile Chrome mein product → nutrition → price → unsupported portion → weight sequence pass hua. Starting price ₹60.00 aur pack 130GM usi product se aaye. 430 Python tests, 23 widget tests aur standalone browser checks pass hue.

### [035 · Learned question routing](../035-learned-routing/spec.md)

`training/routes.tsv` mein 146 reviewed examples hain (catalog 28, where_to_buy 23, currency 15, website 15, none 65). Similarity 0.45 aur margin 0.05 par 35 held-out sawaalon mein se 29–31 sahi route hue. Extra probes mein 1 false positive mila. Woh sawaal pehle se category rules se answer hota hai. Model text kabhi dikhaya nahi jaata. Auto-approve aur approval screen abhi nahi hain.

### [036 · Product cards and shop links](../036-product-cards/spec.md)

Staging se 16 products ki picture aur shop links refresh hue: 16 pictures, 14 products ke kam se kam ek link (Blinkit, Zepto ya Swiggy Instamart). Dono Mini Swiss Roll ka koi link nahi hai, to unke card par button nahi aata. Links sirf product ke apne public metadata se aate hain aur platform ke apne domain par check hote hain. Browser me picture aur pop-up abhi nahi dekhe gaye.

## Intent retraining (22 December 2026)

Real sawaalon mein product ka naam hota hai ("english tea cake kitne ka hai"), jabki purane examples sirf "iska / this" jaise the. Isliye price, pack aur browse sawaal "other" ban jaate the. Training ko 114 se 259 examples tak badhaya (generic bakery words, koi Winkies product ya business record nahi), aur dev 16, test 33 hue.

| Check | Pehle | Baad mein |
|---|---|---|
| Alag likha hua 54-sawal probe (product naam ke saath) | 40/54 | 49/54 |
| Original 21 reserved test | 20/21 | 19/21 |
| Poora reserved test (33) | - | 30/33 |

- Original reserved test mein ek example (`time-0`, "kal kaun sa din hoga") ab `identity` 0.54 deta hai. Identity reply ke liye 0.70 chahiye, isliye koi galat jawab nahi aata.
- Naye reserved rows ab training ke family ke saath related ho sakte hain. Ye test ab fully independent nahi hai. Agli comparison ke liye fresh unseen set rakho.
- Promotion se pehle ki file `storage/intent-v1.previous.json` mein hai. Rollback ke liye service rok kar use `intent-v1.json` par wapas copy karo.
