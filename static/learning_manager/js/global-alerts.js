(function () {
    document.addEventListener("DOMContentLoaded", function () {
        const alerts = document.querySelectorAll("[data-alert-kind]");

        function dismissAlert(alert) {
            if (!alert || alert.dataset.alertClosing === "1") {
                return;
            }

            alert.dataset.alertClosing = "1";
            alert.classList.add("global-alert-is-hiding");

            window.setTimeout(function () {
                alert.remove();
            }, 300);
        }

        alerts.forEach(function (alert) {
            const closeButton = alert.querySelector("[data-alert-close]");
            if (closeButton) {
                closeButton.addEventListener("click", function () {
                    dismissAlert(alert);
                });
            }

            if (alert.dataset.alertKind === "success") {
                window.setTimeout(function () {
                    dismissAlert(alert);
                }, 4000);
            }
        });
    });
})();
