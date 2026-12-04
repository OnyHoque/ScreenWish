const formatter = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

for (const time of document.querySelectorAll("time[datetime]")) {
  const date = new Date(time.dateTime);
  if (Number.isFinite(date.getTime())) {
    time.textContent = formatter.format(date);
  }
}

for (const poster of document.querySelectorAll(".artwork img")) {
  poster.addEventListener("error", () => poster.remove(), { once: true });
  if (poster.complete && !poster.naturalWidth) poster.remove();
}

for (const form of document.querySelectorAll("[data-confirm-delete]")) {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Delete this request?")) event.preventDefault();
  });
}
