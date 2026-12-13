import {deliveryLinkChanges} from '/delivery-links.mjs';

let sessionToken = '';
let currentRepo = '';
let currentRows = [];
let editingDeliveryLinks = [];
const $ = id => document.getElementById(id);
const stateNames = {active:'进行中',review:'待评审',merge:'待合回',verify:'待验证',paused:'暂缓',done:'已结束',unknown:'用途未知'};
const sourceNames = {'joy-git':'JoyStack 自建','adopted':'来源未知或其他','codex-managed':'Codex 托管'};
const deliveryKindNames = {'change-request':'变更单','merge-request':'合并请求'};
const boardStages = {backlog:'待开始',active:'进行中',review:'待评审',merge:'待合回',verify:'待验证',paused:'暂停/阻塞',done:'已完成'};

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value != null) node.textContent = String(value);
  return node;
}

async function request(path, options = {}) {
  const response = await fetch(path, {...options, headers: {'X-JoyStack-Token': sessionToken, ...options.headers}});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function metric(number, label) {
  const node = element('div','metric');
  node.append(element('b','',number), element('span','',label));
  return node;
}

let evidenceRefreshId = 0;
async function refreshEvidence() {
  const id = ++evidenceRefreshId;
  $('evidence-message').textContent = '正在读取归档索引…';
  try {
    const search = $('evidence-query').value.trim();
    const data = await request(`/api/overview?${new URLSearchParams({search})}`);
    if (id !== evidenceRefreshId) return;
    $('capture-count').textContent = `${data.captures} 条归档`;
    const cards = data.recent_captures.map(capture => {
      const card = element('article', 'row evidence-row');
      const details = element('div');
      const title = element('div', 'row-top');
      title.append(element('h3', '', `${capture.project} · ${capture.task}`),
        element('span', 'badge', capture.outcome));
      details.append(title, element('p', 'meta', `${capture.step} · ${capture.captured_at}`));
      if (capture.what_proves) details.append(element('p', 'evidence-text', capture.what_proves));
      if (capture.known_gaps) details.append(element('p', 'meta', `已知边界：${capture.known_gaps}`));
      card.append(details);
      return card;
    });
    $('evidence-content').replaceChildren(...cards);
    $('evidence-message').textContent = cards.length ? `显示最近 ${cards.length} 条${search ? '匹配结果' : '记录'}` :
      (search ? '没有匹配的归档记录。' : '还没有归档记录。');
  } catch (error) { if (id === evidenceRefreshId) $('evidence-message').textContent = error.message; }
}

let localModelRefreshId = 0;
async function refreshLocalModel() {
  const id = ++localModelRefreshId;
  $('local-model-message').textContent = '正在读取本地模型台账…';
  try {
    const data = await request('/api/local-model');
    if (id !== localModelRefreshId) return;
    $('local-model-count').textContent = `${data.decisions} 条决定`;
    const usage = `${data.prompt_eval_count?.toLocaleString() ?? '未知'} / ${data.eval_count?.toLocaleString() ?? '未知'}`;
    const savings = data.codex_paired_samples ? `${data.codex_measured_net_tokens.toLocaleString()} Token` : '待校准';
    $('local-model-summary').replaceChildren(metric(data.attempts, '生成调用'),
      metric(data.accepted, '已采纳'), metric(usage, 'Ollama 输入 / 输出 Token'),
      metric(savings, `Codex 配对净差 · ${data.codex_paired_samples} 组`));
    const estimates = data.calibrated_estimates || [];
    $('local-model-estimates').replaceChildren(...(estimates.length ? estimates.map(item =>
      element('p', 'meta', `${item.task_kind} · ${item.cohort}：预计每次净差 ${item.net_tokens_per_decision.toLocaleString()} Codex Token（${item.samples} 组同质量配对）`)) :
      [element('p', 'meta', 'Codex 节省预估：待校准（需要至少 3 组同类、同模型、同质量配对样本）。')]));
    const cards = data.recent_decisions.map(row => {
      const card = element('article', 'row evidence-row');
      const head = element('div', 'row-top');
      head.append(element('h3', '', row.model || '模型未记录'),
        element('span', 'badge', row.attempted ? (row.status === 'ok' ? '已调用' : '调用失败') : '未调用'));
      card.append(head, element('p', 'meta', `${row.task_kind} · ${row.observed_at}`),
        element('p', 'meta', `输入 ${row.prompt_eval_count ?? '未知'} · 输出 ${row.eval_count ?? '未知'} Token · 耗时 ${row.total_duration_ms ?? '未知'} ms · 验收 ${row.review}`));
      if (row.baseline_codex_tokens != null && row.routed_codex_tokens != null)
        card.append(element('p', 'meta', `同质量配对 Codex 净差：${row.baseline_codex_tokens - row.routed_codex_tokens} Token`));
      return card;
    });
    $('local-model-content').replaceChildren(...cards);
    $('local-model-message').textContent = cards.length ? `显示最近 ${cards.length} 条决定` : '尚无本地模型委派记录。';
  } catch (error) { if (id === localModelRefreshId) $('local-model-message').textContent = error.message; }
}

function selectView(view) {
  const board = view === 'board';
  const evidence = view === 'evidence';
  const localModel = view === 'local-model';
  $('board-view').hidden = !board;
  $('evidence-view').hidden = !evidence;
  $('local-model-view').hidden = !localModel;
  $('worktree-view').hidden = board || evidence || localModel;
  for (const [id, active] of [['tab-board', board], ['tab-worktrees', !board && !evidence && !localModel], ['tab-local-model', localModel], ['tab-evidence', evidence]]) {
    $(id).classList.toggle('quiet', !active);
    if (active) $(id).setAttribute('aria-current', 'page');
    else $(id).removeAttribute('aria-current');
  }
  if (evidence) refreshEvidence();
  if (localModel) refreshLocalModel();
  if (board) refreshBoard();
  if (view === 'worktrees') refresh();
  history.replaceState(null, '', view === 'board' ? location.pathname : `#${view}`);
}

let boardRefreshId = 0;
let boardRows = [];
function boardFilterOptions(id, values, emptyLabel) {
  const select = $(id);
  const selected = select.value;
  select.replaceChildren(new Option(emptyLabel, ''), ...values.map(value => new Option(value, value)));
  if (values.includes(selected)) select.value = selected;
}

async function moveBoardTask(row, stage) {
  if (row.stage === stage) return;
  try {
    await request('/api/board', {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({mode:'update', id:row.id, expected_updated_at:row.updated_at, stage})});
    await refreshBoard();
  } catch (error) {
    await refreshBoard();
    $('board-message').textContent = `阶段更新失败：${error.message}`;
  }
}

async function refreshBoard() {
  const id = ++boardRefreshId;
  $('board-message').textContent = '正在读取任务阶段…';
  try {
    const search = $('board-query').value.trim();
    const project = $('board-project').value;
    const owner = $('board-owner').value;
    const data = await request(`/api/board?${new URLSearchParams({search, project, owner})}`);
    if (id !== boardRefreshId) return;
    boardRows = data.tasks;
    boardFilterOptions('board-project', data.projects, '全部项目');
    boardFilterOptions('board-owner', data.owners, '全部负责人');
    const columns = Object.entries(boardStages).map(([stage, name]) => {
      const column = element('section', 'board-column');
      column.setAttribute('aria-label', name);
      const head = element('div', 'board-column-head');
      head.append(element('h3', '', name), element('span', 'count', data.counts[stage] || 0));
      const body = element('div', 'board-column-body');
      column.append(head, body);
      column.addEventListener('dragover', event => {
        if (event.dataTransfer.types.includes('text/plain')) event.preventDefault();
      });
      column.addEventListener('drop', event => {
        event.preventDefault();
        const row = boardRows.find(task => task.id === event.dataTransfer.getData('text/plain'));
        if (row) moveBoardTask(row, stage);
      });
      for (const row of data.tasks.filter(task => task.stage === stage)) {
        const card = element('article', 'board-card');
        card.draggable = true;
        card.addEventListener('dragstart', event => {
          event.dataTransfer.setData('text/plain', row.id);
          event.dataTransfer.effectAllowed = 'move';
        });
        card.append(element('h4', '', row.title), element('p', 'meta', row.project));
        if (row.application_key) card.append(element('p', 'meta', `${row.application_kind === 'function' ? '函数应用' : '应用'}：${row.application_key}`));
        if (row.application_key) {
          const changes = row.changes || [];
          const observed = row.changes_observed_at;
          if (!observed) card.append(element('p', 'board-next', '变更状态尚未同步'));
          else {
            const details = element('details', 'board-changes');
            const scope = row.application_kind === 'function' ? '我的进行中' : '未完成';
            const totals = row.application_kind !== 'application' ? ''
              : row.finished_count >= 0 && row.closed_count >= 0
                ? ` · FINISH ${row.finished_count} · CLOSED ${row.closed_count}`
                : ' · 终态待同步';
            details.append(element('summary', '', `${scope}变更 ${changes.length} 项${totals}`));
            details.append(element('p', 'meta', `查询于 ${new Date(observed).toLocaleString()}`));
            for (const change of changes) {
              const line = element('p', 'board-next');
              const label = `${change.status} · ${change.id} · ${change.title}`;
              if (change.url?.startsWith('https://')) {
                const link = element('a', '', label);
                link.href = change.url;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                line.append(link);
              } else line.textContent = label;
              details.append(line);
            }
            card.append(details);
          }
        }
        if (row.owner) card.append(element('p', 'meta', `负责人：${row.owner}`));
        if (row.next_action) card.append(element('p', 'board-next', `下一步：${row.next_action}`));
        const button = element('button', 'quiet', '维护任务');
        button.type = 'button';
        button.addEventListener('click', () => editBoardTask(row));
        card.append(button);
        body.append(card);
      }
      const add = element('button', 'quiet board-column-add', `＋ 在${name}中新建`);
      add.type = 'button';
      add.addEventListener('click', () => editBoardTask(null, stage));
      column.append(add);
      return column;
    });
    $('board-columns').replaceChildren(...columns);
    $('board-message').textContent = `显示 ${data.tasks.length} 项已登记任务；拖动卡片可更新阶段，工作树数量不计入任务。`;
  } catch (error) { if (id === boardRefreshId) $('board-message').textContent = error.message; }
}

function editBoardTask(row = null, stage = 'backlog') {
  const form = $('board-form');
  form.reset();
  form.dataset.mode = row ? 'update' : 'create';
  form.dataset.id = row?.id || '';
  form.dataset.updatedAt = row?.updated_at || '';
  $('board-dialog-title').textContent = row ? '维护任务' : '登记任务';
  $('board-error').textContent = '';
  for (const key of ['project', 'owner', 'title', 'application_kind', 'application_key', 'stage', 'next_action'])
    if (row) form.elements.namedItem(key).value = row[key] || '';
  if (!row) {
    form.elements.namedItem('stage').value = stage;
    form.elements.namedItem('project').value = $('board-project').value;
    form.elements.namedItem('owner').value = $('board-owner').value;
  }
  $('board-editor').showModal();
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
    if (data.filter && !rows.length) continue;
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
      const gitInfo = row.cleanup_blockers?.includes('not-registered-in-git')
        ? `Git 已注销 · 上次登记分支 ${row.record?.branch || '未知'}`
        : `分支 ${row.branch || 'detached'} · HEAD ${(row.head || '未知').slice(0,12)}${row.dirty ? ' · 有未提交改动' : ''}${row.ignored_files ? ' · 有忽略文件' : ''}`;
      details.append(top,element('p','path',row.path),element('p','meta',gitInfo));
      if (row.reason) details.append(element('p','meta',`用途原因：${row.reason}`));
      if (row.record) details.append(element('p','meta',`来源：${sourceNames[row.record.source] || '未知'} · 会话：${row.record.session} · 目标：${row.record.target} · 清理条件：${row.record.cleanup_when}`));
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
  if (data.filter && !currentRows.length) content.append(element('p','notice','当前范围没有匹配的工作树。可更换关键词或清除筛选。'));
  else if (!grouped.size) content.append(element('div','notice','尚无已知仓库。输入仓库路径扫描，或先用 JoyStack CLI 登记工作树。'));
  const issues = [...(data.repository_errors || []).map(e => `${e.requested_path || e.common_dir}: ${e.error}`),
    ...(data.unresolved_managed_paths || []).map(p => `未识别目录：${p}`)];
  $('uncertain').hidden = !issues.length;
  $('uncertain-content').replaceChildren(...issues.map(message => element('p','notice',message)));
}

let refreshId = 0;
async function refresh() {
  const id = ++refreshId;
  $('message').textContent = '正在读取 Git 与台账…';
  try {
    const params = new URLSearchParams({repo: currentRepo, search: $('query').value.trim(), state: $('filter-state').value});
    const data = await request(`/api/inventory?${params}`);
    if (id !== refreshId) return;
    render(data);
    $('message').textContent = [data.filter && `匹配 ${data.filter.matched} / ${data.filter.total} 个目录`, data.repository_errors?.length && '部分仓库读取失败，详见页面下方。'].filter(Boolean).join(' · ');
  } catch(error) { if (id === refreshId) $('message').textContent = error.message; }
}

function addLink(link) {
  const row = $('link-template').content.firstElementChild.cloneNode(true);
  for (const field of row.querySelectorAll('[data-key]')) {
    if (link) field.value = link[field.dataset.key];
  }
  row.querySelector('button').addEventListener('click', () => { row.remove(); $('add-link').focus(); });
  $('link-rows').append(row);
  if (!link) row.querySelector('select').focus();
}

function edit(row) {
  const record = row.record || {};
  editingDeliveryLinks = record.delivery_links || [];
  const form = $('record-form'); form.reset();
  form.dataset.mode = row.record ? 'update' : 'register';
  form.elements.namedItem('source').disabled = Boolean(row.record);
  form.elements.namedItem('source').value = record.source || 'adopted';
  $('dialog-title').textContent = row.record ? '维护任务台账' : '登记工作树用途';
  $('edit-path').textContent = row.path;
  for (const key of ['path','expected-head','task','reason','session','target','cleanup-when','keep-reason','state']) {
    const field = form.elements.namedItem(key);
    field.value = key === 'path' ? row.path : key === 'expected-head' ? row.head : (record[key.replaceAll('-','_')] || (key === 'state' ? 'active' : ''));
  }
  if (!row.record) form.elements.namedItem('session').value = 'manual:worktree-ledger';
  $('edit-error').textContent = '';
  $('link-rows').replaceChildren();
  editingDeliveryLinks.forEach(addLink);
  $('editor').showModal();
}

$('record-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = Object.fromEntries(new FormData(form));
  const desiredLinks = Array.from($('link-rows').children, row =>
    Object.fromEntries(Array.from(row.querySelectorAll('[data-key]'), field => [field.dataset.key, field.value.trim()])));
  const changes = deliveryLinkChanges(editingDeliveryLinks, desiredLinks);
  payload['delivery-links'] = changes.updates;
  payload['remove-delivery-links'] = changes.removals;
  $('save').disabled = true;
  try {
    await request(`/api/${form.dataset.mode}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    $('editor').close(); await refresh();
  } catch(error) { $('edit-error').textContent = error.message; }
  finally { $('save').disabled = false; }
});
$('cancel').addEventListener('click',() => $('editor').close());
$('board-cancel').addEventListener('click', () => $('board-editor').close());
$('board-add').addEventListener('click', () => editBoardTask());
$('board-search').addEventListener('submit', event => { event.preventDefault(); refreshBoard(); });
$('board-clear').addEventListener('click', () => { $('board-query').value = ''; $('board-project').value = ''; $('board-owner').value = ''; refreshBoard(); });
$('board-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = {...Object.fromEntries(new FormData(form)), mode: form.dataset.mode};
  if (form.dataset.mode === 'update') {
    payload.id = form.dataset.id;
    payload.expected_updated_at = form.dataset.updatedAt;
  }
  $('board-save').disabled = true;
  try {
    await request('/api/board', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
    $('board-editor').close();
    await refreshBoard();
  } catch (error) { $('board-error').textContent = error.message; }
  finally { $('board-save').disabled = false; }
});
$('add-link').addEventListener('click', () => addLink());
for (const [value, label] of Object.entries(stateNames)) $('filter-state').add(new Option(label, value));
$('filters').addEventListener('submit', event => { event.preventDefault(); refresh(); });
$('filters').addEventListener('reset', () => queueMicrotask(refresh));
$('refresh').addEventListener('click', () => $('board-view').hidden ? ($('evidence-view').hidden ? ($('local-model-view').hidden ? refresh() : refreshLocalModel()) : refreshEvidence()) : refreshBoard());
$('tab-board').addEventListener('click', () => selectView('board'));
$('tab-worktrees').addEventListener('click', () => selectView('worktrees'));
$('tab-local-model').addEventListener('click', () => selectView('local-model'));
$('tab-evidence').addEventListener('click', () => selectView('evidence'));
$('evidence-search').addEventListener('submit', event => { event.preventDefault(); refreshEvidence(); });
$('scan').addEventListener('click',() => {currentRepo = $('repo').value.trim(); refresh();});
$('all').addEventListener('click',() => {currentRepo = ''; $('repo').value = ''; refresh();});
fetch('/api/session').then(response => response.json()).then(data => {
  sessionToken = data.token;
  selectView(location.hash === '#local-model' ? 'local-model' : location.hash === '#evidence' ? 'evidence' : location.hash === '#worktrees' ? 'worktrees' : 'board');
}).catch(error => {$('message').textContent = error.message;});
window.addEventListener('hashchange', () => selectView(location.hash === '#local-model' ? 'local-model' : location.hash === '#evidence' ? 'evidence' : location.hash === '#worktrees' ? 'worktrees' : 'board'));
