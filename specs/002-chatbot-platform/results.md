# Winkies local chatbot · 21 December 2026

[Audit](audit.md) · [Roadmap and task lists](roadmap.md) · [API contract](../001-local-catalog-rag/contracts/chat.md)

## Kya train hua?

[114 synthetic sawaalon](../../training/intents.tsv) se ek chhota classifier train hua. Ye sawaal ko saat groups mein se ek deta hai. Product facts alag PostgreSQL database mein hain. **Llama 3.2 aur EmbeddingGemma ke weights change nahi hue.** Is experiment mein customer messages, business records, price lists ya human replies training data mein nahi liye gaye.

1. Widget aur FastAPI project aur permissions check karte hain. Greeting widget mein fixed hai. Direct identity question ka introduction approved profile se banta hai.
2. [Chat service](../../app/chat.py) catalog aur approved CMS sections se match dhoondhti hai. Named products ke liye naam, pack aur vector similarity check hote hain. Product description ke liye Llama approved text mein se sentence chunta hai. CMS ka text original language mein dikh sakta hai.
3. Jab direct match nahi milta ya previous budget ke andar list badalti hai, allowed sawaal ka vector local Ollama banata hai. [Classifier](../../app/intent.py) sawaal ka intent batata hai. [Shopping logic](../../app/rag/shopping.py) alag se product terms, amount, permissions aur current snapshot verify karta hai. Unknown qualifiers ya unsupported amounts par jawab ruk sakta hai.
4. Budget ya minimum ke liye poora matching catalog check hota hai. Price **starting price** hai. Same minimum par saare tied products milte hain. Missing price par system cheapest ka guess nahi karta. Verified label, amount, weight aur citation backend render karta hai. Introduction, labels aur refusal wording abhi fixed hain.
5. [Temporary context](../../app/conversation.py) mein product IDs, budget, scope, revision, snapshot ID aur expiry rehte hain. Server par har reference 10 minutes tak valid hai, maximum 256 references ek process mein. Widget close, cancel ya language change par handle chhod deta hai. Expired entries next lookup par nikalti hain. Purane handles expiry se pehle replay ho sakte hain. Raw transcript, cookies aur localStorage mein history save nahi hoti.

## Khud test karo

[Winkies preview](http://127.0.0.1:5173/) par **Ask Winkies** kholo. Ye chaar sawaal same chat mein poochho. Product options ka button dabana zaroori nahi hai.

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
- Dataset SHA-256 `b9022002262118063326249692dfb6892af585ed73d797b367f71c36ec693ea5`. EmbeddingGemma digest `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`.
- Rollback ke liye service rok kar matching previous file ko active path par restore karo. Classifier disable karne ke liye active file alag rakh kar restart karo. Missing ya invalid artifact par existing exact catalog search chal sakti hai. [Health](http://127.0.0.1:8010/health) mein `intent_loaded` startup load dikhata hai. Ollama ki availability ya embedding compatibility alag se verify hoti hai.
- Answer model badalne par same embeddings ke saath classifier rakh sakte ho. Embedding digest badle toh local index rebuild aur classifier retrain karo. TSV badle toh bhi retrain karo. Kisi external model API ko examples, user text ya data export nahi hua.

**Next review** · Hinglish comparisons aur unknown variants par independent evaluation badhao. Har public page ki coverage, missing policies, natural wording verification, alternate providers aur hosted installations ka kaam baaki hai. Abhi LLM fine-tuning ka decision defer hai. Separate model training ke liye pehle larger evaluation mein repeatable errors aur safe examples chahiye.
