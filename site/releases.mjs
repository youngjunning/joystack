const repo = 'https://github.com/youngjunning/joystack';
const comparison = repo + '/compare/';
const api = 'https://api.github.com/repos/youngjunning/joystack/releases?per_page=30';

export function published(rows) {
  return rows.filter(r => r && !r.draft && !r.prerelease &&
    /^v\d+\.\d+\.\d+$/.test(r.tag_name) && Number.isFinite(Date.parse(r.published_at)))
    .sort((a, b) => Date.parse(b.published_at) - Date.parse(a.published_at));
}

export function notes(body) {
  const changes = [], plans = [];
  let compare;
  for (const line of String(body || '').split(/\r?\n/)) {
    const url = line.trim().replace(/^\*\*Full Changelog\*\*:\s*/, '');
    if (url.startsWith(comparison) && /^v\d+\.\d+\.\d+\.\.\.v\d+\.\d+\.\d+$/.test(url.slice(comparison.length))) {
      compare = url;
    } else if (/^[-*] /.test(line)) {
      const text = line.slice(2).replaceAll('&lt;', '<');
      if (text.startsWith('下一版计划')) plans.push(text);
      else changes.push(text);
    }
  }
  return { changes, plans, compare };
}

export async function load(request = fetch) {
  for (const source of [api, '/releases.json']) {
    try {
      const response = await request(source, {signal: AbortSignal.timeout(6000), credentials: 'omit'});
      if (!response.ok) continue;
      const rows = published(await response.json());
      if (rows.length) return {rows, snapshot: source !== api};
    } catch {
      // A blocked or rate-limited API can still leave a readable build snapshot.
    }
  }
  return {rows: []};
}

function append(parent, type, text) {
  const node = document.createElement(type);
  node.textContent = text;
  parent.append(node);
  return node;
}

async function render() {
  const status = document.querySelector('#release-status');
  if (status) status.textContent = '正在读取发布记录…';
  const { rows, snapshot } = await load();
  if (!status) {
    if (rows.length && !snapshot) document.querySelector('#latest').textContent = rows[0].tag_name + ' 更新日志';
    return;
  }
  status.textContent = !rows.length ? '暂时无法读取，请从下方查看 GitHub 发布记录。'
    : snapshot ? '实时查询失败，以下是站点构建时的快照，最新版本请以 GitHub 为准。' : '';
  for (const row of rows) {
    const article = append(document.querySelector('#releases'), 'article', '');
    const title = append(article, 'h2', '');
    append(title, 'a', row.tag_name + ' ↗').href = repo + '/releases/tag/' + row.tag_name;
    append(title, 'time', row.published_at.slice(0, 10)).dateTime = row.published_at;
    const {changes, plans, compare} = notes(row.body);
    const list = append(article, 'ul', '');
    for (const change of changes) append(list, 'li', change);
    if (!changes.length) append(article, 'p', '详见该版本发布原文。');
    for (const plan of plans) append(article, 'p', plan);
    if (compare) append(article, 'a', '比较代码 →').href = compare;
  }
}

if (typeof document !== 'undefined') render();
