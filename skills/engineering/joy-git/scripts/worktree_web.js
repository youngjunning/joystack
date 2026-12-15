import {deliveryLinkChanges} from '/delivery-links.mjs';

let sessionToken = '';
let currentRepo = '';
let currentRows = [];
let editingDeliveryLinks = [];
let sessionRefreshPromise;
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

function showStatus(id, message, error = false) {
  const target = $(id);
  target.textContent = message;
  target.classList.toggle('is-error', error);
}

async function refreshSessionToken() {
  sessionRefreshPromise ||= fetch('/api/session', {cache:'no-store'})
    .then(response => response.json())
    .then(data => {
      if (!data.token) throw new Error('无法恢复本地会话，请刷新页面。');
      sessionToken = data.token;
    })
    .finally(() => { sessionRefreshPromise = undefined; });
  return sessionRefreshPromise;
}

async function request(path, options = {}) {
  for (let attempt = 0; attempt < 2; attempt++) {
    let response;
    try {
      response = await fetch(path, {...options, headers: {'X-JoyStack-Token': sessionToken, ...options.headers}});
    } catch (error) {
      if (error instanceof TypeError) throw new Error('无法连接本地工作台，请稍后重试。');
      throw error;
    }
    const data = await response.json();
    if (response.status === 403 && data.error === 'Invalid session' && attempt === 0) {
      await refreshSessionToken();
      continue;
    }
    if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
    return data;
  }
}

function metric(number, label) {
  const node = element('div','metric');
  node.append(element('b','',number), element('span','',label));
  return node;
}

let evidenceRefreshId = 0;
let evidenceImageUrls = [];
let evidenceImageTypes = new Map();
let evidenceLargeUrl = null;
let evidenceOffset = 0;
let previewQueue = Promise.resolve();
let evidenceDialogRequest = 0;
async function evidenceImage(id, size = '') {
  let response = await fetch(`/api/evidence-image?${new URLSearchParams({id, size})}`, {
    headers: {'X-JoyStack-Token': sessionToken}, cache: 'no-store'
  });
  if (response.status === 403) {
    await refreshSessionToken();
    response = await fetch(`/api/evidence-image?${new URLSearchParams({id, size})}`, {
      headers: {'X-JoyStack-Token': sessionToken}, cache: 'no-store'
    });
  }
  if (!response.ok) throw new Error('图片不可读取');
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  evidenceImageUrls.push(url);
  evidenceImageTypes.set(url, blob.type);
  return url;
}

async function openEvidence(capture) {
  const requestId = ++evidenceDialogRequest;
  $('evidence-dialog-title').textContent = `${capture.project} · ${capture.task}`;
  $('evidence-large').removeAttribute('src');
  $('evidence-download').hidden = true;
  $('evidence-download').removeAttribute('href');
  $('evidence-dialog-meta').textContent = `${capture.step} · ${capture.captured_at} · ${capture.outcome}`;
  $('evidence-dialog-proof').textContent = capture.what_proves || '';
  $('evidence-dialog-gaps').textContent = capture.known_gaps ? `已知边界：${capture.known_gaps}` : '';
  $('evidence-dialog').showModal();
  try {
    const url = await evidenceImage(capture.image_id);
    if (requestId === evidenceDialogRequest && $('evidence-dialog').open) {
      evidenceLargeUrl = url;
      $('evidence-large').src = url;
      const extension = {'image/png':'png', 'image/jpeg':'jpg', 'image/webp':'webp'}[evidenceImageTypes.get(url)] || 'png';
      $('evidence-download').download = `spotlight-${capture.image_id}.${extension}`;
      $('evidence-download').href = url;
      $('evidence-download').hidden = false;
    } else URL.revokeObjectURL(url);
  } catch {
    if (requestId === evidenceDialogRequest && $('evidence-dialog').open)
      $('evidence-dialog-proof').textContent = '大图不可读取。';
  }
}

async function refreshEvidence(more = false) {
  if (more && $('evidence-more').disabled) return;
  if (!more) ++evidenceRefreshId;
  const id = evidenceRefreshId;
  $('evidence-more').disabled = true;
  if (!more) {
    evidenceOffset = 0;
    $('evidence-dialog').close();
    $('evidence-large').removeAttribute('src');
    for (const url of evidenceImageUrls) URL.revokeObjectURL(url);
    evidenceImageUrls = [];
    evidenceImageTypes.clear();
  }
  showStatus('evidence-message', '正在读取归档图册…');
  try {
    const search = $('evidence-query').value.trim();
    const data = await request(`/api/overview?${new URLSearchParams({search, offset:evidenceOffset})}`);
    if (id !== evidenceRefreshId) return;
    $('capture-count').textContent = `${data.captures} 条归档`;
    const cards = data.recent_captures.map(capture => {
      const card = element('article', 'evidence-card');
      const preview = element('button', 'evidence-preview');
      preview.type = 'button';
      preview.disabled = true;
      preview.append(element('span', '', capture.image_id ? '正在读取图片…' : '此记录没有图片'));
      if (capture.image_id) {
        const pending = previewQueue.then(() => id === evidenceRefreshId
          ? evidenceImage(capture.image_id, 'thumb') : Promise.reject(new Error('Stale gallery')));
        previewQueue = pending.catch(() => {});
        pending.then(url => {
        if (id !== evidenceRefreshId) { URL.revokeObjectURL(url); return; }
        const img = element('img');
        img.src = url;
        img.alt = `${capture.project} · ${capture.task}，${capture.step}`;
        preview.replaceChildren(img);
        preview.disabled = false;
        preview.addEventListener('click', () => openEvidence(capture));
        }).catch(() => { if (id === evidenceRefreshId) preview.replaceChildren(element('span', '', '图片不可读取')); });
      }
      const details = element('div');
      const title = element('div', 'row-top');
      title.append(element('h3', '', `${capture.project} · ${capture.task}`),
        element('span', 'badge', capture.outcome));
      details.append(title, element('p', 'meta', `${capture.step} · ${capture.captured_at}`));
      if (capture.what_proves) details.append(element('p', 'evidence-text', capture.what_proves));
      if (capture.known_gaps) details.append(element('p', 'meta', `已知边界：${capture.known_gaps}`));
      card.append(preview, details);
      return card;
    });
    if (more) $('evidence-content').append(...cards);
    else $('evidence-content').replaceChildren(...cards);
    evidenceOffset += cards.length;
    $('evidence-more').hidden = !data.has_more;
    $('evidence-more').disabled = false;
    $('evidence-message').textContent = cards.length ? `已显示 ${evidenceOffset} 张${search ? '匹配图片' : '图片'}` :
      (search ? '没有匹配的归档记录。' : '还没有归档记录。');
  } catch (error) {
    $('evidence-more').disabled = false;
    if (id === evidenceRefreshId) showStatus('evidence-message', error.message, true);
  }
}

let localModelRefreshId = 0;
async function refreshLocalModel() {
  const id = ++localModelRefreshId;
  showStatus('local-model-message', '正在读取本地模型台账…');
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
        element('p', 'local-model-purpose', `用途：${row.purpose || '未记录（旧记录）'}`),
        element('p', 'meta', `输入 ${row.prompt_eval_count ?? '未知'} · 输出 ${row.eval_count ?? '未知'} Token · 耗时 ${row.total_duration_ms ?? '未知'} ms · 验收 ${row.review}`));
      if (row.baseline_codex_tokens != null && row.routed_codex_tokens != null)
        card.append(element('p', 'meta', `同质量配对 Codex 净差：${row.baseline_codex_tokens - row.routed_codex_tokens} Token`));
      return card;
    });
    $('local-model-content').replaceChildren(...cards);
    $('local-model-message').textContent = cards.length ? `显示最近 ${cards.length} 条决定` : '尚无本地模型委派记录。';
  } catch (error) { if (id === localModelRefreshId) showStatus('local-model-message', error.message, true); }
}

function selectView(view) {
  const board = view === 'board';
  const timeline = view === 'timeline';
  const evidence = view === 'evidence';
  const localModel = view === 'local-model';
  $('board-view').hidden = !board;
  $('timeline-view').hidden = !timeline;
  $('evidence-view').hidden = !evidence;
  $('local-model-view').hidden = !localModel;
  $('worktree-view').hidden = board || timeline || evidence || localModel;
  for (const [id, active] of [['tab-board', board], ['tab-timeline', timeline], ['tab-worktrees', !board && !timeline && !evidence && !localModel], ['tab-local-model', localModel], ['tab-evidence', evidence]]) {
    $(id).classList.toggle('quiet', !active);
    if (active) $(id).setAttribute('aria-current', 'page');
    else $(id).removeAttribute('aria-current');
  }
  if (evidence) refreshEvidence();
  if (localModel) refreshLocalModel();
  if (board) refreshBoard();
  if (timeline) refreshTimeline();
  if (view === 'worktrees') refresh();
  history.replaceState(null, '', view === 'board' ? location.pathname : `#${view}`);
}

let boardRefreshId = 0;
let boardRows = [];
let timelineRefreshId = 0;
let timelineLoaded = false;
let timelineEvents = [];
let timelineKind = 'all';
let timelineProject = '';
let timelineProjectLabel = '';
let timelineTruncated = [];
const timelineKinds = [['all', '全部'], ['task', '任务'], ['worktree', '工作树'], ['delivery', '变更'], ['conversation', 'Codex 会话']];
const timelineWeekdayOptions = {timeZone:'Asia/Shanghai', weekday:'long'};
const timelineTimeOptions = {timeZone:'Asia/Shanghai', hour:'2-digit', minute:'2-digit', hour12:false};

function timelineDay(at) {
  return new Date(at).toLocaleDateString('zh-CN', {timeZone:'Asia/Shanghai', year:'numeric', month:'2-digit', day:'2-digit'});
}

function timelineTime(at) {
  return new Date(at).toLocaleTimeString('zh-CN', timelineTimeOptions);
}

function timelineReadable(text) {
  return (text || '').replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/`([^`]+)`/g, '$1').replace(/\*\*/g, '')
    .replace(/\[([^\]]+)$/g, '$1').replace(/\s+/g, ' ').trim();
}

function timelineEntries(events) {
  const result = [];
  const batches = new Map();
  for (const event of events) {
    if (event.kind === 'delivery' && event.group) {
      const key = event.group + '|' + event.at;
      if (!batches.has(key)) {
        const batch = {kind:'delivery-batch', at:event.at, events:[]};
        batches.set(key, batch);
        result.push(batch);
      }
      batches.get(key).events.push(event);
    } else result.push(event);
  }
  return result.map(entry => entry.kind === 'delivery-batch' && entry.events.length === 1 ? entry.events[0] : entry);
}

function timelineBadge(label, className = '') {
  return element('span', 'timeline-badge ' + className, label);
}

function timelineLink(event, label) {
  if (event.url && /^https?:\/\//.test(event.url)) {
    const link = element('a', '', label);
    link.href = event.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    return link;
  }
  return element('span', '', label);
}

function timelineCard(entry) {
  const kind = entry.kind === 'delivery-batch' ? 'delivery' : entry.kind;
  const row = element('li', 'timeline-entry timeline-' + kind);
  const card = element('article', 'timeline-card');
  const head = element('div', 'timeline-card-head');
  const label = timelineKinds.find(([key]) => key === kind)?.[1] || kind;
  head.append(timelineBadge(label), element('time', 'timeline-time', timelineTime(entry.at)));
  const title = element('h4', '', '');
  if (entry.kind === 'delivery-batch') {
    const provider = entry.events[0].title.split(' · ')[0];
    title.textContent = provider + ' · ' + entry.events.length + ' 项变更';
  } else if (kind === 'conversation') {
    title.textContent = '最近提问 · ' + (timelineReadable(entry.title) || '未命名会话');
  } else if (kind === 'delivery') {
    title.append(timelineLink(entry, entry.detail.split(' · 状态快照：')[0] || entry.title));
  } else title.textContent = entry.title;
  card.append(head, title);

  if (entry.kind === 'delivery-batch') {
    const statuses = new Map();
    for (const change of entry.events) statuses.set(change.status, (statuses.get(change.status) || 0) + 1);
    card.append(element('p', 'timeline-muted', '同一次状态查询 · ' + [...statuses].map(([status, count]) => status + ' ' + count).join(' · ')));
    const details = element('details', 'timeline-details');
    details.append(element('summary', '', '查看 ' + entry.events.length + ' 项变更'));
    const list = element('ul', 'timeline-change-list');
    for (const change of entry.events) {
      const item = element('li');
      item.append(timelineBadge(change.status || '状态未知', 'status'), timelineLink(change, change.title + ' · ' + change.detail.split(' · 状态快照：')[0]));
      list.append(item);
    }
    details.append(list);
    card.append(details);
  } else if (kind === 'worktree') {
    card.append(timelineBadge(stateNames[entry.status] || entry.status || '状态未知', 'status'));
    const directory = element('p', 'timeline-muted', '目录 · ' + entry.path.split('/').at(-1));
    directory.title = entry.path;
    card.append(directory);
    if (entry.linked_count > 0) card.append(element('p', 'timeline-muted', '已登记交付关联 · ' + entry.linked_count + ' 项'));
  } else if (kind === 'task') {
    card.append(timelineBadge(boardStages[entry.status] || entry.status || '状态未知', 'status'));
    card.append(element('p', 'timeline-muted', '当前任务阶段'));
  } else if (kind === 'delivery') {
    card.append(timelineBadge(entry.status || '状态未知', 'status'));
    card.append(element('p', 'timeline-muted', entry.title + ' · 状态查询快照'));
  } else if (kind === 'conversation') {
    const latest = entry.messages?.at(-1);
    if (latest) {
      const readable = timelineReadable(latest.text);
      const text = readable.length > 180 ? readable.slice(0, 180) + '…' : readable;
      card.append(element('p', 'timeline-preview', '最近消息 · ' + (latest.role === 'user' ? '你：' : 'Codex：') + text));
    }
    card.append(element('p', 'timeline-muted', '起始 ' + timelineDay(entry.started_at || entry.at) + ' ' + timelineTime(entry.started_at || entry.at) + ' · ' + (entry.message_count || entry.messages?.length || 0) + ' 条消息'));
    const details = element('details', 'timeline-details');
    const messages = entry.messages || [];
    details.append(element('summary', '', '查看对话原文' + (entry.message_count > messages.length ? '（最近 ' + messages.length + ' 条）' : '')));
    details.addEventListener('toggle', () => {
      if (!details.open || details.querySelector('.timeline-messages')) return;
      const list = element('div', 'timeline-messages');
      for (const message of messages) {
        const item = element('div', 'timeline-message');
        item.append(element('strong', '', message.role === 'user' ? '你' : 'Codex'),
          element('time', '', timelineTime(message.at)), element('p', '', message.text));
        list.append(item);
      }
      details.append(list);
    });
    card.append(details);
  }
  row.append(card);
  return row;
}

function renderTimelineProjectDirectory(projects) {
  $('timeline-overview').replaceChildren(element('p', 'timeline-intro', '选择项目，查看它最近的任务、工作树、变更和会话。'));
  $('timeline-kinds').replaceChildren();
  const grid = element('div', 'timeline-project-grid');
  for (const item of [...projects].sort((a, b) => {
    const left = a.latest_at ? new Date(a.latest_at).getTime() : 0;
    const right = b.latest_at ? new Date(b.latest_at).getTime() : 0;
    return right - left || a.label.localeCompare(b.label);
  })) {
    const button = element('button', 'timeline-project-card', '');
    button.type = 'button';
    button.append(element('strong', '', item.label));
    button.append(element('span', '', item.latest_at ? '最近记录 · ' + timelineDay(item.latest_at) : '打开查看记录'));
    button.addEventListener('click', () => {
      $('timeline-project').value = item.key;
      timelineKind = 'all';
      try { localStorage.setItem('joystack-timeline-project', item.key); } catch {}
      refreshTimeline();
    });
    grid.append(button);
  }
  $('timeline-content').replaceChildren(grid);
}

function renderTimelineProject() {
  const counts = Object.fromEntries(timelineKinds.slice(1).map(([kind]) =>
    [kind, timelineEvents.filter(event => event.kind === kind).length]));
  const overview = element('div', 'timeline-overview-inner');
  overview.append(element('div', 'timeline-overview-title', timelineProjectLabel),
    element('p', 'timeline-muted', '按最近记录排序 · 工作树与变更为台账快照 · Codex 会话只读取最近七天'));
  const metrics = element('div', 'timeline-metrics');
  for (const [kind, label] of timelineKinds.slice(1)) {
    const metric = element('div', 'timeline-metric');
    metric.append(element('strong', '', counts[kind] + (timelineTruncated.includes(kind) ? '+' : '')), element('span', '', label));
    metrics.append(metric);
  }
  overview.append(metrics);
  if (timelineTruncated.length) overview.append(element('p', 'timeline-unlinked', '每类最多显示最近 200 条；带 + 的数量表示还有较早记录未展示。'));
  if (timelineEvents.some(event => event.kind === 'worktree' && !event.linked_count && event.possible_changes?.length)) {
    overview.append(element('p', 'timeline-unlinked', '项目变更尚未逐项关联到工作树。下方变更卡片仅表示同项目记录。'));
  }
  $('timeline-overview').replaceChildren(overview);

  const filters = timelineKinds.map(([kind, label]) => {
    const count = kind === 'all' ? timelineEvents.length : counts[kind];
    const button = element('button', 'timeline-kind', label + ' ' + count + (kind !== 'all' && timelineTruncated.includes(kind) ? '+' : ''));
    button.type = 'button';
    button.setAttribute('aria-pressed', String(timelineKind === kind));
    button.addEventListener('click', () => { timelineKind = kind; renderTimelineProject(); });
    return button;
  });
  $('timeline-kinds').replaceChildren(...filters);

  const filtered = timelineKind === 'all' ? timelineEvents : timelineEvents.filter(event => event.kind === timelineKind);
  const entries = timelineEntries(filtered);
  const byDay = new Map();
  for (const entry of entries) {
    const day = timelineDay(entry.at);
    if (!byDay.has(day)) byDay.set(day, []);
    byDay.get(day).push(entry);
  }
  const days = [...byDay].map(([day, items], index) => {
    const section = element('details', 'timeline-day');
    section.open = index < 2;
    const heading = element('summary', 'timeline-day-head', '');
    heading.append(element('span', '', day + ' · ' + new Date(items[0].at).toLocaleDateString('zh-CN', timelineWeekdayOptions)),
      element('span', 'timeline-day-count', items.length + ' 条记录'));
    const list = element('ol', 'timeline-day-list');
    list.append(...items.map(timelineCard));
    section.append(heading, list);
    return section;
  });
  $('timeline-content').replaceChildren(...(days.length ? days : [element('p', 'timeline-empty', '这个类型暂无记录。')]));
}

async function refreshTimeline() {
  const id = ++timelineRefreshId;
  showStatus('timeline-message', '正在读取项目记录…');
  try {
    let project = $('timeline-project').value;
    if (!timelineLoaded) {
      try { project = localStorage.getItem('joystack-timeline-project') || ''; } catch {}
    }
    let data = await request('/api/timeline?' + new URLSearchParams({project}));
    if (id !== timelineRefreshId) return;
    if (project && !data.projects.some(item => item.key === project)) {
      project = '';
      try { localStorage.removeItem('joystack-timeline-project'); } catch {}
      data = await request('/api/timeline?' + new URLSearchParams({project}));
      if (id !== timelineRefreshId) return;
    }
    const select = $('timeline-project');
    select.replaceChildren(new Option('选择项目', ''), ...data.projects.map(item => new Option(item.label, item.key)));
    if (data.projects.some(item => item.key === project)) select.value = project;
    else project = '';
    timelineLoaded = true;
    timelineProject = project;
    timelineProjectLabel = data.projects.find(item => item.key === project)?.label || '';
    timelineEvents = data.events;
    timelineTruncated = data.truncated_kinds || [];
    $('timeline-count').textContent = project ? data.events.length + (timelineTruncated.length ? '+ 条最近记录' : ' 条最近记录') : data.projects.length + ' 个项目';
    if (project) renderTimelineProject();
    else renderTimelineProjectDirectory(data.projects);
    showStatus('timeline-message', project ? '记录按最近时间排列。相邻卡片不代表同一任务；台账状态需回到 Git 或平台核验。' : '选择一个项目开始查看。');
  } catch (error) { if (id === timelineRefreshId) showStatus('timeline-message', error.message, true); }
}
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
    showStatus('board-message', `阶段更新失败：${error.message}`, true);
  }
}

async function refreshBoard() {
  const id = ++boardRefreshId;
  showStatus('board-message', '正在读取任务阶段…');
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
    $('board-message').textContent = project && !search && !owner && !data.tasks.length
      ? '该项目尚无已登记任务，可在此新建；工作树不会自动成为任务。'
      : `显示 ${data.tasks.length} 项已登记任务；拖动卡片可更新阶段，工作树数量不计入任务。`;
  } catch (error) { if (id === boardRefreshId) showStatus('board-message', error.message, true); }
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
      const registered = !row.cleanup_blockers?.includes('not-registered-in-git');
      const kind = registered ? (row.bare ? '裸仓库' : row.primary ? '主工作树' : '附加工作树') : '';
      top.append(element('h3','',row.task || kind || '用途未知'),
        element('span',`badge ${row.state === 'unknown' ? 'unknown' : row.state}`,stateNames[row.state] || row.state));
      if (kind && row.task) top.append(element('span','badge',kind));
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
  showStatus('message', '正在读取 Git 与台账…');
  try {
    const params = new URLSearchParams({repo: currentRepo, search: $('query').value.trim(), state: $('filter-state').value});
    const data = await request(`/api/inventory?${params}`);
    if (id !== refreshId) return;
    render(data);
    $('message').textContent = [data.filter && `匹配 ${data.filter.matched} / ${data.filter.total} 个目录`, data.repository_errors?.length && '部分仓库读取失败，详见页面下方。'].filter(Boolean).join(' · ');
  } catch(error) { if (id === refreshId) showStatus('message', error.message, true); }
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
$('refresh').addEventListener('click', () => $('board-view').hidden ? ($('timeline-view').hidden ? ($('evidence-view').hidden ? ($('local-model-view').hidden ? refresh() : refreshLocalModel()) : refreshEvidence()) : refreshTimeline()) : refreshBoard());
$('tab-board').addEventListener('click', () => selectView('board'));
$('tab-timeline').addEventListener('click', () => selectView('timeline'));
$('timeline-filter').addEventListener('submit', event => {
  event.preventDefault();
  timelineKind = 'all';
  try { localStorage.setItem('joystack-timeline-project', $('timeline-project').value); } catch {}
  refreshTimeline();
});
$('tab-worktrees').addEventListener('click', () => selectView('worktrees'));
$('tab-local-model').addEventListener('click', () => selectView('local-model'));
$('tab-evidence').addEventListener('click', () => selectView('evidence'));
$('evidence-search').addEventListener('submit', event => { event.preventDefault(); refreshEvidence(); });
$('evidence-more').addEventListener('click', () => refreshEvidence(true));
$('evidence-close').addEventListener('click', () => $('evidence-dialog').close());
$('evidence-dialog').addEventListener('close', () => {
  ++evidenceDialogRequest;
  $('evidence-large').removeAttribute('src');
  $('evidence-download').hidden = true;
  $('evidence-download').removeAttribute('href');
  if (evidenceLargeUrl) {
    URL.revokeObjectURL(evidenceLargeUrl);
    evidenceImageTypes.delete(evidenceLargeUrl);
    evidenceImageUrls = evidenceImageUrls.filter(url => url !== evidenceLargeUrl);
    evidenceLargeUrl = null;
  }
});
$('scan').addEventListener('click',() => {currentRepo = $('repo').value.trim(); refresh();});
$('all').addEventListener('click',() => {currentRepo = ''; $('repo').value = ''; refresh();});
function styleFilterSelect(select) {
  const wrapper = document.createElement('div');
  wrapper.className = 'workbench-select';
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'workbench-select-trigger';
  trigger.setAttribute('aria-label', document.querySelector(`label[for="${select.id}"]`)?.textContent.trim() || '选择');
  trigger.setAttribute('aria-haspopup', 'listbox');
  trigger.setAttribute('aria-expanded', 'false');
  const menu = document.createElement('div');
  menu.className = 'workbench-select-menu';
  menu.id = `${select.id}-menu`;
  menu.setAttribute('role', 'listbox');
  menu.hidden = true;
  trigger.setAttribute('aria-controls', menu.id);
  wrapper.append(trigger, menu);
  select.after(wrapper);
  select.hidden = true;

  function close() { menu.hidden = true; trigger.setAttribute('aria-expanded', 'false'); }
  function choices() { return [...menu.querySelectorAll('[role="option"]:not(:disabled)')]; }
  function move(key) {
    const items = choices();
    if (!items.length) return;
    const current = items.indexOf(document.activeElement);
    const next = key === 'Home' ? 0 : key === 'End' ? items.length - 1
      : key === 'ArrowUp' ? (current + items.length - 1) % items.length : (current + 1) % items.length;
    items[next].focus();
  }
  function sync() {
    trigger.textContent = select.selectedOptions[0]?.textContent || '请选择';
    menu.replaceChildren(...[...select.options].map(option => {
      const item = document.createElement('button');
      item.type = 'button';
      item.className = 'workbench-select-option';
      item.setAttribute('role', 'option');
      item.setAttribute('aria-selected', String(option.value === select.value));
      item.textContent = option.textContent;
      item.disabled = option.disabled;
      item.addEventListener('click', () => {
        select.value = option.value;
        select.dispatchEvent(new Event('change', {bubbles: true}));
        close();
        trigger.focus();
      });
      return item;
    }));
  }
  function open() {
    document.dispatchEvent(new CustomEvent('workbench-select-open', {detail: select.id}));
    sync();
    const bounds = trigger.getBoundingClientRect();
    const below = window.innerHeight - bounds.bottom - 12;
    const above = bounds.top - 12;
    const useAbove = below < 180 && above > below;
    wrapper.dataset.placement = useAbove ? 'above' : 'below';
    menu.style.maxHeight = `${Math.max(80, Math.min(320, useAbove ? above : below))}px`;
    menu.hidden = false;
    trigger.setAttribute('aria-expanded', 'true');
    (choices().find(item => item.getAttribute('aria-selected') === 'true') || choices()[0])?.focus();
  }
  trigger.addEventListener('click', () => menu.hidden ? open() : close());
  trigger.addEventListener('keydown', event => {
    if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
      event.preventDefault();
      if (menu.hidden) open();
      else move(event.key);
    }
  });
  menu.addEventListener('keydown', event => {
    if (event.key === 'Escape') { close(); trigger.focus(); }
    else if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) { event.preventDefault(); move(event.key); }
    else if (event.key === 'Tab') close();
  });
  document.addEventListener('pointerdown', event => { if (!wrapper.contains(event.target)) close(); });
  document.addEventListener('workbench-select-open', event => { if (event.detail !== select.id) close(); });
  select.addEventListener('change', sync);
  select.form?.addEventListener('reset', () => queueMicrotask(sync));
  new MutationObserver(sync).observe(select, {childList: true, subtree: true});
  sync();
}
for (const id of ['board-project', 'board-owner', 'timeline-project', 'filter-state']) styleFilterSelect($(id));
fetch('/api/session').then(response => response.json()).then(data => {
  sessionToken = data.token;
  selectView(location.hash === '#timeline' ? 'timeline' : location.hash === '#local-model' ? 'local-model' : location.hash === '#evidence' ? 'evidence' : location.hash === '#worktrees' ? 'worktrees' : 'board');
}).catch(error => {showStatus('message', error.message, true);});
window.addEventListener('hashchange', () => selectView(location.hash === '#timeline' ? 'timeline' : location.hash === '#local-model' ? 'local-model' : location.hash === '#evidence' ? 'evidence' : location.hash === '#worktrees' ? 'worktrees' : 'board'));
