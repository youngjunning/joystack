// Curves and their light pulses share one clock and the same control points.
const canvas = document.querySelector('.sky canvas');
const ctx = canvas.getContext('2d');
const toggle = document.querySelector('.motion');
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const sky = canvas.parentElement;
let paused = reduced.matches;
let visible = false;
let frame = 0;
let last = null;
let time = 0;
let pointerX = 0, pointerY = 0, x = 0, y = 0;

// Keep grain and filament spacing stable across frames and resizes.
let seed = 41;
function random() {
  seed = (seed * 16807) % 2147483647;
  return seed / 2147483647;
}
const stars = Array.from({length: 700}, () => [random()*1500, random()*800, random()*1.7]);
const fibers = Array.from({length: 168}, (_, i) => ({
  across: i / 168 - .5,
  jitter: (random() - .5) * (i % 6 ? 15 : 135),
  speed: .14 + random() * .26,
  phase: random(),
  width: .35 + random() * .75,
}));

// Reuse a soft light around each leading particle.
const halo = document.createElement('canvas');
halo.width = halo.height = 48;
const brush = halo.getContext('2d');
if (brush) {
  const light = brush.createRadialGradient(24, 24, 0, 24, 24, 24);
  light.addColorStop(0, '#fff3c9');
  light.addColorStop(.12, '#ffab50bd');
  light.addColorStop(.4, '#ff540535');
  light.addColorStop(1, '#ff540500');
  brush.fillStyle = light;
  brush.fillRect(0, 0, 48, 48);
}

function cubic(a, b, c, d, u) {
  const v = 1 - u;
  return v*v*v*a + 3*v*v*u*b + 3*v*u*u*c + u*u*u*d;
}

function ribbon(side) {
  const t = time + side * 2.4;
  const tilt = (side ? -1 : 1) * x;
  ctx.save();
  if (side) {
    ctx.translate(1500, 0);
    ctx.scale(-1, 1);
  }
  const a = 290 + 88*Math.sin(t*.86) + 46*y;
  const b = 260 + 185*Math.sin(t*.86 - 1.5) + 95*y + 45*tilt;
  const c = 525 + 155*Math.sin(t*.86 - 3.3) + 70*y;
  const twist = Math.cos(t*.67);
  const glow = ctx.createRadialGradient(100, a, 15, 100, a, 390);
  glow.addColorStop(0, '#f547003d');
  glow.addColorStop(1, '#e2480000');
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, 500, 800);

  for (let i = 0; i < fibers.length; i++) {
    const f = fibers[i];
    const k = f.across;
    const ripple = Math.sin(k*7 + t*1.3);
    const start = a + (270 + 105*twist)*k + f.jitter;
    const first = b + (100 - 520*twist)*k + 68*ripple + f.jitter;
    const second = c + 410*k*twist - 85*ripple + f.jitter;
    const end = 875 + 105*k;
    const bright = i % 15 === 0;
    ctx.lineWidth = bright ? 1.5 : f.width;
    ctx.strokeStyle = bright ? '#ff9945b0' : i % 4 ? '#fa490a38' : '#ffb76448';
    ctx.beginPath();
    ctx.moveTo(-40, start);
    ctx.bezierCurveTo(235, first, 340, second, 690, end);
    ctx.stroke();

    // Wrap offscreen. A pulse's trail follows the curve instead of cutting corners.
    const phase = (f.phase + time*f.speed + side*.31) % 1;
    ctx.fillStyle = bright ? '#fff3bf' : '#ff8f43ae';
    for (let n = 0; n < 5; n++) {
      const u = (phase + n*.2) % 1;
      const px = cubic(-40, 235, 340, 690, u);
      const py = cubic(start, first, second, end, u);
      const size = f.width * (bright ? 2.7 : 1.65);
      ctx.fillRect(px, py, size, size);
    }
    if (!bright) continue;
    ctx.drawImage(halo, cubic(-40,235,340,690,phase) - 24,
                  cubic(start,first,second,end,phase) - 24);
    for (let j = 0; j < 9; j++) {
      const u = phase - j*.009;
      if (u <= 0) break;
      ctx.globalAlpha = (1 - j/9) ** 2;
      ctx.lineWidth = 2.2;
      ctx.strokeStyle = '#ffcb83';
      ctx.beginPath();
      ctx.moveTo(cubic(-40,235,340,690,u), cubic(start,first,second,end,u));
      ctx.lineTo(cubic(-40,235,340,690,u-.01), cubic(start,first,second,end,u-.01));
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  ctx.restore();
}

function paint() {
  ctx.clearRect(0, 0, 1500, 800);
  ctx.fillStyle = '#ffddae78';
  for (const [sx, sy, size] of stars) {
    ctx.fillRect(sx + x*size*12, sy + y*size*12, size, size);
  }
  ribbon(0);
  ribbon(1);
}

function resize() {
  const ratio = Math.min(devicePixelRatio, 1.5, 1920 / canvas.clientWidth);
  canvas.width = Math.round(canvas.clientWidth * ratio);
  canvas.height = Math.round(canvas.clientHeight * ratio);
  ctx.setTransform(canvas.width / 1500, 0, 0, canvas.height / 800, 0, 0);
  ctx.globalCompositeOperation = 'lighter';
  paint();
}

function tick(now) {
  frame = requestAnimationFrame(tick);
  if (last !== null && now - last < 1000 / 60 - 1) return;
  const dt = last === null ? 0 : Math.min((now - last) / 1000, .08);
  last = now;
  time += dt;
  const follow = 1 - Math.exp(-dt * 5);
  x += (pointerX - x)*follow;
  y += (pointerY - y)*follow;
  paint();
}

function sync() {
  cancelAnimationFrame(frame);
  last = null;
  toggle.classList.toggle('paused', paused);
  toggle.title = paused ? '播放主视觉动画' : '暂停主视觉动画';
  toggle.setAttribute('aria-label', toggle.title);
  if (!paused && visible && !document.hidden) frame = requestAnimationFrame(tick);
}

if (ctx) {
  resize();
  new ResizeObserver(resize).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }).observe(canvas);
  document.addEventListener('visibilitychange', sync);
  reduced.addEventListener('change', () => {
    paused = reduced.matches;
    sync();
  });
  toggle.hidden = false;
  toggle.onclick = () => {
    paused = !paused;
    sync();
  };
  sky.onpointermove = event => {
    if (paused || !visible || event.pointerType === 'touch') return;
    const rect = canvas.getBoundingClientRect();
    pointerX = 2*(event.clientX - rect.left)/rect.width - 1;
    pointerY = Math.min(1, 2*(event.clientY - rect.top)/rect.height - 1);
  };
  sky.onpointerleave = () => { pointerX = pointerY = 0; };
  sync();
}
