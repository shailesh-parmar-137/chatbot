(() => {
  const script = document.currentScript;
  const project = script?.dataset.projectId;
  if (!project || !/^[a-z0-9][a-z0-9_-]{0,63}$/.test(project)) return;
  const base = new URL(script.src).origin;
  const open = script.dataset.open === 'true';

  function mount() {
    if (document.querySelector('iframe[data-catalog-widget]')) return;
    const frame = document.createElement('iframe');
    frame.dataset.catalogWidget = project;
    frame.title = 'Catalog assistant';
    frame.src = base + '/panel?project=' + encodeURIComponent(project) + (open ? '&open=1' : '');
    frame.referrerPolicy = 'origin';
    // Keep an unavailable or denied panel invisible and out of the tab order.
    Object.assign(frame.style, {
      all: 'initial', position: 'fixed', zIndex: '2147483646', visibility: 'hidden',
      border: 'none', colorScheme: 'normal', background: 'transparent'
    });
    const narrow = window.matchMedia('(max-width: 423px)');
    function resize(expanded) {
      frame.dataset.open = String(expanded);
      const edge = expanded ? 'clamp(0px, 100vw - 424px, 12px)' : '12px';
      frame.style.right = edge;
      frame.style.bottom = edge;
      frame.style.width = expanded ? 'min(424px, 100vw)' : 'min(184px, 100vw - 24px)';
      const height = narrow.matches ? '100dvh' : 'min(674px, 100dvh - ' + edge + ')';
      frame.style.height = expanded ? height : '88px';
    }
    resize(open);
    narrow.addEventListener('change', () => resize(frame.dataset.open === 'true'));
    window.addEventListener('message', event => {
      if (event.origin !== base || event.source !== frame.contentWindow) return;
      if (event.data?.type !== 'catalog.resize' || typeof event.data.open !== 'boolean') return;
      resize(event.data.open);
      frame.style.visibility = 'visible';
    });
    document.body.appendChild(frame);
  }
  if (document.body) mount();
  else document.addEventListener('DOMContentLoaded', mount, {once:true});
})();
