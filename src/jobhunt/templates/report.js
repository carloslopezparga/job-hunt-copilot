"use strict";
(() => {
  const all = (selector, from = document) => [...from.querySelectorAll(selector)];
  const one = (selector) => document.querySelector(selector);
  const root = document.documentElement;
  root.classList.add("js");

  const list = one(".offers");
  if (!list) return;
  const items = all("li", list);
  const wide = matchMedia("(min-width: 60rem)");
  const say = (text) => { one("#said").textContent = text; };

  // Which posting is open. The address says it; on a wide screen there is always one.
  const show = () => {
    const visible = items.filter((item) => !item.hidden);
    const wanted = decodeURIComponent(location.hash.slice(1));
    const target = wanted.startsWith("offer-") && document.getElementById(wanted);
    const first = wide.matches && visible[0] && document.getElementById(`offer-${visible[0].dataset.id}`);
    const open = target || first || null;
    all("article").forEach((article) => article.classList.toggle("on", article === open));
    items.forEach((item) => {
      const link = item.firstElementChild;
      if (!open || open.id !== `offer-${item.dataset.id}`) return link.removeAttribute("aria-current");
      link.setAttribute("aria-current", "true");
      if (target && wide.matches) link.scrollIntoView({ block: "nearest" });
    });
  };
  addEventListener("hashchange", () => {
    show();
    const title = one("article:target h2");
    if (title) { scrollTo(0, 0); title.focus({ preventScroll: true }); }
  });
  wide.addEventListener("change", show);

  // Search, state, score and order.
  const search = one("#search"), state = one("#state"), order = one("#order"), bins = all(".bin");
  const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  items.forEach((item) => { item.plain = plain(item.dataset.text); });
  const filter = () => {
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    const bin = bins.find((button) => button.getAttribute("aria-pressed") === "true");
    let shown = 0;
    items.forEach((item) => {
      const score = Number(item.dataset.score);
      item.hidden = !(words.every((word) => item.plain.includes(word))
        && (!state.value || item.dataset.state === state.value)
        && (!bin || (score >= Number(bin.dataset.from) && score <= Number(bin.dataset.to))));
      if (!item.hidden) shown += 1;
    });
    one("#count").textContent = shown === items.length ? "" : `Showing ${shown} of ${items.length}`;
    show();
  };
  const sort = () => {
    const by = order.value === "posted"
      ? (a, b) => b.dataset.posted.localeCompare(a.dataset.posted) || b.dataset.score - a.dataset.score
      : (a, b) => b.dataset.score - a.dataset.score || a.dataset.id - b.dataset.id;
    list.append(...items.sort(by));
    show();
  };
  one(".tools").addEventListener("submit", (event) => event.preventDefault());
  search.addEventListener("input", filter);
  state.addEventListener("change", filter);
  order.addEventListener("change", sort);
  bins.forEach((button) => button.addEventListener("click", () => {
    const on = button.getAttribute("aria-pressed") !== "true";
    bins.forEach((other) => other.setAttribute("aria-pressed", String(on && other === button)));
    filter();
  }));

  // Copy a draft or a command.
  const copy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
    } catch {                                   // some browsers refuse it in a file
      const box = Object.assign(document.createElement("textarea"), { value: text });
      document.body.append(box);
      box.select();
      document.execCommand("copy");
      box.remove();
    }
  };
  all(".copy").forEach((button) => {
    const words = button.textContent;
    button.addEventListener("click", async () => {
      const { copy: text, fromId } = button.dataset;
      await copy(text ?? document.getElementById(fromId).textContent);
      button.textContent = "Copied";
      say("Copied");
      setTimeout(() => { button.textContent = words; say(""); }, 1600);
    });
  });

  // The checklist is remembered in this browser, and nowhere else.
  all("[data-check]").forEach((box) => {
    const key = `jobhunt:${box.dataset.check}`;
    try { box.checked = localStorage.getItem(key) === "1"; } catch { /* private window */ }
    box.addEventListener("change", () => {
      try { localStorage.setItem(key, box.checked ? "1" : "0"); } catch { /* private window */ }
    });
  });

  show();
})();
