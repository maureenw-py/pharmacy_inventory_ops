const submitBtn = document.querySelector("#submit-btn");
const cancelBtn = document.querySelector("#cancel-btn");
const fieldset = document.querySelector("#fieldset");
const formMessage = document.querySelector("#form-message");
const errorMessage = document.querySelector("#email-error");
const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;

function validateEmail() {
  const err = "Please enter a valid email address.";
  errorMessage.textContent = "";
  email.setCustomValidity("");
  errorMessage.parentElement.classList.remove("has-error");

  if (email.validity.typeMismatch || email.validity.valueMissing) {
    email.setCustomValidity(err);
    errorMessage.textContent = err;
    errorMessage.parentElement.classList.add("has-error");
  }

  return;
}

function disableForm() {
  submitBtn.disabled = true;
  fieldset.disabled = true;
  cancelBtn.disabled = true;
}

function enableForm() {
  submitBtn.disabled = false;
  fieldset.disabled = false;
  cancelBtn.disabled = false;
}

function clearError() {
  formMessage.textContent = "";
  formMessage.parentElement.classList.remove("has-error");
}

async function Return() {
  disableForm();
  clearError();
  cancelBtn.textContent = "Returning...";
  window.location.href = "/api/accounts/pages/login/";
}

form.addEventListener("submit", async function (e) {
  e.preventDefault();
  validateEmail();
  if (!form.checkValidity()) return;

  const data = Object.fromEntries(new FormData(form));
  const url = "/api/accounts/forgot-password/";

  disableForm();
  submitBtn.textContent = "Sending...";

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ ...data }),
    });

    if (response.ok) {
      submitBtn.textContent = "Sent";
      formMessage.textContent =
        "Reset instructions have been sent successfully! Check your email.";
    } else {
      enableForm();
      submitBtn.textContent = "Send Email";
      const errors = await response.json();
      formMessage.textContent = errors.message;
      formMessage.parentElement.classList.add("has-error");
      setTimeout(clearError, 5000);
    }
  } catch (error) {
    enableForm();
    submitBtn.textContent = "Send Email";
    console.error(error.message);
    if (formMessage.textContent === "") {
      formMessage.textContent =
        "Invalid login attempt. Please try again later.";
      formMessage.parentElement.classList.add("has-error");
    }
    setTimeout(clearError, 5000);
  }
});

email.addEventListener("blur", validateEmail);
email.addEventListener("input", clearError);
cancelBtn.addEventListener("click", Return);
