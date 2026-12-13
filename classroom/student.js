(() => {
  document.documentElement.classList.add('js');
  const each = (sel) => Array.from(document.querySelectorAll(sel));
  const byId = (id) => document.getElementById(id);
  const announce = (message) => { byId('notice').textContent = message; };
  function chooseOS(name) {
    each('[data-os]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.os === name)));
    each('[data-system]').forEach(panel => { panel.hidden = panel.dataset.system !== name; });
    try { localStorage.setItem('pp-student-os', name); } catch {}
  }
  let os = navigator.userAgent.includes('Windows') ? 'wsl' : 'mac';
  try { const saved = localStorage.getItem('pp-student-os'); if (['mac','wsl'].includes(saved)) os = saved; } catch {}
  chooseOS(os);
  each('[data-os]').forEach(button => button.addEventListener('click', () => chooseOS(button.dataset.os)));

  async function copyButton(button) {
    const target = byId(button.dataset.copy);
    const value = target.textContent.trim();
    let ok = false;
    if (navigator.clipboard && window.isSecureContext) {
      try { await navigator.clipboard.writeText(value); ok = true; } catch {}
    }
    if (!ok) {
      const field = document.createElement('textarea');
      field.style.cssText = 'position:fixed;left:0;top:0;opacity:0';
      field.value = value;
      document.body.append(field);
      field.select();
      try { ok = document.execCommand('copy'); } catch {}
      field.remove();
      button.focus();
    }
    if (!ok) {
      const range = document.createRange();
      range.selectNodeContents(target);
      const selection = getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      announce('Text selected. Use your keyboard to copy it.');
      return;
    }
    const label = button.dataset.label || button.textContent;
    button.dataset.label = label;
    button.textContent = 'Copied ✓';
    announce('Copied to clipboard.');
    setTimeout(() => { button.textContent = label; }, 1350);
  }
  each('[data-copy]').forEach(button => button.addEventListener('click', () => copyButton(button)));

  const player = byId('style-player');
  const finalFilm = byId('example-finland');
  const names = {classic:'Classic', headline:'Headline Cut'};
  const prompt = byId('edit-prompt');
  let pending = null;
  let activeStyle = 'classic';
  function chooseStyle(key) {
    if (key === activeStyle) return;
    const time = pending ? pending.time : (player.ended ? 0 : player.currentTime || 0);
    const resume = pending ? pending.resume : !player.paused && !player.ended;
    if (pending) player.removeEventListener('loadedmetadata', pending.restore);
    activeStyle = key;
    each('[data-style]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.style === key)));
    byId('style-name').textContent = names[key];
    byId('prompt-label').textContent = names[key] + ' · Claude Code';
    prompt.textContent = prompt.dataset[key];
    player.setAttribute('aria-label', names[key] + ' first-post exercise preview');
    player.poster = player.dataset[key + 'Poster'];
    const restore = () => {
      player.currentTime = Math.min(time, Number.isFinite(player.duration) ? Math.max(0,player.duration-.03) : time);
      if (resume) player.play().catch(() => {});
      pending = null;
    };
    pending = {time, resume, restore};
    player.addEventListener('loadedmetadata', restore, {once:true});
    player.src = player.dataset[key];
    player.load();
    announce(names[key] + ' selected. The edit prompt has been updated.');
  }
  each('[data-style]').forEach(button => button.addEventListener('click', () => chooseStyle(button.dataset.style)));
  let chapter = null;
  each('[data-film-time]').forEach(button => button.addEventListener('click', () => {
    if (chapter) finalFilm.removeEventListener('loadedmetadata', chapter);
    const seek = () => { finalFilm.currentTime = Number(button.dataset.filmTime); chapter = null; };
    if (finalFilm.readyState) seek();
    else { chapter = seek; finalFilm.addEventListener('loadedmetadata', seek, {once:true}); }
    finalFilm.play().catch(() => {});
  }));
  player.addEventListener('play', () => finalFilm.pause());
  finalFilm.addEventListener('play', () => player.pause());

  const modal = byId('zoom');
  each('[data-zoom]').forEach(a => a.addEventListener('click', event => {
    if (!modal.showModal) return;
    event.preventDefault();
    modal.querySelector('img').src = a.href;
    modal.querySelector('img').alt = a.dataset.alt;
    modal.querySelector('p').textContent = a.dataset.alt;
    modal.showModal();
  }));
  modal.querySelector('button').addEventListener('click', () => modal.close());
  modal.addEventListener('click', e => { if (e.target === modal) modal.close(); });
})();
