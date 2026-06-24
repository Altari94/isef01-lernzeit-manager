(function () {
    function formatDuration(totalSeconds) {
        const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
        const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
        const seconds = String(totalSeconds % 60).padStart(2, "0");

        return `${hours}:${minutes}:${seconds}`;
    }

    document.addEventListener("DOMContentLoaded", function () {
        const widget = document.getElementById("stoppuhr-widget");
        if (!widget) {
            return;
        }

        const lernzielSelect = document.getElementById("stoppuhr-lernziel-auswahl");
        const lernzielIdInput = document.getElementById("stoppuhr-lernziel-id");
        const zeitAnzeige = document.getElementById("stoppuhr-zeit");
        const startButton = document.getElementById("stoppuhr-start");
        const pauseButton = document.getElementById("stoppuhr-pause");
        const stoppButton = document.getElementById("stoppuhr-stopp");
        const speichernButton = document.getElementById("stoppuhr-speichern");
        const dauerInput = document.getElementById("stoppuhr-dauer-sekunden");
        const startzeitInput = document.getElementById("stoppuhr-startzeit");
        const endzeitInput = document.getElementById("stoppuhr-endzeit");
        const statusAnzeige = document.getElementById("stoppuhr-status");
        const hinweis = document.getElementById("stoppuhr-hinweis");

        let intervalId = null;
        let startTimestamp = null;
        let sessionStartIso = "";
        let elapsedSeconds = 0;
        let status = "bereit";

        function hasSelectedGoal() {
            return Boolean(lernzielSelect && lernzielSelect.value);
        }

        function clearTimerInterval() {
            if (intervalId) {
                window.clearInterval(intervalId);
                intervalId = null;
            }
        }

        function updateDisplayedTime(seconds) {
            zeitAnzeige.textContent = formatDuration(seconds);
        }

        function updateStoredDuration(seconds) {
            widget.dataset.dauerSekunden = String(seconds);
            dauerInput.value = String(seconds);
        }

        function setStartzeit(value) {
            sessionStartIso = value;
            startzeitInput.value = value;
        }

        function setEndzeit(value) {
            endzeitInput.value = value;
        }

        function syncSelectedGoal() {
            lernzielIdInput.value = lernzielSelect.value;
        }

        function setStatus(nextStatus, message) {
            status = nextStatus;
            widget.dataset.status = nextStatus;
            statusAnzeige.textContent = nextStatus;
            if (message) {
                hinweis.textContent = message;
            }
        }

        function syncControls() {
            const goalSelected = hasSelectedGoal();
            const isRunning = status === "laeuft";
            const isPaused = status === "pausiert";
            const isStopped = status === "gestoppt";

            lernzielSelect.disabled = isRunning || isPaused || isStopped;
            startButton.disabled = !goalSelected || isRunning || isPaused || isStopped;
            pauseButton.disabled = !goalSelected || (!isRunning && !isPaused);
            stoppButton.disabled = !goalSelected || (status !== "laeuft" && status !== "pausiert");
            speichernButton.disabled = !goalSelected || !isStopped;
            speichernButton.hidden = !isStopped;
            pauseButton.textContent = isPaused ? "Fortsetzen" : "Pause";

            if (!goalSelected && status === "bereit") {
                hinweis.textContent = "Bitte zuerst ein Lernziel auswählen.";
            }
        }

        function tick() {
            if (!startTimestamp) {
                return;
            }

            const currentElapsedSeconds = elapsedSeconds + Math.floor((Date.now() - startTimestamp) / 1000);
            updateDisplayedTime(currentElapsedSeconds);
            updateStoredDuration(currentElapsedSeconds);
        }

        function startTimer() {
            if (!hasSelectedGoal()) {
                setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
                syncControls();
                return;
            }

            startTimestamp = Date.now();
            if (!sessionStartIso) {
                setStartzeit(new Date(startTimestamp).toISOString());
            }
            clearTimerInterval();
            intervalId = window.setInterval(tick, 1000);
            tick();
            setStatus("laeuft", "Zeitmessung läuft.");
            syncControls();
        }

        function pauseTimer() {
            if (status === "laeuft" && startTimestamp) {
                elapsedSeconds += Math.floor((Date.now() - startTimestamp) / 1000);
                startTimestamp = null;
                clearTimerInterval();
                updateDisplayedTime(elapsedSeconds);
                updateStoredDuration(elapsedSeconds);
                setStatus("pausiert", "Zeitmessung pausiert.");
                syncControls();
                return;
            }

            if (status === "pausiert") {
                startTimer();
            }
        }

        function stopTimer() {
            if (status !== "laeuft" && status !== "pausiert") {
                return;
            }

            if (status === "laeuft" && startTimestamp) {
                elapsedSeconds += Math.floor((Date.now() - startTimestamp) / 1000);
            }

            startTimestamp = null;
            clearTimerInterval();
            updateDisplayedTime(elapsedSeconds);
            updateStoredDuration(elapsedSeconds);
            setEndzeit(new Date().toISOString());
            setStatus("gestoppt", "Zeitmessung beendet. Bitte Lernzeit zum Speichern bestätigen.");
            syncControls();
        }

        lernzielSelect.addEventListener("change", function () {
            syncSelectedGoal();
            if (!hasSelectedGoal() && status === "bereit") {
                setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
            } else if (hasSelectedGoal() && status === "bereit") {
                hinweis.textContent = "Bereit zum Starten.";
            }

            syncControls();
        });

        startButton.addEventListener("click", startTimer);
        pauseButton.addEventListener("click", pauseTimer);
        stoppButton.addEventListener("click", stopTimer);

        updateDisplayedTime(0);
        updateStoredDuration(0);
        syncSelectedGoal();
        setStartzeit("");
        setEndzeit("");
        setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
        syncControls();
    });
})();
