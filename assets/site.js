(() => {
  'use strict';
  const $ = (selector) => document.querySelector(selector);
  const all = (selector) => [...document.querySelectorAll(selector)];
  const saved = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
  const save = (key, value) => { try { localStorage.setItem(key, value); } catch {} };
  let language = saved('seon-language') === 'ko' ? 'ko' : 'en';
  let researchKind = 'All';
  const main = $('#quarto-document-content');
  // Content language is independent of the interface language.
  if (main) main.lang = document.documentElement.lang || 'en';
  all('.js-only').forEach(el => { el.hidden = false; });
  const path = location.pathname.replace(/\/$/, '/index.html');
  all('nav a').forEach(a => {
    const active = a.pathname === path || a.pathname.startsWith('/notes/') && path.startsWith('/notes/');
    if (active) a.setAttribute('aria-current', 'page');
  });
  function updateResearch() {
    const search = $('#research-search');
    if (!search) return;
    const query = search.value.trim().toLocaleLowerCase();
    let count = 0;
    all('[data-publication]').forEach(el => {
      const visible = (researchKind === 'All' || el.dataset.kind === researchKind) && el.dataset.search.toLocaleLowerCase().includes(query);
      el.hidden = !visible;
      count += Number(visible);
    });
    all('.research-year').forEach(section => { section.hidden = !section.querySelector('[data-publication]:not([hidden])'); });
    const status = $('#research-count');
    status.lang = language;
    status.textContent = language === 'en' ? `Showing ${count} of ${status.dataset.total} works` : (count === Number(status.dataset.total) ? `전체 ${count}건` : `전체 ${status.dataset.total}건 중 ${count}건`);
    $('#research-empty').hidden = count !== 0;
  }
  function applyLanguage() {
    document.documentElement.lang = language;
    all('[data-en][data-ko]').forEach(el => { el.textContent = el.dataset[language]; el.lang = language; });
    all('[data-placeholder-en]').forEach(el => { el.lang = language; el.placeholder = language === 'en' ? el.dataset.placeholderEn : el.dataset.placeholderKo; });
    $('#language').textContent = language === 'en' ? 'KO' : 'EN';
    $('#language').setAttribute('aria-label', language === 'en' ? 'Switch interface to Korean' : 'Switch interface to English');
    updateResearch();
  }
  $('#language')?.addEventListener('click', () => { language = language === 'en' ? 'ko' : 'en'; save('seon-language', language); applyLanguage(); });
  $('#theme-toggle')?.addEventListener('click', () => {
    const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = theme; save('seon-theme', theme);
    $('#theme-toggle').setAttribute('aria-pressed', String(theme === 'dark'));
  });
  $('#theme-toggle')?.setAttribute('aria-pressed', String(document.documentElement.dataset.theme === 'dark'));
  $('#research-search')?.addEventListener('input', updateResearch);
  all('[data-research-kind]').forEach(button => button.addEventListener('click', () => {
    researchKind = button.dataset.researchKind;
    all('[data-research-kind]').forEach(el => el.setAttribute('aria-pressed', String(el === button)));
    updateResearch();
  }));
  all('[data-note-language]').forEach(button => button.addEventListener('click', () => {
    all('[data-note-language]').forEach(el => el.setAttribute('aria-pressed', String(el === button)));
    all('.note-entry').forEach(el => { el.hidden = button.dataset.noteLanguage !== 'All' && el.dataset.noteLang !== button.dataset.noteLanguage; });
    $('#notes-empty').hidden = Boolean($('.note-entry:not([hidden])'));
  }));
  // Read just the lower-right signature region; no image data leaves this page.
  function contrastMark(img) {
    if (!img.complete || !img.naturalWidth) return;
    const mark = img.parentElement.querySelector('.photo-mark');
    if (!mark) return;
    try {
      const bounds = img.getBoundingClientRect();
      const box = mark.getBoundingClientRect();
      if (!bounds.width || !bounds.height) return;
      const canvas = document.createElement('canvas'); canvas.width = 24; canvas.height = 12;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      const scaleX = img.naturalWidth / bounds.width, scaleY = img.naturalHeight / bounds.height;
      ctx.drawImage(img, Math.max(0, (box.left - bounds.left) * scaleX), Math.max(0, (box.top - bounds.top) * scaleY), box.width * scaleX, box.height * scaleY, 0, 0, 24, 12);
      const data = ctx.getImageData(0, 0, 24, 12).data;
      let luminance = 0;
      for (let i = 0; i < data.length; i += 4) luminance += .2126 * data[i] + .7152 * data[i+1] + .0722 * data[i+2];
      mark.classList.toggle('on-light', luminance / (data.length / 4) > 145);
    } catch { /* Explicit per-photo contrast remains the safe fallback. */ }
  }
  all('.photo-frame>img').forEach(img => {
    img.addEventListener('load', () => contrastMark(img));
    if (img.complete) contrastMark(img);
  });
  let resizeFrame;
  window.addEventListener('resize', () => { cancelAnimationFrame(resizeFrame); resizeFrame = requestAnimationFrame(() => all('.photo-frame>img').forEach(contrastMark)); });
  const dialog = $('#photo-dialog');
  const links = all('a[data-photo]');
  let photoIndex = 0, returnFocus;
  function showPhoto(index) {
    photoIndex = (index + links.length) % links.length;
    const link = links[photoIndex], img = $('#dialog-image');
    const thumb = link.querySelector('img');
    img.alt = thumb.alt;
    img.width = thumb.naturalWidth || Number(thumb.width);
    img.height = thumb.naturalHeight || Number(thumb.height);
    img.src = link.href;
    $('#photo-position').textContent = `${photoIndex + 1} / ${links.length}`;
    all('.dialog-navigation button').forEach(button => { button.hidden = links.length < 2; });
    if (!dialog.open) dialog.showModal();
    requestAnimationFrame(() => contrastMark(img));
  }
  links.forEach((link, i) => link.addEventListener('click', event => {
    if (!dialog.showModal || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault(); returnFocus = link; showPhoto(i);
  }));
  $('#close-photo')?.addEventListener('click', () => dialog.close());
  dialog?.addEventListener('click', e => { if (e.target === dialog) dialog.close(); });
  dialog?.addEventListener('close', () => returnFocus?.focus());
  dialog?.addEventListener('keydown', e => {
    if (e.key === 'ArrowRight') { e.preventDefault(); showPhoto(photoIndex + 1); }
    if (e.key === 'ArrowLeft') { e.preventDefault(); showPhoto(photoIndex - 1); }
  });
  $('#previous-photo')?.addEventListener('click', () => showPhoto(photoIndex - 1));
  $('#next-photo')?.addEventListener('click', () => showPhoto(photoIndex + 1));
  $('#load-player')?.addEventListener('click', () => {
    const iframe = document.createElement('iframe');
    iframe.title = 'Spotify artist player: Jin & J';
    iframe.src = 'https://open.spotify.com/embed/artist/01ThAJgM52ZkQaMF4Fe12Q?theme=0';
    iframe.width = '100%'; iframe.height = '352'; iframe.allow = 'autoplay; clipboard-write; encrypted-media; fullscreen; picture-in-picture';
    iframe.loading = 'lazy'; iframe.allowFullscreen = true;
    $('#embed-area').replaceChildren(iframe);
    iframe.addEventListener('load', () => iframe.focus());
  });
  applyLanguage();
})();
