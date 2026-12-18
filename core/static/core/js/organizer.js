(() => {
  const API = "/api/v1";
  const form = document.querySelector("#organizerAuthForm");
  const message = document.querySelector("#organizerMessage");
  const submit = document.querySelector("#organizerSubmit");
  const modes = [...document.querySelectorAll("[data-mode]")];
  const nameField = document.querySelector("#organizerNameField");
  let mode = "login";

  async function request(path, body) {
    const response = await fetch(`${API}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const errors = Object.values(data).flat().filter(value => typeof value === "string");
      throw new Error(errors.join(" · ") || "درخواست انجام نشد؛ اطلاعات را بررسی و دوباره تلاش کن.");
    }
    return data;
  }

  function setMode(nextMode) {
    mode = nextMode;
    modes.forEach(button => button.classList.toggle("active", button.dataset.mode === mode));
    nameField.hidden = mode !== "register";
    form.elements.password.autocomplete = mode === "register" ? "new-password" : "current-password";
    document.querySelector("#organizerTitle").textContent = mode === "register" ? "ساخت حساب جداگانه برگزارکننده" : "ورود برگزارکننده";
    submit.innerHTML = mode === "register" ? "ساخت حساب و ورود <span>←</span>" : "ورود به مدیریت رویدادها <span>←</span>";
    message.textContent = "";
  }

  modes.forEach(button => button.addEventListener("click", () => setMode(button.dataset.mode)));
  setMode(mode);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    submit.disabled = true;
    message.textContent = "";
    try {
      if (mode === "register") {
        await request("/auth/register/", { ...values, role: "ORGANIZER" });
      }
      const login = await request("/auth/login/", { email: values.email, password: values.password, role: "ORGANIZER" });
      const response = await fetch(`${API}/auth/me/`, { headers: { Authorization: `Token ${login.token}` } });
      const user = await response.json();
      if (!response.ok || user.role !== "ORGANIZER") {
        throw new Error("با حساب برگزارکننده وارد شو یا یک حساب جداگانه بساز.");
      }
      localStorage.setItem("eventplanet-token", login.token);
      window.location.href = "/";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      submit.disabled = false;
    }
  });
})();
