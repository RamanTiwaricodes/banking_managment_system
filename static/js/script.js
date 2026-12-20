/* ApexTrust Bank - Interactive Client-Side Helpers */

document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar drawer toggle
  const toggleBtn = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");

  if (toggleBtn && sidebar && backdrop) {
    const closeSidebar = () => {
      sidebar.classList.remove("open");
      backdrop.classList.remove("open");
    };
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      backdrop.classList.toggle("open");
    });
    backdrop.addEventListener("click", closeSidebar);
  }

  // Auto-dismiss non-error flash messages after 6 seconds
  document.querySelectorAll(".alert-dismissible.auto-dismiss").forEach((alertEl) => {
    setTimeout(() => {
      if (window.bootstrap && bootstrap.Alert) {
        bootstrap.Alert.getOrCreateInstance(alertEl).close();
      }
    }, 6000);
  });

  // Confirmation dialogs for sensitive actions
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const msg = form.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        event.preventDefault();
        return;
      }
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.dataset.originalHtml = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing...`;
      }
    });
  });

  // Loading indicator for standard banking forms
  document.querySelectorAll("form.show-loader").forEach((form) => {
    form.addEventListener("submit", () => {
      if (!form.checkValidity()) return;
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Please wait...`;
      }
    });
  });

  // Password visibility toggle
  document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = document.querySelector(btn.getAttribute("data-toggle-password"));
      if (!input) return;
      const isHidden = input.type === "password";
      input.type = isHidden ? "text" : "password";
      const icon = btn.querySelector("i");
      if (icon) {
        icon.classList.toggle("fa-eye", !isHidden);
        icon.classList.toggle("fa-eye-slash", isHidden);
      }
    });
  });
});

// Helper: Render ApexTrust Monthly Cash Flow Bar Chart
function renderMonthlyChart(canvasId, labels, deposits, withdrawals) {
  const el = document.getElementById(canvasId);
  if (!el || typeof Chart === "undefined") return;
  new Chart(el.getContext("2d"), {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Inflow / Deposits (₹)",
          data: deposits,
          backgroundColor: "rgba(11, 37, 69, 0.88)",
          borderRadius: 7,
          barPercentage: 0.72,
          categoryPercentage: 0.68,
        },
        {
          label: "Outflow / Withdrawals (₹)",
          data: withdrawals,
          backgroundColor: "rgba(212, 155, 39, 0.88)",
          borderRadius: 7,
          barPercentage: 0.72,
          categoryPercentage: 0.68,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: "top",
          labels: { usePointStyle: true, padding: 14, font: { size: 12, weight: "600" } },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ₹${Number(ctx.raw).toLocaleString("en-IN", { minimumFractionDigits: 2 })}`,
          },
        },
      },
      scales: {
        y: {
          beginAtZero: true,
          grid: { color: "#e8edf5" },
          ticks: {
            callback: (val) => "₹" + Number(val).toLocaleString("en-IN"),
            font: { size: 11 },
          },
        },
        x: {
          grid: { display: false },
          ticks: { font: { size: 11 } },
        },
      },
    },
  });
}

// Helper: Render Transaction Type Doughnut Chart
function renderBreakdownChart(canvasId, labels, values) {
  const el = document.getElementById(canvasId);
  if (!el || typeof Chart === "undefined") return;
  new Chart(el.getContext("2d"), {
    type: "doughnut",
    data: {
      labels: labels,
      datasets: [
        {
          data: values,
          backgroundColor: ["#0b2545", "#d49b27", "#dc2626", "#0f766e"],
          borderWidth: 2,
          borderColor: "#ffffff",
          hoverOffset: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "66%",
      plugins: {
        legend: {
          position: "bottom",
          labels: { usePointStyle: true, padding: 12, font: { size: 12, weight: "600" } },
        },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.label}: ${ctx.raw} txns`,
          },
        },
      },
    },
  });
}
