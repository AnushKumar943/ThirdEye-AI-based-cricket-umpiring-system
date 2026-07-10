const green = "#154734";
const maroon = "#9b1c31";
const lime = "#d6a84f";
const grid = "rgba(112, 16, 34, 0.13)";

function applyTheme(theme) {
    document.body.classList.toggle("dark-theme", theme === "dark");
    document.querySelectorAll("[data-theme-toggle]").forEach((toggle) => {
        toggle.checked = theme === "dark";
    });
}

const savedTheme = localStorage.getItem("thirdeyeTheme") || "light";
applyTheme(savedTheme);
const appSettings = JSON.parse(localStorage.getItem("thirdeyeSettings") || "{}");

function settingEnabled(name) {
    return appSettings[name] !== false;
}

function applyFeatureSettings() {
    document.querySelectorAll("[href='/live']").forEach((link) => {
        link.classList.toggle("disabled-link", !settingEnabled("liveCamera"));
        link.setAttribute("aria-disabled", String(!settingEnabled("liveCamera")));
    });

    document.querySelectorAll("a[href*='download-report'], a[href*='download-pdf-report']").forEach((link) => {
        link.classList.toggle("disabled-link", !settingEnabled("reportDownloads"));
        link.setAttribute("aria-disabled", String(!settingEnabled("reportDownloads")));
    });
}

document.querySelectorAll("[data-theme-toggle]").forEach((toggle) => {
    toggle.addEventListener("change", () => {
        const theme = toggle.checked ? "dark" : "light";
        localStorage.setItem("thirdeyeTheme", theme);
        applyTheme(theme);
    });
});

document.querySelectorAll("[data-setting-toggle]").forEach((toggle) => {
    toggle.checked = appSettings[toggle.dataset.settingToggle] !== false;
    toggle.addEventListener("change", () => {
        appSettings[toggle.dataset.settingToggle] = toggle.checked;
        localStorage.setItem("thirdeyeSettings", JSON.stringify(appSettings));
        applyFeatureSettings();
    });
});

document.addEventListener("click", (event) => {
    const disabledLink = event.target.closest(".disabled-link");
    if (!disabledLink) return;
    event.preventDefault();
});

applyFeatureSettings();

function makeChart(id, config) {
    const element = document.getElementById(id);
    if (!element || !window.Chart) return;
    return new Chart(element, config(element));
}

document.querySelectorAll("[data-count]").forEach((node) => {
    const finalValue = Number(node.dataset.count || 0);
    let current = 0;
    const steps = 28;
    const increment = Math.max(1, Math.ceil(finalValue / steps));
    const timer = setInterval(() => {
        current = Math.min(finalValue, current + increment);
        node.textContent = current;
        if (current >= finalValue) clearInterval(timer);
    }, 24);
});

makeChart("analysisChart", (canvas) => ({
    type: "bar",
    data: {
        labels: ["LBW", "Boundary", "Heat Map"],
        datasets: [{
            label: "Analyses",
            data: [canvas.dataset.lbw || 0, canvas.dataset.boundary || 0, canvas.dataset.heatmap || 0],
            backgroundColor: [maroon, green, lime],
            borderRadius: 8
        }]
    },
    options: {
        responsive: true,
        plugins: { legend: { display: false } },
        scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true, grid: { color: grid }, ticks: { precision: 0 } }
        }
    }
}));

makeChart("boundaryChart", () => ({
    type: "line",
    data: {
        labels: ["Contact", "30m", "50m", "70m", "Rope"],
        datasets: [{
            label: "Projected distance",
            data: [0, 34, 56, 72, 84],
            borderColor: green,
            backgroundColor: "rgba(155, 28, 49, .12)",
            fill: true,
            tension: .35,
            pointRadius: 4
        }]
    },
    options: {
        plugins: { legend: { display: false } },
        scales: {
            x: { grid: { display: false } },
            y: { beginAtZero: true, grid: { color: grid } }
        }
    }
}));

makeChart("playerBattingChart", () => ({
    type: "radar",
    data: {
        labels: ["Timing", "Power", "Control", "Rotation", "Strike Rate"],
        datasets: [{ data: [82, 76, 88, 71, 91], borderColor: maroon, backgroundColor: "rgba(155, 28, 49, .18)" }]
    },
    options: { plugins: { legend: { display: false } } }
}));

makeChart("playerBowlingChart", () => ({
    type: "doughnut",
    data: {
        labels: ["Dot Balls", "Good Length", "Yorkers", "Variations"],
        datasets: [{ data: [36, 28, 18, 18], backgroundColor: [maroon, green, lime, "#f1d9a5"] }]
    },
    options: { plugins: { legend: { position: "bottom" } } }
}));

document.querySelectorAll("[data-map-search]").forEach((button) => {
    button.addEventListener("click", () => {
        const input = document.getElementById(button.dataset.mapSearch);
        const frame = document.getElementById(button.dataset.mapTarget);
        if (!input || !frame) return;

        const query = encodeURIComponent(input.value.trim() || input.defaultValue);
        frame.src = `https://www.google.com/maps?q=${query}&output=embed`;
    });
});

document.querySelectorAll("[data-live-select]").forEach((select) => {
    select.addEventListener("change", () => {
        if (select.value) {
            window.location.href = select.value;
        }
    });
});

document.querySelectorAll("[data-live-feed]").forEach((feed) => {
    const wrap = feed.closest(".live-stream-wrap");
    const message = document.querySelector("[data-live-message]");
    const status = document.querySelector("[data-live-status]");
    const retryButton = document.querySelector("[data-live-retry]");
    const baseSrc = feed.dataset.streamSrc || feed.src;

    function setState(text, connected) {
        if (status) status.textContent = text;
        if (wrap) wrap.classList.toggle("is-connected", connected);
        if (message && !connected) {
            message.querySelector("strong").textContent = text;
        }
    }

    function reloadStream() {
        setState("Connecting to stream", false);
        feed.src = `${baseSrc}?v=${Date.now()}`;
    }

    feed.addEventListener("load", () => setState("Live stream connected", true));
    feed.addEventListener("error", () => setState("Stream not available", false));

    if (retryButton) {
        retryButton.addEventListener("click", reloadStream);
    }

    setTimeout(() => {
        if (!wrap || wrap.classList.contains("is-connected")) return;
        setState("Still waiting for camera", false);
    }, 6000);
});

document.querySelectorAll("[data-profile-edit]").forEach((button) => {
    button.addEventListener("click", () => {
        const form = document.querySelector("[data-profile-form]");
        if (!form) return;
        form.querySelectorAll("input, textarea, select, button[data-profile-save]").forEach((field) => {
            field.disabled = false;
        });
        button.textContent = "Editing";
        button.disabled = true;
    });
});

document.querySelectorAll("form").forEach((form) => {
    const videoInput = form.querySelector("[data-cricket-video]");
    if (!videoInput) return;

    form.addEventListener("submit", (event) => {
        const file = videoInput.files && videoInput.files[0];
        if (!file) return;

        const name = file.name.toLowerCase();
        const keywords = ["cricket", "match", "ball", "bat", "bowling", "bowler", "batter", "batsman", "lbw", "boundary", "pitch", "wicket", "over", "innings"];
        const hasKeyword = keywords.some((keyword) => name.includes(keyword));
        if (settingEnabled("cricketVideoCheck") && !hasKeyword) {
            event.preventDefault();
            alert("Upload only cricket video for analysis.");
        }
    });
});

document.querySelectorAll("[data-alert-message]").forEach((node) => {
    if (node.dataset.alertMessage) alert(node.dataset.alertMessage);
});

function initScoreboard() {
    const root = document.querySelector("[data-scoreboard]");
    if (!root) return;

    const $ = (selector) => root.querySelector(selector);
    const formatOvers = (balls) => `${Math.floor(balls / 6)}.${balls % 6}`;
    const rate = (runs, balls) => balls ? (runs / (balls / 6)).toFixed(2) : "0.00";
    const strikerRate = (runs, balls) => balls ? ((runs / balls) * 100).toFixed(2) : "0.00";
    const clone = (value) => JSON.parse(JSON.stringify(value));

    let state = {
        matchId: Date.now().toString(),
        innings: 1,
        maxOvers: 20,
        teams: ["Mumbai Strikers", "Delhi Royals"],
        target: null,
        matchFinished: false,
        history: [],
        completedInnings: [],
        current: null
    };
    let savedMatches = JSON.parse(localStorage.getItem("thirdeyeScorecards") || "[]");
    const params = new URLSearchParams(window.location.search);

    function persistMatches() {
        localStorage.setItem("thirdeyeScorecards", JSON.stringify(savedMatches.slice(0, 12)));
    }

    function setScorecardMode(show) {
        const summary = $("[data-summary-panel]");
        const view = $("[data-scorecard-view]");
        const showScorecard = Boolean(show);
        if (summary) {
            summary.hidden = showScorecard;
            summary.style.display = showScorecard ? "none" : "";
        }
        if (view) {
            view.hidden = !showScorecard;
            view.style.display = showScorecard ? "" : "none";
        }
    }

    function emptyInnings() {
        return {
            runs: 0,
            wickets: 0,
            balls: 0,
            extras: { wide: 0, noball: 0, bye: 0, legbye: 0 },
            striker: "Rohit Sharma",
            nonStriker: "Virat Kohli",
            bowler: "Jasprit Bumrah",
            batters: {},
            bowlers: {},
            currentOver: [],
            overs: []
        };
    }

    function ensureInnings() {
        if (!state.current) state.current = emptyInnings();
        ensureBatter(state.current.striker);
        ensureBatter(state.current.nonStriker);
        ensureBowler(state.current.bowler);
    }

    function ensureBatter(name) {
        if (!state.current.batters[name]) {
            state.current.batters[name] = { name, runs: 0, balls: 0, fours: 0, sixes: 0, out: false };
        }
    }

    function ensureBowler(name) {
        if (!state.current.bowlers[name]) {
            state.current.bowlers[name] = { name, balls: 0, runs: 0, wickets: 0 };
        }
    }

    function saveHistory() {
        state.history.push(clone({ ...state, history: [] }));
        if (state.history.length > 80) state.history.shift();
    }

    function overStats(balls) {
        return balls.reduce((stats, ball) => {
            if (ball === "W") stats.wickets += 1;
            if (ball === "Wd" || ball === "Nb" || ball === "B" || ball === "Lb") stats.runs += 1;
            const numeric = Number(ball);
            if (!Number.isNaN(numeric)) stats.runs += numeric;
            return stats;
        }, { runs: 0, wickets: 0 });
    }

    function legalBall(label, batterRuns, teamRuns, isWicket = false, isBatterBall = true) {
        if (appSettings.manualScoring === false) return;
        if (state.matchFinished) return;
        ensureInnings();
        saveHistory();

        const batter = state.current.batters[state.current.striker];
        const bowler = state.current.bowlers[state.current.bowler];

        state.current.runs += teamRuns;
        state.current.balls += 1;
        state.current.currentOver.push(label);
        bowler.balls += 1;
        bowler.runs += teamRuns;

        if (isBatterBall) {
            batter.balls += 1;
            batter.runs += batterRuns;
            if (batterRuns === 4) batter.fours += 1;
            if (batterRuns === 6) batter.sixes += 1;
        }

        if (isWicket) {
            state.current.wickets += 1;
            bowler.wickets += 1;
            batter.out = true;
        }

        if ([1, 3].includes(batterRuns)) swapStrike();
        if (state.current.balls % 6 === 0) completeOver();
        checkInningsEnd();
        render();
    }

    function addRun(runs) {
        legalBall(String(runs), runs, runs);
    }

    function addExtra(type) {
        if (appSettings.manualScoring === false) return;
        if (state.matchFinished) return;
        ensureInnings();
        saveHistory();

        const labels = { wide: "Wd", noball: "Nb", bye: "B", legbye: "Lb" };
        const legal = type === "bye" || type === "legbye";
        const bowler = state.current.bowlers[state.current.bowler];

        state.current.runs += 1;
        state.current.extras[type] += 1;
        state.current.currentOver.push(labels[type]);

        if (type === "wide" || type === "noball") {
            bowler.runs += 1;
        }

        if (legal) {
            state.current.balls += 1;
            bowler.balls += 1;
            if (state.current.balls % 6 === 0) completeOver();
        }

        checkInningsEnd();
        render();
    }

    function addWicket() {
        if (state.matchFinished) return;
        legalBall("W", 0, 0, true);
    }

    function swapStrike() {
        const next = state.current.striker;
        state.current.striker = state.current.nonStriker;
        state.current.nonStriker = next;
    }

    function completeOver() {
        state.current.overs.push({
            over: state.current.overs.length + 1,
            bowler: state.current.bowler,
            balls: [...state.current.currentOver],
            ...overStats(state.current.currentOver),
            score: `${state.current.runs}/${state.current.wickets}`
        });
        state.current.currentOver = [];
        swapStrike();
    }

    function checkInningsEnd() {
        const maxBalls = state.maxOvers * 6;
        const allOut = state.current.wickets >= 10;
        const oversDone = state.current.balls >= maxBalls;
        const chaseDone = state.innings === 2 && state.target && state.current.runs >= state.target;
        if (allOut || oversDone || chaseDone) endInnings();
    }

    function endInnings() {
        ensureInnings();
        if (state.current.currentOver.length) {
            state.current.overs.push({
                over: state.current.overs.length + 1,
                bowler: state.current.bowler,
                balls: [...state.current.currentOver],
                ...overStats(state.current.currentOver),
                score: `${state.current.runs}/${state.current.wickets}`
            });
            state.current.currentOver = [];
        }

        if (state.innings === 1) {
            state.completedInnings[0] = clone(state.current);
            state.target = state.current.runs + 1;
            state.innings = 2;
            const next = emptyInnings();
            next.striker = "David Warner";
            next.nonStriker = "KL Rahul";
            next.bowler = "Mohammed Shami";
            state.current = next;
        } else {
            state.completedInnings[1] = clone(state.current);
            state.matchFinished = true;
            saveMatch();
            showWinnerOverlay();
        }
        render();
    }

    function applySetup() {
        if (state.matchFinished) return;
        saveHistory();
        state.teams = [($("[data-team-one]").value || "Team A").trim(), ($("[data-team-two]").value || "Team B").trim()];
        state.maxOvers = Math.max(1, Number($("[data-match-overs]").value || 20));
        state.current.striker = ($("[data-striker-name]").value || "Striker").trim();
        state.current.nonStriker = ($("[data-nonstriker-name]").value || "Non-Striker").trim();
        state.current.bowler = ($("[data-bowler-name]").value || "Bowler").trim();
        ensureInnings();
        render();
    }

    function applyUrlTeams() {
        const teamA = params.get("teamA");
        const teamB = params.get("teamB");
        const overs = params.get("overs");
        if (teamA) $("[data-team-one]").value = teamA;
        if (teamB) $("[data-team-two]").value = teamB;
        if (overs) $("[data-match-overs]").value = overs;
        if (teamA || teamB) applySetup();
    }

    function setNewBatter() {
        if (state.matchFinished) return;
        const input = $("[data-new-batter]");
        const name = (input.value || "").trim();
        if (!name) return;
        saveHistory();
        state.current.striker = name;
        ensureBatter(name);
        input.value = "";
        render();
    }

    function resetMatch() {
        state = {
            matchId: Date.now().toString(),
            innings: 1,
            maxOvers: Math.max(1, Number($("[data-match-overs]").value || 20)),
            teams: [($("[data-team-one]").value || "Team A").trim(), ($("[data-team-two]").value || "Team B").trim()],
            target: null,
            matchFinished: false,
            history: [],
            completedInnings: [],
            current: emptyInnings()
        };
        applySetup();
    }

    function newMatch() {
        resetMatch();
        setReadOnly(false);
        setScorecardMode(true);
        window.history.replaceState({}, "", `${window.location.pathname}?new=1`);
    }

    function undo() {
        const previous = state.history.pop();
        if (!previous) return;
        const history = state.history;
        state = previous;
        state.history = history;
        render();
    }

    function battingRows() {
        return Object.values(state.current.batters).map((batter) => `
            <tr>
                <td>${batter.name}${batter.name === state.current.striker ? " *" : ""}${batter.out ? " out" : ""}</td>
                <td>${batter.runs}</td>
                <td>${batter.balls}</td>
                <td>${batter.fours}</td>
                <td>${batter.sixes}</td>
                <td>${strikerRate(batter.runs, batter.balls)}</td>
            </tr>
        `).join("");
    }

    function bowlingRows() {
        const completedOvers = state.current.overs || [];
        return Object.values(state.current.bowlers).map((bowler) => `
            <tr>
                <td>${bowler.name}${bowler.name === state.current.bowler ? " *" : ""}</td>
                <td>${formatOvers(bowler.balls)}</td>
                <td>${completedOvers.filter((over) => over.bowler === bowler.name && Number(over.runs || 0) === 0).length}</td>
                <td>${bowler.runs}</td>
                <td>${bowler.wickets}</td>
                <td>${bowler.wickets ? (bowler.runs / bowler.wickets).toFixed(2) : "-"}</td>
                <td>${rate(bowler.runs, bowler.balls)}</td>
            </tr>
        `).join("");
    }

    function resultText() {
        if (state.innings === 1) return "Match in progress";
        if (state.target && state.current.runs >= state.target) {
            const wicketsLeft = 10 - state.current.wickets;
            return `${state.teams[1]} won by ${wicketsLeft} wicket${wicketsLeft === 1 ? "" : "s"}`;
        }
        const ballsLeft = Math.max(0, state.maxOvers * 6 - state.current.balls);
        if (state.current.wickets >= 10 || ballsLeft === 0) {
            const margin = Math.max(0, state.target - state.current.runs - 1);
            if (margin === 0) return "Match tied";
            return `${state.teams[0]} won by ${margin} run${margin === 1 ? "" : "s"}`;
        }
        return "Match in progress";
    }

    function playerOfMatch() {
        const innings = [...state.completedInnings, state.current].filter(Boolean);
        const batters = innings.flatMap((item) => Object.values(item.batters || {}));
        const bowlers = innings.flatMap((item) => Object.values(item.bowlers || {}));
        const topBatter = batters.sort((a, b) => b.runs - a.runs)[0];
        const topBowler = bowlers.sort((a, b) => (b.wickets * 25 - b.runs) - (a.wickets * 25 - a.runs))[0];
        if (topBowler && (!topBatter || topBowler.wickets >= 3)) return `${topBowler.name} (${topBowler.wickets} wickets)`;
        if (topBatter) return `${topBatter.name} (${topBatter.runs} runs)`;
        return "To be decided";
    }

    function chaseText() {
        if (state.innings === 1) {
            return `${state.teams[0]} are setting a target. ${state.maxOvers * 6 - state.current.balls} balls remaining.`;
        }
        const needed = Math.max(0, state.target - state.current.runs);
        const ballsLeft = Math.max(0, state.maxOvers * 6 - state.current.balls);
        if (needed === 0) return `${state.teams[1]} won the chase.`;
        return `${state.teams[1]} need ${needed} runs from ${ballsLeft} balls. Required rate ${rate(needed, ballsLeft)}.`;
    }

    function render() {
        ensureInnings();
        const battingTeam = state.innings === 1 ? state.teams[0] : state.teams[1];
        const bowlingTeam = state.innings === 1 ? state.teams[1] : state.teams[0];

        $("[data-batting-team]").textContent = battingTeam;
        $("[data-bowling-team]").textContent = bowlingTeam;
        $("[data-innings]").textContent = state.innings;
        $("[data-current-innings]").textContent = state.innings === 1 ? "1st Innings" : "2nd Innings";
        $("[data-runs]").textContent = state.current.runs;
        $("[data-wickets]").textContent = state.current.wickets;
        $("[data-overs]").textContent = formatOvers(state.current.balls);
        $("[data-run-rate]").textContent = rate(state.current.runs, state.current.balls);
        $("[data-extras]").textContent = Object.values(state.current.extras).reduce((sum, item) => sum + item, 0);
        $("[data-target]").textContent = state.target || "-";
        $("[data-chase-line]").textContent = chaseText();
        const inningsTabs = $("[data-innings-tabs]");
        if (inningsTabs) inningsTabs.hidden = true;
        $("[data-batting-table]").innerHTML = battingRows();
        $("[data-bowling-table]").innerHTML = bowlingRows();
        $("[data-current-over]").innerHTML = state.current.currentOver.length
            ? state.current.currentOver.map((ball) => `<span>${ball}</span>`).join("")
            : "<span>-</span>";
        $("[data-over-list]").innerHTML = state.current.overs.length
            ? state.current.overs.map((over) => `<div class="over-row"><strong>Over ${over.over}</strong><span>${over.bowler}: ${over.balls.join(" ")} (${over.score})</span></div>`).join("")
            : "<p class='muted'>No completed overs yet.</p>";

        const first = state.completedInnings[0];
        $("[data-innings-summary]").innerHTML = `
            <div class="summary-row"><span>Current batting</span><strong>${battingTeam}</strong></div>
            <div class="summary-row"><span>Current bowler</span><strong>${state.current.bowler}</strong></div>
            <div class="summary-row"><span>Striker</span><strong>${state.current.striker}</strong></div>
            <div class="summary-row"><span>Non-striker</span><strong>${state.current.nonStriker}</strong></div>
            ${first ? `<div class="summary-row"><span>First innings</span><strong>${state.teams[0]} ${first.runs}/${first.wickets} (${formatOvers(first.balls)})</strong></div>` : ""}
            <div class="summary-row"><span>Result</span><strong>${resultText()}</strong></div>
            <div class="summary-row"><span>Player of the Match</span><strong>${playerOfMatch()}</strong></div>
        `;
        renderTeamScorecards();
        renderOverChart();
        renderMatchTabs();
        updateScoringLock();
    }

    function renderTeamScorecards(match = null) {
        const target = $("[data-team-scorecards]");
        if (!target) return;
        const innings = match
            ? (match.innings || [])
            : [
                state.completedInnings[0] ? serializeInnings(state.teams[0], state.completedInnings[0]) : null,
                serializeInnings(state.innings === 1 ? state.teams[0] : state.teams[1], state.current)
            ].filter(Boolean);

        target.innerHTML = innings.map((item) => `
            <article class="team-scorecard">
                <div>
                    <span>${item.team}</span>
                    <strong>${item.score}</strong>
                </div>
                <div>
                    <span>Overs</span>
                    <strong>${item.overs}</strong>
                </div>
                <div>
                    <span>Run Rate</span>
                    <strong>${item.runRate}</strong>
                </div>
            </article>
        `).join("");
    }

    function renderOverChart() {
        const chart = $("[data-over-chart]");
        const overs = [...state.current.overs];
        if (state.current.currentOver.length) {
            overs.push({ over: overs.length + 1, balls: [...state.current.currentOver], ...overStats(state.current.currentOver) });
        }
        const maxRuns = Math.max(6, ...overs.map((over) => over.runs || 0));
        chart.innerHTML = overs.length
            ? overs.map((over) => {
                const height = Math.max(8, Math.round(((over.runs || 0) / maxRuns) * 160));
                return `<div class="bar-wrap"><div class="bar" style="height:${height}px">${over.wickets ? `<span class="wicket-marker"></span>` : ""}</div><strong>${over.runs || 0}</strong><small>O${over.over}</small></div>`;
            }).join("")
            : "<p class='muted'>Over graph appears after scoring starts.</p>";
    }

    function scorecardPayload() {
        const overs = [...state.current.overs];
        if (state.current.currentOver.length) {
            overs.push({ over: overs.length + 1, balls: [...state.current.currentOver], ...overStats(state.current.currentOver) });
        }
        return {
            id: state.matchId,
            title: `${state.teams[0]} vs ${state.teams[1]}`,
            result: resultText(),
            playerOfMatch: playerOfMatch(),
            score: `${state.current.runs}/${state.current.wickets}`,
            overs: overs.map((over) => ({ ...over, balls: over.balls.join(" ") })),
            overCount: formatOvers(state.current.balls),
            runRate: rate(state.current.runs, state.current.balls),
            target: state.target || "-",
            chaseLine: chaseText(),
            innings: [
                state.completedInnings[0] ? serializeInnings(state.teams[0], state.completedInnings[0]) : null,
                serializeInnings(state.innings === 1 ? state.teams[0] : state.teams[1], state.current)
            ].filter(Boolean),
            batters: Object.values(state.current.batters).map((batter) => ({
                ...batter,
                sr: strikerRate(batter.runs, batter.balls)
            }))
        };
    }

    function serializeInnings(team, innings) {
        const completedOvers = innings.overs || [];
        return {
            team,
            score: `${innings.runs}/${innings.wickets}`,
            overs: formatOvers(innings.balls),
            runRate: rate(innings.runs, innings.balls),
            extras: Object.values(innings.extras || {}).reduce((sum, item) => sum + item, 0),
            batters: Object.values(innings.batters || {}).map((batter) => ({ ...batter, sr: strikerRate(batter.runs, batter.balls) })),
            bowlers: Object.values(innings.bowlers || {}).map((bowler) => ({
                ...bowler,
                overs: formatOvers(bowler.balls),
                maidens: completedOvers.filter((over) => over.bowler === bowler.name && Number(over.runs || 0) === 0).length,
                average: bowler.wickets ? (bowler.runs / bowler.wickets).toFixed(2) : "-",
                economy: rate(bowler.runs, bowler.balls)
            })),
            overDetails: completedOvers.map((over) => ({ ...over, balls: Array.isArray(over.balls) ? over.balls.join(" ") : over.balls }))
        };
    }

    function saveMatch() {
        if (appSettings.saveMatches === false) return;
        const payload = scorecardPayload();
        const existing = savedMatches.findIndex((match) => match.id === payload.id);
        if (existing >= 0) savedMatches.splice(existing, 1);
        savedMatches.unshift(payload);
        persistMatches();
        renderMatchTabs();
    }

    function renderMatchTabs() {
        const target = $("[data-match-tabs]");
        if (!target) return;
        if (appSettings.saveMatches === false) {
            target.innerHTML = "<p class='muted mb-0'>Saved matches are disabled in Settings.</p>";
            return;
        }
        target.innerHTML = savedMatches.length
            ? savedMatches.map((match) => `
                <article class="match-summary-card">
                    <div>
                        <strong>${match.title}</strong>
                        <span>${match.result}</span>
                    </div>
                    <div class="match-card-actions">
                        <a class="btn btn-primary-thirdeye btn-sm" href="/live-scores?match=${encodeURIComponent(match.id)}">Show Scorecard</a>
                        <button class="btn btn-outline-thirdeye btn-sm" type="button" data-download-match="${match.id}">Download Scorecard</button>
                        <button class="icon-btn delete-scorecard-btn" type="button" data-delete-match="${match.id}" aria-label="Delete scorecard" title="Delete scorecard">
                            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 15H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>
                        </button>
                    </div>
                </article>
            `).join("")
            : "<p class='muted mb-0'>No saved scorecards yet. Start a match and save it.</p>";

        target.querySelectorAll("[data-download-match]").forEach((button) => {
            button.addEventListener("click", () => {
                if (!settingEnabled("pdfDownloads")) {
                    alert("Scorecard PDF downloads are disabled in Settings.");
                    return;
                }
                const match = savedMatches.find((item) => item.id === button.dataset.downloadMatch);
                if (match) downloadPayload(match);
            });
        });
        target.querySelectorAll("[data-delete-match]").forEach((button) => {
            button.addEventListener("click", () => {
                savedMatches = savedMatches.filter((item) => item.id !== button.dataset.deleteMatch);
                persistMatches();
                renderMatchTabs();
            });
        });
    }

    function renderSavedInnings(match, index = 0) {
        const innings = match.innings || [];
        const displayInnings = innings[index] || innings[innings.length - 1] || { batters: match.batters || [], bowlers: [], overDetails: match.overs || [] };
        const parts = match.title.split(" vs ");
        const bowlingTeam = innings.length > 1
            ? innings.find((item) => item.team !== displayInnings.team)?.team
            : (parts.find((team) => team !== displayInnings.team) || parts[1] || "");

        $("[data-batting-team]").textContent = displayInnings.team || parts[0] || match.title;
        $("[data-bowling-team]").textContent = bowlingTeam;
        $("[data-innings]").textContent = index + 1;
        $("[data-current-innings]").textContent = `${index + 1}${index === 0 ? "st" : "nd"} Innings`;

        const scoreParts = String(displayInnings.score || match.score || "0/0").split("/");
        $("[data-runs]").textContent = scoreParts[0] || "0";
        $("[data-wickets]").textContent = scoreParts[1] || "0";
        $("[data-overs]").textContent = displayInnings.overs || match.overCount || "0.0";
        $("[data-run-rate]").textContent = displayInnings.runRate || match.runRate || "0.00";
        $("[data-extras]").textContent = displayInnings.extras || 0;
        $("[data-target]").textContent = match.target || "-";
        $("[data-chase-line]").textContent = `${match.result}. ${match.chaseLine || ""}`;

        $("[data-batting-table]").innerHTML = (displayInnings.batters || []).map((batter) => `
            <tr><td>${batter.name}${batter.out ? " out" : " not out"}</td><td>${batter.runs}</td><td>${batter.balls}</td><td>${batter.fours}</td><td>${batter.sixes}</td><td>${batter.sr}</td></tr>
        `).join("") || "<tr><td colspan='6'>No batting data.</td></tr>";
        $("[data-bowling-table]").innerHTML = (displayInnings.bowlers || []).map((bowler) => `
            <tr><td>${bowler.name}</td><td>${bowler.overs}</td><td>${bowler.maidens || 0}</td><td>${bowler.runs}</td><td>${bowler.wickets}</td><td>${bowler.average || "-"}</td><td>${bowler.economy}</td></tr>
        `).join("") || "<tr><td colspan='7'>No bowling data.</td></tr>";
        $("[data-over-list]").innerHTML = (displayInnings.overDetails || []).map((over) => `<div class="over-row"><strong>Over ${over.over}</strong><span>${over.bowler || "-"}: ${over.balls || "-"} | ${over.runs || 0} runs, ${over.wickets || 0} wickets | ${over.score || "-"}</span></div>`).join("") || "<p class='muted'>No over-wise data.</p>";
        $("[data-innings-summary]").innerHTML = innings.map((item, itemIndex) => `<div class="summary-row"><span>${itemIndex + 1}${itemIndex === 0 ? "st" : "nd"} innings - ${item.team}</span><strong>${item.score} (${item.overs}) RR ${item.runRate}</strong></div>`).join("") + `<div class="summary-row"><span>Winner</span><strong>${match.result}</strong></div><div class="summary-row"><span>Player of the Match</span><strong>${match.playerOfMatch || "To be decided"}</strong></div>`;
        renderTeamScorecards(match);

        const tabs = $("[data-innings-tabs]");
        if (tabs) {
            tabs.hidden = innings.length < 2;
            tabs.innerHTML = innings.map((item, itemIndex) => `<button class="${itemIndex === index ? "active" : ""}" type="button" data-saved-innings="${itemIndex}">${itemIndex + 1}${itemIndex === 0 ? "st" : "nd"} Innings: ${item.team}</button>`).join("");
            tabs.querySelectorAll("[data-saved-innings]").forEach((button) => {
                button.addEventListener("click", () => renderSavedInnings(match, Number(button.dataset.savedInnings || 0)));
            });
        }

        const chartOvers = displayInnings.overDetails || match.overs || [];
        const maxRuns = Math.max(6, ...chartOvers.map((over) => over.runs || 0));
        $("[data-over-chart]").innerHTML = chartOvers.length ? chartOvers.map((over) => {
            const height = Math.max(8, Math.round(((over.runs || 0) / maxRuns) * 160));
            return `<div class="bar-wrap"><div class="bar" style="height:${height}px">${over.wickets ? `<span class="wicket-marker"></span>` : ""}</div><strong>${over.runs || 0}</strong><small>O${over.over}</small></div>`;
        }).join("") : "<p class='muted'>No run graph data.</p>";
    }

    function loadSavedMatchFromUrl() {
        const id = new URLSearchParams(window.location.search).get("match");
        if (!id) return;
        const match = savedMatches.find((item) => item.id === id);
        if (!match) return;
        setScorecardMode(true);
        setReadOnly(true);

        renderSavedInnings(match, 0);
    }

    function setReadOnly(readOnly) {
        root.classList.toggle("scoreboard-readonly", readOnly);
        const setup = $("[data-score-setup]");
        const entry = $("[data-score-entry]");
        if (setup) setup.hidden = readOnly;
        if (entry) entry.hidden = readOnly;
    }

    function updateScoringLock() {
        root.querySelectorAll("[data-run], [data-extra], [data-action='wicket'], [data-action='end-innings'], [data-action='set-new-batter']").forEach((button) => {
            button.disabled = state.matchFinished || !settingEnabled("manualScoring");
        });
        root.querySelectorAll("[data-action='download-scorecard']").forEach((button) => {
            button.disabled = !settingEnabled("pdfDownloads");
        });
    }

    function showWinnerOverlay() {
        const overlay = $("[data-winner-overlay]");
        if (!overlay) return;
        $("[data-winner-text]").textContent = resultText();
        $("[data-winner-player]").textContent = `Player of the Match: ${playerOfMatch()}`;
        overlay.hidden = false;
    }

    function closeWinnerOverlay() {
        const overlay = $("[data-winner-overlay]");
        if (overlay) overlay.hidden = true;
        document.querySelector("[data-scorecard-area]")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    function downloadScorecard() {
        if (!settingEnabled("pdfDownloads")) {
            alert("Scorecard PDF downloads are disabled in Settings.");
            return;
        }
        saveMatch();
        downloadPayload(scorecardPayload());
    }

    function downloadPayload(payload) {
        fetch("/scorecard-pdf", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        })
            .then((response) => response.blob())
            .then((blob) => {
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = `${payload.title || "scorecard"}_scorecard.pdf`.replaceAll(" ", "_");
                link.click();
                URL.revokeObjectURL(url);
            });
    }

    root.querySelectorAll("[data-run]").forEach((button) => {
        button.addEventListener("click", () => addRun(Number(button.dataset.run)));
    });

    root.querySelectorAll("[data-extra]").forEach((button) => {
        button.addEventListener("click", () => addExtra(button.dataset.extra));
    });

    root.querySelectorAll("[data-action]").forEach((button) => {
        button.addEventListener("click", () => {
            const action = button.dataset.action;
            if (action === "apply-setup") applySetup();
            if (action === "reset-match") resetMatch();
            if (action === "new-match") newMatch();
            if (action === "undo") undo();
            if (action === "wicket") addWicket();
            if (action === "end-innings") {
                saveHistory();
                endInnings();
            }
            if (action === "set-new-batter") setNewBatter();
            if (action === "save-match") saveMatch();
            if (action === "download-scorecard") downloadScorecard();
            if (action === "close-winner") closeWinnerOverlay();
        });
    });

    const shouldShowScorecard = params.has("new") || params.has("match");
    if (!shouldShowScorecard) {
        setScorecardMode(false);
        renderMatchTabs();
        return;
    }

    setScorecardMode(true);
    state.current = emptyInnings();
    applySetup();
    applyUrlTeams();
    setScorecardMode(true);
    loadSavedMatchFromUrl();
}

initScoreboard();

function initTournament() {
    const root = document.querySelector("[data-tournament]");
    if (!root) return;
    const $ = (selector) => root.querySelector(selector);
    let tournament = JSON.parse(localStorage.getItem("thirdeyeTournament") || "null");
    const savedMatches = () => JSON.parse(localStorage.getItem("thirdeyeScorecards") || "[]");
    const parseOvers = (overs) => {
        const [whole, balls = "0"] = String(overs || "0").split(".");
        return Number(whole || 0) + (Number(balls || 0) / 6);
    };

    function teamsFromInput() {
        return $("[data-team-names]").value.split(/\n|,/).map((team) => team.trim()).filter(Boolean);
    }

    function autoFixtures(teams) {
        const fixtures = [];
        for (let i = 0; i < teams.length; i += 1) {
            for (let j = i + 1; j < teams.length; j += 1) {
                fixtures.push({ id: `${Date.now()}-${i}-${j}`, teamA: teams[i], teamB: teams[j], status: "Scheduled" });
            }
        }
        if (teams.length >= 2) fixtures.push({ id: `${Date.now()}-final`, teamA: "Qualifier 1", teamB: "Qualifier 2", status: "Final after league", final: true });
        return fixtures;
    }

    function manualFixtures() {
        return $("[data-manual-fixtures]").value.split("\n").map((line, index) => {
            const [teamA, teamB] = line.split(" vs ").map((team) => (team || "").trim());
            return teamA && teamB ? { id: `${Date.now()}-m-${index}`, teamA, teamB, status: "Scheduled" } : null;
        }).filter(Boolean);
    }

    function createTournament() {
        const teams = teamsFromInput();
        const fixtures = $("[data-fixture-type]").value === "manual" ? manualFixtures() : autoFixtures(teams);
        tournament = {
            name: $("[data-tournament-name]").value,
            overs: Number($("[data-tournament-overs]").value || 5),
            ground: $("[data-ground-name]").value,
            time: $("[data-tournament-time]").value,
            teams,
            fixtures
        };
        localStorage.setItem("thirdeyeTournament", JSON.stringify(tournament));
        $("[data-tournament-form]").hidden = true;
        renderTournament();
    }

    function matchForFixture(fixture) {
        return savedMatches().find((match) => match.title === `${fixture.teamA} vs ${fixture.teamB}` || match.title === `${fixture.teamB} vs ${fixture.teamA}`);
    }

    function leagueFixtures() {
        return (tournament?.fixtures || []).filter((fixture) => !fixture.final);
    }

    function tournamentMatches(includeFinal = true) {
        if (!tournament) return [];
        return savedMatches().filter((match) => (tournament.fixtures || []).some((fixture) => {
            if (fixture.final) {
                if (!includeFinal || !leagueDone()) return false;
                const topTwo = standings(false).slice(0, 2);
                const teamA = topTwo[0]?.team;
                const teamB = topTwo[1]?.team;
                if (!teamA || !teamB) return false;
                return match.title === `${teamA} vs ${teamB}` || match.title === `${teamB} vs ${teamA}`;
            }
            return match.title === `${fixture.teamA} vs ${fixture.teamB}` || match.title === `${fixture.teamB} vs ${fixture.teamA}`;
        }));
    }

    function standings(includeFinal = false) {
        if (!tournament) return [];
        const rows = Object.fromEntries(tournament.teams.map((team) => [team, { team, played: 0, won: 0, lost: 0, tied: 0, points: 0, runsFor: 0, oversFor: 0, runsAgainst: 0, oversAgainst: 0 }]));
        tournamentMatches(includeFinal).forEach((match) => {
            const [a, b] = match.title.split(" vs ");
            if (!rows[a] || !rows[b]) return;
            rows[a].played += 1;
            rows[b].played += 1;
            if ((match.result || "").includes("tied") || (match.result || "").includes("withdrawn")) {
                rows[a].tied += 1; rows[b].tied += 1; rows[a].points += 1; rows[b].points += 1;
            } else if ((match.result || "").includes(a)) {
                rows[a].won += 1; rows[b].lost += 1; rows[a].points += 2;
            } else if ((match.result || "").includes(b)) {
                rows[b].won += 1; rows[a].lost += 1; rows[b].points += 2;
            }
            (match.innings || []).forEach((inn) => {
                const opponent = inn.team === a ? b : a;
                if (rows[inn.team]) {
                    rows[inn.team].runsFor += Number((inn.score || "0").split("/")[0]);
                    rows[inn.team].oversFor += parseOvers(inn.overs);
                }
                if (rows[opponent]) {
                    rows[opponent].runsAgainst += Number((inn.score || "0").split("/")[0]);
                    rows[opponent].oversAgainst += parseOvers(inn.overs);
                }
            });
        });
        return Object.values(rows).map((r) => ({
            ...r,
            nrr: (r.runsFor / Math.max(.1, r.oversFor)) - (r.runsAgainst / Math.max(.1, r.oversAgainst))
        })).sort((a, b) => b.points - a.points || b.nrr - a.nrr || a.team.localeCompare(b.team));
    }

    function leagueDone() {
        return leagueFixtures().every((fixture) => matchForFixture(fixture));
    }

    function resolvedFixture(fixture) {
        if (!fixture.final || !leagueDone()) return fixture;
        const topTwo = standings(false).slice(0, 2);
        return { ...fixture, teamA: topTwo[0]?.team || "Qualifier 1", teamB: topTwo[1]?.team || "Qualifier 2", status: "Final" };
    }

    function renderTournament() {
        $("[data-tournament-summary]").innerHTML = tournament
            ? `<div class="summary-row"><span>${tournament.name}</span><strong>${tournament.teams.length} Teams | ${tournament.overs} Overs | ${tournament.ground} | ${tournament.time}</strong></div>`
            : "<p class='muted mb-0'>Create a tournament to generate fixtures, stats, and points table.</p>";
        renderMatches();
        renderStats();
        renderPoints();
    }

    function renderMatches() {
        const panel = $("[data-tab-panel='matches']");
        if (!tournament) { panel.innerHTML = ""; return; }
        panel.innerHTML = `<div class="match-summary-list">${tournament.fixtures.map((fixture) => {
            const display = resolvedFixture(fixture);
            const match = matchForFixture(display);
            const canStart = !display.final || leagueDone();
            const startUrl = `/live-scores?new=1&teamA=${encodeURIComponent(display.teamA)}&teamB=${encodeURIComponent(display.teamB)}&overs=${encodeURIComponent(tournament.overs)}`;
            return `<article class="match-summary-card"><div><strong>${display.teamA} vs ${display.teamB}</strong><span>${match ? match.result : display.status}</span></div><div class="match-card-actions">${match ? `<a class="btn btn-primary-thirdeye btn-sm" href="/live-scores?match=${match.id}">Show Scorecard</a><button class="btn btn-outline-thirdeye btn-sm" type="button" data-tournament-download="${match.id}">Download Scorecard</button>` : `<a class="btn btn-primary-thirdeye btn-sm ${canStart ? "" : "disabled-link"}" href="${startUrl}">Start Match</a>`}</div></article>`;
        }).join("")}</div>`;
    }

    function allInnings() {
        return savedMatches().flatMap((match) => match.innings || []);
    }

    function renderStats() {
        const panel = $("[data-tab-panel='stats']");
        const batters = {};
        const bowlers = {};
        tournamentMatches().flatMap((match) => match.innings || []).forEach((innings) => {
            (innings.batters || []).forEach((batter) => {
                batters[batter.name] ||= { name: batter.name, matches: 0, runs: 0, balls: 0, fours: 0, sixes: 0, outs: 0 };
                batters[batter.name].matches += 1; batters[batter.name].runs += Number(batter.runs || 0); batters[batter.name].balls += Number(batter.balls || 0); batters[batter.name].fours += Number(batter.fours || 0); batters[batter.name].sixes += Number(batter.sixes || 0); if (batter.out) batters[batter.name].outs += 1;
            });
            (innings.bowlers || []).forEach((bowler) => {
                bowlers[bowler.name] ||= { name: bowler.name, matches: 0, balls: 0, runs: 0, wickets: 0 };
                bowlers[bowler.name].matches += 1; bowlers[bowler.name].balls += Math.round(parseOvers(bowler.overs) * 6); bowlers[bowler.name].runs += Number(bowler.runs || 0); bowlers[bowler.name].wickets += Number(bowler.wickets || 0);
            });
        });
        const topBatters = Object.values(batters).sort((a, b) => b.runs - a.runs).slice(0, 5);
        const topBowlers = Object.values(bowlers).sort((a, b) => b.wickets - a.wickets).slice(0, 5);
        panel.innerHTML = `<section class="content-grid two-col"><article><h3>Top 5 Batsmen</h3>${statTable(topBatters, "bat")}</article><article><h3>Top 5 Bowlers</h3>${statTable(topBowlers, "bowl")}</article></section>`;
    }

    function statTable(rows, type) {
        if (!rows.length) return "<p class='muted'>No completed match stats yet.</p>";
        if (type === "bat") return `<div class="table-wrap"><table><thead><tr><th>Name</th><th>Matches</th><th>Runs</th><th>SR</th><th>6s</th><th>4s</th><th>Avg</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${r.name}</td><td>${r.matches}</td><td>${r.runs}</td><td>${r.balls ? ((r.runs / r.balls) * 100).toFixed(2) : "0.00"}</td><td>${r.sixes}</td><td>${r.fours}</td><td>${(r.runs / Math.max(1, r.outs)).toFixed(2)}</td></tr>`).join("")}</tbody></table></div>`;
        return `<div class="table-wrap"><table><thead><tr><th>Name</th><th>Matches</th><th>Overs</th><th>Wickets</th><th>Economy</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${r.name}</td><td>${r.matches}</td><td>${Math.floor(r.balls / 6)}.${r.balls % 6}</td><td>${r.wickets}</td><td>${r.balls ? (r.runs / (r.balls / 6)).toFixed(2) : "0.00"}</td></tr>`).join("")}</tbody></table></div>`;
    }

    function renderPoints() {
        const panel = $("[data-tab-panel='points']");
        if (!tournament) { panel.innerHTML = ""; return; }
        const sorted = standings();
        panel.innerHTML = `<div class="table-wrap"><table><thead><tr><th>Pos</th><th>Team</th><th>M</th><th>W</th><th>L</th><th>T/NR</th><th>Pts</th><th>NRR</th></tr></thead><tbody>${sorted.map((r, i) => `<tr><td>${i + 1}${leagueDone() && i < 2 ? " Q" : ""}</td><td>${r.team}</td><td>${r.played}</td><td>${r.won}</td><td>${r.lost}</td><td>${r.tied}</td><td>${r.points}</td><td>${r.nrr.toFixed(3)}</td></tr>`).join("")}</tbody></table></div>`;
    }

    root.querySelectorAll("[data-tournament-action]").forEach((button) => {
        button.addEventListener("click", () => {
            if (button.dataset.tournamentAction === "show-create") $("[data-tournament-form]").hidden = false;
            if (button.dataset.tournamentAction === "create") createTournament();
        });
    });
    root.querySelectorAll("[data-tab-button]").forEach((button) => {
        button.addEventListener("click", () => {
            root.querySelectorAll("[data-tab-button]").forEach((b) => b.classList.remove("active"));
            button.classList.add("active");
            root.querySelectorAll("[data-tab-panel]").forEach((panel) => panel.hidden = panel.dataset.tabPanel !== button.dataset.tabButton);
        });
    });
    root.addEventListener("click", (event) => {
        const button = event.target.closest("[data-tournament-download]");
        if (!button) return;
        if (!settingEnabled("pdfDownloads")) {
            alert("Scorecard PDF downloads are disabled in Settings.");
            return;
        }
        const match = savedMatches().find((item) => item.id === button.dataset.tournamentDownload);
        if (!match) return;
        fetch("/scorecard-pdf", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(match)
        })
            .then((response) => response.blob())
            .then((blob) => {
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = `${match.title || "scorecard"}_scorecard.pdf`.replaceAll(" ", "_");
                link.click();
                URL.revokeObjectURL(url);
            });
    });
    renderTournament();
}

initTournament();
