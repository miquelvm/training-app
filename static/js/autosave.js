// Saves forms marked data-autosave as they change, and shows the result of every save.

const DELAY = 1000;

const unsaved = new Map(); // Form → number of edits not saved yet
const delays = new Map(); // Form → delayed save
const requests = new Map(); // Request → its form, status line and number of edits
const failures = new Map(); // Form → its status line
let finishing = null;

const isAutosave = (form) => form?.matches("[data-autosave]");

function save(form) {
  clearTimeout(delays.get(form));
  htmx.trigger(form, "save");
}

function countEdit(form) {
  unsaved.set(form, (unsaved.get(form) ?? 0) + 1);
}

function show(status, text, clearAfter) {
  clearTimeout(delays.get(status));
  status.textContent = "";
  if (!text) return;
  const message = document.createElement("span");
  message.textContent = text;
  status.append(message);
  if (clearAfter) delays.set(status, setTimeout(() => show(status), clearAfter));
}

function showFailure(status) {
  show(status, "Not saved");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button";
  button.textContent = "Retry";
  button.addEventListener("click", () => {
    for (const [form, line] of [...failures]) {
      if (line !== status) continue;
      failures.delete(form);
      if (isAutosave(form)) save(form);
      else form.requestSubmit();
    }
  });
  status.append(button);
}

// Typing is saved after a pause, everything else at once.
document.addEventListener("input", ({ target }) => {
  const { form } = target;
  if (!isAutosave(form)) return;
  countEdit(form);
  clearTimeout(delays.get(form));
  delays.set(form, setTimeout(() => save(form), DELAY));
});

document.addEventListener("change", ({ target, isTrusted }) => {
  const { form } = target;
  if (!isAutosave(form)) return;
  // The step buttons change a field without an input event.
  if (!isTrusted) countEdit(form);
  if (unsaved.has(form)) save(form);
});

document.addEventListener("htmx:beforeRequest", ({ detail }) => {
  const form = detail.elt;
  const status = form.closest("[data-saves]")?.querySelector(".save-status");
  if (!status) return;
  clearTimeout(delays.get(status));
  delays.set(status, setTimeout(() => show(status, "Saving"), 300));
  requests.set(detail.xhr, {
    form,
    status,
    edits: unsaved.get(form),
  });
});

// After signing out, every request ends at the login page. That is not a save.
document.addEventListener("htmx:beforeSwap", ({ detail }) => {
  const { responseURL } = detail.xhr;
  if (responseURL && new URL(responseURL).pathname !== detail.requestConfig.path) {
    detail.shouldSwap = false;
    detail.isError = true;
  }
});

document.addEventListener("htmx:afterRequest", ({ detail }) => {
  const request = requests.get(detail.xhr);
  if (!request) return;
  requests.delete(detail.xhr);
  const { form, status, edits } = request;
  clearTimeout(delays.get(status));
  failures.delete(form);

  if (detail.xhr.status === 422) {
    markInvalid(form, status);
    stopFinishing(status);
  } else if (!detail.successful) {
    failures.set(form, status);
    showFailure(status);
    stopFinishing(status);
  } else {
    if (unsaved.get(form) === edits) unsaved.delete(form);
    markInvalid(form);
    if ([...failures.values()].includes(status)) showFailure(status);
    else show(status, "Saved", 2000);
  }
  // The next request in the queue starts right after this event.
  setTimeout(finishWhenSaved);
});

function markInvalid(form, status) {
  const names = status?.querySelector("[data-invalid]")?.dataset.invalid.split(" ") ?? [];
  for (const field of form.elements) {
    if (names.includes(field.name)) field.setAttribute("aria-invalid", "true");
    else field.removeAttribute("aria-invalid");
  }
}

// Finish waits until everything is saved.

function pendingForms() {
  // An updated row replaces its forms.
  for (const form of unsaved.keys()) if (!form.isConnected) unsaved.delete(form);
  return [...unsaved.keys()];
}

function finishWhenSaved() {
  if (!finishing || pendingForms().length || requests.size) return;
  const form = finishing;
  finishing = null;
  form.requestSubmit();
}

function stopFinishing(status) {
  if (finishing) status.scrollIntoView({ block: "center" });
  finishing = null;
}

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (isAutosave(form)) {
    // Enter in a field.
    event.preventDefault();
    if (unsaved.has(form)) save(form);
  } else if (form.matches("[data-finish]") && (pendingForms().length || requests.size)) {
    event.preventDefault();
    finishing = form;
    pendingForms().forEach(save);
  }
});

// The page may be closed without another chance to save.
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "hidden") return;
  for (const form of pendingForms()) navigator.sendBeacon(form.action, new FormData(form));
});

// Going back can show an old copy of the page.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
