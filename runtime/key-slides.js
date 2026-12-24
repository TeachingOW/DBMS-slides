/* Highlights the key slides listed in content/key-slides.json. Every slide stays in the deck. */
(async () => {
  const page = window.DBMS_PAGE; if (!page?.deck) return;
  const response = await fetch(new URL('content/key-slides.json', page.rootUrl), {cache: 'no-cache'}); if (!response.ok) return;
  const entry = (await response.json()).decks?.[page.deck]; if (!entry?.slides?.length) return;
  const keys = entry.slides.map(s => s.number), titles = new Map(entry.slides.map(s => [s.number, s.title]));
  const library = Boolean(document.querySelector('[data-status]'));
  const current = () => {
    const text = (document.querySelector('[data-status]') || document.querySelector('#eyebrow'))?.textContent || '';
    return Number(text.match(/Slide (\d+)/)?.[1]) || 1;
  };
  const goTo = n => { if (library) location.hash = String(n); else { const u = new URL(location.href); u.searchParams.set('slide', n); location.assign(u); } };
  const bar = document.createElement('div'); bar.className = 'key-slide-bar';
  const badge = document.createElement('span'); badge.className = 'key-slide-badge'; badge.textContent = '★ Key slide';
  const next = document.createElement('button'); next.type = 'button'; next.textContent = 'Next key slide';
  const list = document.createElement('select'); list.setAttribute('aria-label', 'Jump to a key slide');
  list.append(new Option(`${keys.length} key slides`, ''), ...entry.slides.map(s => new Option(`${s.number}. ${s.title}`, s.number)));
  bar.append(badge, next, list);
  const anchor = document.querySelector('.slide-controls') || document.querySelector('#count')?.parentElement || document.querySelector('main') || document.body;
  anchor.after ? anchor.after(bar) : document.body.prepend(bar);
  const update = () => {
    const n = current(), on = keys.includes(n);
    document.body.classList.toggle('key-slide-on', on);
    badge.title = on ? titles.get(n) : '';
    const following = keys.find(k => k > n); next.disabled = !following;
  };
  next.addEventListener('click', () => { const f = keys.find(k => k > current()); if (f) goTo(f); });
  list.addEventListener('change', () => { if (list.value) goTo(Number(list.value)); list.value = ''; });
  new MutationObserver(update).observe(document.body, {subtree: true, childList: true, characterData: true});
  update();
})().catch(error => console.warn('Key slides unavailable:', error));
