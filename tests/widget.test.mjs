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
  const frame = {style:{}, contentWindow:{}};
  let receive;
  const origin = 'http://127.0.0.1:8010';
  script('widget.js', {
    window:{addEventListener:(_,cb)=>{receive=cb;}},
    document:{
      currentScript:{src:origin+'/widget.js', dataset:{projectId:'winkies'}},
      createElement:()=>frame, body:{appendChild:item=>assert.equal(item,frame)}
    }
  });
  assert.equal(frame.src,origin+'/panel?project=winkies');
  const event = {origin,source:frame.contentWindow,data:{type:'catalog.resize',open:true}};
  receive({...event,origin:'http://localhost:3001'});
  receive({...event,source:{}});
  assert.equal(frame.style.width,'184px');
  receive(event);
  assert.match(frame.style.width,/100vw/);
  receive({...event,data:{type:'catalog.resize',open:false}});
  assert.equal(frame.style.width,'184px');
});

test('embed without project ID creates no frame', () => {
  script('widget.js', {document:{
    currentScript:{src:'http://127.0.0.1:8010/widget.js',dataset:{}},
    createElement:()=>assert.fail('Missing project')
  }});
});

function panel(respond) {
  function element() {
    return {
      children:[], hidden:false, classList:{remove(){}},focus(){},setAttribute(){},
      replaceChildren(...nodes){this.children=[];this.append(...nodes);},
      appendChild(node){this.children.push(node);node.parent=this;},
      append(...nodes){for(const node of nodes)this.appendChild(node);},
      remove(){this.parent.children=this.parent.children.filter(n=>n!==this);},
      querySelectorAll(){return [];}
    };
  }
  const keys=['input','form','footer','#panel','#launch','#close','#suggestions','#log','#language','#greeting'];
  const nodes=Object.fromEntries(keys.map(key=>[key,element()]));
  nodes.form.querySelector=()=>element();
  const language=nodes['#language'];
  language.options=['auto','en','hi','hinglish'].map(value=>({value}));
  language.value='auto';
  const requests=[];
  script('panel.js',{
    document:{body:{dataset:{revision:'7',hinglish:'ka ki daam'}},documentElement:{},
      querySelector:key=>nodes[key],createElement:element,addEventListener(){}},
    location:{search:'?project=winkies'},parent:{postMessage(){}},
    fetch:async (url,opt)=>{
      assert.equal(url,'/v1/chat');
      const body=JSON.parse(opt.body);
      requests.push({...body,signal:opt.signal});
      return respond(body,requests.length);
    }
  });
  const open=()=>nodes['#launch'].onclick();
  open();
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
      ui.nodes.input.value='Draft';
      ui.close();ui.open();
      assert.equal(ui.nodes.input.value,'');
      assert.deepEqual(ui.nodes['#log'].children,[ui.nodes['#greeting'],ui.nodes['#suggestions']]);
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
