// Set rows, tallies and focus on the log page.

let emptyInput = null;

document.addEventListener("focusin", ({ target }) => {
  emptyInput = target.matches("[data-fill]") && target.value === "" ? target : null;
});

// Runs before the form is saved, so the filled sets are saved with it.
document.addEventListener(
  "change",
  ({ target }) => {
    // A value typed in an empty set also fills the later sets that are still empty.
    if (target === emptyInput && target.value !== "") {
      const same = [...target.form.querySelectorAll(`[data-fill="${target.dataset.fill}"]`)];
      for (const input of same.slice(same.indexOf(target) + 1)) {
        if (input.value === "") input.value = target.value;
      }
      emptyInput = null;
    }
    const count = target.parentElement?.querySelector("[data-count]");
    if (count) count.textContent = target.value || 0;
  },
  true,
);

// A pressed button may be gone after the update. Then continue from the row.
document.addEventListener("htmx:afterSettle", ({ detail }) => {
  if (document.activeElement === document.body) {
    detail.target.querySelector(":scope > details > summary")?.focus({ preventScroll: true });
  }
});
