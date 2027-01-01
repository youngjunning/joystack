// Draw the cover once at each size. Nothing animates while the reader inspects the test.
function draw() {
  const canvas = document.querySelector('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const scale = Math.min(2, window.devicePixelRatio);
  canvas.width = width * scale;
  canvas.height = height * scale;
  ctx.scale(scale * width / 1500, scale * height / 800);
  let seed = 41;
  function random() {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  }
  for (let i = 0; i < 1900; i++) {
    ctx.fillStyle = 'rgba(255,220,190,' + random() * .6 + ')';
    const size = random() * 1.8;
    ctx.fillRect(random() * 1500, random() * 780, size, size);
  }
  ctx.globalCompositeOperation = 'lighter';
  for (const right of [false, true]) {
    ctx.save();
    if (right) {
      ctx.translate(1500, 0);
      ctx.scale(-1, 1);
    }
    const glow = ctx.createRadialGradient(130, 400, 10, 130, 400, 410);
    glow.addColorStop(0, '#b52e052e');
    glow.addColorStop(1, '#e2480000');
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, 650, 800);
    for (let i = 0; i < 370; i++) {
      const t = i / 370;
      const offset = (random() - .5) * (i % 6 ? 18 : 150);
      const start = (right ? 95 : 210) + 365 * t + offset;
      const first = right ? 560 - 310 * t : 165 + 420 * t;
      const second = right ? 260 + 330 * t : 680 - 515 * t;
      const end = 650 + 100 * t;
      const bright = i % 23 === 0;
      ctx.lineWidth = bright ? 1.35 : random() * .85 + .15;
      ctx.strokeStyle = bright ? '#ff953a88' : i % 4 ? '#fb4a0a21' : '#ffa45526';
      ctx.beginPath();
      ctx.moveTo(-20, start);
      ctx.bezierCurveTo(230, first + offset, 305, second + offset, 650, end);
      ctx.stroke();
      for (let n = 0; n < 14; n++) {
        const u = random();
        const v = 1 - u;
        const x = -20*v**3 + 690*v*v*u + 915*v*u*u + 650*u**3;
        const y = start*v**3 + 3*(first+offset)*v*v*u + 3*(second+offset)*v*u*u + end*u**3;
        ctx.fillStyle = bright ? '#ffe6a9' : '#ff762d85';
        const size = random() * (bright ? 3 : 1.6);
        ctx.fillRect(x, y + (random() - .5) * 16, size, size);
      }
    }
    ctx.restore();
  }
}
if ('ResizeObserver' in window) {
  new ResizeObserver(draw).observe(document.querySelector('canvas'));
}

async function setup() {
  const {deliveryLinkChanges} = await import('./worktree_delivery_links.mjs');
  const link = {
    provider: 'delivery-system', kind: 'change-request', id: 'CR-42',
    url: 'https://delivery.example.test/CR-42', status: 'approved',
    observed_at: '2026-12-11T08:10:00+00:00',
  };
  const modes = document.querySelector('.modes');
  const buttons = Array.from(modes.children);
  const payload = document.querySelector('#payload');
  const verdict = document.querySelector('#verdict');
  const run = document.querySelector('#execute');
  let index = 0;

  function test() {
    const desired = [[{...link}], [{...link, status:'merged'}], []][index];
    const {updates, removals} = deliveryLinkChanges([link], desired);
    const passed = updates.length === Number(index === 1)
      && removals.length === Number(index === 2)
      && (index !== 1 || (updates[0].id === link.id && updates[0].status === 'merged'))
      && (index !== 2 || (removals[0].id === link.id && removals[0].observed_at === link.observed_at));
    const summary = [
      '链接更新为空，不会提交旧链接。',
      '提交了链接更新，需检查服务端冲突处理。',
      '仅提交删除请求，保留原观察时间。',
    ][index];
    payload.textContent = JSON.stringify({updates, removals}, null, 2);
    verdict.classList.toggle('fail', !passed);
    verdict.textContent = passed ? '✓ PASS   ' + summary : '✕ FAIL   输出与预期不符';
    run.textContent = '↻ 重新运行';
    if (verdict.animate && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      verdict.animate([{opacity:.75}, {opacity:1}], 200);
    }
  }

  buttons.forEach((button, i) => {
    button.onclick = () => {
      index = i;
      buttons.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
      test();
    };
  });
  modes.hidden = run.hidden = false;
  run.onclick = test;
  document.querySelector('.run').addEventListener('click', test);
  test();
}

setup().catch(() => {
  document.querySelector('#verdict').classList.add('fail');
  document.querySelector('#verdict').textContent = '运行失败，请查看原始测试或刷新重试。';
});
