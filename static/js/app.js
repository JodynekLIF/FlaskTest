// ─────────────────────────── Archiver — frontend ───────────────────────────
// Komunikuje s Flask backendem přes /api/* endpointy.

const AVATAR_COLORS = {
  "KŠ": "#1a1612",
  "JN": "#9a3a1f",
  "TM": "#3a4a6a",
  default: "#5a6b3a",
};

const state = {
  section: 1,
  filter: "all",
  query: "",
  selectedId: null,
  items: [],
};

// ─────────────── API ───────────────
async function api(path, opts = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...opts,
  });
  if (res.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!res.ok && res.status !== 204) {
    const err = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(err.error || "Chyba serveru");
  }
  if (res.status === 204) return null;
  return res.json();
}

async function fetchItems() {
  const params = new URLSearchParams();
  params.set("section", state.section);
  if (state.filter !== "all") params.set("status", state.filter);
  if (state.query) params.set("q", state.query);
  state.items = await api(`/api/items?${params.toString()}`);
  if (!state.items.find(it => it.id === state.selectedId)) {
    state.selectedId = state.items[0]?.id ?? null;
  }
  render();
}

async function refreshCounts() {
  const sections = await api("/api/sections");
  sections.forEach(s => {
    const el = document.querySelector(`.menu-item[data-section="${s.id}"] .menu-meta`);
    if (el) el.textContent = s.count;
  });
}

// ─────────────── render ───────────────
const list      = document.getElementById("list");
const cVisible  = document.getElementById("cVisible");
const cActive   = document.getElementById("cActive");

function avatarFor(initials) {
  const c = AVATAR_COLORS[initials] || AVATAR_COLORS.default;
  return `<span class="a" style="background:${c}">${escapeHtml(initials)}</span>`;
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

function render() {
  const visible = state.items;

  if (!visible.length) {
    list.innerHTML = `<div class="list-empty">V této sekci zatím nic není.</div>`;
  } else {
    list.innerHTML = visible.map((it, i) => `
      <article class="row ${it.id === state.selectedId ? "is-selected" : ""}" data-id="${it.id}">
        <div class="idx">${String(i + 1).padStart(2, "0")}</div>
        <div class="title">
          <strong>${escapeHtml(it.title)}</strong>
          <span>${escapeHtml(it.sub || "")}</span>
        </div>
        <div class="tag t-${it.tagN}">${escapeHtml(it.tag)}</div>
        <div class="avatars">${(it.who || []).map(avatarFor).join("")}</div>
        <div class="meta">${escapeHtml(it.date || "")}</div>
      </article>
    `).join("");
  }

  cVisible.textContent = visible.length;
  cActive.textContent  = visible.filter(v => v.status !== "done").length;

  list.querySelectorAll(".row").forEach(r => {
    r.addEventListener("click", () => {
      state.selectedId = Number(r.dataset.id);
      render();
    });
  });
}

// ─────────────── menu ───────────────
document.querySelectorAll(".menu-item").forEach(mi => {
  mi.addEventListener("click", () => {
    document.querySelectorAll(".menu-item").forEach(m => m.classList.remove("is-active"));
    mi.classList.add("is-active");
    state.section = Number(mi.dataset.section);
    state.selectedId = null;
    fetchItems();
  });
});

// ─────────────── pills (filter) ───────────────
document.querySelectorAll(".pill").forEach(p => {
  p.addEventListener("click", () => {
    document.querySelectorAll(".pill").forEach(x => x.classList.remove("is-active"));
    p.classList.add("is-active");
    state.filter = p.dataset.filter;
    fetchItems();
  });
});

// ─────────────── search ───────────────
const qInput = document.getElementById("q");
let qTimer;
qInput.addEventListener("input", e => {
  clearTimeout(qTimer);
  qTimer = setTimeout(() => {
    state.query = e.target.value;
    fetchItems();
  }, 120);
});

window.addEventListener("keydown", e => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    qInput.focus();
  }
});

// ─────────────── new-item dialog ───────────────
const dialog   = document.getElementById("newDialog");
const newForm  = document.getElementById("newForm");
const dlgCancel = document.getElementById("dlgCancel");

function openDialog() {
  newForm.reset();
  newForm.elements.section.value = state.section;
  dialog.showModal();
  setTimeout(() => newForm.elements.title.focus(), 50);
}

document.getElementById("addBtn")?.addEventListener("click", openDialog);
document.getElementById("addBtn2")?.addEventListener("click", openDialog);
dlgCancel.addEventListener("click", () => dialog.close());

newForm.addEventListener("submit", async e => {
  e.preventDefault();
  const fd = new FormData(newForm);
  const section = Number(fd.get("section"));
  // odvození tagu podle sekce (1=Návrh, 2=Komponenta, 3=Revize, 4=Archiv)
  const tagMap = { 1: "Návrh", 2: "Komponenta", 3: "Revize", 4: "Archiv" };
  const payload = {
    title:   fd.get("title"),
    sub:     fd.get("sub"),
    section,
    status:  fd.get("status"),
    tag:     tagMap[section] || "Návrh",
    tagN:    section,
    who:     ["KŠ"],
  };
  try {
    const created = await api("/api/items", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    dialog.close();
    // přepneme se na sekci nově vytvořené položky
    if (state.section !== section) {
      document.querySelectorAll(".menu-item").forEach(m => m.classList.remove("is-active"));
      document.querySelector(`.menu-item[data-section="${section}"]`)?.classList.add("is-active");
      state.section = section;
    }
    state.selectedId = created.id;
    await fetchItems();
    await refreshCounts();
  } catch (err) {
    alert("Nepodařilo se vytvořit položku: " + err.message);
  }
});

// ─────────────── user menu dropdown ───────────────
const userMenu = document.getElementById("userMenu");
if (userMenu) {
  const av = document.getElementById("userAvatar");
  av.addEventListener("click", e => {
    e.stopPropagation();
    userMenu.classList.toggle("is-open");
  });
  document.addEventListener("click", () => userMenu.classList.remove("is-open"));
}

// ─────────────── init ───────────────
fetchItems();
