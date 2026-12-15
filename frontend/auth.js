const AUTH_API_URL =
  window.location.hostname === "127.0.0.1" ||
  window.location.hostname === "localhost"
    ? "http://127.0.0.1:8000"
    : "https://kariera-plus-ai-api.onrender.com";

/* =====================================
   REGISTRACE
===================================== */

const registerForm = document.getElementById("registerForm");

if (registerForm) {
  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const name = document.getElementById("registerName").value.trim();
    const email = document
      .getElementById("registerEmail")
      .value.trim()
      .toLowerCase();
    const password = document.getElementById("registerPassword").value;
    const passwordConfirm = document.getElementById(
      "registerPasswordConfirm",
    ).value;

    const message = document.getElementById("registerMessage");

    message.textContent = "";

    if (!name || !email || !password || !passwordConfirm) {
      message.textContent = "⚠️ Vyplň všechna pole.";
      return;
    }

    if (password.length < 6) {
      message.textContent = "⚠️ Heslo musí mít alespoň 6 znaků.";
      return;
    }

    if (password !== passwordConfirm) {
      message.textContent = "⚠️ Hesla se neshodují.";
      return;
    }

    message.textContent = "🤖 Vytvářím účet...";

    try {
      const response = await fetch(AUTH_API_URL + "/auth/register", {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
        },

        body: JSON.stringify({
          name: name,
          email: email,
          password: password,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Registrace se nepodařila.",
        );
      }

      message.textContent =
        "✅ Registrace proběhla úspěšně. Za chvíli budete přesměrováni na přihlášení.";

      setTimeout(() => {
        window.location.href = "login.html";
      }, 3000);
    } catch (error) {
      console.error("Registrace selhala:", error);

      message.textContent = "❌ " + error.message;
    }
  });
}

/* =====================================
   PŘIHLÁŠENÍ
===================================== */

const loginForm = document.getElementById("loginForm");

if (loginForm) {
  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email = document
      .getElementById("loginEmail")
      .value.trim()
      .toLowerCase();
    const password = document.getElementById("loginPassword").value;

    const message = document.getElementById("loginMessage");

    message.textContent = "";

    if (!email || !password) {
      message.textContent = "⚠️ Vyplň e-mail a heslo.";
      return;
    }

    message.textContent = "🤖 Přihlašuji...";

    try {
      const response = await fetch(AUTH_API_URL + "/auth/login", {
        method: "POST",

        headers: {
          "Content-Type": "application/json",
        },

        body: JSON.stringify({
          email: email,
          password: password,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }

      if (!response.ok) {
        let errorMessage = "Přihlášení se nepodařilo.";

        if (typeof data.detail === "string") {
          errorMessage = data.detail;
        } else if (Array.isArray(data.detail)) {
          errorMessage = data.detail.map((error) => error.msg).join(", ");
        }

        throw new Error(errorMessage);
      }

      if (!data.access_token || !data.user || !data.user.name) {
        throw new Error("Server vrátil neplatnou odpověď při přihlášení.");
      }

      localStorage.setItem("access_token", data.access_token);
      localStorage.setItem("user_name", data.user.name);

      message.textContent = "✅ Přihlášení proběhlo úspěšně.";

      setTimeout(() => {
        window.location.href = "index.html";
      }, 800);
    } catch (error) {
      console.error("Přihlášení selhalo:", error);

      message.textContent = "❌ " + error.message;
    }
  });
}

/* =====================================
   ZMĚNA HESLA
===================================== */

const changePasswordForm = document.getElementById("changePasswordForm");

if (changePasswordForm) {
  changePasswordForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const currentPassword = document.getElementById("currentPassword").value;
    const newPassword = document.getElementById("newPassword").value;
    const confirmPassword = document.getElementById("confirmNewPassword").value;
    const message = document.getElementById("changePasswordMessage");
    const token = localStorage.getItem("access_token");

    message.textContent = "";

    if (!token) {
      message.textContent = "⚠️ Pro změnu hesla se nejprve přihlaste.";
      return;
    }

    if (newPassword.length < 6) {
      message.textContent = "⚠️ Nové heslo musí mít alespoň 6 znaků.";
      return;
    }

    if (newPassword !== confirmPassword) {
      message.textContent = "⚠️ Nová hesla se neshodují.";
      return;
    }

    message.textContent = "🤖 Měním heslo...";

    try {
      const response = await fetch(AUTH_API_URL + "/auth/change-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          localStorage.removeItem("access_token");
          localStorage.removeItem("user_name");
        }
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Heslo se nepodařilo změnit.",
        );
      }

      changePasswordForm.reset();
      message.textContent = "✅ Heslo bylo úspěšně změněno.";
    } catch (error) {
      console.error("Změna hesla selhala:", error);
      message.textContent = "❌ " + error.message;
    }
  });
}

/* =====================================
   ZAPOMENUTÉ HESLO / OBNOVENÍ HESLA
===================================== */

const forgotPasswordBtn = document.getElementById("forgotPasswordBtn");
const forgotPasswordForm = document.getElementById("forgotPasswordForm");
const resetPasswordForm = document.getElementById("resetPasswordForm");

if (forgotPasswordBtn && forgotPasswordForm) {
  forgotPasswordBtn.addEventListener("click", () => {
    const isHidden =
      forgotPasswordForm.style.display === "none" ||
      !forgotPasswordForm.style.display;

    forgotPasswordForm.style.display = isHidden ? "block" : "none";

    if (!isHidden && resetPasswordForm) {
      resetPasswordForm.style.display = "none";
    }
  });
}

if (forgotPasswordForm) {
  forgotPasswordForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const emailInput = document.getElementById("forgotEmail");
    const loginEmailInput = document.getElementById("loginEmail");
    const message = document.getElementById("loginMessage");
    const tokenInput = document.getElementById("resetToken");

    const email = (emailInput?.value || loginEmailInput?.value || "")
      .trim()
      .toLowerCase();

    message.textContent = "";

    if (!email) {
      message.textContent = "⚠️ Zadej e-mail účtu pro obnovení hesla.";
      return;
    }

    message.textContent = "🤖 Generuji kód pro obnovení hesla...";

    try {
      const response = await fetch(AUTH_API_URL + "/auth/forgot-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: email,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }

      if (!response.ok) {
        let errorMessage = "Nepodařilo se vygenerovat kód.";
        if (typeof data.detail === "string") {
          errorMessage = data.detail;
        } else if (Array.isArray(data.detail)) {
          errorMessage = data.detail.map((err) => err.msg).join(", ");
        }
        throw new Error(errorMessage);
      }

      if (data.reset_token) {
        if (tokenInput) {
          tokenInput.value = data.reset_token;
        }
        if (resetPasswordForm) {
          resetPasswordForm.style.display = "block";
        }
      } else if (resetPasswordForm) {
        resetPasswordForm.style.display = "none";
      }

      message.textContent =
        "✅ " +
        (data.message || "Kód byl vygenerován. Zadej ho a nastav nové heslo.");
    } catch (error) {
      console.error("Obnovení hesla selhalo:", error);
      message.textContent = "❌ " + error.message;
    }
  });
}

if (resetPasswordForm) {
  resetPasswordForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const token = document.getElementById("resetToken").value.trim();
    const newPassword = document.getElementById("newResetPassword").value;
    const message = document.getElementById("loginMessage");

    if (!message) {
      return;
    }

    message.textContent = "";

    if (!token) {
      message.textContent = "⚠️ Vyplň resetovací kód.";
      return;
    }

    if (newPassword.length < 6) {
      message.textContent = "⚠️ Nové heslo musí mít alespoň 6 znaků.";
      return;
    }

    message.textContent = "🤖 Ukládám nové heslo...";

    try {
      const response = await fetch(AUTH_API_URL + "/auth/reset-password", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          token: token,
          new_password: newPassword,
        }),
      });

      let data = {};
      try {
        data = await response.json();
      } catch {
        data = {};
      }

      if (!response.ok) {
        let errorMessage = "Heslo se nepodařilo obnovit.";
        if (typeof data.detail === "string") {
          errorMessage = data.detail;
        } else if (Array.isArray(data.detail)) {
          errorMessage = data.detail.map((err) => err.msg).join(", ");
        }
        throw new Error(errorMessage);
      }

      resetPasswordForm.reset();
      forgotPasswordForm.reset();
      resetPasswordForm.style.display = "none";
      forgotPasswordForm.style.display = "none";

      message.textContent =
        "✅ " + (data.message || "Heslo bylo úspěšně obnoveno.");
    } catch (error) {
      console.error("Nastavení nového hesla selhalo:", error);
      message.textContent = "❌ " + error.message;
    }
  });
}

/* =====================================
   ODHLÁŠENÍ
===================================== */

document.addEventListener("DOMContentLoaded", () => {
  const logoutMenuLink = document.getElementById("logoutMenuLink");
  const loginMenuLink = document.getElementById("loginMenuLink");
  const registerMenuLink = document.getElementById("registerMenuLink");
  const changePasswordMenuLink = document.getElementById(
    "changePasswordMenuLink",
  );

  if (!logoutMenuLink) {
    return;
  }

  const token = localStorage.getItem("access_token");

  if (token) {
    logoutMenuLink.style.display = "block";

    if (loginMenuLink) {
      loginMenuLink.style.display = "none";
    }

    if (registerMenuLink) {
      registerMenuLink.style.display = "none";
    }
    if (changePasswordMenuLink) {
      changePasswordMenuLink.style.display = "block";
    }
  } else {
    logoutMenuLink.style.display = "none";
    if (loginMenuLink) {
      loginMenuLink.style.display = "block";
    }
    if (registerMenuLink) {
      registerMenuLink.style.display = "block";
    }
    if (changePasswordMenuLink) {
      changePasswordMenuLink.style.display = "none";
    }
  }

  logoutMenuLink.addEventListener("click", (event) => {
    event.preventDefault();

    localStorage.removeItem("access_token");
    localStorage.removeItem("user_name");

    window.location.href = "login.html";
  });
});
