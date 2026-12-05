document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  document.querySelectorAll(".flash-close").forEach((button) => {
    button.addEventListener("click", () => button.closest(".flash")?.remove());
  });

  const menuButton = document.querySelector(".mobile-menu");
  const sidebar = document.getElementById("sidebar");
  menuButton?.addEventListener("click", () => {
    const open = sidebar.classList.toggle("sidebar-open");
    menuButton.setAttribute("aria-expanded", String(open));
  });

  const chartData = document.getElementById("category-chart-data");
  const chartCanvas = document.getElementById("categoryChart");
  if (chartData && chartCanvas && window.Chart) {
    const { labels, values } = JSON.parse(chartData.textContent);
    new Chart(chartCanvas, {
      type: "doughnut",
      data: {
        labels,
        datasets: [{
          data: values,
          backgroundColor: ["#6d5ce8", "#3b82f6", "#f59e0b", "#14b8a6", "#ec6683", "#8b70d6", "#61a89a", "#9aa6b8"],
          borderWidth: 0,
          hoverOffset: 5,
        }],
      },
      options: {
        maintainAspectRatio: false,
        cutout: "70%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { usePointStyle: true, pointStyle: "circle", padding: 17, color: "#657087", font: { family: "DM Sans", size: 11 } },
          },
        },
      },
    });
  }

  const notificationButton = document.getElementById("enable-notifications");
  const alertData = document.getElementById("browser-notification-data");
  const showAlerts = () => {
    if (!alertData || !("Notification" in window) || Notification.permission !== "granted") return;
    let seen = {};
    try {
      seen = JSON.parse(localStorage.getItem("lifedesk-notifications-seen") || "{}");
    } catch {
      seen = {};
    }
    const alerts = JSON.parse(alertData.textContent);
    alerts.forEach((alert) => {
      const key = `${alert.id}:${alert.due_date}:${alert.priority}`;
      if (seen[key]) return;
      const detail = alert.priority === "Overdue" ? "This reminder is overdue." : `Due ${alert.due_date}.`;
      new Notification(alert.title, { body: detail, tag: key });
      seen[key] = Date.now();
    });
    try {
      localStorage.setItem("lifedesk-notifications-seen", JSON.stringify(seen));
    } catch {
      // Browser storage can be disabled; alerts still work for this page view.
    }
  };

  if (notificationButton) {
    if (!("Notification" in window)) {
      notificationButton.disabled = true;
      notificationButton.title = "This browser does not support desktop notifications.";
    } else if (Notification.permission === "granted") {
      notificationButton.innerHTML = '<i class="bi bi-bell-fill"></i> Browser alerts on';
      showAlerts();
    } else if (Notification.permission === "denied") {
      notificationButton.disabled = true;
      notificationButton.title = "Notifications are blocked in this browser's site settings.";
    }
    notificationButton.addEventListener("click", async () => {
      if (!("Notification" in window)) return;
      const permission = await Notification.requestPermission();
      if (permission === "granted") {
        notificationButton.innerHTML = '<i class="bi bi-bell-fill"></i> Browser alerts on';
        showAlerts();
      } else {
        notificationButton.textContent = permission === "denied" ? "Alerts blocked in browser settings" : "Browser alerts not enabled";
      }
    });
  }
});
