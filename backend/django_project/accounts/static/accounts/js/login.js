const form = document.querySelector("form");
const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
const email = document.querySelector("#email");
const password = document.querySelector("#password");
const submitBtn = document.getElementById("submit-btn");
const forgotPassword = document.getElementById("forgot-password");
const fieldset = document.getElementById("fieldset");
const formMessage = document.getElementById("form-message");

const rules = [
  {
    el: email,
    checks: {
      valueMissing: "Email address is required",
      typeMismatch: "Please enter a valid email address.",
    },
  },
  {
    el: password,
    checks: {
      valueMissing: "Password is required",
      tooShort: "Password must be at least 8 characters",
    },
  },
];

function validate(el, checks) {
  let err = "";

  for (const [flag, message] of Object.entries(checks)) {
    if (el.validity[flag]) {
      err = message;
    }

    if (err !== "") {
      break;
    }
  }

  el.parentElement.classList.toggle("has-error", err !== "");
  el.setCustomValidity(err);
  const errorSpan = document.querySelector(`#${el.id}-error`);
  errorSpan.textContent = err;
}

rules.forEach(({ el, checks }) => {
  el.addEventListener("blur", () => validate(el, checks));

  el.addEventListener("input", () => {
    const errorSpan = document.getElementById(`${el.id}-error`);
    if (errorSpan.textContent !== "") validate(el, checks);
  });
});

function disableForm() {
  submitBtn.disabled = true;
  fieldset.disabled = true;
  forgotPassword.disabled = true;
}

function enableForm() {
  submitBtn.disabled = false;
  fieldset.disabled = false;
  forgotPassword.disabled = false;
}

function clearError() {
  formMessage.textContent = "";
  formMessage.parentElement.classList.remove("has-error");
}

async function forgotPasswordRedirect() {
  disableForm();
  clearError();
  forgotPassword.textContent = "Redirecting...";
  window.location.href = "/api/accounts/pages/forgot-password/";
}

form.addEventListener("submit", async function (e) {
  e.preventDefault();
  rules.forEach(({ el, checks }) => validate(el, checks));
  if (!form.checkValidity()) return;

  const data = Object.fromEntries(new FormData(form));
  const url = "/api/accounts/login/";

  disableForm();
  submitBtn.textContent = "Logging In...";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ ...data }),
    });

    if (response.ok) {
      window.location.href = "/api/core/pages/home/";
    } else {
      const errors = await response.json();
      formMessage.textContent = errors.message;
      formMessage.parentElement.classList.add("has-error");
    }
  } catch (error) {
    console.error(error.message);
    if (formMessage.textContent === "") {
      formMessage.textContent =
        "Invalid login attempt. Please try again later.";
      formMessage.parentElement.classList.add("has-error");
    }
  } finally {
    enableForm();
    submitBtn.textContent = "Log In";
    setTimeout(clearError, 5000);
  }
});

forgotPassword.addEventListener("click", forgotPasswordRedirect);
