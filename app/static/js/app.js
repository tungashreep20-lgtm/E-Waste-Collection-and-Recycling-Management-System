document.addEventListener("DOMContentLoaded", () => {
  const resetTokenInput = document.getElementById("password-reset-token");
  if (resetTokenInput && window.location.hash.length > 1) {
    resetTokenInput.value = window.location.hash.slice(1);
    window.history.replaceState(
      null,
      document.title,
      window.location.pathname + window.location.search,
    );
  }

  document.querySelectorAll(".flash").forEach((message) => {
    window.setTimeout(() => {
      message.classList.add("flash-dismissed");
      window.setTimeout(() => message.remove(), 300);
    }, 5000);
  });

  const revealItems = document.querySelectorAll(".reveal");
  if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    revealItems.forEach((item) => item.classList.add("is-visible"));
    return;
  }

  const revealObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.18 });

  revealItems.forEach((item) => revealObserver.observe(item));
});
