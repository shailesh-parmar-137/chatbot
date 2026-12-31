const find = selector => document.querySelector(selector);
const params = new URLSearchParams(location.search);
const parentOrigin = document.referrer ? new URL(document.referrer).origin : location.origin;
const field = find('textarea');
// The box grows with what is typed (up to a few lines), so long text stays inside it.
function fit() {
  if (!field.style) return;
  field.style.height = 'auto';
  // scrollHeight leaves out the 1px border on each side of the box.
  field.style.height = Math.min((field.scrollHeight || 0) + 2, 132) + 'px';
}
function setField(value) { field.value = value; fit(); }
field.addEventListener?.('input', fit);
// Enter sends, Shift+Enter starts a new line.
field.addEventListener?.('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit?.(); }
});
const form = find('form');
const send = form.querySelector('button');
const log = find('#log');
const launch = find('#launch');
const panel = find('#panel');
const language = find('#language');
const greeting = find('#greeting');
const suggestions = find('#suggestions');
const intro = find('#intro');
const welcome = intro.textContent;
const enabled = Array.from(language.options, option => option.value).slice(1);
const hinglish = new Set(document.body.dataset.hinglish.split(' '));
const suggestionTranslations = new Map([
  ['Show Swiss rolls', {hi:'स्विस रोल दिखाओ', 'hi-Latn':'Swiss rolls dikhao'}],
  ['How much is Novo Vanilla?', {hi:'नोवो वैनिला की कीमत क्या है?', 'hi-Latn':'Novo Vanilla ka price kya hai?'}],
  ['Choco Swiss Roll nutrition', {hi:'चोको स्विस रोल की पोषण जानकारी', 'hi-Latn':'Choco Swiss Roll ka nutrition batao'}],
  ['When was Winkies launched?', {hi:'विंकीज़ कब लॉन्च हुआ था?', 'hi-Latn':'Winkies kab launch hua tha?'}],
  ['cheapest cake', {hi:'सबसे सस्ता केक कौन सा है?', 'hi-Latn':'Sabse sasta cake kaunsa hai?'}],
  ['cake under 100', {hi:'₹100 से कम के केक दिखाओ', 'hi-Latn':'₹100 se kam ke cakes dikhao'}]
]);

function suggestionLabel(question, lang) {
  return suggestionTranslations.get(question)?.[lang] ?? question;
}

// Match the follow-up formats from app/tips.py and app/rag/shopping.py.
function followUpLabel(question, lang) {
  if (lang === 'en' || suggestionTranslations.has(question)) return suggestionLabel(question, lang);
  const hindi = lang === 'hi';
  const product = /^(.+) (price|nutrition|pack size)$/.exec(question);
  if (product) {
    const [, name, field] = product;
    if (field === 'price') return name + (hindi ? ' की कीमत क्या है?' : ' ka price kya hai?');
    if (field === 'nutrition') return name + (hindi ? ' की पोषण जानकारी' : ' ka nutrition batao');
    return name + (hindi ? ' का पैक साइज़ क्या है?' : ' ka pack size kya hai?');
  }
  const range = /^products (under|above) (\d+(?:\.\d+)?) rupees$/.exec(question);
  if (range) {
    const under = range[1] === 'under';
    const amount = '₹' + range[2];
    return hindi
      ? amount + (under ? ' से कम' : ' से ज़्यादा') + ' के प्रोडक्ट दिखाओ'
      : amount + (under ? ' se kam' : ' se zyada') + ' ke products dikhao';
  }
  return question;
}

const messages = {
  en: {
    lang:'en', hello:'Hi there!', slowDown:'Too many questions in a short time. Please wait a minute and ask again.', emailUs:'Email us', callUs:'Call us', viewMap:'Open in Maps', promptTitle:'Try asking', online:'Online', offline:'Offline', showMore:'Show more products', language:'Reply language', chat:'Winkies chat', close:'Close chat', viewProduct:'View product', viewPage:'Open this page', viewCategory:'View category', viewProducts:'View all products', viewOn:'View on {p}', starting:'From', restore:'Restore previous chat',
    greeting:'Ask me about products, prices, pack sizes, nutrition or policies.',
    prompt:'Ask a question…', send:'Send question', footer:'Don’t share personal or payment details',
    pending:'Checking Winkies sources…', denied:'Catalog unavailable. Reload to check access.',
    expired:'These choices have expired. Check the current options.', again:'Ask again',
    failure:'Could not verify an answer right now. Please retry in a moment.', retry:'Retry',
    cancel:'Cancel', cancelled:'Selection cancelled.', tryTitle:'You could try'
  },
  hi: {
    lang:'hi', hello:'नमस्ते!', slowDown:'थोड़े समय में बहुत ज़्यादा सवाल हो गए। कृपया एक मिनट रुककर फिर पूछें।', emailUs:'ईमेल करें', callUs:'कॉल करें', viewMap:'मैप में खोलें', promptTitle:'ये सवाल पूछें', online:'ऑनलाइन', offline:'ऑफ़लाइन', showMore:'और प्रोडक्ट दिखाएँ', language:'जवाब की भाषा', chat:'कैटलॉग से पूछें', close:'चैट बंद करें', viewProduct:'प्रोडक्ट देखें', viewPage:'यह पेज खोलें', viewCategory:'कैटेगरी देखें', viewProducts:'सभी प्रोडक्ट देखें', viewOn:'{p} पर देखें', starting:'शुरुआती कीमत', restore:'पिछली चैट वापस लाएँ',
    greeting:'प्रोडक्ट, कीमत, पैक, पोषण या नीतियों के बारे में पूछें।',
    prompt:'अपना सवाल लिखें…', send:'सवाल भेजें', footer:'निजी या भुगतान की जानकारी न भेजें',
    pending:'कैटलॉग में देख रहे हैं…', denied:'कैटलॉग उपलब्ध नहीं है। पेज फिर से खोलें।',
    expired:'ये विकल्प अब मान्य नहीं हैं। नए विकल्प देखें।', again:'फिर से पूछें',
    failure:'अभी जवाब की पुष्टि नहीं हो सकी। थोड़ी देर बाद कोशिश करें।', retry:'फिर कोशिश करें',
    cancel:'रद्द करें', cancelled:'चयन रद्द कर दिया गया।', tryTitle:'ये आज़मा सकते हैं'
  },
  hinglish: {
    lang:'hi-Latn', hello:'Namaste!', slowDown:'Thode samay me bahut zyada sawal ho gaye. Ek minute ruk kar phir poochho.', emailUs:'Email karo', callUs:'Call karo', viewMap:'Map me kholo', promptTitle:'Ye sawaal poochhein', online:'Online', offline:'Offline', showMore:'Aur products dikhao', language:'Jawab ki bhasha', chat:'Catalog se poochho', close:'Chat band karo', viewProduct:'Product dekho', viewPage:'Ye page kholo', viewCategory:'Category dekho', viewProducts:'Saare products dekho', viewOn:'{p} par dekho', starting:'Shuruaati price', restore:'Pichli chat wapas lao',
    greeting:'Products, price, pack size, nutrition ya policies ke baare mein poochhiye.',
    prompt:'Sawaal likho…', send:'Sawaal bhejo', footer:'Personal ya payment details mat bhejo',
    pending:'Winkies ki jaankari dekh rahe hain…', denied:'Catalog available nahi hai. Page reload karo.',
    expired:'Ye options expire ho gaye hain. Naye options dekho.', again:'Dobara poochho',
    failure:'Abhi jawab verify nahi ho paya. Thodi der baad try karo.', retry:'Phir try karo',
    cancel:'Cancel karo', cancelled:'Selection cancel ho gaya.', tryTitle:'Ye try kar sakte ho'
  }
};

function preferred(question = '') {
  if (language.value !== 'auto') return language.value;
  if (!question) return enabled[0];
  const words = question.toLowerCase().match(/[a-z0-9]+/g) || [];
  const detected = /[\u0900-\u097f]/.test(question) ? 'hi' :
    words.some(word => hinglish.has(word)) ? 'hinglish' : 'en';
  return enabled.includes(detected) ? detected : enabled[0];
}

function showConnection(text) {
  const offline = globalThis.navigator?.onLine === false;
  const role = find('#role');
  role.textContent = offline ? text.offline : text.online;
  role.className = offline ? 'offline' : '';
}
for (const event of ['online', 'offline']) {
  globalThis.addEventListener?.(event, () => showConnection(messages[preferred()]));
}

function localize(key) {
  const text = messages[key];
  document.documentElement.lang = text.lang;
  language.setAttribute('aria-label', text.language);
  panel.setAttribute('aria-label', text.chat);
  find('#close').setAttribute('aria-label', text.close);
  find('#copy').setAttribute('aria-label', text_for_copy().copy);
  find('#copy').title = text_for_copy().copy;
  find('#fresh').setAttribute('aria-label', fresh_label());
  find('#fresh').title = fresh_label();
  field.placeholder = text.prompt;
  field.setAttribute('aria-label', text.prompt);
  send.setAttribute('aria-label', text.send);
  find('#privacy').textContent = text.footer;
  showConnection(text);
  find('#hello').textContent = text.hello;
  find('#prompt').textContent = text.promptTitle;
  for (const {question, label} of starters) {
    label.textContent = suggestionLabel(question, text.lang);
  }
  intro.textContent = language.value === 'auto' && enabled[0] === 'en' ? welcome : text.greeting;
  return text;
}

// Only one response may own active choices or a retry button.
// Opaque handle to short-lived product references, never browser storage.
let context;
let actions = null;
let pending = null;
// The question and waiting bubble of a request that has not been answered yet.
let inflight = null;
// The visible chat survives page changes in this tab only (sessionStorage), never longer.
// Only the displayed texts are kept. Choice buttons, handles and private-looking text are not.
const STORE = 'catalog.chat.' + (params.get('project') || '');
// What the chat window shows now, as plain items. Choice buttons, handles and private-looking text are not kept.
function collectChat() {
  return Array.from(log.querySelectorAll('.bubble'))
    .filter(item => !item.hidden && !item.redacted && item.id !== 'greeting' &&
      !item.classList.contains('pending') && !item.querySelector('.actions'))
    .map(item => [item.classList.contains('mine') ? 'mine' : '',
      (item.fullText ?? item.innerText ?? item.textContent).trim(), item.cardsData, item.linksData])
    .filter(([, text]) => text)
    .slice(-40);
}
function saveChat() {
  try {
    const text = JSON.stringify(collectChat());
    if (text.length < 40000) sessionStorage.setItem(STORE, text);
  } catch {}
}
function clearChat() {
  try { sessionStorage.removeItem(STORE); } catch {}
}
// A saved reply keeps its tap links (email, phone, map, website page). They are checked again
// like a fresh reply: only the website's own address, mail, phone and Google Maps search are allowed.
function safeLink(href) {
  if (typeof href !== 'string' || href.length > 600) return false;
  if (/^mailto:[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/.test(href)) return true;
  if (/^tel:\d{10,11}$/.test(href)) return true;
  if (href.startsWith('https://www.google.com/maps/search/?api=1&query=')) return true;
  try { return !!SITE && new URL(href).origin === new URL(SITE).origin; } catch { return false; }
}
function showLinks(reply, links) {
  if (!links.length) return;
  reply.linksData = links.map(link => ({href:link.href, label:link.textContent}));
  if (!reply.cardsData) {
    // Keep link labels out of the saved and copied answer.
    reply.fullText ??= reply.textContent;
    reply.append(...links);
    return;
  }
  const row = document.createElement('div');
  row.className = 'reply-links';
  row.append(...links);
  reply.after(row);
}
function restoreLinks(item, links) {
  if (!Array.isArray(links)) return;
  const kept = [];
  for (const entry of links.slice(0, 6)) {
    if (!entry || typeof entry.label !== 'string' || entry.label.length > 40 || !safeLink(entry.href)) continue;
    const link = document.createElement('a');
    link.className = 'sitelink';
    link.href = entry.href;
    if (entry.href.startsWith('http')) { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
    link.textContent = entry.label;
    kept.push(link);
  }
  showLinks(item, kept);
  const web = kept.find(entry => entry.href.startsWith('http'));
  if (web) item.linkUrl = web.href;
}
function renderItems(items) {
  greeting.hidden = true;
  suggestions.hidden = true;
  for (const [who, text, extra, links] of items) {
    if (typeof text !== 'string' || !text) continue;
    const content = who === 'mine' ? text : withoutRemainingCount(text);
    const item = bubble(content, who === 'mine' ? 'mine' : '');
    // Cards are checked again, exactly like a fresh reply. If anything is off, the text stays.
    const cards = who !== 'mine' && extra && typeof extra.head === 'string'
      ? cleanCards(extra.cards) : [];
    if (who !== 'mine' && !cards.length && /^• /m.test(text)) {
      // A saved label goes back into its table. Text that is not a label stays as it is.
      item.fullText = content;
      showNutrition(item);
    }
    if (cards.length && messages[extra.lang]) {
      const head = extra.head.slice(0, 400);
      item.fullText = content;
      showCards(item, head, cards, messages[extra.lang]);
      // Remember the short heading only. In a browser, textContent now also holds the card text.
      item.cardsData = {head, cards, lang:extra.lang};
    }
    if (who !== 'mine') restoreLinks(item, links);
  }
}
function restoreChat() {
  try {
    const items = JSON.parse(sessionStorage.getItem(STORE) || '[]');
    if (Array.isArray(items) && items.length) renderItems(items);
  } catch {}
}
// "New chat" keeps the chat it replaced in memory only (never storage), so one tap brings it back.
let undo = null;
function offerRestore(items) {
  // A second "New chat" on an empty window must not lose the chat that can still come back.
  if (!items.length) return;
  // Only ever one way back. Older buttons are removed, even ones left from a previous round.
  for (const old of Array.from(suggestions.children)) {
    if (old.className === 'restore') old.remove();
  }
  undo = null;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'restore';
  button.textContent = '↺ ' + messages[preferred()].restore;
  button.onclick = () => {
    button.remove();
    undo = null;
    log.replaceChildren(greeting, suggestions);
    renderItems(items);
    saveChat();
    log.scrollTop = log.scrollHeight;
    field.focus({preventScroll:true});
  };
  suggestions.appendChild(button);
  undo = button;
}
function discardActions() {
  actions?.remove();
  actions = null;
}
function busy(value) {
  form.setAttribute('aria-busy', String(value));
  field.disabled = send.disabled = language.disabled = value || form.hidden;
}
// A fresh start: the only way the visible chat is erased besides closing the tab.
function resetChat() {
  const previous = collectChat();
  clearChat();
  context = undefined;
  pending?.abort();
  pending = null;
  discardActions();
  tips?.group.remove();
  tips = null;
  setField('');
  language.value = 'auto';
  greeting.hidden = false;
  suggestions.hidden = false;
  log.replaceChildren(greeting, suggestions);
  log.scrollTop = 0;
  localize(preferred());
  offerRestore(previous);
  busy(false);
}
function toggle(open, initial = false) {
  if (!open) {
    // Closing only hides the panel. The conversation stays until "New chat" or the tab closes.
    // An unanswered question is dropped together with its waiting bubble.
    if (pending) {
      pending.abort();
      pending = null;
      inflight?.mine.remove();
      inflight?.reply.remove();
      inflight = null;
      if (!log.querySelector('.bubble:not(#greeting)') && !form.hidden) {
        greeting.hidden = false;
        suggestions.hidden = false;
      }
    }
    discardActions();
    setField('');
    busy(false);
  }
  panel.hidden = !open;
  launch.hidden = open;
  launch.setAttribute('aria-expanded', String(open));
  parent.postMessage({type:'catalog.resize',open}, parentOrigin);
  // Mounting a closed widget must not take focus away from the host page.
  if (!initial || open) (open ? field : launch).focus({preventScroll:true});
}
launch.onclick = () => toggle(true);
find('#close').onclick = () => toggle(false);
find('#fresh').onclick = () => { resetChat(); field.focus({preventScroll:true}); };
// Copy the visible conversation as plain text, handy for sharing a test chat.
find('#copy').onclick = async () => {
  const lines = Array.from(log.querySelectorAll('.bubble'))
    .filter(item => (!item.hidden || item.redacted) &&
      !item.classList.contains('pending') && item.id !== 'greeting')
    .map(item => item.redacted ? 'User: [hidden: looked like private data]' :
      (item.classList.contains('mine') ? 'User: ' : 'Bot: ') +
      (item.fullText ?? item.innerText ?? item.textContent).trim() +
      (item.linkUrl ? '\nLink: ' + item.linkUrl : ''));
  const transcript = lines.join('\n');
  if (!transcript) return;
  let copied = false;
  try { await navigator.clipboard.writeText(transcript); copied = true; } catch {}
  if (!copied) {
    const area = document.createElement('textarea');
    area.value = transcript;
    document.body.appendChild(area);
    area.select();
    try { copied = document.execCommand('copy'); } catch {}
    area.remove();
  }
  const button = find('#copy');
  button.classList.toggle('done', copied);
  button.title = copied ? text_for_copy().copied : text_for_copy().copy;
  setTimeout(() => { button.classList.remove('done'); button.title = text_for_copy().copy; }, 1800);
};
function fresh_label() {
  const hi = document.documentElement.lang;
  return hi === 'hi' ? 'नई चैट' : hi === 'hi-Latn' ? 'Nayi chat' : 'New chat';
}
function text_for_copy() {
  const hi = document.documentElement.lang;
  return hi === 'hi' ? {copy:'चैट कॉपी करें', copied:'कॉपी हो गया'}
    : hi === 'hi-Latn' ? {copy:'Chat copy karo', copied:'Copy ho gaya'}
    : {copy:'Copy chat', copied:'Copied'};
}
document.addEventListener('keydown', e => {
  if (e.key !== 'Escape' || panel.hidden || e.isComposing || e.defaultPrevented) return;
  // Let the open language picker handle the first Escape.
  if (language.matches(':is(:open)')) return;
  toggle(false);
});
language.onchange = () => {
  context = undefined;
  discardActions();
  const key = preferred();
  localize(key);
  tips?.update(key);
};

function bubble(message, who = '') {
  const item = document.createElement('div');
  item.className = 'bubble ' + who;
  item.textContent = message;
  log.appendChild(item);
  log.scrollTop = log.scrollHeight;
  return item;
}

function offer(reply, text, options, keepAnswer = false) {
  const group = document.createElement('div');
  group.className = 'actions';
  actions = group;
  function button(label, click) {
    const item = document.createElement('button');
    item.textContent = label;
    item.onclick = () => {
      if (actions === group) return click();
    };
    group.appendChild(item);
    return item;
  }
  for (const {label, question, choice} of options) {
    button(label, () => ask(question, choice, choice ? label : question));
  }
  button(text.cancel, () => {
    discardActions();
    context = undefined;
    if (keepAnswer && reply.fullText) {
      // A list is an answer, not a question. Closing the product buttons keeps the list.
      const extras = Array.from(reply.childNodes || []).filter(node => node.nodeType !== 3);
      reply.textContent = reply.fullText;
      extras.forEach(node => reply.appendChild(node));
    } else {
      reply.textContent = text.cancelled;
    }
    field.focus({preventScroll:true});
  }).className = 'cancel';
  reply.appendChild(group);
}

// The service suggests follow-ups that fit the question. Anything unexpected falls back to the examples.
function tipsFor(result) {
  const list = result.tips;
  if (!Array.isArray(list)) return tipQuestions;
  const clean = list.filter(item => typeof item === 'string' && item.trim() && item.length <= 80)
    .map(item => item.trim()).slice(0, 4);
  return clean.length ? clean : tipQuestions;
}
let tips = null;
function offerTips(reply, languageKey, questions) {
  if (!questions.length) return;
  const group = document.createElement('div');
  group.className = 'tips';
  const title = document.createElement('small');
  group.appendChild(title);
  const buttons = questions.map(() => {
    const item = document.createElement('button');
    group.appendChild(item);
    return item;
  });
  function update(key) {
    const text = messages[key];
    group.lang = text.lang;
    title.textContent = text.tryTitle;
    buttons.forEach((item, i) => {
      const question = questions[i];
      item.textContent = followUpLabel(question, text.lang);
      // Keep the exact catalog query and the displayed language, even in Auto.
      item.onclick = () => ask(question, undefined, item.textContent, key);
    });
  }
  update(languageKey);
  tips = {group, update};
  reply.appendChild(group);
}

const starters = Array.from(suggestions.querySelectorAll('button'), button => {
  const question = button.textContent.trim();
  const artwork = [
    [/price|cost|how much|कीमत/i, 'tag'],
    [/nutrition|label|pack|weight|पोषण/i, 'label'],
    [/about|story|launch|history/i, 'book'],
    [/cake|roll/i, 'cake']
  ].find(([pattern]) => pattern.test(question));
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#' + (artwork?.[1] || 'chat'));
  svg.setAttribute('class', 'line');
  svg.setAttribute('aria-hidden', 'true');
  svg.appendChild(use);
  const label = document.createElement('span');
  button.replaceChildren(svg, label);
  button.onclick = () => ask(label.textContent);
  return {question, label};
});
const tipQuestions = starters.map(item => item.question).filter(Boolean).slice(0, 4);
localize(preferred());
form.onsubmit = e => { e.preventDefault(); ask(field.value.replace(/\s+/g, ' ').trim()); };
function sourceNote(result) {
  if (result.citations.length !== result.sources.length ||
      !result.citations.every((c,i) => c.project_id === params.get('project') &&
        c.snapshot_id === result.snapshot_id && c.synced_at === result.synced_at &&
        c.name === result.sources[i].name && c.slug === result.sources[i].slug)) {
    throw new Error('Source mismatch');
  }
  const note = document.createElement('details');
  const summary = document.createElement('summary');
  const date = new Date(result.synced_at).toLocaleDateString('en-IN', {
    day:'numeric', month:'short', year:'numeric', timeZone:'UTC'
  });
  summary.textContent = result.citations[0].source + ' · ' + date;
  note.appendChild(summary);
  if (result.reply && result.wording !== "source_excerpt") {
    const evidence = document.createElement('small');
    evidence.textContent = result.answer;
    note.appendChild(evidence);
  }
  for (const citation of result.citations) {
    const record = document.createElement('small');
    const target = citation.fields?.includes('name') ? siteUrl(citation) : null;
    if (target) {
      // The product's own page on the Winkies website, built from the checked slug only.
      const link = document.createElement('a');
      link.href = target.href;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = citation.name;
      const slug = document.createElement('span');
      slug.textContent = citation.slug;
      record.appendChild(link);
      record.appendChild(slug);
    } else {
      record.textContent = citation.name + '\n' + citation.slug;
    }
    note.appendChild(record);
  }
  return note;
}

// A link to the same item on the Winkies website. Built only from a checked slug and the
// configured site address, so a reply can never point anywhere else.
const SITE = document.body.dataset.siteUrl || '';
// The source note (data name, date, product ids) is for staging checks, not for customers.
const SHOW_SOURCES = document.body.dataset.sources === '1';
const SLUG = /^[a-z0-9][a-z0-9_-]{0,80}(\/[a-z0-9][a-z0-9_-]{0,100})?$/;
function categoryLink(result, text) {
  if (!SITE || !/^(?:home|products|category(?:\/[a-z0-9-]{1,60})?)$/.test(result.page || '')) return null;
  let url;
  try { url = new URL(result.page === 'home' ? '/' : '/' + result.page, SITE); } catch { return null; }
  if (url.origin !== new URL(SITE).origin) return null;
  const link = document.createElement('a');
  link.className = 'sitelink';
  link.href = url.href;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.textContent = (result.page === 'products' ? text.viewProducts
    : result.page === 'home' ? text.viewPage : text.viewCategory) + ' ↗';
  return link;
}
// Tap-to-contact links. Each value must be a plain email, phone number or address that is
// written in the answer itself, and the address of every link is built here, never taken from the reply.
function contactLinks(result, text) {
  const list = Array.isArray(result.contact_links) ? result.contact_links.slice(0, 4) : [];
  const shown = typeof result.answer === 'string' ? result.answer.replace(/\s+/g, ' ') : '';
  const out = [];
  for (const item of list) {
    const value = item && typeof item.value === 'string' ? item.value.replace(/\s+/g, ' ').trim() : '';
    if (!value || value.length > 220 || !shown.includes(value)) continue;
    let href = '', label = '';
    if (item.type === 'email' && /^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/.test(value)) {
      href = 'mailto:' + value; label = text.emailUs || 'Email us';
    } else if (item.type === 'phone' && /^\d{10,11}$/.test(value)) {
      href = 'tel:' + value; label = text.callUs || 'Call us';
    } else if (item.type === 'map' && /^[\p{L}\p{M}\p{N} ,.:'()\/&-]{5,220}$/u.test(value)) {
      href = 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(value);
      label = text.viewMap || 'Open in Maps';
    }
    if (!href) continue;
    const link = document.createElement('a');
    link.className = 'sitelink';
    link.href = href;
    if (href.startsWith('https:')) { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
    link.textContent = label + ' ↗';
    out.push(link);
  }
  return out;
}
function siteUrl(citation) {
  if (!SITE) return null;
  const slug = citation.slug;
  if (typeof slug !== 'string' || !SLUG.test(slug)) return null;
  const isProduct = citation.fields.includes('name');
  const path = slug === 'home' ? '/' : slug.startsWith('products/') ? '/' + slug
    : isProduct ? '/products/' + slug : '/' + slug;
  let url;
  try { url = new URL(path, SITE); } catch { return null; }
  return url.origin === new URL(SITE).origin ? url : null;
}
function pageLink(result, text) {
  if (result.wording === 'policy_list' || result.wording === 'currency') return null;
  if (result.page) return categoryLink(result, text);
  if (!SITE || result.sources.length !== 1) return null;
  const citation = result.citations[0];
  const slug = citation.slug;
  const url = siteUrl(citation);
  if (!url) return null;
  const isProduct = citation.fields.includes('name');
  const link = document.createElement('a');
  link.className = 'sitelink';
  link.href = url.href;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.textContent = (isProduct || slug.startsWith('products/') ? text.viewProduct : text.viewPage) + ' ↗';
  return link;
}

// Product cards. Everything is re-checked here: the cards must be the answer's own products,
// pictures must be https, and a shop button must be https on that shop's own domain.
const SHOPS = {
  blinkit:/(^|\.)blinkit\.com$/, zepto:/(^|\.)zepto\.com$/, instamart:/(^|\.)swiggy\.com$/
};
const SHOP_NAMES = {blinkit:'Blinkit', zepto:'Zepto', instamart:'Swiggy Instamart'};
function safeUrl(value, hostTest) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !url.username && !url.password &&
      (!hostTest || hostTest.test(url.hostname)) ? url : null;
  } catch { return null; }
}
// One card from the service, or from this tab's saved chat. Null when anything is wrong.
function normalizeCard(card, known) {
  if (!card || typeof card.name !== 'string' || !card.name || card.name.length > 120 ||
      typeof card.slug !== 'string' || !SLUG.test(card.slug) || (known && !known.has(card.slug))) return null;
  const links = [];
  for (const link of Array.isArray(card.links) ? card.links : []) {
    const url = link && SHOPS[link.platform] ? safeUrl(link.url || link.href, SHOPS[link.platform]) : null;
    if (url && !links.some(item => item.platform === link.platform)) {
      links.push({platform:link.platform, href:url.href});
    }
  }
  const image = typeof card.image === 'string' ? safeUrl(card.image) : null;
  return {
    slug:card.slug, name:card.name,
    price:typeof card.price === 'string' && card.price.length <= 24 ? card.price : '',
    pack:typeof card.pack === 'string' && card.pack.length <= 24 ? card.pack : '',
    note:typeof card.note === 'string' && card.note.length <= 60 ? card.note : '',
    image:image ? image.href : '', links
  };
}
function cleanCards(cards, known) {
  if (!Array.isArray(cards) || !cards.length || cards.length > 4) return [];
  const out = cards.map(card => normalizeCard(card, known));
  return out.every(Boolean) ? out : [];
}
function validCards(result) {
  return cleanCards(result.cards, new Set(result.sources.map(source => source.slug)));
}
// "Show next 4": the service names the exact range to ask for, so nothing has to be remembered.
function nextButton(more, text) {
  if (!more || typeof more.label !== 'string' || typeof more.question !== 'string' ||
      !more.label || more.label.length > 40 || !/^[\p{L}\p{M}\p{N} ]{1,60}$/u.test(more.question)) return null;
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'morebtn';
  button.textContent = text.showMore;
  button.title = more.label;
  button.onclick = () => {
    button.remove();
    ask(more.question, undefined, button.textContent);
  };
  return button;
}
// Drop only the catalog's trailing count, including in older saved transcripts.
function withoutRemainingCount(answer) {
  return answer.replace(/\n…(?:and \d+ more not shown\.|aur \d+ products baaki hain\.|और \d+ प्रोडक्ट बाकी हैं।)$/, '');
}
function showCards(reply, head, cards, text) {
  const heading = document.createElement('div');
  heading.className = 'cardintro';
  heading.textContent = head;
  reply.replaceChildren(heading);

  const list = document.createElement('div');
  list.className = 'cards';
  for (const card of cards) {
    const item = document.createElement('div');
    item.className = 'card';
    if (card.image) {
      const picture = document.createElement('img');
      picture.src = card.image;
      picture.alt = card.name;
      picture.loading = 'lazy';
      picture.referrerPolicy = 'no-referrer';
      // A picture that cannot load simply disappears. The card still works without it.
      const photo = document.createElement('div');
      photo.className = 'photo';
      picture.onerror = () => photo.remove();
      photo.appendChild(picture);
      item.appendChild(photo);
    }
    const body = document.createElement('div');
    body.className = 'cardbody';
    const target = siteUrl({slug:card.slug, fields:['name']});
    const title = document.createElement(target ? 'a' : 'strong');
    title.className = 'cardname';
    title.textContent = card.name;
    if (target) {
      title.href = target.href;
      title.target = '_blank';
      title.rel = 'noopener noreferrer';
    }
    body.appendChild(title);
    if (card.price || card.pack) {
      const line = document.createElement('div');
      line.className = 'cardfacts';
      if (card.price) {
        const price = document.createElement('strong');
        price.textContent = text.starting + ' ' + card.price.replace(/(\d)\.00$/, '$1');
        line.appendChild(price);
      }
      if (card.pack) {
        const pack = document.createElement('span');
        pack.textContent = card.pack.replace(/^(\d+(?:\.\d+)?)\s*gm?$/i, '$1 g');
        line.appendChild(pack);
      }
      body.appendChild(line);
    }
    if (card.note) {
      const fact = document.createElement('span');
      fact.className = 'cardnote';
      fact.textContent = card.note;
      body.appendChild(fact);
    }
    item.appendChild(body);
    if (card.links.length) {
      const row = document.createElement('div');
      row.className = 'shops';
      for (const link of card.links) {
        const button = document.createElement('a');
        button.className = 'shop';
        button.href = link.href;
        button.target = '_blank';
        button.rel = 'noopener noreferrer';
        const name = SHOP_NAMES[link.platform];
        button.setAttribute('aria-label', text.viewOn.replace('{p}', name) + ' · ' + card.name);
        const logo = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        const use = document.createElementNS(logo.namespaceURI, 'use');
        use.setAttribute('href', '#shop-' + link.platform);
        logo.setAttribute('aria-hidden', 'true');
        logo.appendChild(use);
        const label = document.createElement('span');
        label.textContent = link.platform === 'instamart' ? 'Instamart' : name;
        button.append(logo, label);
        row.appendChild(button);
      }
      item.appendChild(row);
    }
    list.appendChild(item);
  }
  reply.appendChild(list);
}

// Keep the original wording intact if a label ever arrives in another format.
function showNutrition(reply) {
  const [heading, ...lines] = reply.textContent.split('\n');
  const warning = lines.length && !lines.at(-1).startsWith('• ') ? lines.pop() : '';
  const rows = lines.map(line => /^• (.+?) (\d+(?:\.\d+)? (?:kcal|g|mg))$/.exec(line));
  if (!heading || !rows.length || rows.some(row => !row)) return;
  const list = document.createElement('dl');
  for (const [, name, value] of rows) {
    const row = document.createElement('div');
    const label = document.createElement('dt');
    const amount = document.createElement('dd');
    label.textContent = name;
    amount.textContent = value;
    row.append(label, amount);
    list.appendChild(row);
  }
  reply.textContent = heading;
  reply.appendChild(list);
  if (warning) {
    const note = document.createElement('div');
    note.className = 'notice';
    note.textContent = warning;
    reply.appendChild(note);
  }
}

async function ask(question, choice, display = question, replyLanguage = language.value) {
  if (!question || pending || field.disabled || panel.hidden) return;
  discardActions();
  tips?.group.remove();
  tips = null;
  const controller = new AbortController();
  pending = controller;
  let text = localize(replyLanguage === 'auto' ? preferred(question) : replyLanguage);
  setField('');
  if (!choice && /^(hi|hello|hey|namaste|नमस्ते|हेलो)( winkies)?[.!?]*$/i.test(question)) {
    pending = null;
    context = undefined;
    bubble(display, 'mine');
    suggestions.hidden = true;
    greeting.hidden = true;
    bubble(text.hello + ' ' + intro.textContent);
    saveChat();
    return;
  }
  busy(true);
  greeting.hidden = true;
  suggestions.hidden = true;
  // Show the question at once, like any chat. Text that looks personal (email, long numbers)
  // waits for the server's privacy check, and the server can still retract any question.
  const mine = bubble('', 'mine');
  const personal = choice === undefined && /@|\d[\d\s().-]{6,}\d/.test(display);
  if (personal) mine.hidden = true; else mine.textContent = display;
  const reply = bubble(text.pending, 'pending');
  inflight = {mine, reply};
  try {
    const response = await fetch('/v1/chat', {
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question,choice,context,language:replyLanguage,
        project_id:params.get('project'),revision:Number(document.body.dataset.revision)}),
      signal:AbortSignal.any([controller.signal, AbortSignal.timeout(150000)])
    });
    if (controller !== pending) return;
    if (response.status === 403 || response.status === 404) {
      context = undefined;
      log.replaceChildren();
      bubble(text.denied);
      form.hidden = true;
      return;
    }
    if (response.status === 409) {
      context = undefined;
      reply.textContent = text.expired;
      offer(reply, text, [{label:text.again,question}]);
      return;
    }
    if (response.status === 429) {
      reply.textContent = text.slowDown || 'Too many questions in a short time. Please wait a minute and ask again.';
      offer(reply, text, [{label:text.retry,question}]);
      return;
    }
    if (!response.ok) throw new Error(String(response.status));
    const result = await response.json();
    if (controller !== pending) return;
    if (!enabled.includes(result.language) ||
        (replyLanguage !== 'auto' && result.language !== replyLanguage)) {
      throw new Error('Unexpected language');
    }
    text = localize(result.language);
    reply.lang = text.lang;
    const hasEvidence = ['answered','clarify'].includes(result.status);
    if ((!hasEvidence && !['unavailable','conflict','introduction','conversation'].includes(result.status)) ||
        typeof result.answer !== 'string' || !result.answer.trim() ||
        !Array.isArray(result.sources) || !Array.isArray(result.citations) ||
        result.sources.length !== result.citations.length ||
        hasEvidence !== Boolean(result.sources.length) ||
        (result.status === 'clarify' && result.sources.length < 2) ||
        (result.sources.length > 1 && result.sources.some(source => !source.token))) {
      throw new Error('Invalid catalog response');
    }
    const note = hasEvidence ? sourceNote(result) : null;
    // Only keep a prior handle on a source-free reply when the server validated it.
    context = hasEvidence || result.context === context ? result.context : undefined;
    if (hasEvidence || result.show_question === true) {
      mine.textContent = display;
      mine.hidden = false;
    } else {
      // The server asked not to show it (private data). Keep a placeholder for the copy button.
      mine.hidden = true;
      mine.redacted = true;
    }
    reply.textContent = hasEvidence && typeof result.reply === 'string' && result.reply.trim()
      ? result.reply : result.answer;
    const cards = result.status === 'answered' ? validCards(result) : [];
    if (cards.length) {
      // Cards replace the bullet list. Keep the product details for copy and history.
      reply.fullText = withoutRemainingCount(result.answer);
      let head = result.sources.length > 1 ? reply.fullText.split('\n')[0] : reply.fullText;
      if (result.wording === 'all_products' && result.language === 'en') {
        head = head.replace(/^Showing 1–\d+ of (\d+) Winkies products:$/, 'Here are $1 Winkies products.');
      }
      showCards(reply, head, cards, text);
      const next = nextButton(result.more, text);
      if (next) reply.appendChild(next);
      // Kept so this tab's saved chat can show the same cards again after a reload.
      reply.cardsData = {head, cards, lang:result.language};
    } else if (result.sources.length > 1) {
      reply.fullText = withoutRemainingCount(result.answer);
      reply.textContent = result.answer.split('\n')[0];
      offer(reply, text, result.sources.map(source => ({
        label:source.label || source.name,question,
        choice:{slug:source.slug,snapshot_id:result.snapshot_id,token:source.token}
      })), result.status === 'answered');
    }
    if (result.status === 'unavailable' && !result.sources.length) {
      reply.fullText = reply.textContent;
      offerTips(reply, result.language, tipsFor(result));
    }
    if (note && result.wording === 'nutrition_label') {
      // Keep the plain lines, so a reloaded tab can build the same table again.
      reply.fullText = reply.textContent;
      showNutrition(reply);
    }
    if (note && SHOW_SOURCES) reply.appendChild(note);
    const tapLinks = hasEvidence ? contactLinks(result, text) : [];
    const link = hasEvidence ? pageLink(result, text) : null;
    if (link) {
      tapLinks.push(link);
      reply.linkUrl = link.href;
    }
    showLinks(reply, tapLinks);
  } catch {
    if (controller !== pending) return;
    mine.hidden = true;
    reply.textContent = text.failure;
    offer(reply, text, [{label:text.retry,question,choice}]);
  } finally {
    if (mine.hidden && !mine.redacted) mine.remove();
    if (controller === pending) {
      pending = null;
      inflight = null;
      reply.classList.remove('pending');
      busy(false);
      saveChat();
      // Keep the beginning of long answers visible inside the chat frame.
      const overflow = log.scrollHeight - log.clientHeight;
      const first = reply.cardsData && !mine.hidden && mine.offsetHeight < log.clientHeight / 3 ? mine : reply;
      const start = first.offsetTop - log.offsetTop - 12;
      log.scrollTop = Math.min(overflow, start);
      if (!panel.hidden && document.activeElement !== find('#close')) {
        if (form.hidden) find('#close').focus();
        else if (actions) actions.querySelector('button').focus();
        else field.focus({preventScroll:true});
      }
    }
  }
}

// Start last: the restored chat uses constants and helpers defined above.
restoreChat();
toggle(params.has('open'), true);
