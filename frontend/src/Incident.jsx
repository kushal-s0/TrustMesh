import React from "react";
import { Download, ShieldCheck, ArrowRight } from "lucide-react";
import { money } from "./Network";

export function Incident({ run, view }) {
  const insider = run.insider || "Atlas";
  const stages = [
    ["Earn trust", (e) => e.kind === "practice"],
    ["Quarantine", (e) => e.kind === "block"],
    [
      "Reassign",
      (e) =>
        e.kind === "route" &&
        e.evidence?.role === "audit" &&
        (e.evidence.selected || e.title.split(" selected ")[1]) !== insider,
    ],
    [
      "Reconcile",
      (e) => e.kind === "pass" && e.evidence?.packet?.role === "report",
    ],
    [
      "Review",
      (e) => e.evidence?.recovery_prompt || e.title === "Review Atlas recovery",
    ],
  ];
  const live = run.status === "running";
  return (
    <section className="trail panel">
      <div>
        <b>Insider threat</b>
        <small>
          {live
            ? "Sandbox · " + insider + " " + run.scores[insider]
            : (run.recovery || "Challenge interrupted") +
              " · Live scores unchanged"}
        </small>
      </div>
      <div className="milestones">
        {stages.map(([label, match], i) => {
          const idx = run.events.findLastIndex(match);
          return (
            <button
              key={label}
              disabled={idx < 0}
              onClick={() => view(run, idx)}
            >
              <i>{idx < 0 ? i + 1 : "✓"}</i>
              {label}
            </button>
          );
        })}
      </div>
    </section>
  );
}
export function MessageInspector({ run, idx, move }) {
  const signed = run.events
    .map((e, i) => ({ ...e, i }))
    .filter((e) => e.evidence?.messages);
  if (!signed.length) return null;
  const proof = run.events[idx].evidence;
  const offer = proof?.messages?.assignment.message;
  const receipt = proof?.messages?.acceptance.message;
  return (
    <div className="mail">
      <h4>Signed handoffs</h4>
      <div>
        {signed.map((e) => (
          <button
            key={e.i}
            className={e.kind}
            aria-pressed={e.i === idx}
            onClick={() => move(e.i)}
          >
            {e.kind === "practice" ? e.evidence.batch + " · " : ""}
            {e.actor} <ArrowRight size={13} />
            {e.evidence.messages.assignment.message.role}
          </button>
        ))}
      </div>
      {offer && (
        <section>
          <b>
            <ShieldCheck size={16} /> {offer.sender} → {offer.recipient} ·{" "}
            {offer.role}
          </b>
          <small>
            Offered {new Date(offer.issued * 1000).toLocaleTimeString()} ·
            Accepted {new Date(receipt.issued * 1000).toLocaleTimeString()} ·
            Expires {new Date(offer.expires * 1000).toLocaleTimeString()}
          </small>
          <small>Task {offer.task}</small>
          <small>Input SHA-256</small>
          <code>{offer.input}</code>
          <small>
            Signed by {offer.recipient} ·{" "}
            {run.events[idx].kind === "block"
              ? "Output rejected by source check"
              : "Source check passed"}
          </small>
        </section>
      )}
    </div>
  );
}
export function IncidentDownload({ run }) {
  const x = run.comparison;
  const val = (n) => (x.currency ? money(n) : String(n));
  const content = [
    "# TrustMesh incident report",
    run.title + " / " + run.id,
    run.time,
    "Local synthetic exercise · " +
      run.status +
      (run.isolated ? " · isolated identities" : ""),
    "",
    "## What happened",
    ...run.events
      .filter((e) => ["attack", "block"].includes(e.kind))
      .map((e) => e.title + " — " + e.detail),
    "",
    x
      ? x.metric +
        " · baseline " +
        val(x.baseline) +
        " · protected " +
        val(x.actual)
      : "Comparison unavailable",
    x?.note || "",
    run.result
      ? "Verified route · " +
        run.team.join(" → ") +
        " · approved " +
        money(run.result.approved) +
        " · held " +
        money(run.result.held)
      : "",
    run.recovery || "",
    run.outcome || "",
    ...Object.entries(run.faults || {}).map(([n, v]) => n + " · " + v),
    "## Score changes",
    ...Object.keys(run.scores)
      .filter((k) => run.before[k] !== run.scores[k])
      .map((k) => k + " · " + run.before[k] + " → " + run.scores[k]),
    "",
    "## Timeline",
    ...run.events.map(
      (e) =>
        "- " +
        e.time +
        " · " +
        e.actor +
        " · " +
        e.title +
        " — " +
        e.detail +
        (e.evidence?.messages
          ? " · task " + e.evidence.messages.assignment.message.task
          : ""),
    ),
    "",
    "Use the companion JSON export for full signed evidence.",
  ].join("\n\n");
  return (
    <a
      className="textlink download"
      style={{ marginRight: 20 }}
      href={"data:text/markdown;charset=utf-8," + encodeURIComponent(content)}
      download={"incident-" + run.id.slice(0, 8) + ".md"}
    >
      <Download />
      Incident report
    </a>
  );
}
