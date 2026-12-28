/* O capacete salvou — player + micro-interações */
(() => {
  const v = document.getElementById('video');
  const phone = document.getElementById('phone');
  const bigplay = document.getElementById('bigplay');
  const ppBtn = document.getElementById('playpause');
  const ppIcon = document.getElementById('pp-icon');
  const ppLabel = document.getElementById('pp-label');
  const sndBtn = document.getElementById('sound');
  const sndLabel = document.getElementById('sound-label');
  const clock = document.getElementById('clock');
  const seeks = document.getElementById('seeks');
  const verbar = document.getElementById('verbar');
  const take = document.getElementById('take');
  const dl = document.getElementById('dl');
  const stamp = document.getElementById('stamp');

  const VER = {
    v2: { src: '/v2/entrega/final_10s_v2.mp4', poster: '/site/thumbs/v2/t01.jpg',
          take: 'TAKE 02', dl: '/v2/entrega/final_10s_v2.mp4',
          stamp: 'render CPU-only · rasterizador numpy · 553 s' },
    v1: { src: '/entrega/final_10s.mp4', poster: '/site/thumbs/t01.jpg',
          take: 'TAKE 01', dl: '/entrega/final_10s.mp4',
          stamp: 'render CPU-only · 240 quadros · 178 s' }
  };
  let cur = document.body.dataset.ver || 'v2';

  function setVer(name) {
    if (!VER[name] || name === cur) return;
    const wasMuted = v.muted;
    cur = name;
    document.body.dataset.ver = name;
    [...verbar.querySelectorAll('button')].forEach((b) =>
      b.classList.toggle('on', b.dataset.verBtn === name));
    const c = VER[name];
    v.src = c.src;
    v.poster = c.poster;
    take.textContent = c.take;
    dl.href = c.dl;
    stamp.textContent = c.stamp;
    v.load();
    v.muted = wasMuted;
    v.play().catch(() => {});
    paint();
  }

  verbar.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-ver-btn]');
    if (b) setVer(b.dataset.verBtn);
  });

  const ICON_PLAY = 'M6 5h4v14H6zM14 5h4v14h-4z';   // pausa desenhada (2 barras)
  const ICON_PAUSE = 'M8 5v14l11-7z';                 // play desenhado

  const fmt = (s) => {
    const t = Math.max(0, Math.min(9.9, s || 0));
    return `00:${t.toFixed(1).padStart(4, '0')}`;   // 00:03.5
  };

  function paint() {
    const paused = v.paused;
    phone.classList.toggle('playing', !paused);
    ppIcon.setAttribute('d', paused ? ICON_PAUSE : ICON_PLAY);
    ppLabel.textContent = paused ? 'Reproduzir' : 'Pausar';
    clock.textContent = `${fmt(v.currentTime)} / 00:10`;
  }

  function setSound(on) {
    v.muted = !on;
    sndBtn.classList.toggle('on', on);
    sndLabel.textContent = on ? 'Som ligado' : 'Ativar som';
  }

  // autoplay silencioso (política dos navegadores) + som no primeiro toque
  v.addEventListener('loadeddata', () => { v.play().catch(() => {}); paint(); });
  v.addEventListener('play', paint);
  v.addEventListener('pause', paint);
  v.addEventListener('timeupdate', () => { clock.textContent = `${fmt(v.currentTime)} / 00:10`; });
  v.addEventListener('ended', () => { v.currentTime = 0; v.play().catch(() => {}); });

  bigplay.addEventListener('click', () => {
    setSound(true);
    v.currentTime = 0;
    v.play().catch(() => {});
    phone.classList.add('playing');
  });

  ppBtn.addEventListener('click', () => {
    if (v.paused) { setSound(true); v.play().catch(() => {}); }
    else { v.pause(); }
  });

  sndBtn.addEventListener('click', () => {
    const on = v.muted;
    setSound(on);
    if (on && v.paused) v.play().catch(() => {});
  });

  // clicar no vídeo alterna play/pause
  v.addEventListener('click', () => { if (v.paused) v.play().catch(() => {}); else v.pause(); });

  // miniaturas -> seek
  seeks.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-t]');
    if (!b) return;
    v.currentTime = parseFloat(b.dataset.t);
    if (v.paused) v.play().catch(() => {});
    setSound(true);
  });

  // teclado: espaço / setas
  document.addEventListener('keydown', (e) => {
    if (e.code === 'Space') { e.preventDefault(); v.paused ? v.play() : v.pause(); }
    if (e.code === 'ArrowRight') { v.currentTime = Math.min(9.9, v.currentTime + 0.5); }
    if (e.code === 'ArrowLeft') { v.currentTime = Math.max(0, v.currentTime - 0.5); }
    if (e.key.toLowerCase() === 'm') { setSound(v.muted); }
  });

  // loop visual do contador quando o vídeo ainda não começou
  setInterval(() => { if (v.paused) clock.textContent = `${fmt(v.currentTime)} / 00:10`; }, 400);

  paint();
})();
