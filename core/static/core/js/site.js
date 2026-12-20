(() => {
  const API = "/api/v1";
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const state = { events: [], finishedEvents: [], filter: "all", categoryFilter: "all", query: "", user: null, token: localStorage.getItem("eventplanet-token"), authMode: "login", registrations: [], editingEvent: null };
  const categoryLabels = { EDUCATION: "آموزش و کارگاه", TECHNOLOGY: "فناوری و خلاقیت", ART_CULTURE: "هنر و فرهنگ", SPORTS: "ورزش و سلامت", BUSINESS: "کسب‌وکار و شبکه‌سازی", ENTERTAINMENT: "سرگرمی و دورهمی", OTHER: "سایر" };
  const colors = ["coral", "green", "lilac", "blue", "yellow", "pink"];
  const jalaliFormatter = new Intl.DateTimeFormat("en-US-u-ca-persian-nu-latn", { year: "numeric", month: "numeric", day: "numeric", timeZone: "UTC" });
  const localJalaliFormatter = new Intl.DateTimeFormat("en-US-u-ca-persian-nu-latn", { year: "numeric", month: "numeric", day: "numeric" });
  const eventGrid = $("#eventGrid");
  eventGrid?.addEventListener("click", event => {
    const card = event.target.closest("[data-event-card]");
    if (card && !event.target.closest("button")) showPublicEvent(card.dataset.eventCard);
  });
  eventGrid?.addEventListener("keydown", event => {
    const card = event.target.closest("[data-event-card]");
    if (card && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      showPublicEvent(card.dataset.eventCard);
    }
  });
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
  const canOrganize = user => Boolean(user?.is_organizer || user?.role === "ORGANIZER");
  function escapeHTML(value = "") { return String(value).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]); }
  function dateParts(value) {
    if (!value) return { day: "--", month: "به‌زودی", full: "زمان اعلام نشده" };
    const date = new Date(value);
    return { day: new Intl.DateTimeFormat("fa-IR", { day: "2-digit" }).format(date), month: new Intl.DateTimeFormat("fa-IR", { month: "short" }).format(date), full: new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium", timeStyle: "short" }).format(date) };
  }
  function localDateTime(value) {
    const date = new Date(value);
    const parts = Object.fromEntries(localJalaliFormatter.formatToParts(date).map(part => [part.type, Number(part.value)]));
    const pad = number => String(number).padStart(2, "0");
    return `${parts.year}/${pad(parts.month)}/${pad(parts.day)} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }
  function isoDateTime(value, label) {
    const digits = String(value || "").replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit))).replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit))).trim();
    const match = digits.match(/^(\d{4})[\/-](\d{1,2})[\/-](\d{1,2})[ T،]+(\d{1,2}):(\d{2})$/);
    if (!match) throw new Error(`${label} را به شکل شمسی «۱۴۰۵/۰۹/۲۸ ۱۴:۳۰» وارد کن.`);
    const [, yearText, monthText, dayText, hourText, minuteText] = match;
    const jalali = [Number(yearText), Number(monthText), Number(dayText)];
    const [hour, minute] = [Number(hourText), Number(minuteText)];
    if (jalali[1] < 1 || jalali[1] > 12 || jalali[2] < 1 || jalali[2] > 31 || hour > 23 || minute > 59) throw new Error(`${label} معتبر نیست؛ تاریخ و ساعت را بررسی کن.`);
    const key = parts => `${parts.year}-${String(parts.month).padStart(2, "0")}-${String(parts.day).padStart(2, "0")}`;
    const target = `${jalali[0]}-${String(jalali[1]).padStart(2, "0")}-${String(jalali[2]).padStart(2, "0")}`;
    let low = Date.UTC(jalali[0] + 621, 0, 1) / 86400000;
    let high = Date.UTC(jalali[0] + 623, 0, 1) / 86400000;
    while (low < high) {
      const mid = Math.floor((low + high) / 2);
      const parts = Object.fromEntries(jalaliFormatter.formatToParts(new Date(mid * 86400000)).map(part => [part.type, Number(part.value)]));
      if (key(parts) < target) low = mid + 1;
      else high = mid;
    }
    const dayParts = Object.fromEntries(jalaliFormatter.formatToParts(new Date(low * 86400000)).map(part => [part.type, Number(part.value)]));
    if (key(dayParts) !== target) throw new Error(`${label} معتبر نیست؛ روز واردشده در این ماه وجود ندارد.`);
    const gregorian = new Date(low * 86400000);
    const date = new Date(gregorian.getUTCFullYear(), gregorian.getUTCMonth(), gregorian.getUTCDate(), hour, minute);
    if (Number.isNaN(date.getTime())) throw new Error(`${label} معتبر نیست؛ تاریخ و ساعت را بررسی کن.`);
    return date.toISOString();
  }
  function category(event) {
    return categoryLabels[event.category] || categoryLabels.OTHER;
  }
  function toast(message) { const el = $("#toast"); el.textContent = message; el.classList.add("show"); clearTimeout(toast.timer); toast.timer = setTimeout(() => el.classList.remove("show"), 3000); }
  function openModal(id) { const modal = $(`#${id}`); modal.hidden = false; document.body.style.overflow = "hidden"; $("input,textarea,select", modal)?.focus(); }
  function closeModal(id) { $(`#${id}`).hidden = true; document.body.style.overflow = ""; }
  function setAuthMode(mode) {
    state.authMode = mode;
    $$(".auth-tab").forEach(tab => tab.classList.toggle("active", tab.dataset.authMode === mode));
    $("#nameField").hidden = mode !== "register"; $("#roleField").hidden = false;
    $("#authSubmit").innerHTML = mode === "register" ? "ساخت حساب <span>←</span>" : "ورود به حساب <span>←</span>";
    $("#authMessage").textContent = "";
    $("#authForm [name=password]").autocomplete = mode === "register" ? "new-password" : "current-password";
  }
  function updateHeader() {
    $("#authOpen").hidden = Boolean(state.user); $("#accountButton").hidden = !state.user; $("#myEventsBtn").hidden = !state.user;
    $("#myEventsBtn").textContent = canOrganize(state.user) ? "مدیریت رویدادها" : "رویدادهای من";
    if (state.user) { $("#accountButton").textContent = (state.user.name || state.user.email || "?").trim().charAt(0).toLocaleUpperCase("fa-IR"); $("#accountButton").title = `${state.user.name || state.user.email} — برای خروج کلیک کن`; }
  }
  function signOut(notify = true) { state.user = null; state.token = null; state.registrations = []; localStorage.removeItem("eventplanet-token"); updateHeader(); $("#dashboard").hidden = true; if (notify) toast("از حسابت خارج شدی."); }
  async function loadEvents() {
    const grid = $("#eventGrid");
    try { const data = await request("/events/"); state.events = rows(data); drawEvents(); }
    catch (error) { grid.innerHTML = `<div class="loading-card"><p>${escapeHTML(error.message)}<br><button class="row-action" id="retryEvents">تلاش دوباره</button></p></div>`; $("#retryEvents")?.addEventListener("click", loadEvents); $("#eventCount").textContent = "اتصال به رویدادها برقرار نشد"; }
  }
  async function loadFinishedEvents() {
    const grid = $("#pastEventGrid");
    try {
      let data = await request("/events/finished/");
      const events = rows(data);
      while (data.next) {
        const next = new URL(data.next);
        data = await request(`${next.pathname.replace(/^\/api\/v1/, "")}${next.search}`);
        events.push(...rows(data));
      }
      state.finishedEvents = events;
      $("#pastEventEmpty").hidden = events.length > 0;
      grid.innerHTML = events.map((event, index) => {
        const date = dateParts(event.start_at);
        return `<article class="event-card past-event-card" style="animation-delay:${index * 45}ms"><div class="card-art ${colors[index % colors.length]}" data-number="${String(index + 1).padStart(2, "0")}"><span class="event-type">${escapeHTML(category(event))}</span><span class="event-date">پایان‌یافته</span></div><div class="card-body"><h3 class="card-title">${escapeHTML(event.title)}</h3><p class="card-organizer">برگزارکننده: ${escapeHTML(event.organizer?.name || "ایونت پلنت")}</p><p class="card-desc">${escapeHTML(event.description || "این رویداد برگزار شده است.")}</p><div class="card-meta"><span>◷ <b>${escapeHTML(date.full)}</b></span><span class="card-actions"><button class="card-action" data-finished-details="${event.id}">جزئیات</button><button class="card-action" data-public-reviews="${event.id}" data-title="${escapeHTML(event.title)}">دیدن نظرها</button></span></div></div></article>`;
      }).join("");
    } catch (error) {
      grid.innerHTML = `<div class="loading-card"><p>${escapeHTML(error.message)}</p></div>`;
      $("#pastEventEmpty").hidden = true;
    }
  }
  async function showPublicReviews(eventId, title) {
    try {
      const feedback = rows(await request(`/events/${eventId}/reviews/`));
      const content = feedback.length ? `<div class="manage-list">${feedback.map(item => `<article class="manage-item feedback-item"><div><b><span class="rating-stars">${"★".repeat(item.rating)}${"☆".repeat(5 - item.rating)}</span></b><small>${escapeHTML(item.comment)}<br>${escapeHTML(dateParts(item.created_at).full)}</small></div></article>`).join("")}</div>` : '<p class="subtle-note">هنوز نظری برای این رویداد ثبت نشده.</p>';
      showManage(`نظرهای ${title}`, content, "تجربهٔ شرکت‌کنندگان · رویداد برگزارشده");
    } catch (error) { toast(error.message); }
  }
  async function showFinishedEventDetails(eventId) {
    const event = state.finishedEvents.find(item => String(item.id) === String(eventId));
    if (!event) { toast("جزئیات رویداد پیدا نشد."); return; }
    try {
      const reviews = rows(await request(`/events/${event.id}/reviews/`));
      const stages = event.stages?.length ? `<h3 class="manage-subtitle">برنامهٔ رویداد</h3><div class="manage-list">${event.stages.map(stage => `<article class="manage-item"><div><b>${escapeHTML(stage.order)}. ${escapeHTML(stage.title)}</b><small>${escapeHTML(dateParts(stage.start_at).full)}</small></div></article>`).join("")}</div>` : "";
      const reviewList = reviews.length ? `<h3 class="manage-subtitle">نظر شرکت‌کنندگان</h3><div class="manage-list">${reviews.map(item => `<article class="manage-item feedback-item"><div><b><span class="rating-stars">${"★".repeat(item.rating)}${"☆".repeat(5 - item.rating)}</span></b><small>${escapeHTML(item.comment || "بدون توضیح") }<br>${escapeHTML(dateParts(item.created_at).full)}</small></div></article>`).join("")}</div>` : '<p class="subtle-note">هنوز نظری برای این رویداد ثبت نشده.</p>';
      const detail = `<p class="event-detail-description">${escapeHTML(event.description || "توضیحی برای این رویداد نوشته نشده است.")}</p><div class="event-detail-meta"><span>◷ شروع: ${escapeHTML(dateParts(event.start_at).full)}</span><span>◷ پایان: ${escapeHTML(dateParts(event.end_at).full)}</span><span>⌂ ظرفیت ${escapeHTML(event.capacity)} نفر</span><span>دسته‌بندی: ${escapeHTML(category(event))}</span><span>برگزارکننده: ${escapeHTML(event.organizer?.name || "Event Planet")}</span></div>${stages}${reviewList}`;
      showManage(event.title, detail, "جزئیات رویداد برگزارشده");
    } catch (error) { toast(error.message); }
  }
  function drawEvents() {
    const query = state.query.trim().toLocaleLowerCase("fa-IR");
    const events = state.events.filter(event => (!query || `${event.title} ${event.description} ${category(event)}`.toLocaleLowerCase("fa-IR").includes(query)) && (state.filter !== "soon" || new Date(event.start_at) > new Date()) && (state.categoryFilter === "all" || event.category === state.categoryFilter));
    $("#eventCount").textContent = `${new Intl.NumberFormat("fa-IR").format(events.length)} رویداد پیدا شد`;
    $("#emptyState").hidden = events.length !== 0;
    if (!events.length) { $("#eventGrid").innerHTML = ""; return; }
    $("#eventGrid").innerHTML = events.map((event, index) => {
      const date = dateParts(event.start_at); const full = dateParts(event.end_at).full;
      const description = event.description || "یک قرار تازه با آدم‌های هم‌فکر؛ جزئیات بیشتر را از برگزارکننده بپرس.";
      return `<article class="event-card" data-event-card="${event.id}" tabindex="0" aria-label="${escapeHTML(event.title)}" style="animation-delay:${index * 55}ms"><div class="card-art ${colors[index % colors.length]}" data-number="${String(index + 1).padStart(2, "0")}"><span class="event-type">${escapeHTML(category(event))}</span><span class="event-date">${escapeHTML(date.day)} · ${escapeHTML(date.month)}</span></div><div class="card-body"><h3 class="card-title">${escapeHTML(event.title)}</h3><p class="card-organizer">برگزارکننده: ${escapeHTML(event.organizer?.name || "ایونت پلنت")}</p><p class="card-desc">${escapeHTML(description)}</p><div class="card-meta"><span>◷ <b>${escapeHTML(date.full)}</b></span><span class="card-actions"><button class="card-action" data-detail="${event.id}">جزئیات</button><button class="card-action" data-event-id="${event.id}">${state.user?.role === "ORGANIZER" ? "↗" : "ثبت‌نام ↗"}</button></span></div></div></article>`;
    }).join("");
    $$("[data-event-id]", $("#eventGrid")).forEach(button => button.addEventListener("click", () => state.user?.role === "ORGANIZER" ? toast("رویدادهای خودت را از میز کار مدیریت کن.") : registerEvent(button.dataset.eventId)));
    $$("[data-detail]", $("#eventGrid")).forEach(button => button.addEventListener("click", () => showPublicEvent(button.dataset.detail)));
  }
  async function registerEvent(id) {
    if (!state.user) { openModal("authModal"); toast("برای ثبت‌نام اول وارد حسابت شو."); return; }
    if (state.user.role !== "PARTICIPANT") { toast("ثبت‌نام رویداد برای حساب شرکت‌کننده است."); return; }
    const event = state.events.find(item => String(item.id) === String(id));
    let scope = "EVENT";
    let stage = null;
    if (event?.stages?.length) {
      const options = event.stages.map((item, index) => `${index + 2}) فقط مرحله ${item.order}: ${item.title}`).join("\n");
      const choice = window.prompt(`این رویداد چندمرحله‌ای است. عدد گزینه را وارد کن:\n1) ثبت‌نام در کل رویداد\n${options}`, "1");
      if (choice === null) return;
      const index = Number(choice) - 2;
      if (choice === "1") scope = "EVENT";
      else if (Number.isInteger(index) && event.stages[index]) { scope = "STAGE"; stage = event.stages[index].id; }
      else { toast("گزینه ثبت‌نام معتبر نیست."); return; }
    }
    try { await request(`/events/${id}/register/`, { method: "POST", body: JSON.stringify({ scope, stage }) }); toast(scope === "STAGE" ? "برای مرحله انتخاب‌شده ثبت‌نام شدی." : "ثبت‌نامت برای کل رویداد انجام شد؛ منتظرت هستیم! 🎉"); await loadMyEvents(); }
    catch (error) { toast(error.message); }
  }
  async function loadMyEvents() {
    if (!state.user) return;
    $("#dashboard").hidden = false;
    $("#dashboardTitle").textContent = canOrganize(state.user) ? "رویدادهایی که ساخته‌ای" : "قرارهایی که انتخاب کردی";
    $("#createEventBtn").hidden = !canOrganize(state.user);
    const content = $("#dashboardContent"); content.innerHTML = '<div class="loading-card"><span class="loader"></span></div>';
    try {
      const list = rows(await request(canOrganize(state.user) ? "/organizer/events/" : "/registrations/"));
      if (!canOrganize(state.user)) state.registrations = list;
      if (!list.length) { content.innerHTML = `<div class="dashboard-empty">${canOrganize(state.user) ? "هنوز رویدادی نساخته‌ای؛ اولین قرار را تو شروع کن." : "هنوز برای رویدادی ثبت‌نام نکرده‌ای."}</div>`; return; }
      content.innerHTML = `<div class="dashboard-list">${list.map(item => {
        const event = canOrganize(state.user) ? item : { title: item.event_title, start_at: item.registered_at, status: item.status };
        const date = dateParts(event.start_at); const status = canOrganize(state.user) ? item.status : item.status;
        const actions = canOrganize(state.user) ? organizerAction(item) : `<span class="row-actions">${item.status === "REGISTERED" ? `<button class="row-action" data-cancel="${item.id}">لغو ثبت‌نام</button>` : ""}${item.status === "REGISTERED" && item.event_status === "FINISHED" ? `<button class="row-action" data-feedback="${item.event}" data-title="${escapeHTML(item.event_title)}">ثبت نظر</button><button class="row-action" data-results="${item.event}" data-title="${escapeHTML(item.event_title)}">نتایج</button>` : ""}</span>`;
        return `<div class="dashboard-row"><div><h3>${escapeHTML(event.title)}</h3><p>${escapeHTML(date.full)}</p></div><span class="status-tag ${status === "PUBLISHED" || status === "REGISTERED" ? "status-published" : status === "CLOSED" || status === "CANCELLED" || status === "FINISHED" ? "status-closed" : ""}">${escapeHTML(statusFa[status] || (status === "REGISTERED" ? "ثبت‌نام شده" : "لغوشده"))}</span>${actions}</div>`;
      }).join("")}</div>`;
      $$("[data-cancel]", content).forEach(button => button.addEventListener("click", () => cancelRegistration(button.dataset.cancel)));
      $$("[data-publish]", content).forEach(button => button.addEventListener("click", () => publishEvent(button.dataset.publish)));
      $$("[data-edit]", content).forEach(button => button.addEventListener("click", () => editEvent(button.dataset.edit)));
      $$("[data-delete]", content).forEach(button => button.addEventListener("click", () => deleteEvent(button.dataset.delete)));
      $$("[data-stages]", content).forEach(button => button.addEventListener("click", () => manageStages(button.dataset.stages)));
      $$("[data-attributes]", content).forEach(button => button.addEventListener("click", () => manageAttributes(button.dataset.attributes)));
      $$("[data-participants]", content).forEach(button => button.addEventListener("click", () => showParticipants(button.dataset.participants)));
      $$("[data-feedback-list]", content).forEach(button => button.addEventListener("click", () => showFeedback(button.dataset.feedbackList)));
      $$("[data-results]", content).forEach(button => button.addEventListener("click", () => showResults(button.dataset.results, button.dataset.title)));
      $$("[data-feedback]", content).forEach(button => button.addEventListener("click", () => openFeedbackForm(button.dataset.feedback, button.dataset.title)));
    } catch (error) { content.innerHTML = `<div class="dashboard-empty">${escapeHTML(error.message)}</div>`; }
  }
  function organizerAction(event) {
    const transition = event.status === "DRAFT" ? `<button class="row-action" data-publish="${event.id}">انتشار</button>` : event.status === "PUBLISHED" ? `<button class="row-action" data-publish="${event.id}" data-next="CLOSED">بستن ثبت‌نام</button>` : event.status === "CLOSED" ? `<button class="row-action" data-publish="${event.id}" data-next="FINISHED">پایان رویداد</button>` : "";
    return `<span class="row-actions">${transition}<button class="row-action" data-edit="${event.id}">ویرایش</button><button class="row-action danger-action" data-delete="${event.id}">حذف</button><button class="row-action" data-stages="${event.id}">مرحله‌ها</button><button class="row-action" data-attributes="${event.id}">&#1608;&#1740;&#1688;&#1711;&#1740;&#8204;&#1607;&#1575;</button><button class="row-action" data-participants="${event.id}">شرکت‌کننده‌ها</button><button class="row-action" data-feedback-list="${event.id}">بازخوردها</button>${event.status === "FINISHED" ? `<button class="row-action" data-results="${event.id}" data-title="${escapeHTML(event.title)}">نتایج</button>` : ""}</span>`;
  }
  function showManage(title, content, eyebrow = "مدیریت رویداد") {
    $("#manageEyebrow").textContent = eyebrow; $("#manageTitle").textContent = title; $("#manageBody").innerHTML = content; openModal("manageModal");
  }
  async function editEvent(id) {
    try {
      const event = await request(`/organizer/events/${id}/`);
      state.editingEvent = id;
      const form = $("#eventForm"); form.elements.title.value = event.title; form.elements.description.value = event.description || "";
      form.elements.category.value = event.category || "OTHER";
      form.elements.start_at.value = localDateTime(event.start_at); form.elements.end_at.value = localDateTime(event.end_at); form.elements.capacity.value = event.capacity;
      $("#eventModalTitle").textContent = "ویرایش رویداد"; $("#eventSubmit").innerHTML = "ذخیرهٔ تغییرات <span>←</span>"; $("#eventMessage").textContent = ""; openModal("eventModal");
    } catch (error) { toast(error.message); }
  }
  async function deleteEvent(id) {
    if (!window.confirm("این رویداد و اطلاعات وابسته به آن حذف می‌شود. ادامه می‌دهی؟")) return;
    try { await request(`/organizer/events/${id}/`, { method: "DELETE" }); toast("رویداد حذف شد."); await loadMyEvents(); await loadEvents(); }
    catch (error) { toast(error.message); }
  }
  async function manageAttributes(eventId) {
    try {
      const values = rows(await request(`/organizer/events/${eventId}/attributes/`));
      const definitions = rows(await request("/organizer/attributes/"));
      const typeNames = { STRING: "متن", INTEGER: "عدد", BOOLEAN: "بله/خیر", DATE: "تاریخ" };
      const current = values.length ? `<div class="manage-list">${values.map(item => `<article class="manage-item"><div><b>${escapeHTML(item.attribute_name)}</b><small>${escapeHTML(item.value)} · ${escapeHTML(typeNames[item.value_type] || item.value_type)}</small></div><button class="row-action danger-action" data-remove-attribute="${item.id}">حذف</button></article>`).join("")}</div>` : '<p class="subtle-note">هنوز ویژگی‌ای برای این رویداد انتخاب نشده است.</p>';
      const choices = definitions.map(item => `<option value="${item.id}" data-type="${item.value_type}">${escapeHTML(item.name)} (${typeNames[item.value_type] || item.value_type})</option>`).join("");
      const chooseForm = definitions.length ? `<form id="eventAttributeForm" class="event-form compact-form" data-event="${eventId}"><h3 class="full-field">انتخاب ویژگی برای رویداد</h3><label class="field-label full-field">ویژگی<select name="attribute" required>${choices}</select></label><label class="field-label full-field">مقدار<input name="value" required></label><button class="button button-orange form-submit full-field">افزودن ویژگی</button><p class="form-message full-field" id="eventAttributeMessage"></p></form>` : '<p class="subtle-note">برای شروع، ویژگی دلخواهت را در فرم پایین بساز.</p>';
      const createForm = `<form id="attributeDefinitionForm" class="event-form compact-form"><h3 class="full-field">ساخت ویژگی جدید</h3><label class="field-label">نام ویژگی<input name="name" maxlength="100" required placeholder="مثلاً سطح سختی"></label><label class="field-label">نوع داده<select name="value_type"><option value="STRING">متن</option><option value="INTEGER">عدد</option><option value="BOOLEAN">بله یا خیر</option><option value="DATE">تاریخ</option></select></label><label class="field-label full-field">توضیح کوتاه<input name="description" maxlength="250"></label><button class="button button-dark form-submit full-field">ساخت ویژگی</button><p class="form-message full-field" id="attributeDefinitionMessage"></p></form>`;
      showManage("ویژگی‌های رویداد", `${current}${chooseForm}${createForm}`, "ویژگی‌های دلخواه");

      const form = $("#eventAttributeForm");
      const typeInput = () => {
        const type = $("[name=attribute]", form)?.selectedOptions[0]?.dataset.type;
        const input = $("[name=value]", form);
        if (!input) return;
        if (type === "BOOLEAN") input.outerHTML = '<select name="value" required><option value="true">بله</option><option value="false">خیر</option></select>';
        else input.outerHTML = `<input name="value" required ${type === "INTEGER" ? 'type="number" step="1"' : type === "DATE" ? 'type="date"' : 'type="text"'}>`;
      };
      form?.elements.attribute.addEventListener("change", typeInput);
      if (form) typeInput();
      form?.addEventListener("submit", async event => {
        event.preventDefault();
        const attribute = form.elements.attribute.selectedOptions[0];
        const raw = form.elements.value.value;
        const value = attribute.dataset.type === "INTEGER" ? Number(raw) : attribute.dataset.type === "BOOLEAN" ? raw === "true" : raw;
        try {
          await request(`/organizer/events/${eventId}/attributes/`, { method: "POST", body: JSON.stringify({ attribute: Number(attribute.value), value }) });
          toast("ویژگی به رویداد اضافه شد."); await manageAttributes(eventId);
        } catch (error) { $("#eventAttributeMessage").textContent = error.message; }
      });
      $("#attributeDefinitionForm").addEventListener("submit", async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const data = Object.fromEntries(new FormData(form));
        try {
          await request("/organizer/attributes/", { method: "POST", body: JSON.stringify(data) });
          toast("ویژگی ساخته شد؛ حالا آن را به رویداد اضافه کن."); await manageAttributes(eventId);
        } catch (error) { $("#attributeDefinitionMessage").textContent = error.message; }
      });
      $$('[data-remove-attribute]', $("#manageBody")).forEach(button => button.addEventListener("click", async () => {
        try { await request(`/organizer/events/${eventId}/attributes/${button.dataset.removeAttribute}/`, { method: "DELETE" }); await manageAttributes(eventId); }
        catch (error) { toast(error.message); }
      }));
    } catch (error) { showManage("ویژگی‌های رویداد", `<p class="subtle-note">${escapeHTML(error.message)}</p>`, "ویژگی‌های دلخواه"); }
  }

  async function manageStages(eventId) {
    try {
      const stages = rows(await request(`/organizer/events/${eventId}/stages/`));
      const list = stages.length ? `<div class="manage-list">${stages.map(stage => `<article class="manage-item"><div><b>${escapeHTML(stage.order)}. ${escapeHTML(stage.title)}</b><small>${escapeHTML(dateParts(stage.start_at).full)} · ${escapeHTML(stage.speaker || "بدون سخنران")}</small></div><span class="row-actions"><button class="row-action" data-edit-stage="${stage.id}">ویرایش</button><button class="row-action danger-action" data-delete-stage="${stage.id}">حذف</button></span></article>`).join("")}</div>` : '<p class="subtle-note">برای این رویداد هنوز مرحله‌ای نساخته‌ای.</p>';
      showManage("برنامهٔ رویداد", `${list}<form id="stageForm" class="event-form compact-form" data-event="${eventId}"><h3 class="full-field">افزودن مرحله</h3><input type="hidden" name="stage_id"><label class="field-label">شمارهٔ ترتیب<input name="order" type="number" min="1" required></label><label class="field-label">عنوان مرحله<input name="title" required></label><label class="field-label">ظرفیت مرحله<input name="capacity" type="number" min="1" value="30" required></label><label class="field-label">شروع<input name="start_at" class="jalali-datetime" type="text" dir="ltr" inputmode="numeric" placeholder="۱۴۰۵/۰۹/۲۸ ۱۴:۳۰" autocomplete="off" required></label><label class="field-label">پایان<input name="end_at" class="jalali-datetime" type="text" dir="ltr" inputmode="numeric" placeholder="۱۴۰۵/۰۹/۲۸ ۱۶:۳۰" autocomplete="off" required></label><label class="field-label">سخنران<input name="speaker"></label><label class="field-label">داور<input name="judge"></label><label class="field-label">مربی<input name="coach"></label><label class="field-label full-field">توضیح<textarea name="description" rows="2"></textarea></label><button class="button button-orange form-submit full-field" id="stageSubmit">افزودن مرحله <span>←</span></button><p class="form-message full-field" id="stageMessage" aria-live="polite"></p></form>`);
      $$("[data-edit-stage]", $("#manageBody")).forEach(button => button.addEventListener("click", () => editStage(eventId, button.dataset.editStage)));
      $$("[data-delete-stage]", $("#manageBody")).forEach(button => button.addEventListener("click", () => deleteStage(eventId, button.dataset.deleteStage)));
      $("#stageForm").addEventListener("submit", submitStage);
    } catch (error) { toast(error.message); }
  }
  async function editStage(eventId, stageId) {
    try {
      const stage = await request(`/organizer/events/${eventId}/stages/${stageId}/`); const form = $("#stageForm");
      for (const key of ["order", "title", "description", "speaker", "judge", "coach", "capacity"]) form.elements[key].value = stage[key] || "";
      form.elements.start_at.value = localDateTime(stage.start_at); form.elements.end_at.value = localDateTime(stage.end_at); form.elements.stage_id.value = stageId;
      $("#stageSubmit").innerHTML = "ذخیرهٔ تغییرات <span>←</span>";
    } catch (error) { toast(error.message); }
  }
  async function deleteStage(eventId, stageId) {
    if (!window.confirm("این مرحله حذف شود؟")) return;
    try { await request(`/organizer/events/${eventId}/stages/${stageId}/`, { method: "DELETE" }); await manageStages(eventId); toast("مرحله حذف شد."); }
    catch (error) { toast(error.message); }
  }
  async function submitStage(event) {
    event.preventDefault(); const form = event.currentTarget; const values = Object.fromEntries(new FormData(form)); const stageId = values.stage_id; delete values.stage_id;
    values.order = Number(values.order);
    try { values.start_at = isoDateTime(values.start_at, "زمان شروع"); values.end_at = isoDateTime(values.end_at, "زمان پایان"); if (new Date(values.end_at) <= new Date(values.start_at)) throw new Error("زمان پایان باید بعد از زمان شروع باشد."); await request(`/organizer/events/${form.dataset.event}/stages/${stageId ? `${stageId}/` : ""}`, { method: stageId ? "PATCH" : "POST", body: JSON.stringify(values) }); toast(stageId ? "مرحله ویرایش شد." : "مرحله اضافه شد."); await manageStages(form.dataset.event); }
    catch (error) { $("#stageMessage").textContent = error.message; }
  }
  async function showParticipants(eventId) {
    try {
      const people = rows(await request(`/organizer/events/${eventId}/participants/`));
      const content = people.length ? `<div class="manage-list">${people.map(person => `<article class="manage-item"><div><b>${escapeHTML(person.name || "بدون نام")}</b><small>${escapeHTML(person.email)} · ${escapeHTML(dateParts(person.registered_at).full)}</small></div><span class="person-number">#${escapeHTML(person.id)}</span></article>`).join("")}</div>` : '<p class="subtle-note">هنوز کسی برای این رویداد ثبت‌نام نکرده است.</p>';
      showManage(`شرکت‌کننده‌ها · ${people.length}`, content, "آدم‌هایی که به قرار تو پیوسته‌اند");
    } catch (error) { toast(error.message); }
  }
  async function showFeedback(eventId) {
    try {
      const feedback = rows(await request(`/organizer/events/${eventId}/feedback/`));
      const content = feedback.length ? `<div class="manage-list">${feedback.map(item => `<article class="manage-item feedback-item"><div><b>${escapeHTML(item.participant?.name || item.participant?.email || "شرکت‌کننده")} <span class="rating-stars">${"★".repeat(item.rating)}${"☆".repeat(5 - item.rating)}</span></b><small>${escapeHTML(item.comment || "بدون توضیح")}<br>${escapeHTML(dateParts(item.created_at).full)}</small></div></article>`).join("")}</div>` : '<p class="subtle-note">هنوز بازخوردی برای این رویداد ثبت نشده.</p>';
      showManage(`بازخوردها · ${feedback.length}`, content, "صدای شرکت‌کننده‌ها");
    } catch (error) { toast(error.message); }
  }
  async function openFeedbackForm(eventId, title) {
    try {
      const previous = rows(await request(`/events/${eventId}/feedback/`))[0];
      if (previous) {
        showManage("ممنون از بازخوردت", `<article class="manage-item feedback-item"><div><b><span class="rating-stars">${"★".repeat(previous.rating)}${"☆".repeat(5 - previous.rating)}</span></b><small>${escapeHTML(previous.comment || "بدون توضیح")}</small></div></article>`, escapeHTML(title || "رویداد"));
        return;
      }
    } catch (error) { toast(error.message); return; }
    showManage("تجربه‌ات چطور بود؟", `<p class="subtle-note">${escapeHTML(title || "رویداد")}</p><form id="feedbackForm" data-event="${eventId}"><label class="field-label">امتیاز<select name="rating" required><option value="5">۵ ــ عالی بود</option><option value="4">۴ ــ خیلی خوب</option><option value="3">۳ ــ خوب</option><option value="2">۲ ــ می‌توانست بهتر باشد</option><option value="1">۱ ــ راضی نبودم</option></select></label><label class="field-label">نظر تو<textarea name="comment" rows="4" placeholder="چه چیزی برایت خاطره شد؟"></textarea></label><button class="button button-orange form-submit">ثبت بازخورد <span>←</span></button><p class="form-message" id="feedbackMessage" aria-live="polite"></p></form>`, "یک دقیقه برای تعریف تجربه‌ات");
    $("#feedbackForm").addEventListener("submit", async event => {
      event.preventDefault(); const form = event.currentTarget; const values = Object.fromEntries(new FormData(form)); values.rating = Number(values.rating);
      try { await request(`/events/${form.dataset.event}/feedback/`, { method: "POST", body: JSON.stringify(values) }); toast("بازخوردت ثبت شد، ممنون! ❤️"); closeModal("manageModal"); }
      catch (error) { $("#feedbackMessage").textContent = error.message; }
    });
  }
  async function showResults(eventId, title = "نتایج رویداد") {
    try {
      const results = rows(await request(`/events/${eventId}/results/`));
      let publishForm = "";
      if (canOrganize(state.user)) {
        const participants = rows(await request(`/organizer/events/${eventId}/participants/`));
        publishForm = participants.length ? `<form id="resultForm" class="event-form compact-form" data-event="${eventId}"><h3 class="full-field">ثبت یا ویرایش نتیجه</h3><label class="field-label full-field">شرکت‌کننده<select name="participant" required>${participants.map(person => `<option value="${person.id}">${escapeHTML(person.name || person.email)} · #${person.id}</option>`).join("")}</select></label><label class="field-label">رتبه<input name="rank" type="number" min="1"></label><label class="field-label">امتیاز<input name="score" type="number" step="0.01"></label><label class="field-label full-field">یادداشت<textarea name="note" rows="2"></textarea></label><button class="button button-orange form-submit full-field">انتشار نتیجه <span>←</span></button><p class="form-message full-field" id="resultMessage" aria-live="polite"></p></form>` : '<p class="subtle-note">برای انتشار نتیجه، ابتدا باید شرکت‌کننده‌ای با ثبت‌نام فعال وجود داشته باشد.</p>';
      }
      const resultList = results.length ? `<div class="manage-list">${results.map(item => `<article class="manage-item"><div><b>${escapeHTML(item.rank ? `رتبهٔ ${item.rank}` : "نتیجه")} · ${escapeHTML(item.participant_name || `شرکت‌کننده ${item.participant}`)}</b><small>${escapeHTML(item.score ?? "بدون امتیاز")}${item.note ? ` · ${escapeHTML(item.note)}` : ""}</small></div></article>`).join("")}</div>` : '<p class="subtle-note">هنوز نتیجه‌ای منتشر نشده.</p>';
      showManage(title, `${resultList}${publishForm}`, "نتیجه‌های اعلام‌شده");
      $("#resultForm")?.addEventListener("submit", async event => {
        event.preventDefault(); const form = event.currentTarget; const values = Object.fromEntries(new FormData(form)); values.participant = Number(values.participant); values.rank = values.rank ? Number(values.rank) : null; values.score = values.score ? Number(values.score) : null;
        try { await request(`/organizer/events/${form.dataset.event}/results/`, { method: "POST", body: JSON.stringify(values) }); toast("نتیجه منتشر شد."); await showResults(form.dataset.event, title); }
        catch (error) { $("#resultMessage").textContent = error.message; }
      });
    } catch (error) { showManage(title, `<p class="subtle-note">${escapeHTML(error.message.includes("404") ? "نتایج هنوز منتشر نشده‌اند یا رویداد هنوز پایان نیافته است." : error.message)}</p>`, "نتیجه‌های اعلام‌شده"); }
  }
  async function showPublicEvent(eventId) {
    try {
      const event = await request(`/events/${eventId}/`); const stages = event.stages || []; const attributes = event.attributes || [];
      const stageList = stages.length ? `<h3 class="manage-subtitle">برنامهٔ رویداد</h3><div class="manage-list">${stages.map(stage => `<article class="manage-item"><div><b>${escapeHTML(stage.order)}. ${escapeHTML(stage.title)}</b><small>${escapeHTML(dateParts(stage.start_at).full)}${stage.speaker ? ` · ${escapeHTML(stage.speaker)}` : ""}</small></div></article>`).join("")}</div>` : "";
      const attributeList = attributes.length ? `<div class="attribute-list">${attributes.map(item => `<span>${escapeHTML(item.attribute_name)}: <b>${escapeHTML(item.value)}</b></span>`).join("")}</div>` : "";
      const action = state.user?.role === "PARTICIPANT" ? `<button class="button button-orange" id="detailRegister" data-event="${event.id}">ثبت‌نام در رویداد <span>←</span></button>` : !state.user ? '<button class="button button-orange" id="detailLogin">ورود برای ثبت‌نام <span>←</span></button>' : state.user?.role === "ORGANIZER" ? '<p class="subtle-note">???? ???????? ?? ???? ?????????? ???? ??.</p>' : "";
      showManage(event.title, `<p class="event-detail-description">${escapeHTML(event.description || "توضیحی برای این رویداد نوشته نشده است.")}</p><div class="event-detail-meta"><span>◷ ${escapeHTML(dateParts(event.start_at).full)}</span><span>⌂ ظرفیت ${escapeHTML(event.capacity)} نفر</span><span>برگزارکننده: ${escapeHTML(event.organizer?.name || event.organizer?.email || "Event Planet")}</span></div>${stageList}${attributeList}${action}`, "جزئیات رویداد");
      $("#detailRegister")?.addEventListener("click", async buttonEvent => { await registerEvent(buttonEvent.currentTarget.dataset.event); });
      $("#detailLogin")?.addEventListener("click", () => { closeModal("manageModal"); setAuthMode("login"); openModal("authModal"); });
    } catch (error) { toast(error.message); }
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
      const login = await request("/auth/login/", { method: "POST", body: JSON.stringify({ email: values.email, password: values.password, role: values.role }) });
      state.token = login.token; localStorage.setItem("eventplanet-token", login.token); state.user = await request("/auth/me/"); updateHeader(); closeModal("authModal"); form.reset();
      toast(state.authMode === "register" ? "حسابت ساخته شد، خوش اومدی!" : `خوش اومدی ${state.user.name || ""}`); drawEvents();
      if (canOrganize(state.user)) await loadMyEvents();
    } catch (error) { message.textContent = error.message; }
    finally { submit.disabled = false; }
  }
  async function createEvent(form) {
    const message = $("#eventMessage"); const values = Object.fromEntries(new FormData(form));
    const addStages = values.multi_stage === "on"; delete values.multi_stage; values.capacity = Number(values.capacity); message.textContent = "";
    try {
      values.start_at = isoDateTime(values.start_at, "زمان شروع"); values.end_at = isoDateTime(values.end_at, "زمان پایان");
      if (new Date(values.end_at) <= new Date(values.start_at)) throw new Error("زمان پایان باید بعد از زمان شروع باشد.");
      const editing = state.editingEvent;
      const savedEvent = await request(editing ? `/organizer/events/${editing}/` : "/organizer/events/", { method: editing ? "PATCH" : "POST", body: JSON.stringify(values) });
      state.editingEvent = null; form.reset(); $("[name=capacity]", form).value = 30; $("#eventModalTitle").textContent = "یک رویداد تازه بساز"; $("#eventSubmit").innerHTML = "ساخت پیش‌نویس <span>←</span>";
      closeModal("eventModal"); toast(editing ? "تغییرات رویداد ذخیره شد." : "پیش‌نویس رویدادت ساخته شد."); await loadMyEvents(); await loadEvents(); if (addStages && !editing) await manageStages(savedEvent.id);
    }
    catch (error) { message.textContent = error.message; }
  }
  async function restoreSession() {
    if (!state.token) return;
    try { state.user = await request("/auth/me/"); updateHeader(); if (canOrganize(state.user)) await loadMyEvents(); }
    catch { signOut(false); }
  }
  $("#searchInput").addEventListener("input", event => { state.query = event.target.value; drawEvents(); });
  $("#pastEventGrid").addEventListener("click", event => { const details = event.target.closest("[data-finished-details]"); const reviews = event.target.closest("[data-public-reviews]"); if (details) showFinishedEventDetails(details.dataset.finishedDetails); else if (reviews) showPublicReviews(reviews.dataset.publicReviews, reviews.dataset.title); });
  $$(".suggestion-chip").forEach(button => button.addEventListener("click", () => { $("#searchInput").value = button.dataset.query; state.query = button.dataset.query; drawEvents(); document.querySelector("#events").scrollIntoView({ behavior: "smooth" }); }));
  $$(".hero-filter [data-filter]").forEach(button => button.addEventListener("click", () => { state.filter = button.dataset.filter; $$(".hero-filter [data-filter]").forEach(item => item.classList.toggle("selected", item === button)); drawEvents(); }));
  $$("[data-category-filter]").forEach(button => button.addEventListener("click", () => { state.categoryFilter = button.dataset.categoryFilter; $$("[data-category-filter]").forEach(item => item.classList.toggle("selected", item === button)); drawEvents(); }));
  $("#authOpen").addEventListener("click", () => { setAuthMode("login"); openModal("authModal"); });
  $$(".auth-tab").forEach(button => button.addEventListener("click", () => setAuthMode(button.dataset.authMode)));
  $("#authForm").addEventListener("submit", event => { event.preventDefault(); authenticate(event.currentTarget); });
  $("#eventForm").addEventListener("submit", event => { event.preventDefault(); createEvent(event.currentTarget); });
  const organizerCta = () => { if (!state.user || !canOrganize(state.user)) { window.location.href = "/organizer/"; return; } state.editingEvent = null; $("#eventForm").reset(); $("[name=capacity]", $("#eventForm")).value = 30; $("#eventModalTitle").textContent = "یک رویداد تازه بساز"; $("#eventSubmit").innerHTML = "ساخت پیش‌نویس <span>←</span>"; openModal("eventModal"); };
  $("#organizerCta").addEventListener("click", organizerCta);
  $("#headerOrganizerCta").addEventListener("click", organizerCta);
  $("#createEventBtn").addEventListener("click", () => { state.editingEvent = null; $("#eventForm").reset(); $("[name=capacity]", $("#eventForm")).value = 30; $("#eventModalTitle").textContent = "یک رویداد تازه بساز"; $("#eventSubmit").innerHTML = "ساخت پیش‌نویس <span>←</span>"; openModal("eventModal"); });
  $("#myEventsBtn").addEventListener("click", () => { if (canOrganize(state.user)) { loadMyEvents(); $("#dashboard").scrollIntoView({ behavior: "smooth" }); } else window.location.href = "/account/"; });
  $("#accountButton").addEventListener("click", () => signOut());
  $$("[data-close]").forEach(button => button.addEventListener("click", () => closeModal(button.dataset.close)));
  $$(".modal-backdrop").forEach(backdrop => backdrop.addEventListener("click", event => { if (event.target === backdrop) closeModal(backdrop.id); }));
  document.addEventListener("keydown", event => { if (event.key === "Escape") $$(".modal-backdrop").forEach(modal => { if (!modal.hidden) closeModal(modal.id); }); });
  restoreSession().then(() => Promise.all([loadEvents(), loadFinishedEvents()]));
})();
