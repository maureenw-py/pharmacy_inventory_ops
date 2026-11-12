const form = document.getElementById("form");
const product = document.getElementById("name");
const NAFDAC = document.getElementById("NAFDAC");
const category = document.getElementById("category");
const quantity = document.getElementById("quantity");
const price = document.getElementById("unit_price");
const table = document.getElementById("tbody");
const submitBtn = document.querySelector("#submitBtn");

const expiry = document.getElementById("expiry_date");
const now = new Date();
const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(
  2,
  "0"
)}-${String(now.getDate()).padStart(2, "0")}`;
expiry.min = today;

function clearErrors() {
  document.querySelectorAll(".error").forEach((el) => (el.textContent = ""));
  message.textContent = "";
}

function showErrors(data) {
  const { status, ...fields } = data;
  for (const [field, errors] of Object.entries(fields)) {
    const text = Array.isArray(errors) ? errors.join(" ") : errors;
    const el = document.getElementById(`${field}-error`);
    if (el) {
      el.textContent = text;
    } else {
      message.textContent += `${text} `;
    }
  }
}

const rules = [
  { el: product, checks: { valueMissing: "Product name is required" } },
  {
    el: NAFDAC,
    checks: {
      valueMissing: "NAFDAC number is required",
      patternMismatch: "Incorrect format for NAFDAC.",
    },
  },
  { el: category, checks: { valueMissing: "Category is required" } },
  {
    el: quantity,
    checks: {
      valueMissing: "Quantity is required",
      rangeUnderflow: "Quantity is outside of acceptable range",
      rangeOverflow: "Quantity is outside of acceptable range",
    },
  },
  {
    el: price,
    checks: {
      valueMissing: "Unit price is required",
      badInput: "Invalid value. Numbers only.",
    },
  },
  {
    el: expiry,
    checks: {
      valueMissing: "Expiry date is required",
      rangeUnderflow: "Expiry date cannot be in the past",
    },
  },
];

rules.forEach(({ el, checks }) => {
  const eventName = el.tagName === "SELECT" ? "change" : "input";

  el.addEventListener(eventName, () => {
    el.setCustomValidity("");
    for (const [flag, message] of Object.entries(checks)) {
      if (el.validity[flag]) {
        el.setCustomValidity(message);
        break;
      }
    }
  });
});

form.addEventListener("submit", async function (event) {
  event.preventDefault();
  clearErrors();
  submitBtn.disabled = true;
  submitBtn.textContent = "Adding...";
  fieldset.disabled = true;

  const data = Object.fromEntries(new FormData(form));
  const url = "/inventory/";
  try {
    const response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });

    if (response.ok) {
      form.reset();
      getInventory();
    } else {
      const errors = await response.json();
      showErrors(errors);
    }
  } catch (error) {
    console.error(error.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Add Item";
    fieldset.disabled = false;
  }
});

async function getInventory() {
  const url = "/inventory/";
  try {
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error(`Response status: ${response.status}`);
    } else {
      const inventoryEntries = await response.json();
      buildInventory(inventoryEntries);
    }
  } catch (error) {
    console.error(error.message);
  }
}

function buildInventory(itemEntries) {
  table.replaceChildren();
  for (const item of itemEntries) {
    const row = document.createElement("tr");

    const values = [
      item.name,
      item.dosage,
      item.NAFDAC,
      item.category,
      item.quantity,
      item.unit_price,
      item.expiry_date,
    ];

    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.appendChild(cell);
    }

    table.appendChild(row);
  }
}

getInventory();
