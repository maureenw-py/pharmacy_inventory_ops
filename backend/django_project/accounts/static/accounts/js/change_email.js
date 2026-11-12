const csrftoken = document.querySelector("[name=csrfmiddlewaretoken]").value;
const token = sessionStorage.getItem("verifyToken");
const email = document.querySelector("#email");
const oldEmail = sessionStorage.getItem("pendingEmail");
const form = document.querySelector("#form");
const submitBtn = document.querySelector("#submit-btn");
const cancelBtn = document.querySelector("#cancel-btn");
const errorMessage = document.querySelector("#email-error");
const successMessage = document.querySelector("#email-success");

if (!oldEmail) {
  window.location.href = "/api/accounts/pages/register/";
}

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

function saveNewEmail(newEmail) {
  sessionStorage.removeItem("pendingEmail");
  sessionStorage.setItem("pendingEmail", newEmail);
}

function clearError() {
  errorMessage.textContent = "";
  email.setCustomValidity("");
  errorMessage.parentElement.classList.remove("has-error");
}

function cancelChange() {
  submitBtn.disabled = true;
  cancelBtn.disabled = true;
  window.location.href = "/api/accounts/pages/verify-email/";
}

form.addEventListener("submit", async function (e) {
  e.preventDefault();
  validateEmail();
  if (!form.checkValidity()) return;
  submitBtn.disabled = true;
  cancelBtn.disabled = true;

  const data = Object.fromEntries(new FormData(form));
  const url = "/api/accounts/change-email/";
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrftoken },
      mode: "same-origin",
      body: JSON.stringify({ ...data, token }),
    });

    if (response.ok) {
      const result = await response.json();
      saveNewEmail(data.email);
      successMessage.textContent = "Email updated successfully!";
      window.location.href = "/api/accounts/pages/verify-email/";
    } else {
      const errors = await response.json();
      errorMessage.parentElement.classList.add("has-error");

      if (errors.message) {
        errorMessage.textContent = errors.message;
      } else {
        errorMessage.textContent = "Failed to change email. Try again later.";
      }
    }
  } catch (error) {
    console.error(error.message);
    if ((errorMessage.textContent = "")) {
      errorMessage.textContent = "Failed to change email. Try again later.";
    }
  } finally {
    submitBtn.disabled = false;
    cancelBtn.disabled = false;
    setTimeout(clearError, 5000);
  }
});

email.addEventListener("blur", validateEmail);
email.addEventListener("input", clearError);
cancelBtn.addEventListener("click", cancelChange);
