(() => {
  const API = "/api/v1";
  const token = localStorage.getItem("eventplanet-token");
  const message = document.querySelector("#accountMessage");
  const list = document.querySelector("#registrationList");
  const userLabel = document.querySelector("#accountUser");
  const signOut = document.querySelector("#signOutButton");
  const escapeHTML = value => String(value ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  const formatDate = value => value ? new Intl.DateTimeFormat("fa-IR", { dateStyle: "long", timeStyle: "short" }).format(new Date(value)) : "زمان اعلام نشده";

  async function request(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: { ...(token ? { Authorization: `Token ${token}` } : {}), ...(options.headers || {}) },
    });
    if (!response.ok) {
      let detail = "دریافت اطلاعات انجام نشد.";
      try { detail = (await response.json()).detail || detail; } catch { /* use the fallback message */ }
      throw new Error(detail);
    }
    return response.status === 204 ? null : response.json();
  }

  function showMessage(text, withHomeLink = false) {
    message.hidden = false;
    message.innerHTML = `${escapeHTML(text)}${withHomeLink ? ' <a href="/">ورود به حساب از صفحهٔ اصلی</a>' : ""}`;
    message.classList.remove("is-loading");
  }

  function render(registrations) {
    const active = registrations.filter(item => item.status === "REGISTERED");
    if (!active.length) {
      showMessage("هنوز برای رویدادی ثبت‌نام نکرده‌ای. از صفحهٔ رویدادها یک قرار انتخاب کن.", true);
      return;
    }
    message.hidden = true;
    list.innerHTML = active.map((item, index) => `<article class="registration-card">
      <div class="registration-art art-${index % 4}"><span>رویداد ${String(index + 1).padStart(2, "0")}</span><b>${escapeHTML(new Intl.DateTimeFormat("fa-IR", { day: "2-digit" }).format(new Date(item.event_start_at)))}</b></div>
      <div class="registration-content"><span class="status-tag status-published">ثبت‌نام شده</span>
        <h2>${escapeHTML(item.event_title)}</h2>
        <p>${escapeHTML(item.event_description || "توضیحی برای این رویداد ثبت نشده است.")}</p>
        <dl><div><dt>زمان برگزاری</dt><dd>${escapeHTML(formatDate(item.event_start_at))}</dd></div><div><dt>برگزارکننده</dt><dd>${escapeHTML(item.organizer_name || "ایونت پلنت")}</dd></div><div><dt>ظرفیت</dt><dd>${escapeHTML(item.event_capacity)} نفر</dd></div></dl>
        <button class="row-action cancel-registration" data-registration="${item.id}">لغو ثبت‌نام</button>
      </div>
    </article>`).join("");
    list.querySelectorAll("[data-registration]").forEach(button => button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await request(`/registrations/${button.dataset.registration}/`, { method: "DELETE" });
        await loadRegistrations();
      } catch (error) {
        button.disabled = false;
        showMessage(error.message);
      }
    }));
  }

  async function loadRegistrations() {
    try {
      const data = await request("/registrations/");
      render(Array.isArray(data) ? data : data.results || []);
    } catch (error) {
      showMessage(error.message, error.message.includes("credentials") || error.message.includes("Authentication"));
    }
  }

  signOut.addEventListener("click", () => {
    localStorage.removeItem("eventplanet-token");
    window.location.href = "/";
  });

  async function start() {
    if (!token) {
      userLabel.textContent = "وارد حساب نشده‌ای";
      showMessage("برای دیدن ثبت‌نام‌هایت ابتدا وارد حساب شو.", true);
      return;
    }
    try {
      const user = await request("/auth/me/");
      if (user.role !== "PARTICIPANT") {
        userLabel.textContent = user.name || user.email;
        showMessage("این صفحه برای نمایش ثبت‌نام‌های شرکت‌کننده‌هاست. رویدادهای ساخته‌شده را از صفحهٔ اصلی مدیریت کن.", true);
        signOut.hidden = false;
        return;
      }
      userLabel.textContent = user.name || user.email;
      signOut.hidden = false;
      await loadRegistrations();
    } catch {
      localStorage.removeItem("eventplanet-token");
      userLabel.textContent = "وارد حساب نشده‌ای";
      showMessage("نشستت معتبر نیست؛ دوباره وارد حساب شو.", true);
    }
  }

  start();
})();
