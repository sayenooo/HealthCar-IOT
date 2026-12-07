const el = id => document.getElementById(id);
let run = null, busy = false;
function text(tag, value) {
  const node = document.createElement(tag);
  node.textContent = value;
  return node;
}
async function refresh() {
  el("dispatch").disabled = true;
  run = null;
  el("requests").replaceChildren();
  try {
    const response = await fetch("/api/research", {cache:"no-store"});
    if (!response.ok) throw Error("Research API unavailable");
    const data = await response.json();
    const entry = data.sources.find(s => s.source === "paderborn");
    const course = entry?.course;
    if (!course || entry.status !== "manual_ready" || course.status !== "manual_ready") {
      el("state").textContent = "Manual replay is not ready. Start the manual defense launcher and refresh.";
      return;
    }
    run = course.run_id;
    const reviews = course.reviews || [];
    const proposals = (course.actions || []).filter(a => a.stage === "approval_request");
    el("state").textContent = "Run: " + run + " · " + proposals.length + " simulated requests";
    el("dispatch").disabled = busy || !reviews.some(r => r.decision === "approve" && !r.executed);
    for (const action of proposals) {
      const article = document.createElement("article");
      article.append(text("h3", "HIGH · " + (action.message || action.tool || "Inspection request")));
      article.append(text("small", "Action ID: " + action.action_id));
      const review = reviews.find(r => r.action_id === action.action_id);
      if (review) {
        article.append(text("p", review.decision + " · " + (review.executed ? "MQTT execution acknowledged" : "Not executed")));
        article.append(text("small", "Reason: " + review.reason));
      } else {
        const reason = document.createElement("textarea");
        reason.placeholder = "Reason for decision"; reason.maxLength = 500;
        article.append(reason);
        for (const decision of ["approve", "reject"]) {
          const button = text("button", decision === "approve" ? "Approve simulated ticket" : "Reject");
          button.disabled = busy;
          button.addEventListener("click", () => submit({operation:"review",action_id:action.action_id,
            decision,operator:el("operator").value,reason:reason.value}));
          article.append(button);
        }
      }
      el("requests").append(article);
    }
  } catch (error) { el("state").textContent = error.message; }
}
async function submit(body) {
  if (busy || !run) return;
  if (!el("token").value) { el("message").textContent = "Enter the private local review token."; return; }
  if (body.operation === "review" && (!body.operator.trim() || !body.reason.trim())) {
    el("message").textContent = "Enter operator label and decision reason."; return;
  }
  busy = true;
  document.querySelectorAll("button").forEach(button => button.disabled = true);
  try {
    const response = await fetch("/api/course/review", {method:"POST",
      headers:{"Content-Type":"application/json","Authorization":"Bearer "+el("token").value},
      body:JSON.stringify({...body,run_id:run})});
    const result = await response.json();
    if (!response.ok) throw Error(result.error || "Operation rejected");
    el("message").textContent = body.operation === "dispatch" ?
      result.acknowledged + " simulated executions acknowledged by MQTT receiver." :
      "Review recorded. Approved requests require dispatch.";
  } catch (error) { el("message").textContent = error.message; }
  finally { busy = false; el("refresh").disabled = false; await refresh(); }
}
el("refresh").addEventListener("click", refresh);
el("dispatch").addEventListener("click", () => submit({operation:"dispatch"}));
refresh();
