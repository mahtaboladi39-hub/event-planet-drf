(() => {
  const API = "/api/v1";
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const state = { events: [], filter: "all", query: "", user: null, token: localStorage.getItem("eventplanet-token"), authMode: "login", registrations: [] };
  const colors = ["coral", "green", "lilac", "blue", "yellow", "pink"];
  const statusFa = { DRAFT: "پیش‌نویس", PUBLISHED: "در حال ثبت‌نام", CLOSED: "ثبت‌نام بسته", FINISHED: "برگزارشده" };

  async function request(path, options = {}) {
    const headers = { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(state.token ? { Authorization: `Token ${state.token}` } : {}), ...options.headers };
    const response = await fetch(`${API}${path}`, { ...options, headers });
    if (response.status === 204) return null;
    const text = await response.text();
    let data = {};
    try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text || "پاسخ سرور قابل خواندن نبود." }; }
    if (!response.ok) {
      if (response.status === 401) signOut(false);
      const message = typeof data === "string" ? data : Object.entries(data).map(([key, value]) => `${key === "detail" ? "" : `${key}: `}${Array.isArray(value) ? value.join("، ") : typeof value === "object" && value ? JSON.stringify(value) : value}`).join(" · ");
      throw new Error(message || "درخواست انجام نشد. دوباره تلاش کن.");
    }
    return data;
  }
  function rows(data) { return Array.isArray(data) ? data : data.results || []; }
  function escapeHTML(value = "") { return String(value).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]); }
  function dateParts(value) {
    if (!value) return { day: "--", month: "به‌زودی", full: "زمان اعلام نشده" };
    const date = new Date(value);
    return { day: new Intl.DateTimeFormat("fa-IR", { day: "2-digit" }).format(date), month: new Intl.DateTimeFormat("fa-IR", { month: "short" }).format(date), full: new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeStyle: "short" }).format(date) };
  }
  function category(event) {
    const text = `${event.title} ${event.description}`.toLowerCase();
    if (/کد|فناوری|تکنولوژی|طراحی|استارت|برنامه|دیجیتال|tech|design|code/i.test(text)) return "فناوری و خلاقیت";
    if (/هنر|موسیقی|فیلم|کتاب|عکاس|نقاش|فرهنگ|art|music/i.test(text)) return "هنر و فرهنگ";
    if (/ورزش|دویدن|طبیعت|پیاده|کوهنورد|سلامت|sport|yoga/i.test(text)) return "زندگی و تجربه";
    return "دورهمی و گفت‌وگو";
  }
  function toast(message) { const el = $("#toast"); el.textContent = message; el.classList.add("show"); clearTimeout(toast.timer); toast.timer = setTimeout(() => el.classList.remove("show"), 3000); }
  function openModal(id) { const modal = $(`#${id}`); modal.hidden = false; document.body.style.overflow = "hidden"; $("input,textarea,select", modal)?.focus(); }
  function closeModal(id) { $(`#${id}`).hidden = true; document.body.style.overflow = ""; }
  function setAuthMode(mode) {
    state.authMode = mode;
    $$(".auth-tab").forEach(tab => tab.classList.toggle("active", tab.dataset.authMode === mode));
    $("#nameField").hidden = mode !== "register"; $("#roleField").hidden = mode !== "register";
    $("#authSubmit").innerHTML = mode === "register" ? "ساخت حساب <span>←</span>" : "ورود به حساب <span>←</span>";
    $("#authMessage").textContent = "";
    $("#authForm [name=password]").autocomplete = mode === "register" ? "new-password" : "current-password";
  }
  function updateHeader() {
    $("#authOpen").hidden = Boolean(state.user); $("#accountButton").hidden = !state.user; $("#myEventsBtn").hidden = !state.user;
    if (state.user) { $("#accountButton").textContent = (state.user.name || state.user.email || "?").trim().charAt(0).toLocaleUpperCase("fa-IR"); $("#accountButton").title = `${state.user.name || state.user.email} — برای خروج کلیک کن`; }
  }
  function signOut(notify = true) { state.user = null; state.token = null; state.registrations = []; localStorage.removeItem("eventplanet-token"); updateHeader(); $("#dashboard").hidden = true; if (notify) toast("از حسابت خارج شدی."); }
  async function loadEvents() {
    const grid = $("#eventGrid");
    try { const data = await request("/events/"); state.events = rows(data); drawEvents(); }
    catch (error) { grid.innerHTML = `<div class="loading-card"><p>${escapeHTML(error.message)}<br><button class="row-action" id="retryEvents">تلاش دوباره</button></p></div>`; $("#retryEvents")?.addEventListener("click", loadEvents); $("#eventCount").textContent = "اتصال به رویدادها برقرار نشد"; }
  }
  function drawEvents() {
    const query = state.query.trim().toLocaleLowerCase("fa-IR");
    const events = state.events.filter(event => (!query || `${event.title} ${event.description} ${category(event)}`.toLocaleLowerCase("fa-IR").includes(query)) && (state.filter !== "soon" || new Date(event.start_at) > new Date()));
    $("#eventCount").textContent = `${new Intl.NumberFormat("fa-IR").format(events.length)} رویداد پیدا شد`;
    $("#emptyState").hidden = events.length !== 0;
    if (!events.length) { $("#eventGrid").innerHTML = ""; return; }
    $("#eventGrid").innerHTML = events.map((event, index) => {
      const date = dateParts(event.start_at); const full = dateParts(event.end_at).full;
      const description = event.description || "یک قرار تازه با آدم‌های هم‌فکر؛ جزئیات بیشتر را از برگزارکننده بپرس.";
      const isFull = Number(event.capacity) < 1;
      return `<article class="event-card" style="animation-delay:${index * 55}ms"><div class="card-art ${colors[index % colors.length]}" data-number="${String(index + 1).padStart(2, "0")}"><span class="event-type">${escapeHTML(category(event))}</span><span class="event-date">${escapeHTML(date.day)} · ${escapeHTML(date.month)}</span></div><div class="card-body"><h3 class="card-title">${escapeHTML(event.title)}</h3><p class="card-desc">${escapeHTML(description)}</p><div class="card-meta"><span>◷ <b>${escapeHTML(date.full)}</b></span><button class="card-action" data-event-id="${event.id}" ${isFull ? "disabled" : ""}>${state.user?.role === "ORGANIZER" ? "جزئیات ↗" : "ثبت‌نام ↗"}</button></div></div></article>`;
    }).join("");
    $$(".card-action", $("#eventGrid")).forEach(button => button.addEventListener("click", () => state.user?.role === "ORGANIZER" ? toast("رویدادهای خودت را از میز کار مدیریت کن.") : registerEvent(button.dataset.eventId)));
  }
  async function registerEvent(id) {
    if (!state.user) { openModal("authModal"); toast("برای ثبت‌نام اول وارد حسابت شو."); return; }
    if (state.user.role !== "PARTICIPANT") { toast("ثبت‌نام رویداد برای حساب شرکت‌کننده است."); return; }
    try { await request(`/events/${id}/register/`, { method: "POST", body: "{}" }); toast("ثبت‌نامت انجام شد؛ منتظرت هستیم! 🎉"); await loadMyEvents(); }
    catch (error) { toast(error.message); }
  }
  async function loadMyEvents() {
    if (!state.user) return;
    $("#dashboard").hidden = false;
    $("#dashboardTitle").textContent = state.user.role === "ORGANIZER" ? "رویدادهایی که ساخته‌ای" : "قرارهایی که انتخاب کردی";
    $("#createEventBtn").hidden = state.user.role !== "ORGANIZER";
    const content = $("#dashboardContent"); content.innerHTML = '<div class="loading-card"><span class="loader"></span></div>';
    try {
      const list = rows(await request(state.user.role === "ORGANIZER" ? "/organizer/events/" : "/registrations/"));
      if (state.user.role !== "ORGANIZER") state.registrations = list;
      if (!list.length) { content.innerHTML = `<div class="dashboard-empty">${state.user.role === "ORGANIZER" ? "هنوز رویدادی نساخته‌ای؛ اولین قرار را تو شروع کن." : "هنوز برای رویدادی ثبت‌نام نکرده‌ای."}</div>`; return; }
      content.innerHTML = `<div class="dashboard-list">${list.map(item => {
        const event = state.user.role === "ORGANIZER" ? item : { title: item.event_title, start_at: item.registered_at, status: item.status };
        const date = dateParts(event.start_at); const status = state.user.role === "ORGANIZER" ? item.status : item.status;
        const actions = state.user.role === "ORGANIZER" ? organizerAction(item) : item.status === "REGISTERED" ? `<button class="row-action" data-cancel="${item.id}">لغو ثبت‌نام</button>` : "";
        return `<div class="dashboard-row"><div><h3>${escapeHTML(event.title)}</h3><p>${escapeHTML(date.full)}</p></div><span class="status-tag ${status === "PUBLISHED" || status === "REGISTERED" ? "status-published" : status === "CLOSED" || status === "CANCELLED" ? "status-closed" : ""}">${escapeHTML(statusFa[status] || (status === "REGISTERED" ? "ثبت‌نام شده" : "لغوشده"))}</span>${actions}</div>`;
      }).join("")}</div>`;
      $$("[data-cancel]", content).forEach(button => button.addEventListener("click", () => cancelRegistration(button.dataset.cancel)));
      $$("[data-publish]", content).forEach(button => button.addEventListener("click", () => publishEvent(button.dataset.publish)));
    } catch (error) { content.innerHTML = `<div class="dashboard-empty">${escapeHTML(error.message)}</div>`; }
  }
  function organizerAction(event) {
    if (event.status === "DRAFT") return `<button class="row-action" data-publish="${event.id}">انتشار رویداد ↗</button>`;
    if (event.status === "PUBLISHED") return `<button class="row-action" data-publish="${event.id}" data-next="CLOSED">بستن ثبت‌نام</button>`;
    if (event.status === "CLOSED") return `<button class="row-action" data-publish="${event.id}" data-next="FINISHED">پایان رویداد</button>`;
    return "";
  }
  async function publishEvent(id) {
    const button = $(`[data-publish="${id}"]`); const next = button?.dataset.next || "PUBLISHED";
    try { await request(`/organizer/events/${id}/transition/`, { method: "POST", body: JSON.stringify({ to: next }) }); toast(`وضعیت رویداد: ${statusFa[next]}`); await loadMyEvents(); await loadEvents(); }
    catch (error) { toast(error.message); }
  }
  async function cancelRegistration(id) {
    try { await request(`/registrations/${id}/`, { method: "DELETE" }); toast("ثبت‌نام لغو شد."); await loadMyEvents(); }
    catch (error) { toast(error.message); }
  }
  async function authenticate(form) {
    const message = $("#authMessage"); const submit = $("#authSubmit"); const values = Object.fromEntries(new FormData(form));
    message.textContent = ""; submit.disabled = true;
    try {
      if (state.authMode === "register") {
        await request("/auth/register/", { method: "POST", body: JSON.stringify(values) });
      }
      const login = await request("/auth/login/", { method: "POST", body: JSON.stringify({ username: values.email, password: values.password }) });
      state.token = login.token; localStorage.setItem("eventplanet-token", login.token); state.user = await request("/auth/me/"); updateHeader(); closeModal("authModal"); form.reset();
      toast(state.authMode === "register" ? "حسابت ساخته شد، خوش اومدی!" : `خوش اومدی ${state.user.name || ""}`); drawEvents();
      if (state.user.role === "ORGANIZER") await loadMyEvents();
    } catch (error) { message.textContent = error.message; }
    finally { submit.disabled = false; }
  }
  async function createEvent(form) {
    const message = $("#eventMessage"); const values = Object.fromEntries(new FormData(form));
    values.capacity = Number(values.capacity); values.start_at = new Date(values.start_at).toISOString(); values.end_at = new Date(values.end_at).toISOString(); message.textContent = "";
    try { await request("/organizer/events/", { method: "POST", body: JSON.stringify(values) }); form.reset(); $("[name=capacity]", form).value = 30; closeModal("eventModal"); toast("پیش‌نویس رویدادت ساخته شد."); await loadMyEvents(); }
    catch (error) { message.textContent = error.message; }
  }
  async function restoreSession() {
    if (!state.token) return;
    try { state.user = await request("/auth/me/"); updateHeader(); }
    catch { signOut(false); }
  }
  $("#searchInput").addEventListener("input", event => { state.query = event.target.value; drawEvents(); });
  $$(".filter-pill").forEach(button => button.addEventListener("click", () => { state.filter = button.dataset.filter; $$(".filter-pill").forEach(item => item.classList.toggle("selected", item === button)); drawEvents(); }));
  $("#authOpen").addEventListener("click", () => { setAuthMode("login"); openModal("authModal"); });
  $$(".auth-tab").forEach(button => button.addEventListener("click", () => setAuthMode(button.dataset.authMode)));
  $("#authForm").addEventListener("submit", event => { event.preventDefault(); authenticate(event.currentTarget); });
  $("#eventForm").addEventListener("submit", event => { event.preventDefault(); createEvent(event.currentTarget); });
  $("#organizerCta").addEventListener("click", () => { if (!state.user) { setAuthMode("register"); $("#roleField").hidden = false; $("[name=role]").value = "ORGANIZER"; openModal("authModal"); } else if (state.user.role === "ORGANIZER") openModal("eventModal"); else toast("برای ساخت رویداد با حساب برگزارکننده وارد شو."); });
  $("#createEventBtn").addEventListener("click", () => openModal("eventModal"));
  $("#myEventsBtn").addEventListener("click", () => { loadMyEvents(); $("#dashboard").scrollIntoView({ behavior: "smooth" }); });
  $("#accountButton").addEventListener("click", () => signOut());
  $$("[data-close]").forEach(button => button.addEventListener("click", () => closeModal(button.dataset.close)));
  $$(".modal-backdrop").forEach(backdrop => backdrop.addEventListener("click", event => { if (event.target === backdrop) closeModal(backdrop.id); }));
  document.addEventListener("keydown", event => { if (event.key === "Escape") $$(".modal-backdrop").forEach(modal => { if (!modal.hidden) closeModal(modal.id); }); });
  restoreSession().then(loadEvents);
})();
