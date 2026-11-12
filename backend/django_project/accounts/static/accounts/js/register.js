const togglePassword = document.querySelector("#togglePassword");
const form = document.querySelector("#form");
const user_name = document.querySelector("#name");
const email = document.querySelector("#email");
const password = document.querySelector("#password");
const password2 = document.querySelector("#password2");
const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
const message = document.getElementById("form-message");
const submitBtn = document.querySelector("#submitBtn");
const fieldset = document.querySelector("#fieldset");
password.setAttribute("type", "password");

togglePassword.addEventListener("click", function (e) {
  const type =
    password.getAttribute("type") === "password" ? "text" : "password";
  password.setAttribute("type", type);
  this.classList.toggle("fa-eye-slash");
});

const rules = [
  {
    el: user_name,
    checks: {
      valueMissing: "Name is required",
    },
  },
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

form.addEventListener("submit", async function (event) {
  event.preventDefault();
  message.textContent = "";
  rules.forEach(({ el, checks, custom }) => validate(el, checks, custom));
  if (!form.checkValidity()) return;

  const data = Object.fromEntries(new FormData(form));
  const url = "/api/accounts/register/";

  submitBtn.disabled = true;
  submitBtn.textContent = "Registering...";
  fieldset.disabled = true;

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ ...data }),
    });

    if (response.ok) {
      const result = await response.json();
      sessionStorage.setItem("pendingEmail", data.email);
      sessionStorage.setItem("verifyToken", result.token);
      window.location.href = "/api/accounts/pages/verify-email/";
    } else {
      const errors = await response.json();
      message.textContent = errors.message;
    }
  } catch (error) {
    console.error(error.message);
    if (message.textContent === "") {
      message.textContent = "Something went wrong. Try again later";
    }
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Register";
    fieldset.disabled = false;
  }
});
