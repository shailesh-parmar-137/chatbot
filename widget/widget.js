(() => {
  const script = document.currentScript;
  const base = new URL(script.src).origin;
  const project = script.dataset.projectId || 'winkies';
  const frame = document.createElement('iframe');
  frame.title = 'Winkies catalog assistant';
  frame.src = base + '/panel?project=' + encodeURIComponent(project);
  frame.referrerPolicy = 'no-referrer';
  Object.assign(frame.style, {
    position: 'fixed', zIndex: '2147483646', bottom: '12px', right: '12px',
    border: 'none', colorScheme: 'normal', background: 'transparent'
  });
  function resize(open) {
    frame.style.width = open ? 'min(424px, 100vw - 24px)' : '184px';
    frame.style.height = open ? 'min(674px, 100dvh - 24px)' : '88px';
  }
  resize(script.dataset.open === 'true');
  window.addEventListener('message', event => {
    if (event.origin !== base || event.source !== frame.contentWindow) return;
    if (event.data?.type === 'catalog.resize') resize(event.data.open === true);
  });
  if (script.dataset.open === 'true') frame.src += '&open=1';
  document.body.appendChild(frame);
})();
