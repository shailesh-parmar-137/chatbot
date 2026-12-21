const find = selector => document.querySelector(selector);
const params = new URLSearchParams(location.search);
const field = find('input');
const form = find('form');
const log = find('#log');
const launch = find('#launch');
const panel = find('#panel');

function toggle(open) {
  panel.hidden = !open;
  launch.hidden = open;
  launch.setAttribute('aria-expanded', String(open));
  parent.postMessage({type:'catalog.resize',open}, '*');
  if (open) field.focus({preventScroll:true});
  else launch.focus({preventScroll:true});
}
launch.onclick = () => toggle(true);
find('#close').onclick = () => toggle(false);
document.addEventListener('keydown', e => { if (e.key === 'Escape') toggle(false); });
toggle(params.has('open'));

function bubble(message, who = '') {
  const item = document.createElement('div');
  item.className = 'bubble ' + who;
  item.textContent = message;
  log.appendChild(item);
  log.scrollTop = log.scrollHeight;
  return item;
}
function option(label, question = label, choice) {
  const button = document.createElement('button');
  button.textContent = label;
  button.onclick = () => ask(question, choice, choice ? label : question);
  return button;
}
find('#suggestions').querySelectorAll('button').forEach(b => b.onclick = () => ask(b.textContent));
form.onsubmit = e => { e.preventDefault(); ask(field.value.trim()); };
async function ask(question, choice, display = question) {
  if (!question || field.disabled) return;
  field.value = '';
  field.disabled = true;
  form.querySelector('button').disabled = true;
  find('#suggestions').hidden = true;
  bubble(display, 'mine');
  const reply = bubble('Checking the local catalog…','pending');
  try {
    const response = await fetch('/v1/chat', {
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({question,choice,project_id:params.get('project'),revision:Number(document.body.dataset.revision)}),
      signal:AbortSignal.timeout(150000)
    });
    if (response.status === 403 || response.status === 404) {
      log.replaceChildren();
      bubble('Catalog unavailable. Reload to check access.');
      form.hidden = true;
      return;
    }
    if (response.status === 409) {
      reply.textContent = 'The catalog changed. Check the current options.';
      reply.appendChild(option('Ask again', question));
      return;
    }
    if (!response.ok) throw new Error(String(response.status));
    const result = await response.json();
    reply.textContent = result.answer;
    if (result.sources.length) {
      const note = document.createElement('small');
      note.textContent = 'Staging · ' + new Date(result.synced_at).toLocaleDateString('en-IN') +
        (result.sources.length === 1 ? ' · ' + result.sources[0].slug : '');
      if (result.sources.length > 1) {
        const choices = document.createElement('div');
        choices.className = 'choices';
        for (const source of result.sources) {
          choices.appendChild(option(source.label || source.name, question, {
            slug:source.slug, snapshot_id:result.snapshot_id
          }));
        }
        reply.textContent = result.answer.split('\n')[0];
        reply.append(choices,note);
      } else { reply.appendChild(note); }
    }
  } catch {
    reply.textContent = 'Could not load the local catalog. Check Ollama and the manual sync, then retry.';
    reply.appendChild(option('Retry',question,choice));
  } finally {
    reply.classList.remove('pending');
    field.disabled = form.hidden;
    form.querySelector('button').disabled = form.hidden;
    log.scrollTop = log.scrollHeight;
    if (!panel.hidden && !form.hidden) field.focus({preventScroll:true});
  }
}
