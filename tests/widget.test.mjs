// Minimal DOM doubles exercise script logic and local integration boundaries.
import test from 'node:test';
import assert from 'node:assert/strict';
import {runInNewContext} from 'node:vm';
import {readFileSync} from 'node:fs';

function script(file, globals) {
  const code = readFileSync(new URL('../widget/' + file, import.meta.url), 'utf8');
  runInNewContext(code, {URL, URLSearchParams, AbortController, AbortSignal, ...globals});
}

test('embed uses the service origin and verifies resize messages', () => {
  const frame = {style:{}, dataset:{}, contentWindow:{}};
  let receive;
  const origin = 'http://127.0.0.1:8010';
  script('widget.js', {
    window:{addEventListener:(_,cb)=>{receive=cb;},matchMedia:()=>({matches:false,addEventListener(){}})},
    document:{
      currentScript:{src:origin+'/widget.js', dataset:{projectId:'winkies'}},
      querySelector:()=>null, createElement:()=>frame, body:{appendChild:item=>assert.equal(item,frame)}
    }
  });
  assert.equal(frame.src,origin+'/panel?project=winkies');
  const event = {origin,source:frame.contentWindow,data:{type:'catalog.resize',open:true}};
  receive({...event,origin:'http://localhost:3001'});
  receive({...event,source:{}});
  assert.equal(frame.style.width,'min(184px, 100vw - 24px)');
  receive({...event,data:{type:'catalog.resize',open:'yes'}});
  assert.equal(frame.style.visibility,'hidden');
  receive(event);
  assert.equal(frame.style.visibility,'visible');
  assert.equal(frame.dataset.open,'true');
  assert.match(frame.style.width,/100vw/);
  receive({...event,data:{type:'catalog.resize',open:false}});
  assert.equal(frame.style.width,'min(184px, 100vw - 24px)');
});

test('embed without project ID creates no frame', () => {
  script('widget.js', {document:{
    currentScript:{src:'http://127.0.0.1:8010/widget.js',dataset:{}},
    createElement:()=>assert.fail('Missing project')
  }});
});

function panel(respond, examples = [], siteUrl = '', storage = undefined, real = false, sources = '1') {
  function element() {
    const el = {
      children:[], hidden:false,
      focus(){this.focused=true;},
      setAttribute(name,value){this[name]=value;},
      // Like a browser: ".actions" finds only the choice buttons. Anything else keeps the old shortcut.
      querySelector(selector){
        return selector==='.actions' ? (this.children.find(c=>c.className==='actions')||null) : this.children[0];
      },
      replaceChildren(...nodes){this.textContent='';this.children=[];this.append(...nodes);},
      appendChild(node){this.children.push(node);node.parent=this;},
      after(node){const siblings=this.parent.children;siblings.splice(siblings.indexOf(this)+1,0,node);node.parent=this.parent;},
      append(...nodes){for(const node of nodes)this.appendChild(node);},
      remove(){this.parent.children=this.parent.children.filter(n=>n!==this);},
      querySelectorAll(){return [];}
    };
    if (real) {
      // Like a browser: reading textContent includes the children, and setting it clears them.
      let own = '';
      Object.defineProperty(el,'textContent',{enumerable:true,
        get:()=>own+el.children.map(child=>child.textContent??'').join(''),
        set:value=>{own=String(value);el.children=[];}});
    }
    el.classList={remove(name){el.className=String(el.className||'').split(/\s+/).filter(x=>x&&x!==name).join(' ');},contains:name=>String(el.className||'').split(/\s+/).includes(name)};
    return el;
  }
  const keys=['input','form','footer','#panel','#launch','#close','#copy','#fresh','#suggestions','#log','#language','#greeting','#intro','#hello','#role','#prompt','#privacy'];
  const nodes=Object.fromEntries(keys.map(key=>[key,element()]));
  nodes.form.querySelector=()=>element();
  nodes['#log'].querySelectorAll=()=>nodes['#log'].children.filter(c=>String(c.className||'').split(/\s+/).includes('bubble'));
  const starters=examples.map(textContent=>Object.assign(element(),{textContent}));
  nodes['#suggestions'].querySelectorAll=()=>starters;
  const language=nodes['#language'];
  language.options=['auto','en','hi','hinglish'].map(value=>({value}));
  language.value='auto';
  const requests=[];
  const messages=[];
  script('panel.js',{
    document:{referrer:'http://localhost:3001/',body:{dataset:{revision:'7',hinglish:'ka ki daam',siteUrl,sources}},documentElement:{},
      querySelector:key=>nodes[key==='textarea'?'input':key],createElement:element,createElementNS:element,addEventListener(){}},
    ...(storage?{sessionStorage:storage}:{}),
    location:{search:'?project=winkies'},parent:{postMessage(data,target){messages.push({data,target});}},
    fetch:async (url,opt)=>{
      assert.equal(url,'/v1/chat');
      const body=JSON.parse(opt.body);
      requests.push({...body,signal:opt.signal});
      return respond(body,requests.length);
    }
  });
  assert.equal(nodes['#launch'].focused,undefined);
  assert.equal(messages[0].target,'http://localhost:3001');
  const open=()=>nodes['#launch'].onclick();
  open();
  assert.equal(nodes.input.focused,true);
  return {
    nodes,requests,open,
    close:()=>nodes['#close'].onclick(),
    select(value){language.value=value;language.onchange();},
    last:()=>nodes['#log'].children.at(-1),
    async submit(question) {
      nodes.input.value=question;
      nodes.form.onsubmit({preventDefault(){}});
      await new Promise(resolve=>setImmediate(resolve));
    }
  };
}

function choices(language='en') {
  const result={language,snapshot_id:'snapshot-1',synced_at:'2026-12-20T00:00:00Z',
    status:'clarify',answer:'Which product?',sources:[
      {name:'Vanilla',label:'Vanilla · 50 g',slug:'a',token:'one'},
      {name:'Vanilla',label:'Vanilla · 100 g',slug:'b',token:'two'}
    ]};
  result.citations=result.sources.map(({name,slug})=>({
    name,slug,source:'Winkies · Staging catalog',project_id:'winkies',
    snapshot_id:result.snapshot_id,synced_at:result.synced_at
  }));
  return result;
}
const ok = result=>({ok:true,json:async()=>result});

test('a selection retains the question and language, renders text and retires both choices', async () => {
  const ui=panel(body=>{
    const result=choices('hi');
    if(body.choice){
      result.status='answered';
      result.answer='<b>₹50</b>';
      result.sources.pop();
      result.citations.pop();
    }
    return ok(result);
  });
  ui.select('hi');
  await ui.submit('Novo price');
  const buttons=ui.last().children[0].children;
  assert.equal(buttons[0].textContent,'Vanilla · 50 g');
  assert.equal(buttons[2].textContent,'रद्द करें');
  await buttons[0].onclick();
  const sent=ui.requests[1];
  assert.equal(sent.question,'Novo price');
  assert.equal(sent.project_id,'winkies');
  assert.equal(sent.revision,7);
  assert.equal(sent.language,'hi');
  assert.deepEqual(sent.choice,{slug:'a',snapshot_id:'snapshot-1',token:'one'});
  assert.equal(ui.nodes['#log'].children.at(-2).textContent,'Vanilla · 50 g');
  assert.equal(ui.last().textContent,'<b>₹50</b>');
  const note=ui.last().children[0];
  assert.match(note.children[0].textContent,/Winkies · Staging catalog · 20 Dec 2026/);
  assert.equal(note.children[1].textContent,'Vanilla\na');
  await buttons[1].onclick();
  assert.equal(ui.requests.length,2);
});

test('expired option asks afresh without the old selection, invalid citations fail safely and access denial clears chat',async()=>{
  const ui=panel((body,n)=>{
    if(n===2)return {status:409};
    if(n===5)return {status:404};
    const result=choices();
    if(n===4)result.citations[0].snapshot_id='old';
    return ok(result);
  });
  await ui.submit('Novo price');
  await ui.last().children[0].children[0].onclick();
  assert.match(ui.last().textContent,/expired/);
  await ui.last().children[0].children[0].onclick();
  assert.equal(ui.requests[2].question,'Novo price');
  assert.equal(ui.requests[2].choice,undefined);
  await ui.submit('Another price');
  assert.match(ui.last().textContent,/Could not/);
  await ui.last().children[0].children[0].onclick();
  assert.equal(ui.nodes.form.hidden,true);
  assert.equal(ui.nodes.input.disabled,true);
  assert.equal(ui.nodes['#log'].children.length,1);
  assert.match(ui.last().textContent,/unavailable/);
});

for(const action of ['cancel','replace','language','close']) {
  test(action+' discards pending options before a fresh question',async()=>{
    const ui=panel(body=>ok(choices(body.language==='auto'?'en':body.language)));
    await ui.submit('Novo price');
    const buttons=ui.last().children[0].children;
    if(action==='cancel') {
      await buttons[2].onclick();
      assert.match(ui.last().textContent,/cancelled/);
    }
    if(action==='language')ui.select('hi');
    if(action==='close'){
      const bubble=ui.last(),group=bubble.children[0];
      ui.nodes.input.value='Draft';
      ui.close();ui.open();
      assert.equal(ui.nodes.input.value,'');
      assert.equal(bubble.children.includes(group),false,'the old choices are retired');
      assert.ok(ui.nodes['#log'].children.some(item=>/Novo price/.test(item.textContent)),'the question stays');
    }
    if(action!=='replace')await buttons[0].onclick();
    await ui.submit('Swiss rolls');
    await buttons[0].onclick();
    assert.equal(ui.requests.length,2);
    assert.equal(ui.requests[1].question,'Swiss rolls');
    assert.equal(ui.requests[1].choice,undefined);
  });
}

test('close aborts in-flight work and a late reply cannot replace the new conversation',async()=>{
  let release;
  const slow=new Promise(resolve=>{release=resolve;});
  const ui=panel((body,n)=>n===1?slow:ok(choices()));
  await ui.submit('Vanilla daam?');
  assert.match(ui.last().textContent,/dekh rahe/);
  await ui.submit('Duplicate');
  assert.equal(ui.requests.length,1);
  ui.close();
  assert.equal(ui.requests[0].signal.aborted,true);
  ui.open();
  await ui.submit('Cake price');
  release({status:404});
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(ui.last().textContent,'Which product?');
  assert.equal(ui.nodes.input.disabled,false);
});

for(const [key,pending,retry,denied] of [
  ['en','Checking','Retry','Reload'],
  ['hi','देख रहे','फिर कोशिश करें','उपलब्ध नहीं'],
  ['hinglish','dekh rahe','Phir try karo','reload karo']
]){
  test(key+' controls take priority over detected language',async()=>{
    let release;
    const ui=panel((body,n)=>n===1?new Promise(resolve=>{release=resolve;}):{status:403});
    ui.select(key);
    await ui.submit(key==='hi'?'Vanilla price':'वनीला की कीमत');
    assert.ok(ui.last().textContent.includes(pending));
    release({status:503});
    await new Promise(resolve=>setImmediate(resolve));
    const button=ui.last().children[0].children[0];
    assert.equal(button.textContent,retry);
    await button.onclick();
    assert.equal(ui.requests.length,2);
    assert.equal(ui.requests[1].language,key);
    assert.ok(ui.last().textContent.includes(denied));
  });
}

test('a duplicate script or a script loaded before the body mounts only once',()=>{
  const listeners=[];
  const frames=[];
  const document={
    currentScript:{src:'http://127.0.0.1:8010/widget.js',dataset:{projectId:'winkies'}},
    createElement:()=>({dataset:{},style:{}}),
    querySelector:()=>frames[0],
    addEventListener:(_,cb)=>listeners.push(cb)
  };
  const window={addEventListener(){},matchMedia:()=>({matches:false,addEventListener(){}})};
  script('widget.js',{window,document});
  document.body={appendChild:frame=>frames.push(frame)};
  listeners[0]();
  script('widget.js',{window,document});
  assert.equal(frames.length,1);
});

test('a slow selection and a deliberate retry send the same body exactly twice',async()=>{
  let finish;
  const ui=panel((_,n)=>{
    if(n===1)return ok(choices());
    if(n===2)return new Promise(resolve=>{finish=resolve;});
    return ok({status:'unavailable',answer:'No evidence',language:'en',sources:[],citations:[]});
  });
  await ui.submit('Novo price');
  const choice=ui.last().children[0].children[0];
  assert.equal(choice.focused,true);
  const waiting=choice.onclick();
  await choice.onclick();
  assert.equal(ui.requests.length,2);
  assert.equal(ui.nodes.form['aria-busy'],'true');
  finish({status:503});
  await waiting;
  const retry=ui.last().children[0].children[0];
  assert.equal(retry.textContent,'Retry');
  await Promise.all([retry.onclick(),retry.onclick()]);
  assert.equal(ui.requests.length,3);
  const body=({signal,...data})=>data;
  assert.deepEqual(body(ui.requests[1]),body(ui.requests[2]));
  assert.equal(ui.nodes.form['aria-busy'],'false');
  assert.equal(ui.last().textContent,'No evidence');
  assert.equal(ui.last().children.length,0);
  ui.close();
  assert.equal(ui.nodes['#launch'].focused,true);
});

test('a malformed success response never presents unverified text as an answer',async()=>{
  const ui=panel(()=>ok({status:'unexpected',language:'en',answer:'unverified',sources:[],citations:[]}));
  await ui.submit('Novo price');
  assert.match(ui.last().textContent,/Could not verify/);
  assert.equal(ui.last().children[0].children[0].textContent,'Retry');
});

test('unverified visitor inputs never enter the transcript',async()=>{
  let resolve;
  const ui=panel(()=>new Promise(done=>{resolve=done;}));
  await ui.submit('Vanilla test-marker@example.invalid');
  const displayed=()=>ui.nodes['#log'].children.map(el=>el.textContent).join(' ');
  assert.doesNotMatch(displayed(),/test-marker/);
  assert.equal(ui.nodes.input.value,'');
  resolve(ok({status:'unavailable',language:'en',answer:'No evidence',sources:[],citations:[]}));
  await new Promise(done=>setImmediate(done));
  assert.doesNotMatch(displayed(),/test-marker/);
  assert.equal(ui.last().textContent,'No evidence');
});

for(const [status,question,answer] of [
  ['conversation','tum pagal ho kya','Sorry, Winkies ke baare mein kya check karun?'],
  ['introduction','tum kon ho','Main Winkies ka AI chatbot hoon.'],
  ['unavailable','Mango cheesecake price','No match'],
  ['conflict','Vanilla price','Conflicting records']
]){
  test(status+' shows a safe question without inventing a source',async()=>{
    const ui=panel(()=>ok({status,answer,language:'hinglish',sources:[],citations:[],show_question:true}));
    await ui.submit(question);
    const mine=ui.nodes['#log'].children.at(-2);
    assert.equal(mine.className,'bubble mine');
    assert.equal(mine.hidden,false);
    assert.equal(mine.textContent,question);
    assert.equal(ui.last().textContent,answer);
    assert.equal(ui.last().children.length,0);
  });
}

test('context travels only in the current panel and is discarded on reset', async()=>{
  const token = 'a'.repeat(32);
  const ui=panel(()=>ok({...choices(),context:token}));
  await ui.submit('Choco price');
  await ui.submit('Uska weight?');
  assert.equal(ui.requests[1].context,token);
  await ui.last().children[0].children[2].onclick();
  await ui.submit('Choco price');
  ui.close();
  ui.open();
  await ui.submit('Choco price');
  ui.select('en');
  await ui.submit('Choco price');
  for (const i of [0,2,4]) assert.equal(ui.requests[i].context,undefined);
  assert.equal(ui.requests[3].context,token,'closing the panel keeps the conversation');
});

test('short reply preserves the verified fields under its source',async()=>{
  const data=choices();
  data.status='answered';
  data.answer='Vanilla\nPack · 50 g';
  data.reply='Vanilla comes in a 50 g pack.';
  data.sources.pop();
  data.citations.pop();
  const ui=panel(()=>ok(data));
  await ui.submit('Vanilla weight');
  assert.equal(ui.last().textContent,data.reply);
  assert.equal(ui.last().children[0].children[1].textContent,data.answer);
});

test('a courtesy reply can retain the same product reference until a topic switch', async()=>{
  const context='c'.repeat(32);
  const replies=[
    {...choices(),context},
    {status:'conversation',context,answer:'Happy to help!',show_question:true},
    {status:'unavailable',answer:'Winkies only',show_question:true},
    choices()
  ];
  const ui=panel(()=>ok({language:'en',sources:[],citations:[],...replies.shift()}));
  for (const question of ['Choco price','thanks','weather','its weight']) await ui.submit(question);
  assert.deepEqual(ui.requests.map(r=>r.context),[undefined,context,context,undefined]);
});

test('nutrition separates units, amounts and warnings and preserves the cited table', async()=>{
  const data=choices();
  data.status='answered';
  data.wording='nutrition_label';
  data.answer='Label per 100 g\nEnergy 303 kcal\nProtein 7.1 g';
  data.reply='Values per 100 g\n• Energy 303 kcal\n• Protein 7.1 g\nCheck your pack.';
  data.sources.pop();
  data.citations.pop();
  const ui=panel(()=>ok(data));
  await ui.submit('Vanilla nutrition');
  const [table,warning,source]=ui.last().children;
  assert.equal(ui.last().textContent,'Values per 100 g');
  assert.equal(table.children[1].children[0].textContent,'Protein');
  assert.equal(table.children[1].children[1].textContent,'7.1 g');
  assert.equal(warning.textContent,'Check your pack.');
  assert.equal(source.children[1].textContent,data.answer);
  data.reply='Values per 100 g\n• Check the package';
  await ui.submit('Vanilla nutrition');
  assert.equal(ui.last().textContent,data.reply);
});

function single() {
  const data=choices();
  data.status='answered';
  data.answer='Vanilla\nPack · 50 g';
  data.sources.pop();
  data.citations.pop();
  return data;
}

test('032 · a newer service can add fields at every level without breaking this widget',async()=>{
  const data=single();
  data.reply='Vanilla comes in a 50 g pack.';
  data.future_field={nested:[1,2,3]};
  data.sources[0].future_badge='new';
  data.citations[0].future_scope='public';
  const ui=panel(()=>ok(data));
  await ui.submit('Vanilla weight');
  assert.equal(ui.last().textContent,data.reply);
  assert.equal(ui.last().children[0].children[1].textContent,data.answer);
});

test('032 · an older service without the optional fields still renders its answer',async()=>{
  const data=single();
  for(const key of ['reply','wording','context','missing_fields']) delete data[key];
  const ui=panel(()=>ok(data));
  await ui.submit('Vanilla weight');
  assert.equal(ui.last().textContent,data.answer);
});

test('032 · an outage shows a retry, keeps no stale answer and recovers when the service returns',async()=>{
  let down=false;
  const data=single();
  const ui=panel(()=>down?{ok:false,status:503,json:async()=>assert.fail('No body is read')}:ok(data));
  await ui.submit('Vanilla weight');
  assert.equal(ui.last().textContent,data.answer);
  down=true;
  await ui.submit('Vanilla price');
  const failed=ui.last();
  assert.match(failed.textContent,/Could not verify an answer right now/);
  assert.doesNotMatch(failed.textContent,/Pack · 50 g/);
  assert.equal(failed.children.at(-1).children[0].textContent,'Retry');
  assert.equal(ui.nodes.input.disabled,false);
  down=false;
  await failed.children.at(-1).children[0].onclick();
  assert.equal(ui.last().textContent,data.answer);
});

test('032 · a stale choice (409) offers a fresh question and discards the old context',async()=>{
  let stale=true;
  const first=choices();
  first.context='old-context';
  const ui=panel(body=>{
    if(body.choice&&stale) return {ok:false,status:409,json:async()=>assert.fail('No body is read')};
    return ok(body.choice?single():first);
  });
  await ui.submit('Vanilla price');
  await ui.last().children[0].children[0].onclick();
  const expired=ui.last();
  assert.match(expired.textContent,/choices have expired/);
  assert.equal(expired.children.at(-1).children[0].textContent,'Ask again');
  stale=false;
  await expired.children.at(-1).children[0].onclick();
  const retry=ui.requests.at(-1);
  assert.equal(retry.choice,undefined);
  assert.equal(retry.context,undefined);
});

test('Hindi suggestions switch back to English, keep their icons and send the displayed question',async()=>{
  const examples=['Show Swiss rolls','How much is Novo Vanilla?','Choco Swiss Roll nutrition','When was Winkies launched?'];
  const miss={language:'hi',status:'unavailable',answer:'जानकारी नहीं मिली।',sources:[],citations:[]};
  const ui=panel(()=>ok(miss),examples,'',undefined,true);
  const buttons=ui.nodes['#suggestions'].querySelectorAll('button');
  const labels=()=>buttons.map(b=>b.textContent);
  assert.deepEqual(labels(),examples);
  ui.select('hi');
  const hindi=labels();
  assert.ok(hindi.every(label=>/[\u0900-\u097f]/.test(label)));
  ui.select('en');
  assert.deepEqual(labels(),examples);
  ui.select('hi');
  assert.deepEqual(buttons.map(b=>b.children[0].children[0].href),['#cake','#tag','#label','#book']);
  await buttons[1].onclick();
  assert.equal(ui.requests[0].language,'hi');
  assert.equal(ui.requests[0].question,hindi[1]);
  assert.equal(ui.nodes['#log'].children.at(-2).textContent,hindi[1]);
  const tips=ui.last().children.find(item=>item.className==='tips');
  assert.deepEqual(tips.children.filter(item=>item.onclick).map(item=>item.textContent),hindi);
});

test('Hinglish suggestions follow the selected language and keep custom prompts intact',async()=>{
  const examples=['Show Swiss rolls','How much is Novo Vanilla?','Choco Swiss Roll nutrition','When was Winkies launched?','Custom prompt'];
  const translated=['Swiss rolls dikhao','Novo Vanilla ka price kya hai?','Choco Swiss Roll ka nutrition batao','Winkies kab launch hua tha?','Custom prompt'];
  const miss={language:'hinglish',status:'unavailable',answer:'Nahi mila.',sources:[],citations:[]};
  const ui=panel(()=>ok(miss),examples,'',undefined,true);
  const buttons=ui.nodes['#suggestions'].querySelectorAll('button');
  ui.select('hi');
  ui.select('hinglish');
  assert.deepEqual(buttons.map(b=>b.textContent),translated);
  ui.select('auto');
  assert.deepEqual(buttons.map(b=>b.textContent),examples);
  ui.select('hinglish');
  await buttons[2].onclick();
  assert.equal(ui.requests[0].language,'hinglish');
  assert.equal(ui.requests[0].question,translated[2]);
  assert.equal(ui.nodes['#log'].children.at(-2).textContent,translated[2]);
  const tips=ui.last().children.find(item=>item.className==='tips');
  assert.deepEqual(tips.children.filter(item=>item.onclick).map(item=>item.textContent),translated.slice(0,4));
});

test('a "could not find that" reply offers the example questions and keeps them out of the saved text',async()=>{
  const miss={language:'en',status:'unavailable',answer:'Sorry, I could not find that.',
    snapshot_id:'s',synced_at:'2026-12-20T00:00:00Z',sources:[],citations:[]};
  const ui=panel(()=>ok(miss),['Show Swiss rolls','How much is Novo Vanilla?']);
  await ui.submit('blah blah');
  const reply=ui.last();
  const buttons=reply.children.find(item=>item.className==='tips').children.filter(item=>item.onclick);
  assert.deepEqual(buttons.map(item=>item.textContent),['Show Swiss rolls','How much is Novo Vanilla?']);
  assert.equal(reply.fullText,'Sorry, I could not find that.');
  buttons[0].onclick();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(ui.requests.at(-1).question,'Show Swiss rolls');
  const answered=ui.last();
  assert.ok(answered.children.some(item=>item.className==='tips'));
});

test('an answered reply never shows the example questions',async()=>{
  const data=choices();
  data.status='answered';
  data.sources.pop();
  data.citations.pop();
  const ui=panel(()=>ok(data),['Show Swiss rolls']);
  await ui.submit('Vanilla weight');
  assert.ok(!ui.last().children.some(item=>item.className==='tips'));
});

test('the service can suggest follow-ups that fit the question, with the examples as fallback',async()=>{
  const miss={language:'en',status:'unavailable',answer:'Sorry, I could not find that.',
    snapshot_id:'s',synced_at:'2026-12-20T00:00:00Z',sources:[],citations:[],
    tips:['cheapest cake','cake under 100',42,'<b>x</b>']};
  const ui=panel(()=>ok(miss),['Show Swiss rolls']);
  await ui.submit('sasta kya hai');
  const group=ui.last().children.find(item=>item.className==='tips');
  const labels=group.children.filter(item=>item.onclick).map(item=>item.textContent);
  assert.deepEqual(labels,['cheapest cake','cake under 100','<b>x</b>']);
  const ui2=panel(()=>ok({...miss,tips:'nope'}),['Show Swiss rolls']);
  await ui2.submit('blah');
  const labels2=ui2.last().children.find(item=>item.className==='tips').children
    .filter(item=>item.onclick).map(item=>item.textContent);
  assert.deepEqual(labels2,['Show Swiss rolls']);
});

test('existing product tips switch languages and keep the catalog name and original query',async()=>{
  const tips=['Novo Vanilla price','Swiss Roll nutrition','Mini Cake pack size','cheapest cake'];
  const ui=panel(body=>ok({language:body.language,status:'unavailable',answer:'Sorry',sources:[],citations:[],tips}));
  ui.select('en');
  await ui.submit('price');
  const group=ui.last().children.find(item=>item.className==='tips');
  const buttons=group.children.slice(1);
  const labels=()=>buttons.map(item=>item.textContent);
  assert.deepEqual(labels(),tips);
  ui.select('hi');
  assert.equal(group.children[0].textContent,'ये आज़मा सकते हैं');
  assert.deepEqual(labels(),['Novo Vanilla की कीमत क्या है?','Swiss Roll की पोषण जानकारी',
    'Mini Cake का पैक साइज़ क्या है?','सबसे सस्ता केक कौन सा है?']);
  ui.select('hinglish');
  assert.equal(group.children[0].textContent,'Ye try kar sakte ho');
  assert.deepEqual(labels(),['Novo Vanilla ka price kya hai?','Swiss Roll ka nutrition batao',
    'Mini Cake ka pack size kya hai?','Sabse sasta cake kaunsa hai?']);
  await buttons[0].onclick();
  assert.equal(ui.requests.at(-1).question,tips[0]);
  assert.equal(ui.requests.at(-1).language,'hinglish');
  assert.equal(ui.nodes['#log'].children.at(-2).textContent,'Novo Vanilla ka price kya hai?');
});

test('Auto follows the detected language for budget suggestions without losing the amount or direction',async()=>{
  const tips=['products under 75.50 rupees','products above 75.50 rupees','cake under 100','Custom prompt'];
  const ui=panel(()=>ok({language:'hi',status:'unavailable',answer:'कीमत बताइए',sources:[],citations:[],tips}));
  await ui.submit('कीमत');
  const buttons=ui.last().children.find(item=>item.className==='tips').children.slice(1);
  assert.deepEqual(buttons.map(item=>item.textContent),['₹75.50 से कम के प्रोडक्ट दिखाओ',
    '₹75.50 से ज़्यादा के प्रोडक्ट दिखाओ','₹100 से कम के केक दिखाओ','Custom prompt']);
  await buttons[1].onclick();
  assert.equal(ui.requests.at(-1).question,tips[1]);
  assert.equal(ui.requests.at(-1).language,'hi');
  assert.equal(ui.nodes['#language'].value,'auto');
  ui.select('hinglish');
  const updated=ui.last().children.find(item=>item.className==='tips').children.slice(1);
  assert.deepEqual(updated.map(item=>item.textContent),['₹75.50 se kam ke products dikhao',
    '₹75.50 se zyada ke products dikhao','₹100 se kam ke cakes dikhao','Custom prompt']);
});

test('cancelling the product buttons under a list keeps the list, a clarify question is still cancelled',async()=>{
  const list=choices();
  list.status='answered';
  list.answer='All 2 products:\n• Vanilla · ₹50\n• Vanilla · ₹100';
  const ui=panel(()=>ok(list));
  await ui.submit('product listing');
  const reply=ui.last();
  assert.equal(reply.textContent,'All 2 products:');
  const cancel=reply.children[0].children.at(-1);
  cancel.onclick();
  assert.equal(ui.last().textContent,list.answer);
  const ask=panel(()=>ok(choices()));
  await ask.submit('Vanilla price');
  ask.last().children[0].children.at(-1).onclick();
  assert.equal(ask.last().textContent,'Selection cancelled.');
});

test('products named in the source note link to their own pages on the site only',async()=>{
  const data=choices();
  data.citations=data.citations.map(c=>({...c,fields:['name','price']}));
  const ui=panel(()=>ok(data),[],'http://localhost:3001');
  await ui.submit('Vanilla');
  const note=ui.last().children.find(item=>item.children?.some(child=>child.children?.some?.(x=>x.href)));
  const records=note.children.filter(item=>item.children?.some(child=>child.href));
  const link=records[0].children[0];
  assert.equal(link.href,'http://localhost:3001/products/a');
  assert.equal(link.textContent,'Vanilla');
  assert.equal(link.rel,'noopener noreferrer');
  const plain=panel(()=>ok(data));
  await plain.submit('Vanilla');
  const flat=JSON.stringify(plain.last(), (k,v)=>k==='parent'?undefined:v);
  assert.ok(!flat.includes('"href"'));
});

test('closing keeps the chat, an unanswered question is dropped, and New chat clears everything',async()=>{
  let release;
  const slow=new Promise(resolve=>{release=resolve;});
  const ui=panel((body,n)=>n===2?slow:ok(choices()));
  await ui.submit('Novo price');
  const before=ui.nodes['#log'].children.length;
  await ui.submit('Waiting question');
  assert.equal(ui.nodes['#log'].children.length,before+2);
  ui.close();
  assert.equal(ui.nodes['#log'].children.length,before,'the unanswered question and its waiting bubble are removed');
  ui.open();
  assert.equal(ui.nodes['#log'].children.length,before);
  release(ok(choices()));
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(ui.nodes['#log'].children.length,before,'a late reply is ignored');
  ui.nodes['#fresh'].onclick();
  assert.deepEqual(ui.nodes['#log'].children,[ui.nodes['#greeting'],ui.nodes['#suggestions']]);
});

function cardsReply(cards,extra={}) {
  const list=choices();
  list.status='answered';
  list.answer='Swiss Rolls · 2 products:\n• Vanilla · ₹50\n• Vanilla · ₹100\n…and 3 more not shown.';
  list.cards=cards;
  return {...list,...extra};
}
const shop=(platform,url)=>({platform,label:platform,url});
const good=slug=>({slug,name:'Vanilla '+slug,price:'₹50.00',pack:'90GM',
  image:'https://api.winkies.synnnc.com/storage/x/a.jpg',
  links:[shop('blinkit','https://blinkit.com/prn/x/prid/1'),shop('zepto','https://www.zepto.com/pn/x/pvid/2')]});
const find=(node,pred,out=[])=>{for(const c of node.children||[]){if(pred(c))out.push(c);find(c,pred,out);}return out;};

test('cards show picture, price, pack and one button per platform, in place of the bullets',async()=>{
  const ui=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in');
  await ui.submit('Show Swiss rolls');
  const reply=ui.last();
  assert.equal(find(reply,n=>n.className==='cardintro')[0].textContent,'Swiss Rolls · 2 products:');
  assert.equal(reply.fullText,'Swiss Rolls · 2 products:\n• Vanilla · ₹50\n• Vanilla · ₹100');
  const shown=find(reply,n=>n.className==='card');
  assert.equal(shown.length,2);
  const img=find(shown[0],n=>n.src);
  assert.equal(img[0].src,'https://api.winkies.synnnc.com/storage/x/a.jpg');
  assert.equal(img[0].referrerPolicy,'no-referrer');
  const buttons=find(shown[0],n=>n.className==='shop');
  assert.deepEqual(buttons.map(b=>b.children[1].textContent),['Blinkit','Zepto']);
  assert.deepEqual(buttons.map(b=>b.children[0].children[0].href),['#shop-blinkit','#shop-zepto']);
  assert.equal(buttons[0]['aria-label'],'View on Blinkit · Vanilla a');
  const facts=find(shown[0],n=>n.className==='cardfacts')[0];
  assert.deepEqual(facts.children.map(f=>f.textContent),['From ₹50','90 g']);
  assert.equal(buttons[0].rel,'noopener noreferrer');
  assert.equal(buttons[0].target,'_blank');
  assert.equal(find(reply,n=>n.className==='more').length,0);
  assert.equal(find(reply,n=>n.className==='actions').length,0,'no product choice buttons next to cards');
  img[0].onerror();
  assert.equal(find(shown[0],n=>n.src).length,0,'a picture that fails to load is removed');
});

test('catalog cards use the total only on the first page and preserve exact prices and copy text',async()=>{
  const card={...good('a'),price:'₹50.75',pack:'2 × 90 g',
    links:[shop('instamart','https://www.swiggy.com/instamart/item/1')]};
  const ui=panel((_,page)=>ok(cardsReply([card,good('b')],{
    wording:'all_products',
    answer:'Showing '+(page===1?'1–2':'3–4')+' of 12 Winkies products:\n• Vanilla · ₹50.75'
  })),[],'',undefined,true);
  await ui.submit('Show me Winkies products');
  const first=ui.last();
  assert.equal(first.cardsData.head,'Here are 12 Winkies products.');
  assert.match(first.fullText,/^Showing 1–2 of 12/);
  const facts=find(first,n=>n.className==='cardfacts')[0];
  assert.deepEqual(facts.children.map(f=>f.textContent),['From ₹50.75','2 × 90 g']);
  assert.equal(find(first,n=>n.className==='shop')[0].textContent,'Instamart');
  await ui.submit('show products 3 to 4');
  assert.equal(ui.last().cardsData.head,'Showing 3–4 of 12 Winkies products:');
});

test('cards reject anything unsafe and fall back to the plain list',async()=>{
  const bad=[
    [{...good('a'),links:[shop('blinkit','http://blinkit.com/prn/x')]},'http link'],
    [{...good('a'),links:[shop('blinkit','https://evil.example/blinkit.com/prn/x')]},'wrong host'],
    [{...good('a'),links:[shop('blinkit','https://blinkit.com.evil.example/prn/x')]},'lookalike host'],
    [{...good('a'),links:[shop('amazon','https://amazon.in/x')]},'unknown platform'],
    [{...good('a'),links:[shop('zepto','javascript:alert(1)')]},'script url'],
  ];
  for(const [card] of bad){
    const ui=panel(()=>ok(cardsReply([card])));
    await ui.submit('Show Swiss rolls');
    const buttons=find(ui.last(),n=>n.className==='shop');
    assert.equal(buttons.length,0);
  }
  const http=panel(()=>ok(cardsReply([{...good('a'),image:'http://api.winkies.synnnc.com/x.jpg'}])));
  await http.submit('x');
  assert.equal(find(http.last(),n=>n.src).length,0,'an http picture is never loaded');
  const foreign=panel(()=>ok(cardsReply([good('zzz')])));
  await foreign.submit('x');
  assert.equal(find(foreign.last(),n=>n.className==='card').length,0,'a card for a product that is not a source');
  const many=panel(()=>ok(cardsReply([1,2,3,4,5].map(n=>good('a')))));
  await many.submit('x');
  assert.equal(find(many.last(),n=>n.className==='card').length,0,'more than four cards');
});

test('a product without links shows its card with no shop buttons',async()=>{
  const ui=panel(()=>ok(cardsReply([{...good('a'),links:[]}])));
  await ui.submit('x');
  assert.equal(find(ui.last(),n=>n.className==='card').length,1);
  assert.equal(find(ui.last(),n=>n.className==='shop').length,0);
});

function memory() {
  const data=new Map();
  return {getItem:k=>data.has(k)?data.get(k):null,setItem:(k,v)=>data.set(k,String(v)),removeItem:k=>data.delete(k)};
}

test('a reloaded tab shows the same cards again, checked once more, and the plain text otherwise',async()=>{
  const storage=memory();
  const first=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in',storage);
  await first.submit('Show Swiss rolls');
  const second=panel(()=>ok({}),[],'https://www.winkies.co.in',storage);
  const bubbles=second.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*$/.test(item.className));
  const reply=bubbles.at(-1);
  assert.equal(find(reply,n=>n.className==='cardintro')[0].textContent,'Swiss Rolls · 2 products:');
  assert.equal(find(reply,n=>n.className==='card').length,2);
  assert.deepEqual(find(reply,n=>n.className==='shop').map(b=>b.children[1].textContent),['Blinkit','Zepto','Blinkit','Zepto']);
  // Saved data that was tampered with is not trusted: the text is shown, never the card.
  const saved=JSON.parse(storage.getItem('catalog.chat.winkies'));
  saved.at(-1)[2].cards[0].links[0].href='https://evil.example/x';
  saved.at(-1)[2].cards[1].image='http://insecure.example/a.jpg';
  storage.setItem('catalog.chat.winkies',JSON.stringify(saved));
  const third=panel(()=>ok({}),[],'https://www.winkies.co.in',storage);
  const plain=third.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*$/.test(item.className)).at(-1);
  assert.equal(find(plain,n=>n.className==='shop').length,3,'the tampered button is dropped, the genuine ones stay');
  assert.equal(find(plain,n=>n.src).length,1,'the insecure picture is dropped');
  saved.at(-1)[2].cards[0].slug='../x';
  storage.setItem('catalog.chat.winkies',JSON.stringify(saved));
  const fourth=panel(()=>ok({}),[],'https://www.winkies.co.in',storage);
  const text=fourth.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*$/.test(item.className)).at(-1);
  assert.equal(find(text,n=>n.className==='card').length,0);
  assert.match(text.textContent,/Swiss Rolls/);
});

test('New chat offers one tap to bring the previous chat back, and it keeps the cards',async()=>{
  const storage=memory();
  const ui=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in',storage);
  await ui.submit('Show Swiss rolls');
  const shown=()=>ui.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*(mine)?$/.test(item.className)&&item!==ui.nodes['#greeting']);
  assert.equal(shown().length,2);
  assert.equal(ui.nodes['#greeting'].hidden,true,'the welcome text does not stay on top of a chat');
  ui.nodes['#fresh'].onclick();
  assert.equal(ui.nodes['#greeting'].hidden,false,'a new chat shows the welcome again');
  assert.equal(shown().length,0);
  assert.equal(storage.getItem('catalog.chat.winkies'),null,'the old chat is no longer saved');
  const back=ui.nodes['#suggestions'].children.find(item=>item.className==='restore');
  assert.equal(back.textContent,'↺ Restore previous chat');
  // A second tap on an empty window keeps the way back.
  ui.nodes['#fresh'].onclick();
  assert.ok(ui.nodes['#suggestions'].children.find(item=>item.className==='restore'));
  ui.nodes['#suggestions'].children.find(item=>item.className==='restore').onclick();
  const again=shown();
  assert.equal(again.length,2);
  assert.equal(find(again[1],n=>n.className==='card').length,2);
  assert.ok(storage.getItem('catalog.chat.winkies'),'restored chat is saved again for reloads');
});

test('a reloaded tab shows a nutrition label as the same table, and copy keeps the plain lines',async()=>{
  const storage=memory();
  const data=choices();
  data.status='answered';
  data.wording='nutrition_label';
  data.answer='Label per 100 g\nEnergy 303 kcal\nProtein 7.1 g';
  data.reply='Values per 100 g\n• Energy 303 kcal\n• Protein 7.1 g\nCheck your pack.';
  data.sources.pop();
  data.citations.pop();
  const first=panel(()=>ok(data),[],'',storage);
  await first.submit('Vanilla nutrition');
  const saved=JSON.parse(storage.getItem('catalog.chat.winkies')).at(-1)[1];
  assert.match(saved,/• Energy 303 kcal/,'the plain lines are what gets saved');
  const second=panel(()=>ok({}),[],'',storage);
  const bubbles=second.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*$/.test(item.className)&&item!==second.nodes['#greeting']);
  const reply=bubbles.at(-1);
  assert.equal(reply.textContent,'Values per 100 g');
  const [table,warning]=reply.children;
  assert.equal(table.children[1].children[0].textContent,'Protein');
  assert.equal(table.children[1].children[1].textContent,'7.1 g');
  assert.equal(warning.textContent,'Check your pack.');
});

test('there is never more than one restore button, however often New chat is used',async()=>{
  const ui=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in',memory());
  const restores=()=>ui.nodes['#suggestions'].children.filter(item=>item.className==='restore');
  for(let round=0;round<3;round++){
    await ui.submit('Show Swiss rolls');
    ui.nodes['#fresh'].onclick();
    assert.equal(restores().length,1,'round '+round);
    restores()[0].onclick();
    assert.equal(restores().length,0,'the button is gone once it is used');
  }
  await ui.submit('Show Swiss rolls');
  ui.nodes['#fresh'].onclick();
  ui.nodes['#fresh'].onclick();
  assert.equal(restores().length,1);
});

test('a chat restored twice keeps its short heading (a browser reads child text too)',async()=>{
  const storage=memory();
  const first=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in',storage,true);
  await first.submit('Show Swiss rolls');
  const second=panel(()=>ok(cardsReply([good('a'),good('b')])),[],'https://www.winkies.co.in',storage,true);
  await second.submit('Show Swiss rolls again');
  const third=panel(()=>ok({}),[],'https://www.winkies.co.in',storage,true);
  const saved=JSON.parse(storage.getItem('catalog.chat.winkies')).filter(item=>item[2]);
  assert.equal(saved.length,2);
  for(const item of saved) assert.equal(item[2].head,'Swiss Rolls · 2 products:');
  const replies=third.nodes['#log'].children.filter(item=>item.cardsData);
  assert.equal(replies.length,2);
  for(const reply of replies) assert.equal(reply.cardsData.head,'Swiss Rolls · 2 products:');
});

test('older saved cards omit remaining counts in every language and keep the catalog link',()=>{
  for(const [lang,more] of [['en','…and 12 more not shown.'],['hi','…और 12 प्रोडक्ट बाकी हैं।'],['hinglish','…aur 12 products baaki hain.']]){
    const storage=memory();
    const head='Winkies';
    const link={href:'https://www.winkies.co.in/products',label:'View all products ↗'};
    storage.setItem('catalog.chat.winkies',JSON.stringify([
      ['',head+'\n• Vanilla\n'+more,{head,cards:[good('a')],lang,more},[link]]
    ]));
    const ui=panel(()=>ok({}),[],'https://www.winkies.co.in',storage,true);
    const reply=ui.nodes['#log'].children.at(-2);
    assert.equal(reply.textContent.includes(more),false);
    assert.equal(reply.fullText,head+'\n• Vanilla');
    assert.equal(reply.linkUrl,link.href);
    assert.equal(ui.last().className,'reply-links');
  }
});

test('Show more products asks for the exact range without a remaining count',async()=>{
  const reply=cardsReply([good('a'),good('b')],{more:{label:'Show next 4',question:'show products 5 to 8'}});
  const ui=panel(()=>ok(reply),[],'https://www.winkies.co.in');
  await ui.submit('give me more product');
  const button=find(ui.last(),n=>n.className==='morebtn')[0];
  assert.equal(button.textContent,'Show more products');
  assert.equal(button.title,'Show next 4');
  assert.equal(find(ui.last(),n=>n.className==='more').length,0,'no plain more line next to the button');
  await button.onclick();
  assert.equal(ui.requests.at(-1).question,'show products 5 to 8');
  assert.equal(ui.nodes['#log'].children.some(item=>item.textContent==='Show more products'),true,'the visitor bubble shows the label');
  for(const more of [{label:'x',question:'<script>'},{label:'',question:'products 5 to 8'},{label:'x'.repeat(41),question:'products 5 to 8'},'nope']){
    const bad=panel(()=>ok(cardsReply([good('a')],{more})),[],'https://www.winkies.co.in');
    await bad.submit('x');
    assert.equal(find(bad.last(),n=>n.className==='morebtn').length,0);
  }
});

test('a card can carry one short fact, such as a label value, and ignores anything odd',async()=>{
  const ui=panel(()=>ok(cardsReply([{...good('a'),note:'Total sugar 15.2 g per 100 g'},{...good('b'),note:'x'.repeat(61)}])));
  await ui.submit('lowest sugar');
  const notes=find(ui.last(),n=>n.className==='cardnote');
  assert.deepEqual(notes.map(n=>n.textContent),['Total sugar 15.2 g per 100 g']);
});

test('the source note is hidden from customers unless the service asks for it', async () => {
  const answered=()=>{
    const result=choices('en');
    result.status='answered';
    result.answer='Vanilla · ₹50';
    result.sources.pop();
    result.citations.pop();
    result.sources[0].token=undefined;
    return ok(result);
  };
  const hidden=panel(answered,[],'',undefined,false,'0');
  await hidden.submit('Vanilla price');
  assert.equal(hidden.last().textContent,'Vanilla · ₹50');
  assert.equal(hidden.last().children.some(item=>item.children?.some?.(child=>/Staging/.test(child.textContent||''))),false);
  const shown=panel(answered,[],'',undefined,false,'1');
  await shown.submit('Vanilla price');
  assert.match(shown.last().children[0].children[0].textContent,/Staging catalog/);
  // A reply whose source does not match is still rejected when the note is hidden.
  const bad=panel(()=>{const result=choices('en');result.status='answered';result.sources.pop();result.citations.pop();result.citations[0].slug='other';return ok(result);},[],'',undefined,false,'0');
  await bad.submit('Vanilla price');
  assert.doesNotMatch(bad.last().textContent,/Vanilla/);
});

test('contact links open mail, phone and map only for values written in the answer', async () => {
  const contact=()=>{
    const result=choices('en');
    result.status='answered';
    result.answer='Contact\nDrop us a line: help@winkies.co.in\nGive us a ring: 18001202010';
    result.sources.pop();
    result.citations.pop();
    result.sources[0].token=undefined;
    result.contact_links=[
      {type:'email',value:'help@winkies.co.in'},
      {type:'phone',value:'18001202010'},
      {type:'email',value:'evil@example.com'},      // not in the answer
      {type:'phone',value:'javascript:alert(1)'},   // not a number
    ];
    return ok(result);
  };
  const view=panel(contact,[],'',undefined,false,'0');
  await view.submit('contact email');
  assert.ok(view.last().classList.contains('bubble'));
  const links=view.last().children.filter(item=>item.href);
  assert.deepEqual(links.map(item=>item.href),['mailto:help@winkies.co.in','tel:18001202010']);
});

test('after a reload the saved links are rebuilt as links, not left as plain words', async () => {
  const contact=()=>{
    const result=choices('en');
    result.status='answered';
    result.answer='Contact\nDrop us a line: help@winkies.co.in';
    result.sources.pop();
    result.citations.pop();
    result.sources[0].token=undefined;
    result.sources[0].slug='contact';
    Object.assign(result.citations[0],{slug:'contact',fields:['title','body']});
    result.contact_links=[{type:'email',value:'help@winkies.co.in'}];
    return ok(result);
  };
  const site='http://localhost:3001';
  const storage=memory();
  const first=panel(contact,[],site,storage,true,'0');
  await first.submit('contact email');
  const saved=JSON.parse(storage.getItem('catalog.chat.winkies'));
  const bot=saved.at(-1);
  assert.doesNotMatch(bot[1],/Email us/);                       // link words are not saved as text
  assert.ok(bot[3].some(item=>item.href==='mailto:help@winkies.co.in'));
  const bubbleOf=view=>view.nodes['#log'].children.filter(item=>/(^|\s)bubble\s*$/.test(item.className)).at(-1);
  const again=panel(()=>ok({}),[],site,storage,true,'0');
  assert.equal(again.last(),bubbleOf(again));
  assert.ok(again.last().children.some(item=>item.href==='mailto:help@winkies.co.in'));
  assert.ok(again.last().children.some(item=>item.href===site+'/contact'));
  assert.equal(again.last().fullText,bot[1]);
  // A saved link that is not mail, phone, Maps or the website itself is dropped.
  bot[3]=[{href:'javascript:alert(1)',label:'x'},{href:'https://evil.example/x',label:'y'}];
  storage.setItem('catalog.chat.winkies',JSON.stringify(saved));
  const bad=panel(()=>ok({}),[],site,storage,true,'0');
  assert.equal(bad.last(),bubbleOf(bad));
  assert.equal(bubbleOf(bad).children.filter(item=>item.href).length,0);
});

test('a question typed over several lines is sent as one clean line', async () => {
  const ui=panel(()=>ok(choices('en')));
  await ui.submit('price of   choco\nswiss roll');
  assert.equal(ui.requests[0].question,'price of choco swiss roll');
});

test('a rate-limit reply (429) shows a plain wait message with a retry button', async () => {
  const ui=panel(()=>({ok:false,status:429,json:async()=>({})}));
  await ui.submit('Choco Swiss Roll price');
  assert.match(ui.last().textContent,/Too many questions/);
});
