// 双语官网交互。静态正文默认可读，脚本只增强选择、导航、复制与动效。
const motionQuery = matchMedia("(prefers-reduced-motion: reduce)");

function setupMotion() {
  const hero = document.querySelector(".hero");
  const rider = hero.querySelector(".rider img");
  const button = hero.querySelector(".motion");
  const pauseLabel = button.getAttribute("aria-label");
  let playing = !motionQuery.matches;

  function render() {
    const active = playing && !document.hidden;
    hero.classList.toggle("flying", active);
    rider.src = active ? "/assets/logo.svg" : "/favicon.svg";
    button.setAttribute("aria-label", playing ? pauseLabel : button.dataset.play);
  }

  button.hidden = false;
  button.addEventListener("click", () => {
    playing = !playing;
    render();
  });
  motionQuery.addEventListener("change", () => {
    playing = !motionQuery.matches;
    render();
  });
  document.addEventListener("visibilitychange", render);
  render();
}

function setupCopy() {
  const notice = document.querySelector("#copy-status");
  let timer;
  let last;
  let request = 0;
  async function copy(button) {
    const current = ++request;
    const code = document.getElementById(button.dataset.for);
    clearTimeout(timer);
    last?.classList.remove("copied");
    notice.textContent = "";
    // 1. 只复制代码正文。连续点击时仅最后一次请求更新提示。
    try {
      await navigator.clipboard.writeText(code.textContent);
      if (current !== request) return;
      button.classList.add("copied");
      notice.textContent = notice.dataset.done;
    } catch {
      if (current !== request) return;
      // 2. 非安全来源或拒绝剪贴板权限时，选中命令供手动复制。
      const selection = window.getSelection();
      selection.selectAllChildren(code);
      notice.textContent = notice.dataset.fail;
    }
    last = button;
    timer = setTimeout(() => {
      button.classList.remove("copied");
      notice.textContent = "";
    }, 3200);
  }
  for (const button of document.querySelectorAll(".copy")) {
    button.hidden = false;
    button.addEventListener("click", () => copy(button));
  }
}

function setupSwitcher(section) {
  const options = section.querySelector(".options");
  const buttons = [...options.querySelectorAll("button")];
  const panels = buttons.map(button => document.getElementById(button.dataset.panel));

  function choose(index) {
    buttons.forEach((button, i) => {
      button.setAttribute("aria-selected", String(i === index));
      button.tabIndex = i === index ? 0 : -1;
      panels[i].hidden = i !== index;
    });
  }

  // 1. 仅在脚本可用时切换为单面板模式。
  options.setAttribute("role", "tablist");
  const title = section.querySelector("h2");
  title.id = section.id + "-title";
  options.setAttribute("aria-labelledby", title.id);
  buttons.forEach((button, i) => {
    const panel = panels[i];
    button.id = "show-" + panel.id;
    button.setAttribute("role", "tab");
    button.setAttribute("aria-controls", panel.id);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", button.id);
    panel.tabIndex = 0;
    button.addEventListener("click", () => choose(i));
    button.addEventListener("keydown", event => {
      const next = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: buttons.length - 1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const index = (next + buttons.length) % buttons.length;
      choose(index);
      buttons[index].focus();
    });
  });
  choose(0);
  options.hidden = false;

  // 2. 直接打开某条命令或示例时，先展示对应面板。
  function followAnchor() {
    const target = document.getElementById(location.hash.slice(1));
    const index = panels.findIndex(panel => panel.contains(target));
    if (index < 0) return;
    choose(index);
    section.scrollIntoView({ behavior: "instant" });
  }
  followAnchor();
  window.addEventListener("hashchange", followAnchor);
}

function setupNavigation() {
  const header = document.querySelector(".site-header");
  const nav = header.querySelector("nav");
  const menu = header.querySelector(".menu");
  const narrow = matchMedia("(max-width: 860px)");
  const links = [...nav.querySelectorAll("a")];
  const sections = links.map(link => document.querySelector(link.hash));

  function toggle(open) {
    menu.setAttribute("aria-expanded", String(open));
    nav.hidden = narrow.matches && !open;
  }

  function resize() {
    menu.hidden = !narrow.matches;
    toggle(false);
  }

  // 1. 收起菜单不阻断页内链接和焦点移动。
  resize();
  narrow.addEventListener("change", resize);
  menu.addEventListener("click", () => {
    toggle(nav.hidden);
    if (!nav.hidden) links[0].focus();
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && narrow.matches && !nav.hidden) {
      toggle(false);
      menu.focus();
    }
  });
  for (const type of ["click", "focusin"]) {
    document.addEventListener(type, event => {
      if (!header.contains(event.target) || (type === "click" && event.target.closest("a"))) toggle(false);
    });
  }

  function openComparison() {
    if (location.hash === "#compare") document.getElementById("compare").open = true;
  }
  openComparison();
  window.addEventListener("hashchange", openComparison);

  // 2. 按阅读位置标出当前章节。
  let active;
  function highlight() {
    const next = sections.findIndex(section => {
      const { top, bottom } = section.getBoundingClientRect();
      return top <= 140 && bottom > 140;
    });
    if (next === active) return;
    links[active]?.removeAttribute("aria-current");
    links[next]?.setAttribute("aria-current", "location");
    active = next;
  }
  window.addEventListener("scroll", highlight, { passive: true });
  highlight();
}

setupMotion();
setupCopy();
for (const section of document.querySelectorAll(".switcher")) setupSwitcher(section);
setupNavigation();
