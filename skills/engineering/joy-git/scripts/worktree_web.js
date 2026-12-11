import {deliveryLinkChanges} from '/delivery-links.mjs';

let sessionToken = '';
let currentRepo = '';
let currentRows = [];
let editingDeliveryLinks = [];
const $ = id => document.getElementById(id);
const stateNames = {active:'进行中',review:'待评审',merge:'待合回',verify:'待验证',paused:'暂缓',done:'已结束',unknown:'用途未知'};
const deliveryKindNames = {'change-request':'变更单','merge-request':'合并请求'};

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value != null) node.textContent = String(value);
  return node;
}

async function request(path, options = {}) {
  const response = await fetch(path, {headers: {'X-JoyStack-Token': sessionToken, ...options.headers}, ...options});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function metric(number, label) {
  const node = element('div','metric');
  node.append(element('b','',number), element('span','',label));
  return node;
}

function deliveryLinks(links) {
  const list = element('div','delivery-links');
  for (const link of links || []) {
    const row = element('div','delivery-link');
    const label = `${deliveryKindNames[link.kind] || link.kind} · ${link.provider} · ${link.id}`;
    if (link.url) {
      const anchor = element('a','',label);
      anchor.href = link.url; anchor.target = '_blank'; anchor.rel = 'noopener noreferrer';
      row.append(anchor);
    } else row.append(element('span','',label));
    row.append(element('span','link-status',link.status),
      element('span','observed',`观测于 ${link.observed_at}`));
    list.append(row);
  }
  return list;
}

function render(data) {
  currentRows = data.worktrees || [];
  $('summary').replaceChildren(metric(data.repositories.length,'仓库'),metric(currentRows.filter(r => !r.primary && !r.bare).length,'关联工作树'),metric(currentRows.filter(r => !r.primary && !r.bare && !r.record).length,'用途未知'),metric(currentRows.reduce((n,r) => n + (r.record?.delivery_links?.length || 0),0),'交付关联'));
  const content = $('content'); content.replaceChildren();
  const grouped = new Map(data.repositories.map(repo => [repo.id, {repo, rows:[]} ]));
  for (const row of currentRows) grouped.get(row.repository_id)?.rows.push(row);
  for (const {repo, rows} of grouped.values()) {
    const section = element('section','repo');
    const head = element('div','repo-head');
    head.append(element('h2','',repo.name),element('span','',repo.common_dir));
    section.append(head);
    const list = element('div','rows');
    for (const row of rows.sort((a,b) => Number(Boolean(a.primary)) - Number(Boolean(b.primary)) || a.path.localeCompare(b.path))) {
      const card = element('article','row');
      const details = element('div');
      const top = element('div','row-top');
      top.append(element('h3','',row.task || (row.primary ? '主目录' : '用途未知')),
        element('span',`badge ${row.state === 'unknown' ? 'unknown' : row.state}`,stateNames[row.state] || row.state));
      if (row.primary) top.append(element('span','badge','主目录'));
      if (row.cleanup === 'blocked' && !row.primary) top.append(element('span','badge blocked','暂不可清理'));
      details.append(top,element('p','path',row.path),element('p','meta',`分支 ${row.branch || 'detached'} · HEAD ${(row.head || '未知').slice(0,12)}${row.dirty ? ' · 有未提交改动' : ''}${row.ignored_files ? ' · 有忽略文件' : ''}`));
      if (row.reason) details.append(element('p','meta',`用途原因：${row.reason}`));
      if (row.record?.keep_reason) details.append(element('p','meta',`保留原因：${row.record.keep_reason}`));
      if (row.record?.delivery_links?.length) details.append(deliveryLinks(row.record.delivery_links));
      if (row.cleanup_blockers?.length && !row.primary) details.append(element('p','meta',`清理阻塞：${row.cleanup_blockers.join('、')}`));
      card.append(details);
      if (!row.primary && !row.bare && row.head && !row.inspection_error) {
        const button = element('button','',row.record ? '维护台账' : '登记用途');
        button.type = 'button'; button.addEventListener('click',() => edit(row)); card.append(button);
      }
      list.append(card);
    }
    if (!rows.length) list.append(element('p','meta','没有发现工作树。'));
    section.append(list); content.append(section);
  }
  if (!grouped.size) content.append(element('div','notice','尚无已知仓库。输入仓库路径扫描，或先用 JoyStack CLI 登记工作树。'));
  const issues = [...(data.repository_errors || []).map(e => `${e.requested_path || e.common_dir}: ${e.error}`),
    ...(data.unresolved_managed_paths || []).map(p => `未识别目录：${p}`)];
  $('uncertain').hidden = !issues.length;
  $('uncertain-content').replaceChildren(...issues.map(message => element('p','notice',message)));
}

async function refresh() {
  $('message').textContent = '正在读取 Git 与台账…';
  try {
    const query = currentRepo ? `?repo=${encodeURIComponent(currentRepo)}` : '';
    const data = await request(`/api/inventory${query}`);
    render(data);
    $('message').textContent = data.repository_errors?.length ? '部分仓库读取失败，详见页面下方。' : '';
  } catch(error) { $('message').textContent = error.message; }
}

function edit(row) {
  const record = row.record || {};
  editingDeliveryLinks = record.delivery_links || [];
  const form = $('record-form'); form.reset();
  form.dataset.mode = row.record ? 'update' : 'register';
  $('dialog-title').textContent = row.record ? '维护任务台账' : '登记工作树用途';
  $('edit-path').textContent = row.path;
  for (const key of ['path','expected-head','task','reason','session','target','cleanup-when','keep-reason','state']) {
    const field = form.elements.namedItem(key);
    field.value = key === 'path' ? row.path : key === 'expected-head' ? row.head : (record[key.replaceAll('-','_')] || (key === 'state' ? 'active' : ''));
  }
  if (!row.record) form.elements.namedItem('session').value = 'manual:worktree-ledger';
  form.elements.namedItem('delivery-links').value = editingDeliveryLinks.map(link => JSON.stringify(link)).join('\n');
  $('editor').showModal();
}

$('record-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = Object.fromEntries(new FormData(form));
  try {
    const lines = payload['delivery-links'].split('\n').map(line => line.trim()).filter(Boolean);
    payload['delivery-links'] = lines.map(line => JSON.parse(line));
  } catch(error) {
    $('message').textContent = `交付关联必须每行填写一个有效 JSON：${error.message}`;
    return;
  }
  const desiredLinks = payload['delivery-links'];
  const changes = deliveryLinkChanges(editingDeliveryLinks, desiredLinks);
  payload['delivery-links'] = changes.updates;
  payload['remove-delivery-links'] = changes.removals;
  if (form.dataset.mode === 'register') delete payload['keep-reason'];
  $('save').disabled = true;
  try {
    await request(`/api/${form.dataset.mode}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    $('editor').close(); await refresh();
  } catch(error) { $('message').textContent = error.message; $('editor').close(); }
  finally { $('save').disabled = false; }
});
$('cancel').addEventListener('click',() => $('editor').close());
$('refresh').addEventListener('click',refresh);
$('scan').addEventListener('click',() => {currentRepo = $('repo').value.trim(); refresh();});
$('all').addEventListener('click',() => {currentRepo = ''; $('repo').value = ''; refresh();});
fetch('/api/session').then(response => response.json()).then(data => {sessionToken = data.token; refresh();}).catch(error => {$('message').textContent = error.message;});
