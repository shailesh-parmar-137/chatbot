# Installation recipes aur support status

[Spec](spec.md) · [Tasks](tasks.md) · [Verification evidence](../002-chatbot-platform/verification.md)

22 December 2026 · Local pilot. Sirf loopback hosts (`http://localhost` ya `http://127.0.0.1`) approved hain. Koi hosted, staging-server ya live site abhi supported nahi hai.

## Support status

| Platform | Status | Evidence |
|---|---|---|
| Plain HTML | **Tested** | [examples/embed/index.html](../../examples/embed/index.html) Chrome mein desktop aur 360 px par chala ([widget.browser.cjs](../../tests/widget.browser.cjs)). |
| Next.js (Winkies customer site) | **Tested, sirf local dev** | `?chat=open` par launcher, chat, citation, desktop aur 360 px. Purana widget (commit `17d421a`) bhi current service ke saath chala (neeche rollback dekho). |
| WordPress | **Not tested. Support claim nahi.** | Is machine par WordPress fixture nahi hai. Neeche sirf draft recipe hai. |
| Laravel Blade | **Not tested. Support claim nahi.** | Laravel fixture nahi hai. Neeche sirf draft recipe hai. |

## Sab platforms ke liye rules

- Page par sirf ek script tag aata hai: public project ID. API key, secret, token ya private endpoint HTML mein nahi hota. `widget/` files mein koi secret nahi hai (grep se check kiya).
- Provider, model, host aur tenant client se nahi aate. Server profile se aate hain. Client sirf `project_id` aur profile `revision` bhejta hai.
- Page ka origin profile ki `origins` list mein hona chahiye (`projects/winkies.toml`, phir `python -m app.manage_project apply`). Origin sirf `http://localhost:<port>` ya `http://127.0.0.1:<port>` ho sakta hai. Profile validator `https` ya domain origin reject karta hai.
- Jo page approved nahi hai, wahan iframe hidden rehta hai aur server 403 deta hai.
- Duplicate script tag se doosra iframe nahi banta.
- Chatbot service `127.0.0.1:8010` par chalni chahiye.

## Plain HTML

```html
<script defer src="http://127.0.0.1:8010/widget.js" data-project-id="winkies"></script>
```

Page ko approved origin (jaise `http://127.0.0.1:5173`) par serve karo.

## Next.js (Winkies customer site)

Component `components/CatalogChat/index.js` on-demand iframe banata hai. Ye sirf `localhost` ya `127.0.0.1` ke port `3001` aur `5173` par chalta hai. `NEXT_PUBLIC_APP_ENV` production ho to kuch nahi hota. Local CSP ke liye `next.config.mjs` mein `script-src` aur `frame-src` mein `http://127.0.0.1:8010` chahiye, aur `LOCAL_CHAT_PREVIEW=1` ke saath `npm run dev`. Customer site ka code is repo se nahi badla jata.

## WordPress (draft, tested nahi)

Theme ke `functions.php` mein ek baar enqueue karo:

```php
add_action('wp_footer', function () {
    echo '<script defer src="http://127.0.0.1:8010/widget.js" data-project-id="winkies"></script>';
});
```

Rukawat: WordPress site ko `http://localhost:<port>` par chalana hoga aur us port ko approved origins mein jodna hoga.

## Laravel Blade (draft, tested nahi)

Shared layout (`resources/views/layouts/app.blade.php`) mein `</body>` se pehle ek baar:

```blade
<script defer src="http://127.0.0.1:8010/widget.js" data-project-id="winkies"></script>
```

Rukawat: wahi origin rule. Hosted Laravel site ke liye pehle hosted origin policy chahiye.

## Widget rollback (data se alag)

Widget sirf `widget/` ki static files hain. Database aur snapshot se alag hain. 22 Dec ko do commit purane widget (`git archive 17d421a widget`) ko current service aur current data ke saath chalaya. Asli Next.js site par `Novo Vanilla price` poochha:

| Widget | Desktop | 360 px |
|---|---|---|
| Purana (`17d421a`) | answered, ₹150, overflow 0, page errors 0 | wahi |
| Current | answered, ₹150, overflow 0, page errors 0 | wahi |

Rollback ke liye `widget/` ko pichle commit se restore karo aur service restart karo. Database ko kuch nahi karna padta.

## Version compatibility

- Naye optional response fields (`reply`, `wording`, `context`, naye unknown fields) ko current widget ignore karta hai, aur purane service ke bina un fields ke bhi kaam karta hai (`tests/widget.test.mjs`, "032" tests).
- Profile revision badalne par purana widget 404 leta hai aur "Page reload karo" dikhata hai.
- Stale choice par 409 aata hai, widget naya question offer karta hai aur purana context hata deta hai.
- Service band ho (503) to widget retry offer karta hai, purana jawab nahi dikhata, aur wapas aane par theek ho jata hai.
