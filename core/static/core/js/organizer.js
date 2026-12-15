(() => {
  const API = "/api/v1";
  const form = document.querySelector("#organizerAuthForm");
  const message = document.querySelector("#organizerMessage");
  const submit = document.querySelector("#organizerSubmit");
  const modes = [...document.querySelectorAll("[data-mode]")];
  const mode = "login";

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

  modes.forEach(button => button.classList.toggle("active", button.dataset.mode === mode));
  form.addEventListener("submit", async event => {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(form));
    submit.disabled = true;
    message.textContent = "";
    try {
      const login = await request("/auth/login/", { username: values.email, password: values.password });
      const response = await fetch(`${API}/auth/me/`, { headers: { Authorization: `Token ${login.token}` } });
      const user = await response.json();
      if (!response.ok || !(user.is_organizer || user.role === "ORGANIZER")) {
        throw new Error("این حساب هنوز نقش برگزارکننده ندارد. از مدیر سامانه بخواه نقش را برای همین ایمیل فعال کند.");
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
