const USER_ID = 1;
const GOAL_ID = 1;
let chart;

// ---------- HEALTH SCORE ----------
function updateHealth(savings, income) {
    let score = Math.min(100, Math.max(20, (savings / income) * 100));
    document.getElementById("healthScore").innerText = Math.round(score);

    document.getElementById("healthText").innerText =
        score >= 70 ? "Excellent financial health"
        : score >= 40 ? "Moderate financial stability"
        : "High financial risk";
}

// ---------- ADVISOR ----------
function getAdvisor() {
    fetch(`/advisor/user/${USER_ID}`)
        .then(r => r.json())
        .then(d => {
            document.getElementById("advisorOut").innerText =
                `Savings ₹${d.savings}`;
            updateHealth(d.savings, d.monthly_income);
            renderInsights(d.warnings, d.advice);
        });
}

// ---------- ANALYTICS ----------
function getAnalytics() {
    fetch(`/analytics/${USER_ID}`)
        .then(r => r.json())
        .then(d => {
            document.getElementById("analyticsOut").innerText =
                `Total spent ₹${d.total_spent}`;

            const labels = d.breakdown.map(x => x.category);
            const values = d.breakdown.map(x => x.spent);

            const ctx = document.getElementById("spendChart");

            if (chart) chart.destroy();
            chart = new Chart(ctx, {
                type: "doughnut",
                data: {
                    labels,
                    datasets: [{
                        data: values,
                        backgroundColor: ["#2563eb", "#16a34a", "#f59e0b", "#dc2626"]
                    }]
                }
            });
        });
}

// ---------- GOAL ----------
function getGoal() {
    fetch(`/advisor/goal/${GOAL_ID}`)
        .then(r => r.json())
        .then(d => {
            document.getElementById("goalOut").innerText =
                `Status: ${d.status} | ₹${d.monthly_saving_required}/month`;
        });
}

// ---------- ML ----------
function getPrediction() {
    fetch(`/ml/predict-spending/${USER_ID}`)
        .then(r => r.json())
        .then(d => {
            document.getElementById("mlOut").innerText =
                `Predicted spend ₹${d.predicted_next_spending}`;
        });
}

// ---------- AI INSIGHTS ----------
function renderInsights(warnings = [], advice = []) {
    const list = document.getElementById("insightList");
    list.innerHTML = "";

    [...warnings, ...advice].forEach(i => {
        const li = document.createElement("li");
        li.textContent = "• " + i;
        list.appendChild(li);
    });
}
