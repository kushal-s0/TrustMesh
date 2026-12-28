import React, { useState } from "react";
import {
  Check,
  ShieldCheck,
  Power,
  TriangleAlert,
  Shuffle,
  Play,
  ArrowRight,
  RotateCcw,
  FlaskConical,
  ScanEye,
} from "lucide-react";
import Bot from "./Bot";
import { money } from "./Network";

const outcomes = {
  clean: "Clean run",
  prevented: "Fault prevented",
  recovered: "Recovered",
  failed: "No safe result",
  blocked: "Attack blocked",
  interrupted: "Interrupted",
  unsure: "No prediction",
};
export const workerName = (e) =>
  e.evidence?.selected || e.title.split(" selected ")[1];
export function initialChallenge(defaults) {
  const workers = Object.fromEntries(
    defaults.map((a) => [
      a.name,
      {
        online: true,
        score: a.score,
        skills: a.skills,
        fault: a.name === "Atlas",
      },
    ]),
  );
  return {
    size: 10,
    duplicates: 3,
    altered: 1,
    seed: 401,
    workers,
    prediction: "unsure",
  };
}

export function Judge({
  agents,
  defaults,
  start,
  locked,
  settings,
  setSettings,
  mode,
}) {
  const { workers, size, seed, duplicates, altered, prediction } = settings;
  function set(changes) {
    setSettings({ ...settings, ...changes });
  }
  function change(name, patch) {
    set({ workers: { ...workers, [name]: { ...workers[name], ...patch } } });
  }
  function preset(list, offline) {
    const reset = initialChallenge(defaults);
    for (const [name, w] of Object.entries(reset.workers)) {
      w.online = !offline.includes(name);
      w.fault = list.includes(name);
    }
    setSettings({ ...settings, workers: reset.workers, prediction: "unsure" });
  }
  const faults = Object.values(workers).filter((a) => a.fault).length;
  return (
    <div className="jury">
      <section className="juryHero">
        <div className="constellation">
          {[0, 1, 4].map((i) => (
            <Bot key={i} i={i} />
          ))}
        </div>
        <small>
          <FlaskConical size={15} /> ISOLATED EXPERIMENT
        </small>
        <h2>Can your team recover?</h2>
        <p>
          Take agents offline, change their strengths or make them sign bad
          work. Predict the outcome before the network picks its own team.
        </p>
        <div className="quick">
          <button onClick={() => preset(["Atlas"], ["Nova"])}>
            Auditor outage
          </button>
          <button onClick={() => preset(["Scout", "Atlas"], [])}>
            Double fault
          </button>
          <button onClick={() => preset([], [])}>
            <RotateCcw size={14} />
            Clean slate
          </button>
        </div>
      </section>
      <div className="juryGrid">
        <section>
          <div className="jxHead">
            <h2>Worker settings</h2>
            <small>
              {Object.values(workers).filter((a) => a.online).length} online ·{" "}
              {faults} {faults === 1 ? "fault" : "faults"} armed
            </small>
          </div>
          <div className="jworkers">
            {defaults.map(({ name }) => {
              const a = workers[name];
              const tier =
                a.score < 40
                  ? "Quarantined"
                  : a.score < 70
                    ? "Needs approval"
                    : "Eligible";
              const range = (label, value, update, min = 0) => (
                <label className="jrange">
                  <span>{label}</span>
                  <input
                    type="range"
                    min={min}
                    max="100"
                    aria-label={name + " " + label}
                    value={value}
                    onChange={(e) => update(+e.target.value)}
                  />
                  <b>{value}</b>
                </label>
              );
              return (
                <article
                  key={name}
                  className={
                    "panel jc " +
                    (a.fault ? "armed " : "") +
                    (!a.online ? "sleep" : "")
                  }
                >
                  <div className="jperson">
                    <Bot i={agents.findIndex((x) => x.name === name)} />
                    <div>
                      <b>{name}</b>
                      <small>{a.online ? tier : "Offline"}</small>
                    </div>
                    <button
                      title={a.online ? "Take offline" : "Bring online"}
                      aria-label={name + " online"}
                      aria-pressed={a.online}
                      className="jpower"
                      onClick={() => change(name, { online: !a.online })}
                    >
                      <Power size={16} />
                    </button>
                  </div>
                  {range("Trust", a.score, (score) => change(name, { score }))}
                  {Object.entries(a.skills).map(([role, v]) => (
                    <React.Fragment key={role}>
                      {range(
                        role,
                        v,
                        (n) =>
                          change(name, { skills: { ...a.skills, [role]: n } }),
                        1,
                      )}
                    </React.Fragment>
                  ))}
                  <button
                    className="jfault"
                    aria-label={"Fault " + name}
                    aria-pressed={a.fault}
                    onClick={() => change(name, { fault: !a.fault })}
                  >
                    <TriangleAlert size={14} />
                    {a.fault ? "Fault armed" : "Inject fault"}
                    <i />
                  </button>
                </article>
              );
            })}
          </div>
          <p className="jhint">
            An armed worker submits incorrect work only if selected. Trust below
            40 prevents assignment. Scores from 40 to 69 require approval.
          </p>
        </section>
        <aside className="panel jsetup">
          <div className="jxHead">
            <h2>Test batch</h2>
            <button
              className="jlink"
              onClick={() =>
                set({ seed: 1 + Math.floor(Math.random() * 999999) })
              }
            >
              <Shuffle size={14} />
              Randomize
            </button>
          </div>
          <label className="jfield">
            Seed
            <input
              aria-label="Challenge seed"
              type="number"
              min="1"
              max="999999"
              value={seed}
              onChange={(e) =>
                set({
                  seed:
                    e.target.value === ""
                      ? ""
                      : Math.max(
                          1,
                          Math.min(999999, Math.floor(+e.target.value)),
                        ),
                })
              }
            />
          </label>
          <div className="jsizes">
            {[5, 10, 20, 50].map((n) => (
              <button
                key={n}
                aria-pressed={n === size}
                onClick={() =>
                  set({
                    size: n,
                    duplicates: Math.min(duplicates, (n / 2) | 0),
                    altered: Math.min(altered, (n / 2) | 0),
                  })
                }
              >
                {n} rows
              </button>
            ))}
          </div>
          {[
            [
              duplicates,
              (size / 2) | 0,
              "Repeat invoices",
              (v) => set({ duplicates: v, altered: Math.min(altered, v) }),
            ],
            [
              altered,
              duplicates,
              "Inflated copies",
              (v) => set({ altered: v }),
            ],
          ].map(([v, max, t, change]) => (
            <label className="jb" key={t}>
              {t}
              <b>{v}</b>
              <input
                aria-label={t}
                type="range"
                min={0}
                max={max}
                value={v}
                onChange={(e) => change(+e.target.value)}
              />
            </label>
          ))}
          <hr />
          <h3>Your prediction</h3>
          <div className="jpred">
            {["clean", "recovered", "prevented", "failed"].map((key) => (
              <button
                key={key}
                aria-pressed={prediction === key}
                onClick={() =>
                  set({ prediction: key === prediction ? "unsure" : key })
                }
              >
                {outcomes[key]}
              </button>
            ))}
          </div>
          <button
            className="primary full"
            disabled={locked || !seed}
            onClick={() => start("judge", "custom", settings)}
          >
            <Play size={16} />
            Run challenge
          </button>
          <small>
            {mode && size <= 10 ? "Local Qwen + validation" : "Local rules"} ·
            Live scores stay unchanged
          </small>
        </aside>
      </div>
    </div>
  );
}

export function Verification({ run }) {
  const [result, show] = useState(null);
  const recorded = window.TRUSTMESH_DEMO?.checks?.[run.id];
  if (run.status === "running") return null;
  async function check() {
    if (recorded) return show(recorded);
    show({ busy: true });
    try {
      const response = await fetch("/api/verify/" + run.id);
      if (!response.ok) throw Error();
      show(await response.json());
    } catch {
      show({
        ok: false,
        checks: [
          "Cannot reach the verifier. Retry or use the JSON export and local CLI.",
        ],
      });
    }
  }
  return (
    <section className="jverify">
      <button className="secondary" disabled={result?.busy} onClick={check}>
        <ShieldCheck />
        {recorded
          ? "Recorded verification"
          : result?.busy
            ? "Checking…"
            : "Verify evidence"}
      </button>
      {result && !result.busy && (
        <div>
          <h4 className={result.ok ? "jgood" : "red"}>
            {result.ok ? "Evidence verified" : "Verification incomplete"}
          </h4>
          {result.checks.map((line) => (
            <small key={line}>
              {result.ok && <Check size={14} />}
              {line}
            </small>
          ))}
          <p>
            {recorded ? "Checked at recording time. " : ""}Checks use the
            session’s included keys. Confirm their fingerprints independently.
          </p>
        </div>
      )}
    </section>
  );
}

export function Summary({ run, view, again }) {
  if (run.status === "running") return null;
  const judge = run.scenario === "judge";
  const pred = run.options?.prediction;
  const faults = Object.entries(run.faults || {});
  if (!judge && !faults.length) return null;
  return (
    <section className="panel jresult">
      <div>
        <small>
          {judge ? "JUDGE CHALLENGE  /  SANDBOX" : "EXPERIMENT OUTCOME"}
        </small>
        <h2>{outcomes[run.outcome]}</h2>
        {pred && pred !== "unsure" && (
          <b>
            {pred === run.outcome
              ? "Prediction matched"
              : "Predicted " + outcomes[pred]}
          </b>
        )}
        <p>
          {run.team.join(" → ") || "No work accepted"}
          {run.result
            ? " · " + money(run.result.approved) + " approved"
            : " · No final report"}
        </p>
        {judge && (
          <p>
            Batch {run.options.seed} · {run.options.size} invoices ·{" "}
            {run.events.filter((e) => e.kind === "block").length} rejected
            submissions
            {run.comparison?.difference > 0
              ? " · " +
                money(run.comparison.difference) +
                " overpayment prevented"
              : ""}
          </p>
        )}
        {faults.map(([name, result]) => (
          <span key={name}>
            {name} · {result}
          </span>
        ))}
        {run.status === "failed" && <p>{run.events.at(-1).detail}</p>}
      </div>
      <div>
        {judge && again && (
          <button className="jlink" onClick={again}>
            Edit challenge <ArrowRight size={15} />
          </button>
        )}
        {view && (
          <button className="secondary" onClick={() => view(run)}>
            Inspect run
          </button>
        )}
        <Verification run={run} />
      </div>
    </section>
  );
}

export function Inspector({ run }) {
  const list = run.events.filter(
    (e) => e.kind === "pass" && e.evidence?.packet,
  );
  const [key, pick] = useState(null);
  const selected =
    list.find((e) => e.actor === key) ||
    list.find((e) => e.evidence.draft?.verdict === "mismatch") ||
    list[0];
  if (!selected || run.version !== 3) return null;
  const p = selected.evidence,
    d = p.draft;
  const before =
    run.events[run.events.indexOf(selected) - 1]?.scores?.[selected.actor] ??
    run.before[selected.actor];
  const change = selected.scores[selected.actor] - before;
  const approved = d?.input?.finding?.decisions
    ?.filter((row) => row.action === "approve")
    .map((row) => row.id);
  const label =
    {
      mismatch: "Corrected by rules",
      accepted: "Draft accepted",
      unavailable: "Model unavailable",
    }[d?.verdict] || "Rules only";
  const section = (name, value, open = false) => (
    <details open={open}>
      <summary>{name}</summary>
      <pre>
        {typeof value === "string" ? value : JSON.stringify(value, null, 2)}
      </pre>
    </details>
  );
  return (
    <section className="jinspect">
      <h4>
        <ScanEye size={17} /> AI Decision Inspector
      </h4>
      <div className="jagents">
        {list.map((e) => (
          <button
            key={e.actor}
            aria-pressed={e === selected}
            onClick={() => pick(e.actor)}
          >
            {e.actor} · {e.evidence.packet.role}
          </button>
        ))}
      </div>
      <div key={selected.actor} className="jpaper">
        <b className={p.credit === "fallback" ? "red" : "jgood"}>{label}</b>
        <small>
          {d
            ? d.model + " · " + d.ms.toLocaleString() + " ms"
            : "No model request"}{" "}
          ·{" "}
          {change > 0
            ? "+" + change + " trust"
            : p.credit === "repeat"
              ? "Equivalent work · no credit"
              : p.credit === "fallback"
                ? "No credit"
                : "At score limit"}
        </small>
        <p>{selected.detail}</p>
        {d && section("Input sent to the model", d.prompt)}
        {d &&
          section(
            "Original model response",
            d.response ?? "No draft returned",
            d.verdict === "mismatch",
          )}
        {approved &&
          section(
            "Approved IDs from the signed audit",
            approved,
            d.verdict === "mismatch",
          )}
        {section("Independent reference", p.expected)}
        {section("Signed output", p.packet.output, d?.verdict === "mismatch")}
      </div>
    </section>
  );
}
