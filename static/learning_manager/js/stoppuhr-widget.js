(function () {
    const STORAGE_KEY = "lernzeitManager.stoppuhrState";

    function formatDuration(totalSeconds) {
        const hours = String(Math.floor(totalSeconds / 3600)).padStart(2, "0");
        const minutes = String(Math.floor((totalSeconds % 3600) / 60)).padStart(2, "0");
        const seconds = String(totalSeconds % 60).padStart(2, "0");

        return `${hours}:${minutes}:${seconds}`;
    }

    function formatStatus(status) {
        const labels = {
            bereit: "bereit",
            laeuft: "läuft",
            pausiert: "pausiert",
            gestoppt: "gestoppt",
        };

        return labels[status] || status;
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
        const currentUrl = new URL(window.location.href);

        let intervalId = null;
        let sessionStartIso = "";
        let runningSegmentStartedIso = "";
        let sessionEndIso = "";
        let accumulatedSeconds = 0;
        let status = "bereit";

        function loadState() {
            try {
                const rawState = window.sessionStorage.getItem(STORAGE_KEY);
                return rawState ? JSON.parse(rawState) : null;
            } catch (error) {
                return null;
            }
        }

        function persistState() {
            const state = {
                selectedGoalId: lernzielSelect.value,
                sessionStartIso: sessionStartIso,
                runningSegmentStartedIso: runningSegmentStartedIso,
                sessionEndIso: sessionEndIso,
                accumulatedSeconds: accumulatedSeconds,
                status: status,
            };

            window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
        }

        function clearPersistedState() {
            window.sessionStorage.removeItem(STORAGE_KEY);
        }

        function resetTimerState() {
            clearTimerInterval();
            sessionStartIso = "";
            runningSegmentStartedIso = "";
            sessionEndIso = "";
            accumulatedSeconds = 0;
            status = "bereit";
            lernzielSelect.value = "";
            syncSelectedGoal();
            updateDisplayedTime(0);
            updateStoredDuration(0);
            setStartzeit("");
            setEndzeit("");
            setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
            syncControls();
            clearPersistedState();
        }

        function getCurrentDurationSeconds(nowTimestamp) {
            if (status !== "laeuft" || !runningSegmentStartedIso) {
                return accumulatedSeconds;
            }

            const segmentStartedAt = Date.parse(runningSegmentStartedIso);
            if (Number.isNaN(segmentStartedAt)) {
                return accumulatedSeconds;
            }

            return accumulatedSeconds + Math.floor((nowTimestamp - segmentStartedAt) / 1000);
        }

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
            sessionEndIso = value;
            endzeitInput.value = value;
        }

        function syncSelectedGoal() {
            lernzielIdInput.value = lernzielSelect.value;
        }

        function setStatus(nextStatus, message) {
            status = nextStatus;
            widget.dataset.status = nextStatus;
            statusAnzeige.textContent = formatStatus(nextStatus);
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
            if (status !== "laeuft" || !runningSegmentStartedIso) {
                return;
            }

            const currentElapsedSeconds = getCurrentDurationSeconds(Date.now());
            updateDisplayedTime(currentElapsedSeconds);
            updateStoredDuration(currentElapsedSeconds);
            persistState();
        }

        function startTimer() {
            if (!hasSelectedGoal()) {
                setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
                syncControls();
                return;
            }

            const nowIso = new Date().toISOString();
            if (!sessionStartIso) {
                setStartzeit(nowIso);
            }
            runningSegmentStartedIso = nowIso;
            setEndzeit("");
            clearTimerInterval();
            intervalId = window.setInterval(tick, 1000);
            tick();
            setStatus("laeuft", "Zeitmessung läuft.");
            syncControls();
            persistState();
        }

        function pauseTimer() {
            if (status === "laeuft" && runningSegmentStartedIso) {
                accumulatedSeconds = getCurrentDurationSeconds(Date.now());
                runningSegmentStartedIso = "";
                clearTimerInterval();
                updateDisplayedTime(accumulatedSeconds);
                updateStoredDuration(accumulatedSeconds);
                setStatus("pausiert", "Zeitmessung pausiert.");
                syncControls();
                persistState();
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

            if (status === "laeuft" && runningSegmentStartedIso) {
                accumulatedSeconds = getCurrentDurationSeconds(Date.now());
            }

            runningSegmentStartedIso = "";
            clearTimerInterval();
            updateDisplayedTime(accumulatedSeconds);
            updateStoredDuration(accumulatedSeconds);
            setEndzeit(new Date().toISOString());
            setStatus("gestoppt", "Zeitmessung beendet. Bitte Lernzeit zum Speichern bestätigen.");
            syncControls();
            persistState();
        }

        function restoreState() {
            if (currentUrl.searchParams.has("lernzeit_gespeichert")) {
                resetTimerState();
                return;
            }

            const storedState = loadState();
            if (!storedState) {
                return;
            }

            lernzielSelect.value = storedState.selectedGoalId || "";
            syncSelectedGoal();
            setStartzeit(storedState.sessionStartIso || "");
            runningSegmentStartedIso = storedState.runningSegmentStartedIso || "";
            accumulatedSeconds = Number.isInteger(storedState.accumulatedSeconds)
                ? storedState.accumulatedSeconds
                : 0;
            setEndzeit(storedState.sessionEndIso || "");
            status = storedState.status || "bereit";

            const restoredDuration = getCurrentDurationSeconds(Date.now());
            updateDisplayedTime(restoredDuration);
            updateStoredDuration(restoredDuration);

            if (status === "laeuft" && runningSegmentStartedIso) {
                clearTimerInterval();
                intervalId = window.setInterval(tick, 1000);
                setStatus("laeuft", "Zeitmessung läuft.");
            } else if (status === "pausiert") {
                setStatus("pausiert", "Zeitmessung pausiert.");
            } else if (status === "gestoppt") {
                setStatus("gestoppt", "Zeitmessung beendet. Bitte Lernzeit zum Speichern bestätigen.");
            } else if (hasSelectedGoal()) {
                setStatus("bereit", "Bereit zum Starten.");
            } else {
                setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
            }

            syncControls();
            persistState();
        }

        lernzielSelect.addEventListener("change", function () {
            syncSelectedGoal();
            if (!hasSelectedGoal() && status === "bereit") {
                setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
            } else if (hasSelectedGoal() && status === "bereit") {
                hinweis.textContent = "Bereit zum Starten.";
            }

            syncControls();
            persistState();
        });

        startButton.addEventListener("click", startTimer);
        pauseButton.addEventListener("click", pauseTimer);
        stoppButton.addEventListener("click", stopTimer);
        widget.addEventListener("submit", function () {
            clearPersistedState();
        });

        updateDisplayedTime(0);
        updateStoredDuration(0);
        syncSelectedGoal();
        setStartzeit("");
        setEndzeit("");
        setStatus("bereit", "Bitte zuerst ein Lernziel auswählen.");
        syncControls();
        restoreState();
    });
})();
