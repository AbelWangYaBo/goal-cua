const menuToggle = document.querySelector(".menu-toggle");
const mobileNav = document.querySelector(".mobile-nav");

if (menuToggle && mobileNav) {
  menuToggle.addEventListener("click", () => {
    const open = menuToggle.getAttribute("aria-expanded") === "true";
    menuToggle.setAttribute("aria-expanded", String(!open));
    menuToggle.setAttribute("aria-label", open ? "打开导航" : "关闭导航");
    mobileNav.classList.toggle("is-open", !open);
    mobileNav.setAttribute("aria-hidden", String(open));
  });

  mobileNav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => {
      menuToggle.setAttribute("aria-expanded", "false");
      menuToggle.setAttribute("aria-label", "打开导航");
      mobileNav.classList.remove("is-open");
      mobileNav.setAttribute("aria-hidden", "true");
    });
  });
}

const revealItems = document.querySelectorAll(".reveal");

if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12, rootMargin: "0px 0px -40px 0px" },
  );

  revealItems.forEach((item) => observer.observe(item));
} else {
  revealItems.forEach((item) => item.classList.add("is-visible"));
}

const replayButton = document.querySelector("#replay-button");
const demoConsole = document.querySelector("#demo-console");

if (replayButton && demoConsole) {
  const steps = [...demoConsole.querySelectorAll(".trace-step")];
  let running = false;

  const sleep = (ms) => new Promise((resolve) => window.setTimeout(resolve, ms));

  const setStep = (step, state) => {
    step.classList.remove("is-active", "is-done", "is-waiting");
    if (state) step.classList.add(`is-${state}`);
    const label = step.querySelector(".trace-state");
    if (label) label.textContent = state === "done" ? "done" : state === "active" ? "running" : "waiting";
  };

  replayButton.addEventListener("click", async () => {
    if (running) return;
    running = true;
    replayButton.disabled = true;
    steps.forEach((step) => setStep(step, "waiting"));

    for (let index = 0; index < steps.length; index += 1) {
      setStep(steps[index], "active");
      await sleep(720);
      setStep(steps[index], "done");
      await sleep(160);
    }

    const artifact = demoConsole.querySelector(".artifact-card");
    if (artifact) {
      artifact.animate(
        [
          { transform: "scale(0.98)", opacity: 0.55 },
          { transform: "scale(1)", opacity: 1 },
        ],
        { duration: 420, easing: "cubic-bezier(0.16, 1, 0.3, 1)" },
      );
    }

    running = false;
    replayButton.disabled = false;
  });
}

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const target = document.getElementById(button.dataset.copy);
    if (!target) return;

    try {
      await navigator.clipboard.writeText(target.innerText);
      const previous = button.textContent;
      button.textContent = "已复制";
      window.setTimeout(() => {
        button.textContent = previous;
      }, 1400);
    } catch {
      button.textContent = "复制失败";
      window.setTimeout(() => {
        button.textContent = "复制";
      }, 1400);
    }
  });
});

const year = document.querySelector("#year");
if (year) year.textContent = String(new Date().getFullYear());
