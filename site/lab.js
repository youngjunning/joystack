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
