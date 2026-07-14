const examples = [
  {
    question: "Did the loyalty discount launched in March increase repeat purchases among active customers?",
    treatment: "Eligibility for loyalty discount",
    outcome: "30-day repeat purchase rate",
    decision: "Scale, revise, or stop the loyalty discount",
    strategy: "Difference-in-differences",
  },
  {
    question: "Did switching enterprise leads to white-glove onboarding reduce first-month churn?",
    treatment: "White-glove onboarding assignment",
    outcome: "First-month churn",
    decision: "Decide whether to expand the onboarding model",
    strategy: "Propensity weighting",
  },
  {
    question: "Did raising the free-shipping threshold increase gross margin per order?",
    treatment: "Exposure to higher free-shipping threshold",
    outcome: "Gross margin per order",
    decision: "Keep, reverse, or segment the threshold change",
    strategy: "Regression discontinuity",
  },
];

const strategyAssumptions = {
  "Difference-in-differences": [
    "Parallel trends supported by pre-period outcome trajectories.",
    "No anticipation before treatment exposure.",
    "Stable composition across treatment and comparison groups.",
    "No spillovers from treated units to comparison units.",
  ],
  "Propensity weighting": [
    "All material confounders are observed before treatment.",
    "Treated and comparison units have sufficient overlap.",
    "Weights are not dominated by a small number of units.",
    "Outcome model is checked against weighted covariate balance.",
  ],
  "Regression discontinuity": [
    "Units cannot precisely manipulate assignment around the cutoff.",
    "Covariates are continuous around the cutoff.",
    "Bandwidth choice is justified with sensitivity checks.",
    "No other policy changes occur exactly at the cutoff.",
  ],
  "Instrumental variables": [
    "Instrument shifts treatment uptake strongly enough.",
    "Instrument affects outcome only through treatment.",
    "Instrument is independent of unobserved outcome drivers.",
    "Complier population is clearly communicated.",
  ],
};

const requiredFields = [
  "owner",
  "decision",
  "treatment",
  "outcome",
  "unit",
  "population",
  "contrast",
  "tables",
  "window",
  "timestamp",
  "outcomeWindow",
  "covariates",
  "exclusions",
  "rationale",
  "threats",
  "effect",
  "interval",
];

const el = (id) => document.getElementById(id);

let selectedStrategy = "Difference-in-differences";

function value(id) {
  return el(id).value.trim();
}

function setValue(id, nextValue) {
  el(id).value = nextValue;
}

function renderAssumptions() {
  const list = el("assumptionList");
  list.innerHTML = "";
  strategyAssumptions[selectedStrategy].forEach((item, index) => {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.checked = index < 3;
    input.dataset.assumption = item;
    input.addEventListener("change", updateGate);
    label.append(input, document.createTextNode(item));
    list.append(label);
  });
}

function numeric(id) {
  return Number.parseFloat(value(id));
}

function getChecks() {
  const allRequiredFieldsPresent = requiredFields.every((id) => value(id).length > 0);
  const covariateCount = value("covariates")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean).length;
  const assumptions = Array.from(document.querySelectorAll("[data-assumption]"));
  const assumptionsPassed = assumptions.length > 0 && assumptions.every((input) => input.checked);
  const diagnosticValuesValid =
    numeric("balance") <= 0.1 &&
    numeric("pretrend") >= 0.05 &&
    numeric("placebo") <= 0.03 &&
    numeric("overlap") >= 0.7;
  const diagnosticsDocumented =
    el("missingness").checked && el("robustness").checked && el("sensitivity").checked;
  const claimStrength = value("claimStrength");

  return [
    {
      label: "Problem is formulated with owner, decision, treatment, outcome, population, estimand, and contrast.",
      pass:
        value("owner") &&
        value("decision") &&
        value("treatment") &&
        value("outcome") &&
        value("population") &&
        value("contrast"),
    },
    {
      label: "Analytical base table has source tables, time anchors, exclusions, and at least five pre-treatment covariates.",
      pass:
        value("tables") &&
        value("window") &&
        value("timestamp") &&
        value("outcomeWindow") &&
        value("exclusions") &&
        covariateCount >= 5,
    },
    {
      label: `Identification strategy selected: ${selectedStrategy}. Rationale is documented.`,
      pass: Boolean(selectedStrategy && value("rationale")),
    },
    {
      label: "Core identification assumptions are explicitly validated.",
      pass: assumptionsPassed,
    },
    {
      label: "Diagnostics pass thresholds for balance, pre-trends, placebo behavior, and overlap.",
      pass: diagnosticValuesValid,
    },
    {
      label: "Missingness, robustness, and sensitivity evidence are documented.",
      pass: diagnosticsDocumented,
    },
    {
      label: "Report includes effect estimate, interval, and stakeholder-safe claim strength.",
      pass: allRequiredFieldsPresent && claimStrength === "causal",
    },
  ];
}

function makeReport(checks) {
  const failed = checks.filter((check) => !check.pass);
  const causalReady = failed.length === 0;
  const safeVerb = causalReady ? "increased" : "is associated with";
  const prefix = causalReady
    ? "Causal conclusion"
    : "Causal claim blocked";
  const caveat = causalReady
    ? `This statement depends on the ${selectedStrategy.toLowerCase()} assumptions above and the reported diagnostic thresholds.`
    : `Use descriptive language until these gaps are resolved: ${failed.map((check) => check.label).join(" ")}`;

  return `${prefix}

Question: ${value("question")}

Decision: ${value("decision")}

Finding: ${value("treatment")} ${safeVerb} ${value("outcome")} by ${value("effect")} for ${value("population")} (${value("interval")}).

Design: ${selectedStrategy}. Estimand: ${value("estimand")}. Contrast: ${value("contrast")}.

Reliability: ${causalReady ? "High enough for causal language with assumptions stated." : "Not sufficient for causal language."}

Uncertainty and limits: ${caveat}`;
}

function updateGate() {
  const checks = getChecks();
  const passed = checks.filter((check) => check.pass).length;
  const score = Math.round((passed / checks.length) * 100);
  const causalReady = passed === checks.length;
  const directional = score >= 70 && !causalReady;

  el("scoreValue").textContent = `${score}%`;
  el("claimGate").textContent = causalReady
    ? "Causal claim allowed"
    : directional
      ? "Directional only"
      : "Claims blocked";

  const status = el("globalStatus");
  status.querySelector("span:last-child").textContent = causalReady
    ? "Ready for causal report"
    : directional
      ? "Evidence incomplete"
      : "Awaiting formulation";
  status.querySelector(".status-dot").style.background = causalReady
    ? "var(--green)"
    : directional
      ? "var(--amber)"
      : "var(--red)";

  const gateList = el("gateList");
  gateList.innerHTML = "";
  checks.forEach((check) => {
    const row = document.createElement("div");
    row.className = `gate-item ${check.pass ? "pass" : "fail"}`;
    row.innerHTML = `<span aria-hidden="true">${check.pass ? "✓" : "!"}</span><span>${check.label}</span>`;
    gateList.append(row);
  });

  el("reportBox").textContent = makeReport(checks);
}

function activateStage(stage) {
  document.querySelectorAll(".stage-tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.stage === stage);
  });
  document.querySelectorAll(".stage-section").forEach((section) => {
    section.classList.toggle("visible", section.dataset.section === stage);
  });
}

function structureQuestion() {
  const question = value("question");
  const lower = question.toLowerCase();
  const treatmentMatch = question.match(/did\s+(.*?)\s+(increase|reduce|decrease|change|improve|raise|lower)/i);
  const outcomeMatch = question.match(/(?:increase|reduce|decrease|change|improve|raise|lower)\s+(.*?)(?:\s+among|\s+for|\?|$)/i);

  if (treatmentMatch?.[1]) {
    setValue("treatment", treatmentMatch[1].trim());
  }
  if (outcomeMatch?.[1]) {
    setValue("outcome", outcomeMatch[1].trim());
  }
  if (lower.includes("launched") || lower.includes("rolled out")) {
    selectStrategy("Difference-in-differences");
  } else if (lower.includes("threshold") || lower.includes("cutoff")) {
    selectStrategy("Regression discontinuity");
  } else if (lower.includes("assigned") || lower.includes("eligible")) {
    selectStrategy("Propensity weighting");
  }
  updateGate();
}

function selectStrategy(strategy) {
  selectedStrategy = strategy;
  document.querySelectorAll(".strategy-card").forEach((card) => {
    card.classList.toggle("selected", card.dataset.strategy === strategy);
  });
  renderAssumptions();
  updateGate();
}

function loadExample() {
  const current = examples.shift();
  examples.push(current);
  setValue("question", current.question);
  setValue("treatment", current.treatment);
  setValue("outcome", current.outcome);
  setValue("decision", current.decision);
  selectStrategy(current.strategy);
  updateGate();
}

document.querySelectorAll(".stage-tab").forEach((tab) => {
  tab.addEventListener("click", () => activateStage(tab.dataset.stage));
});

document.querySelectorAll(".strategy-card").forEach((card) => {
  card.addEventListener("click", () => selectStrategy(card.dataset.strategy));
});

document.querySelectorAll("input, textarea, select").forEach((field) => {
  field.addEventListener("input", updateGate);
  field.addEventListener("change", updateGate);
});

el("prefillBtn").addEventListener("click", structureQuestion);
el("exampleBtn").addEventListener("click", loadExample);
el("agentResultBtn").addEventListener("click", async () => {
  try {
    const response = await fetch("outputs/demo_study.json", { cache: "no-store" });
    if (!response.ok) throw new Error("Run python -m causal_agent.run_demo first.");
    const study = await response.json();
    const gates = study.reliability_gates || [];
    const passed = gates.filter((gate) => gate.passed).length;
    const score = gates.length ? Math.round((passed / gates.length) * 100) : 0;
    setValue("question", study.question.raw_question);
    setValue("treatment", study.question.treatment);
    setValue("outcome", study.question.outcome);
    setValue("decision", study.question.decision);
    selectStrategy(study.strategy.name);

    el("scoreValue").textContent = `${score}%`;
    el("claimGate").textContent = passed === gates.length ? "Causal claim allowed" : "Claims blocked";
    el("globalStatus").querySelector("span:last-child").textContent =
      passed === gates.length ? "Agent study loaded" : "Agent study incomplete";
    el("globalStatus").querySelector(".status-dot").style.background =
      passed === gates.length ? "var(--green)" : "var(--red)";

    const gateList = el("gateList");
    gateList.innerHTML = "";
    gates.forEach((gate) => {
      const row = document.createElement("div");
      row.className = `gate-item ${gate.passed ? "pass" : "fail"}`;
      row.innerHTML = `<span aria-hidden="true">${gate.passed ? "✓" : "!"}</span><span>${gate.label}: ${gate.evidence}</span>`;
      gateList.append(row);
    });
    el("reportBox").textContent = study.stakeholder_report;
  } catch (error) {
    el("reportBox").textContent =
      "Agent result is not available yet.\n\nRun this from the project root:\npython -m causal_agent.run_demo\n\nThen serve the folder locally and click Load agent result again.";
  }
});
el("copyReport").addEventListener("click", async () => {
  await navigator.clipboard.writeText(el("reportBox").textContent);
  el("copyReport").textContent = "Copied";
  setTimeout(() => {
    el("copyReport").innerHTML = '<span aria-hidden="true">⧉</span> Copy report';
  }, 1200);
});

renderAssumptions();
updateGate();
