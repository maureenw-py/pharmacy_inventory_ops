const togglePassword = document.querySelector("#togglePassword");
const password = document.querySelector("#password");
const password2 = document.querySelector("#password2");
const submitBtn = document.querySelector("#submit-btn");
const fieldset = document.querySelector("#fieldset");
const form = document.querySelector("#form");
const formMessage = document.querySelector("#form-message");
const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
password.setAttribute("type", "password");
let uid;
let token;

togglePassword.addEventListener("click", function (e) {
  const type =
    password.getAttribute("type") === "password" ? "text" : "password";
  password.setAttribute("type", type);
  this.classList.toggle("fa-eye-slash");
});

const rules = [
  {
    el: password,
    checks: {
      valueMissing: "Password is required",
      tooShort: "Password must be at least 8 characters long.",
    },
  },
  {
    el: password2,
    checks: {
      valueMissing: "Confirm password is required",
    },
    custom: () =>
      password2.value !== password.value ? "Passwords do not match." : "",
  },
];

function validate(el, checks, custom) {
  let err = "";

  for (const [flag, message] of Object.entries(checks)) {
    if (el.validity[flag]) {
      err = message;
    }

    if (err !== "") {
      break;
    }
  }

  if (err === "" && custom) {
    err = custom();
  }

  el.parentElement.classList.toggle("has-error", err !== "");
  el.setCustomValidity(err);
  const errorSpan = document.querySelector(`#${el.id}-error`);
  errorSpan.textContent = err;
}

rules.forEach(({ el, checks, custom }) => {
  el.addEventListener("blur", () => validate(el, checks, custom));

  el.addEventListener("input", () => {
    const errorSpan = document.getElementById(`${el.id}-error`);
    if (errorSpan.textContent !== "") validate(el, checks, custom);
  });
});

const confirmRule = rules.find((rule) => rule.el === password2);

password.addEventListener("input", () => {
  if (password2.value !== "") {
    validate(password2, confirmRule.checks, confirmRule.custom);
  }
});

function disableForm() {
  submitBtn.disabled = true;
  fieldset.disabled = true;
}

function enableForm() {
  submitBtn.disabled = false;
  fieldset.disabled = false;
}

function clearError() {
  formMessage.textContent = "";
  formMessage.parentElement.classList.remove("has-error");
}

async function handleUidAndToken() {
  disableForm();
  //loading state added
  uid = form.dataset.uid;
  token = form.dataset.token;

  form.removeAttribute("data-uid");
  form.removeAttribute("data-token");
  history.replaceState(null, "", "/reset-password/");

  const url = "/api/accounts/validate-reset-token/";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ uid, token }),
    });

    if (response.ok) {
      enableForm();
      //loading state removed
    } else {
      const errors = await response.json();
      formMessage.textContent = errors.message + " Redirecting...";
      formMessage.parentElement.classList.add("has-error");
      setTimeout(() => {
        window.location.href = "/api/accounts/pages/forgot-password/";
      }, 5000);
    }
  } catch (error) {
    console.error(error.message);
    if (formMessage.textContent === "") {
      formMessage.textContent = "Invalid attempt. Redirecting...";
      formMessage.parentElement.classList.add("has-error");
      setTimeout(
        (window.location.href = "/api/accounts/pages/register/"),
        5000
      );
    }
  }
}

form.addEventListener("submit", async function (e) {
  e.preventDefault();
  rules.forEach(({ el, checks, custom }) => validate(el, checks, custom));
  if (!form.checkValidity()) return;

  const data = Object.fromEntries(new FormData(form));
  const url = "/api/accounts/reset-password/";

  disableForm();
  submitBtn.textContent = "Resetting...";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ uid, token, ...data }),
    });

    if (response.ok) {
      formMessage.textContent = "Password changed successfully!";
      window.location.href = "/api/accounts/pages/login/";
    } else {
      const errors = await response.json();
      formMessage.textContent = errors.message;
      formMessage.parentElement.classList.add("has-error");
    }
  } catch (error) {
    console.error(error.message);
    if (formMessage.textContent === "") {
      formMessage.textContent = "Invalid attempt. Please try again later.";
      formMessage.parentElement.classList.add("has-error");
    }
  } finally {
    enableForm();
    submitBtn.textContent = "Reset";
    setTimeout(clearError, 5000);
  }
});

document.addEventListener("DOMContentLoaded", handleUidAndToken);
