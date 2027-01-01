for (const copy of document.querySelectorAll('#install button, .prompt button')) {
  copy.hidden = false;
  let timer;
  copy.onclick = async () => {
    const code = copy.parentElement.querySelector('code, p');
    const notice = copy.parentElement.querySelector('output');
    clearTimeout(timer);
    try {
      await navigator.clipboard.writeText(code.textContent);
      notice.textContent = '已复制';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      notice.textContent = '已选中，请手动复制';
    }
    timer = setTimeout(() => { notice.textContent = ''; }, 2500);
  };
}

const choices = document.querySelector('.switch');
if (choices) {
  choices.hidden = false;
  function show(active) {
    for (const button of choices.children) {
      button.setAttribute('aria-pressed', String(button === active));
      document.getElementById(button.getAttribute('aria-controls')).hidden = button !== active;
    }
  }
  for (const button of choices.children) button.onclick = () => show(button);
  show(choices.firstElementChild);
}

const search = document.querySelector('input[type=search]');
if (search) {
  search.hidden = false;
  const modules = document.querySelectorAll('.library article');
  function filter() {
    let count = 0;
    const key = search.value.trim().toLowerCase();
    for (const item of modules) {
      item.hidden = !item.textContent.toLowerCase().includes(key);
      if (!item.hidden) count++;
    }
    document.querySelector('.library h2').textContent = '共 ' + count + ' 个模块';
    document.querySelector('#empty').hidden = count > 0;
  }
  search.oninput = filter;
  window.addEventListener('pageshow', filter);
}
