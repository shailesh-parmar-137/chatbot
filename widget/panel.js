const find = selector => document.querySelector(selector);
const params = new URLSearchParams(location.search);
const field = find('input');
const form = find('form');
const send = form.querySelector('button');
const log = find('#log');
const launch = find('#launch');
const panel = find('#panel');
const language = find('#language');
const greeting = find('#greeting');
const suggestions = find('#suggestions');
const welcome = greeting.textContent;
const enabled = Array.from(language.options, option => option.value).slice(1);
const hinglish = new Set(document.body.dataset.hinglish.split(' '));

const messages = {
  en: {
    lang:'en', auto:'Auto', language:'Reply language', chat:'Catalog chat', close:'Close chat',
    greeting:'Hi! Ask me about a product, starting price or pack size.',
    prompt:'Ask a question…', send:'Send question', footer:'Snapshot only · No live stock or orders',
    pending:'Checking the local catalog…', denied:'Catalog unavailable. Reload to check access.',
    expired:'These choices have expired. Check the current options.', again:'Ask again',
    failure:'Could not verify an answer right now. Please retry in a moment.', retry:'Retry',
    cancel:'Cancel', cancelled:'Selection cancelled.'
  },
  hi: {
    lang:'hi', auto:'स्वतः', language:'जवाब की भाषा', chat:'कैटलॉग से पूछें', close:'चैट बंद करें',
    greeting:'नमस्ते! प्रोडक्ट, शुरुआती कीमत या पैक के साइज़ के बारे में पूछें।',
    prompt:'अपना सवाल लिखें…', send:'सवाल भेजें', footer:'सेव किया हुआ कैटलॉग · लाइव स्टॉक या ऑर्डर की जानकारी नहीं है',
    pending:'कैटलॉग में देख रहे हैं…', denied:'कैटलॉग उपलब्ध नहीं है। पेज फिर से खोलें।',
    expired:'ये विकल्प अब मान्य नहीं हैं। नए विकल्प देखें।', again:'फिर से पूछें',
    failure:'अभी जवाब की पुष्टि नहीं हो सकी। थोड़ी देर बाद कोशिश करें।', retry:'फिर कोशिश करें',
    cancel:'रद्द करें', cancelled:'चयन रद्द कर दिया गया।'
  },
  hinglish: {
    lang:'hi-Latn', auto:'Auto', language:'Jawab ki bhasha', chat:'Catalog se poochho', close:'Chat band karo',
    greeting:'Namaste! Product, shuruaati price ya pack size ke baare mein poochho.',
    prompt:'Sawaal likho…', send:'Sawaal bhejo', footer:'Saved catalog · Live stock ya order ki jaankari nahi hai',
    pending:'Catalog mein dekh rahe hain…', denied:'Catalog available nahi hai. Page reload karo.',
    expired:'Ye options expire ho gaye hain. Naye options dekho.', again:'Dobara poochho',
    failure:'Abhi jawab verify nahi ho paya. Thodi der baad try karo.', retry:'Phir try karo',
    cancel:'Cancel karo', cancelled:'Selection cancel ho gaya.'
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

function localize(key) {
  const text = messages[key];
  document.documentElement.lang = text.lang;
  language.setAttribute('aria-label', text.language);
  language.options[0].textContent = text.auto;
  panel.setAttribute('aria-label', text.chat);
  find('#close').setAttribute('aria-label', text.close);
  field.placeholder = text.prompt;
  field.setAttribute('aria-label', text.prompt);
  send.setAttribute('aria-label', text.send);
  find('footer').textContent = text.footer;
  greeting.textContent = language.value === 'auto' && enabled[0] === 'en' ? welcome : text.greeting;
  return text;
}

// Only one response may own active choices or a retry button.
let actions = null;
let pending = null;
function discardActions() {
  actions?.remove();
  actions = null;
}
function busy(value) {
  field.disabled = send.disabled = language.disabled = value || form.hidden;
}
function toggle(open) {
  if (!open) {
    pending?.abort();
    pending = null;
    discardActions();
    field.value = '';
    language.value = 'auto';
    if (!form.hidden) {
      suggestions.hidden = false;
      log.replaceChildren(greeting, suggestions);
      localize(preferred());
    }
    busy(false);
  }
  panel.hidden = !open;
  launch.hidden = open;
  launch.setAttribute('aria-expanded', String(open));
  parent.postMessage({type:'catalog.resize',open}, '*');
  (open ? field : launch).focus({preventScroll:true});
}
launch.onclick = () => toggle(true);
find('#close').onclick = () => toggle(false);
document.addEventListener('keydown', e => { if (e.key === 'Escape') toggle(false); });
language.onchange = () => {
  discardActions();
  localize(preferred());
};
localize(preferred());
toggle(params.has('open'));

function bubble(message, who = '') {
  const item = document.createElement('div');
  item.className = 'bubble ' + who;
  item.textContent = message;
  log.appendChild(item);
  log.scrollTop = log.scrollHeight;
  return item;
}

function offer(reply, text, options) {
  const group = document.createElement('div');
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
    reply.textContent = text.cancelled;
    field.focus({preventScroll:true});
  }).className = 'cancel';
  reply.appendChild(group);
}

suggestions.querySelectorAll('button').forEach(b => b.onclick = () => ask(b.textContent));
form.onsubmit = e => { e.preventDefault(); ask(field.value.trim()); };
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
  for (const citation of result.citations) {
    const record = document.createElement('small');
    record.textContent = citation.name + '\n' + citation.slug;
    note.appendChild(record);
  }
  return note;
}

async function ask(question, choice, display = question) {
  if (!question || field.disabled || panel.hidden) return;
  discardActions();
  const controller = new AbortController();
  pending = controller;
  let text = localize(preferred(question));
  field.value = '';
  busy(true);
  suggestions.hidden = true;
  bubble(display, 'mine');
  const reply = bubble(text.pending, 'pending');
  try {
    const response = await fetch('/v1/chat', {
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question,choice,language:language.value,
        project_id:params.get('project'),revision:Number(document.body.dataset.revision)}),
      signal:AbortSignal.any([controller.signal, AbortSignal.timeout(150000)])
    });
    if (controller !== pending) return;
    if (response.status === 403 || response.status === 404) {
      log.replaceChildren();
      bubble(text.denied);
      form.hidden = true;
      return;
    }
    if (response.status === 409) {
      reply.textContent = text.expired;
      offer(reply, text, [{label:text.again,question}]);
      return;
    }
    if (!response.ok) throw new Error(String(response.status));
    const result = await response.json();
    if (controller !== pending) return;
    if (!enabled.includes(result.language) ||
        (language.value !== 'auto' && result.language !== language.value)) {
      throw new Error('Unexpected language');
    }
    text = localize(result.language);
    reply.lang = text.lang;
    const note = result.sources.length ? sourceNote(result) : null;
    if (!note && ['answered','clarify'].includes(result.status)) throw new Error('Missing source');
    reply.textContent = result.answer;
    if (result.sources.length > 1) {
      reply.textContent = result.answer.split('\n')[0];
      offer(reply, text, result.sources.map(source => ({
        label:source.label || source.name,question,
        choice:{slug:source.slug,snapshot_id:result.snapshot_id,token:source.token}
      })));
    }
    if (note) reply.appendChild(note);
  } catch {
    if (controller !== pending) return;
    reply.textContent = text.failure;
    offer(reply, text, [{label:text.retry,question,choice}]);
  } finally {
    if (controller === pending) {
      pending = null;
      reply.classList.remove('pending');
      busy(false);
      log.scrollTop = log.scrollHeight;
      if (!panel.hidden && !form.hidden) field.focus({preventScroll:true});
    }
  }
}
