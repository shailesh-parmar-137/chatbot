// Opt-in Chrome checks. Serve only the standalone example, never the repository.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createServer} = require('node:http');
const {once} = require('node:events');
const {join} = require('node:path');
const {test} = require('node:test');
const puppeteer = require('puppeteer-core');

const service = 'http://127.0.0.1:8010';
const fixture = readFileSync(join(__dirname, '../examples/embed/index.html'));
async function host(t, port) {
  const server = createServer((req, res) => {
    res.writeHead(req.url === '/' ? 200 : 404, {'Content-Type':'text/html; charset=utf-8'});
    res.end(req.url === '/' ? fixture : '');
  });
  server.listen(port, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  return 'http://127.0.0.1:' + server.address().port;
}

async function checkFit(frame) {
  assert.deepEqual(await frame.evaluate(() =>
    [...document.querySelectorAll('body,header,form,#log,.bubble,details,button')]
      .filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 1)
      .map(el => el.id || el.tagName)
  ), []);
}

async function capture(page, file) {
  if (process.env.WIDGET_SCREENSHOTS) {
    await page.screenshot({path:join(process.env.WIDGET_SCREENSHOTS,file+'.png')});
  }
}

test('local catalog widget in Chrome', async t => {
  // The default customer app now owns 3001. Use the other approved
  // loopback origin for isolated HTML tests while the customer site runs.
  const approved = process.argv.includes('--use-example')
    ? 'http://127.0.0.1:5173' : await host(t, 5173);
  const denied = await host(t, 0);
  const browser = await puppeteer.launch({
    executablePath:process.env.CHROME_BIN || '/usr/bin/google-chrome',
    headless:true,
    args:['--disable-background-networking','--disable-component-update','--disable-sync',
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1']
  });
  t.after(() => browser.close());
  const errors = [];
  async function visit(origin, mobile=false) {
    t.diagnostic("Testing "+origin);
    const page = await browser.newPage();
    page.setDefaultTimeout(45000);
    await page.setViewport(mobile ? {width:360,height:700,isMobile:true,hasTouch:true} : {width:1200,height:800});
    await page.setRequestInterception(true);
    const requests = [];
    const handlers = [];
    page.on('pageerror',error=>errors.push(error.message));
    page.on('request',req=>{
      const url = new URL(req.url());
      if (![origin,service].includes(url.origin)) return req.abort();
      if (url.pathname === '/v1/chat') {
        requests.push(req.postData());
        if (handlers.length) return handlers.shift()(req);
      }
      return req.continue();
    });
    const loaded = page.waitForResponse(r=>r.url().startsWith(service+'/panel?'));
    await page.goto(origin);
    const response = await loaded;
    if (origin === denied) {
      assert.equal(response.status(),403);
      assert.deepEqual(await response.json(),{detail:'Catalog unavailable'});
      assert.equal(await page.$eval('iframe',el=>getComputedStyle(el).visibility),'hidden');
      assert.equal(requests.length,0);
      await page.close();
      return;
    }
    assert.equal(response.status(),200);
    await page.waitForSelector('iframe',{visible:true});
    const panel = await page.waitForFrame(f=>f.url().startsWith(service+'/panel?'));
    await panel.waitForSelector('#language');
    return {page,panel,requests,handlers};
  }

  async function price({page,panel}, touch=false) {
    const response = page.waitForResponse(r=>r.url()===service+'/v1/chat');
    await panel.type('input','Novo Vanilla price');
    if (touch) await panel.tap('form button');
    else await page.keyboard.press('Enter');
    const data = await (await response).json();
    assert.equal(data.status,'answered');
    assert.ok(data.citations[0].fields.includes('price'));
    await panel.waitForSelector('.bubble:last-child summary');
    if (touch) await panel.tap('.bubble:last-child summary');
    else {
      await page.keyboard.down('Shift');
      await page.keyboard.press('Tab');
      await page.keyboard.up('Shift');
      await panel.waitForSelector('summary:focus-visible');
      await page.keyboard.press('Enter');
    }
    await panel.waitForSelector('.bubble:last-child details[open]');
    const rendered = await panel.$eval('.bubble:last-child',el=>el.innerText);
    assert.ok(['catalog_fields','model_checked'].includes(data.wording));
    assert.ok(rendered.includes(data.reply));
    assert.ok(rendered.includes(data.answer) && rendered.includes(data.citations[0].slug));
    await checkFit(panel);
    return {answer:data.answer,citations:data.citations};
  }

  const demo = await visit(service);
  await demo.panel.type('input','tum kon ho');
  await demo.page.keyboard.press('Enter');
  await demo.panel.waitForSelector('.mine',{visible:true});
  await demo.panel.waitForSelector('.bubble:last-child:not(.pending)');
  assert.equal(await demo.panel.$eval('.mine',el=>el.innerText),'tum kon ho');
  assert.match(await demo.panel.$eval('.bubble:last-child',el=>el.innerText),/Main Winkies ka AI chatbot hoon/);
  assert.equal(await demo.panel.$('.bubble:last-child summary'),null);
  for (const [question, expected] of [
    ['Tum pagal ho kya?', /Sorry.*Winkies/],
    ['Tell me a joke', /only help with Winkies/],
  ]) {
    await demo.panel.type('input',question);
    await demo.page.keyboard.press('Enter');
    await demo.panel.waitForSelector('input:not(:disabled)');
    assert.equal(await demo.panel.$eval('.bubble:nth-last-child(2)',el=>el.innerText),question);
    assert.match(await demo.panel.$eval('.bubble:last-child',el=>el.innerText),expected);
    assert.equal(await demo.panel.$('.bubble:last-child summary'),null);
    await checkFit(demo.panel);
  }
  const reference = await price(demo);
  await capture(demo.page,'demo');
  const listing = demo.page.waitForResponse(r=>r.url()===service+'/v1/chat');
  await demo.panel.type('input','Show Strawberry Swiss rolls');
  await demo.page.keyboard.press('Enter');
  const single = await (await listing).json();
  assert.equal(single.sources.length,1);
  assert.match(single.sources[0].label,/Strawberry Swiss Roll/);
  await demo.panel.waitForSelector('.bubble:last-child summary');
  const bubble = await demo.panel.$eval('.bubble:last-child',el=>el.innerText);
  assert.ok(bubble.includes(single.sources[0].label));
  assert.equal(await demo.panel.$('.bubble:last-child .actions'),null);
  await demo.page.close();

  const embedded = await visit(approved);
  const {page,panel,requests,handlers} = embedded;
  assert.equal(await page.evaluate(()=>document.activeElement.tagName),'BODY');
  await page.keyboard.press('Tab');
  assert.equal(await page.evaluate(()=>document.activeElement.tagName),'BUTTON');
  const hostStyle = () => page.$eval('main button',el=>getComputedStyle(el).backgroundColor);
  assert.equal(await hostStyle(),'rgb(24, 86, 72)');
  await page.keyboard.press('Tab');
  await panel.waitForSelector('#launch:focus-visible');
  await page.keyboard.press('Enter');
  await panel.waitForSelector('input:focus-visible');
  assert.deepEqual(await price(embedded),reference);
  assert.equal(await hostStyle(),'rgb(24, 86, 72)');
  assert.equal(await panel.$eval('header strong',el=>el.textContent),'Winkies');
  await capture(page,'embed');
  await page.keyboard.press('Escape');
  await panel.waitForSelector('#launch:focus-visible');

  // Hold the first request, attempt duplicate submission, then fail it once.
  await page.keyboard.press('Enter');
  let fail;
  const held = new Promise(resolve=>{fail=resolve;});
  handlers.push(async req=>{await held;await req.respond({status:503,body:'{}'});});
  await panel.type('input','Novo Vanilla price');
  await page.keyboard.press('Enter');
  await panel.waitForSelector('.pending',{visible:true});
  await panel.$eval('form',form=>form.requestSubmit());
  assert.equal(requests.length,2);
  fail();
  await panel.waitForSelector('.actions button:focus-visible');
  await page.keyboard.press('Enter');
  await panel.waitForSelector('.bubble:last-child summary');
  assert.equal(requests.length,3);
  assert.equal(requests[1],requests[2]);
  await panel.type('input','Mango cheesecake price');
  await page.keyboard.press('Enter');
  await panel.waitForSelector('input:not(:disabled)');
  assert.equal(await panel.$('.bubble:last-child button'),null);
  assert.match(await panel.$eval('.bubble:last-child',el=>el.innerText),/couldn't verify/);
  assert.equal(await panel.$eval('.bubble:nth-last-child(2)',el=>el.innerText),'Mango cheesecake price');
  const marker = 'privacy-test@example.invalid';
  const refused = page.waitForResponse(r=>r.url()===service+'/v1/chat');
  await panel.type('input','Vanilla price ' + marker);
  await page.keyboard.press('Enter');
  const denial = await (await refused).json();
  assert.equal(denial.status,'unavailable');
  assert.deepEqual(denial.citations,[]);
  assert.ok(!JSON.stringify(denial).includes(marker));
  await panel.waitForSelector('input:not(:disabled)');
  assert.ok(!(await panel.$eval('#log',el=>el.textContent)).includes(marker));
  // Render a literal markup sample, including inside the source panel.
  const literal = '<b>Vanilla</b>';
  const sample = {
    status:'answered',language:'en',answer:literal,snapshot_id:'fixture',synced_at:'2026-12-20T00:00:00Z',
    sources:[{slug:'vanilla',name:literal}],
    citations:[{project_id:'winkies',name:literal,slug:'vanilla',source:'Example',
      snapshot_id:'fixture',synced_at:'2026-12-20T00:00:00Z'}]
  };
  handlers.push(req=>req.respond({contentType:'application/json',body:JSON.stringify(sample)}));
  await panel.type('input','Vanilla');
  await page.keyboard.press('Enter');
  await panel.waitForSelector('.bubble:last-child summary');
  assert.equal(await panel.$('#log b'),null);
  assert.ok(await panel.$eval('.bubble:last-child',el=>el.textContent.includes('<b>Vanilla</b>')));
  await page.close();

  const mobile = await visit(approved,true);
  await mobile.panel.tap('#launch');
  await mobile.panel.waitForSelector('#panel',{visible:true});
  assert.deepEqual(await price(mobile,true),reference);
  await mobile.panel.type('input','Novo ki price?');
  await mobile.panel.tap('form button');
  await mobile.panel.waitForSelector('.actions .cancel');
  await checkFit(mobile.panel);
  assert.deepEqual(await mobile.panel.evaluate(()=>[innerWidth,innerHeight]),[360,700]);
  await capture(mobile.page,'mobile');
  const button = '.actions button:nth-child(2)';
  const selected = await mobile.panel.$eval(button,el=>el.textContent);
  await mobile.panel.tap(button);
  await mobile.panel.waitForSelector('.bubble:last-child summary');
  const reply = await mobile.panel.$eval('.bubble:last-child',el=>el.innerText);
  assert.ok(reply.includes(selected));
  assert.match(reply,/Shuruaati price/);
  await checkFit(mobile.panel);
  await mobile.panel.tap('#close');
  await mobile.panel.waitForSelector('#launch',{visible:true});
  await mobile.page.close();

  await visit(denied);
  assert.deepEqual(errors,[]);
});
