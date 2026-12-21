// Minimal DOM doubles exercise script logic and local integration boundaries.
import test from 'node:test';
import assert from 'node:assert/strict';
import {runInNewContext} from 'node:vm';
import {readFileSync} from 'node:fs';

function script(file, globals) {
  const code = readFileSync(new URL('../widget/' + file, import.meta.url), 'utf8');
  runInNewContext(code, {URL, URLSearchParams, AbortSignal, ...globals});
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

test('panel submits, renders plain text, handles choices and recovers after failure', async () => {
  const element = () => ({
    children:[], hidden:false, replaceChildren(){this.children=[];}, classList:{remove(){}},focus(){},setAttribute(){},
    appendChild(node){this.children.push(node);},append(...nodes){this.children.push(...nodes);},
    querySelectorAll(){return [];}
  });
  const nodes = Object.fromEntries(['input','form','#panel','#launch','#close','#suggestions','#log'].map(key=>[key,element()]));
  nodes.form.querySelector=()=>element();
  let calls=0;
  script('panel.js',{
    document:{body:{dataset:{revision:"7"}},querySelector:key=>nodes[key],createElement:element,addEventListener(){}},
    location:{search:'?project=winkies'}, parent:{postMessage(){}},
    fetch:async (url,opt)=>{
      assert.equal(url,'/v1/chat');
      assert.equal(JSON.parse(opt.body).project_id,'winkies');
      assert.equal(JSON.parse(opt.body).revision,7);
      calls++;
      if(calls===4) return {ok:false,status:409};
      if(calls===5) assert.equal(JSON.parse(opt.body).choice,undefined);
      if(calls===7) return {ok:false,status:404};
      if(calls===1) return {ok:false,status:503};
      const result={snapshot_id:'snapshot-1',synced_at:'2026-12-20T00:00:00Z',status:'clarify',answer:'Which product?',
        sources:[{name:'Vanilla',label:'Vanilla · 50 g',slug:'a'},{name:'Vanilla',label:'Vanilla · 100 g',slug:'b'}]};
      if (calls===3) {
        assert.equal(JSON.parse(opt.body).question,'Novo price');
        assert.deepEqual(JSON.parse(opt.body).choice,{slug:'a',snapshot_id:'snapshot-1'});
        Object.assign(result,{status:'answered',answer:'<b>₹50</b>',sources:result.sources.slice(0,1)});
      }
      result.citations=result.sources.map(({name,slug})=>({
        name,slug,source:'Winkies · Staging catalog',project_id:'winkies',
        snapshot_id:result.snapshot_id,synced_at:result.synced_at
      }));
      if (calls===6) result.citations[0].snapshot_id='old';
      return {ok:true,json:async()=>result};
    }
  });
  nodes['#launch'].onclick();
  assert.equal(nodes['#panel'].hidden,false);
  nodes.input.value='Novo price';
  const last=()=>nodes['#log'].children.at(-1);
  nodes.form.onsubmit({preventDefault(){}});
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(last().textContent,/Could not/);
  await last().children[0].onclick();
  assert.equal(last().textContent,'Which product?');
  assert.equal(last().children[0].children[0].textContent,'Vanilla · 50 g');
  const buttons=last().children[0].children;
  await buttons[0].onclick();
  assert.equal(nodes['#log'].children.at(-2).textContent,'Vanilla · 50 g');
  assert.equal(last().textContent,'<b>₹50</b>');
  const note=last().children[0];
  assert.match(note.children[0].textContent,/Winkies · Staging catalog · 20 Dec 2026/);
  assert.equal(note.children[1].textContent,'Vanilla\na');
  assert.equal(nodes.input.disabled,false);
  await buttons[1].onclick();
  assert.match(last().textContent,/catalog changed/);
  await last().children[0].onclick();
  assert.equal(last().textContent,'Which product?');
  nodes.input.value='Another price';
  nodes.form.onsubmit({preventDefault(){}});
  await new Promise(resolve=>setImmediate(resolve));
  assert.match(last().textContent,/Could not/);
  await last().children[0].onclick();
  assert.equal(nodes.form.hidden,true);
  assert.equal(nodes.input.disabled,true);
  assert.equal(nodes['#log'].children.length,1);
  assert.match(last().textContent,/unavailable/);
  nodes['#close'].onclick();
  assert.equal(nodes['#panel'].hidden,true);
});

test('embed without project ID creates no frame', () => {
  script('widget.js', {document:{
    currentScript:{src:'http://127.0.0.1:8010/widget.js',dataset:{}},
    createElement:()=>assert.fail('Missing project')
  }});
});
