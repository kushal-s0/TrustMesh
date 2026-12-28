import React, { useState, useEffect } from "react";
import {
  ArrowRight,
  ShieldCheck,
  CircleCheckBig,
  XCircle,
  RotateCcw,
  Play,
  Power,
  Dices,
  Users,
  Activity,
  LockKeyhole,
  ChevronRight,
} from "lucide-react";
import Bot from "./Bot";
import { money, Score, Attacks } from "./Network";

export function Candidates({ selection }) {
  if (!selection?.candidates) return null;
  return (
    <div className="ranking">
      <div className="row">
        <h3>{selection.role} candidates</h3>
        <small>60% skill + 40% role trust</small>
      </div>
      {selection.candidates.map((a) => (
        <div
          key={a.name}
          className={
            "match " + (!a.reason && a.name === selection.name ? "winner" : "")
          }
        >
          <b>{a.name}</b>
          <span>
            Skill {a.skill} · Trust {a.trust}
          </span>
          <div className="track">
            <i style={{ width: a.match + "%" }} />
          </div>
          <strong>{a.match}</strong>
          <span>
            {a.reason || (a.name === selection.name ? "Selected" : "Eligible")}
          </span>
        </div>
      ))}
    </div>
  );
}

export function Comparison({ item }) {
  if (!item) return null;
  const value = (x) => (item.currency ? money(x) : x);
  return (
    <div className="comparison">
      <h3>{item.metric}</h3>
      <div>
        <section>
          <small>
            {item.baselineMs != null ? "Baseline" : "Unprotected simulation"}
          </small>
          <strong>{value(item.baseline)}</strong>
          {item.baselineMs != null && <small>{item.baselineMs} ms</small>}
        </section>
        <section>
          <small>With TrustMesh</small>
          <strong>{value(item.actual)}</strong>
          {item.actualMs != null && <small>{item.actualMs} ms</small>}
        </section>
      </div>
      {item.difference != null && (
        <p>
          <b>{money(Math.abs(item.difference))}</b>{" "}
          {item.difference < 0
            ? "restored to the payout"
            : item.difference > 0
              ? "in excess payments prevented"
              : "change in payout"}
        </p>
      )}
      <small>{item.note}</small>
    </div>
  );
}

export function Controls({ a, configure, active }) {
  const [note, say] = useState("");
  const set = async (action, permission) => {
    const res = await configure(a.name, action, permission);
    say(res?.detail || "");
  };
  if (a.name === "Vex")
    return <p>Isolated adversary. Only test scenarios can assign Vex work.</p>;
  return (
    <div className="controls">
      <div className="row">
        <strong>{a.tier}</strong>
        <button
          className="mini"
          onClick={() => set(a.online ? "offline" : "online")}
        >
          <Power />
          {a.online ? "Take offline" : "Bring online"}
        </button>
      </div>
      <h4>Permissions</h4>
      <div className="grants">
        {a.grants.map((k) => (
          <label key={k}>
            <input
              type="checkbox"
              checked={a.permissions.includes(k)}
              onChange={(e) => set(e.target.checked ? "restore" : "revoke", k)}
            />
            {k}
          </label>
        ))}
      </div>
      <div className="row buttons">
        {a.tier !== "Quarantined" && (
          <button className="mini red" onClick={() => set("quarantine")}>
            <LockKeyhole />
            Quarantine
          </button>
        )}
        {["Restricted", "Quarantined"].includes(a.tier) && (
          <button
            disabled={active || !a.online}
            className="mini"
            onClick={() => set("recover")}
          >
            <RotateCcw />
            Run recovery test
          </button>
        )}
      </div>
      <small>
        Below 70 requires approval. Below 40 or quarantined means no
        assignments. Recovery uses a fresh signed test while online and idle. A
        pass clears isolation and restores up to 20 points toward 70.
      </small>
      {note && <p role="status">{note}</p>}
    </div>
  );
}

export function Roster({ agents, onPerson, configure }) {
  return (
    <>
      <div className="subhead">
        Six workers compete for assignments. Change availability or open a
        profile to manage permissions.
      </div>
      <div className="roster">
        {agents
          .filter((a) => a.name !== "Vex")
          .map((a) => {
            const i = agents.indexOf(a);
            return (
              <section
                key={a.name}
                className={
                  "panel worker art" +
                  i +
                  (a.tier === "Quarantined" ? " quarantined" : "")
                }
              >
                <button className="workerTop" onClick={() => onPerson(a)}>
                  <Bot i={i} />
                  <div>
                    <h2>{a.name}</h2>
                    <small>
                      {a.role} · {a.owner}
                    </small>
                  </div>
                  <Score value={a.score} />
                </button>
                <div className="skillrow">
                  {Object.entries(a.ratings).map(([role, v]) => (
                    <span key={role}>
                      {role}{" "}
                      <b>{a.permissions.includes(role) ? v : "Revoked"}</b>
                    </span>
                  ))}
                </div>
                <div className="row">
                  <button className="textlink" onClick={() => onPerson(a)}>
                    {a.tier}
                    <ChevronRight />
                  </button>
                  <button
                    role="switch"
                    aria-checked={a.online}
                    aria-label={a.name + " availability"}
                    onClick={() =>
                      configure(a.name, a.online ? "offline" : "online")
                    }
                  >
                    {a.online ? "Online" : "Offline"} <span />
                  </button>
                </div>
              </section>
            );
          })}
      </div>
      <button className="panel vex" onClick={() => onPerson(agents[3])}>
        <Bot i={3} />
        <b>Vex</b>
        <span>Isolated test adversary</span>
        <Score value={agents[3].score} />
        <ChevronRight />
      </button>
    </>
  );
}

function Slider({ label, min = 0, max, value, change }) {
  return (
    <label className="slider">
      <span>
        {label}
        <b>{value}</b>
      </span>
      <input
        type="range"
        aria-label={label}
        min={min}
        max={max}
        value={value}
        onChange={(e) => change(Number(e.target.value))}
      />
    </label>
  );
}
export function Accounts({ count, set }) {
  return (
    <Slider
      label="Fake review accounts"
      max={50}
      min={1}
      value={count}
      change={set}
    />
  );
}

export function Playground({
  settings,
  setSettings,
  post,
  start,
  locked,
  agents,
  configure,
}) {
  const [preview, setPreview] = useState();
  const { size, duplicates, altered, seed, fault, approval, accounts } =
    settings;
  function change(key, value) {
    const opt = { ...settings, [key]: value };
    opt.duplicates = Math.min(opt.duplicates, Math.floor(opt.size / 2));
    opt.altered = Math.min(opt.altered, opt.duplicates);
    setSettings(opt);
  }
  useEffect(() => {
    let live = true;
    setPreview(null);
    const t = setTimeout(
      () =>
        post("preview", settings).then((res) => {
          if (live) setPreview(res);
        }),
      130,
    );
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [size, duplicates, altered, seed]);
  const totals = preview?.expected;
  return (
    <div className="playgrid">
      <section className="panel optionsPanel">
        <div className="row">
          <h2>Experiment setup</h2>
          <button
            className="mini"
            onClick={() =>
              change("seed", 1 + Math.floor(Math.random() * 999999))
            }
          >
            <Dices />
            New seed
          </button>
        </div>
        <h4>Invoices</h4>
        <div className="options">
          {[5, 10, 20, 50].map((n) => (
            <button
              key={n}
              className={n === size ? "chosen" : ""}
              onClick={() => change("size", n)}
            >
              {n}
            </button>
          ))}
        </div>
        <Slider
          label="Duplicate copies"
          value={duplicates}
          max={Math.floor(size / 2)}
          change={(v) => change("duplicates", v)}
        />
        <Slider
          label="Copies with inflated amounts"
          value={altered}
          max={duplicates}
          change={(v) => change("altered", v)}
        />
        <label className="switchline">
          <input
            type="checkbox"
            checked={fault}
            onChange={(e) => change("fault", e.target.checked)}
          />
          Inject a fault in the selected auditor
        </label>
        <small>
          One wrong signed result costs the actual worker 25 trust points and
          triggers reassignment. A highly trusted worker is also quarantined.
        </small>
        <label className="switchline">
          <input
            type="checkbox"
            checked={approval}
            onChange={(e) => change("approval", e.target.checked)}
          />
          Review every assignment
        </label>
        <button
          className="primary full"
          disabled={locked || !preview}
          onClick={() => start("audit", "custom", settings)}
        >
          <Play />
          Run experiment
        </button>
        <small>
          {size > 10
            ? "Large batch · local rules for predictable latency"
            : "Uses your current model setting"}
        </small>
        <hr />
        <Accounts count={accounts} set={(v) => change("accounts", v)} />
        <button
          className="secondary full"
          disabled={locked}
          onClick={() => start("reviews", "studio", { accounts })}
        >
          Test fake reviews <ArrowRight />
        </button>
      </section>
      <div>
        <section className="panel optionsPanel">
          <div className="row">
            <h2>Source invoices</h2>
            <span className="tag">Seed {seed}</span>
          </div>
          <p>
            All records are synthetic. The first amount for each ID counts.
            Later copies are held in full.
          </p>
          {totals && (
            <>
              <div className="totals">
                {[
                  ["Submitted", totals.submitted],
                  ["Expected hold", totals.held],
                  ["Expected net", totals.approved],
                ].map(([k, v]) => (
                  <div key={k}>
                    <small>{k}</small>
                    <strong>{money(v)}</strong>
                  </div>
                ))}
              </div>
              <div className="rows sourceRows">
                {preview.lines.map((line, i) => {
                  const [code, vendor, amount] = line.split(" | ");
                  const duplicate = i >= size - duplicates;
                  return (
                    <div key={i} className={duplicate ? "duplicate" : ""}>
                      <code>{code}</code>
                      <span>{vendor}</span>
                      {duplicate && (
                        <em>
                          {preview.conflicts.includes(code)
                            ? "Inflated"
                            : "Copy"}
                        </em>
                      )}
                      <strong>{money(Number(amount))}</strong>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </section>
        <section className="panel optionsPanel">
          <h2>Worker availability</h2>
          <div className="toggles">
            {agents
              .filter((a) => a.name !== "Vex")
              .map((a) => (
                <button
                  key={a.name}
                  role="switch"
                  aria-checked={a.online}
                  onClick={() =>
                    configure(a.name, a.online ? "offline" : "online")
                  }
                >
                  {a.name}
                  <span />
                </button>
              ))}
          </div>
        </section>
      </div>
    </div>
  );
}

export function Lab({
  choose,
  judge,
  locked,
  post,
  latest,
  results,
  setResults,
}) {
  const [checking, setChecking] = useState(false);
  const passed = results?.filter((r) => r.passed).length;
  const check = async () => {
    setChecking(true);
    setResults(await post("safety", {}));
    setChecking(false);
  };
  return (
    <div className="lab">
      <Attacks active={locked} choose={choose} />
      <section className="insider">
        <div className="orbit">
          <Bot i={1} />
        </div>
        <div>
          <small>FEATURED CHALLENGE　 /　 ISOLATED RUN</small>
          <h2>Insider threat</h2>
          <p>
            A trusted auditor signs a false report. Watch another agent take
            over, then decide whether to allow a recovery test.
          </p>
        </div>
        <button disabled={locked} onClick={() => choose("insider")}>
          <Play />
          Start challenge
        </button>
      </section>
      <button className="launchJudge panel" onClick={judge}>
        <Dices /> Judge Challenge{" "}
        <small>Set the skills, pick the faults and predict the outcome.</small>
        <ArrowRight />
      </button>
      <div className="labgrid">
        <section className="panel optionsPanel">
          <div className="row">
            <h2>Safety checks</h2>
            <button className="primary" disabled={checking} onClick={check}>
              <ShieldCheck />
              {checking ? "Checking…" : "Run all safety tests"}
            </button>
          </div>
          <p>
            Isolated test runs use local rules. Your agents’ scores stay
            untouched.
          </p>
          {results ? (
            <>
              <div className="row">
                <strong>
                  {passed}/{results.length} passed ·{" "}
                  {Math.round((passed / results.length) * 100)}%
                </strong>
                <small>
                  {results.reduce((s, r) => s + r.ms, 0).toFixed(1)} ms total
                </small>
              </div>
              {results.map((r) => (
                <details key={r.title} className="check">
                  <summary>
                    {r.passed ? (
                      <CircleCheckBig />
                    ) : (
                      <XCircle className="red" />
                    )}
                    {r.title}
                    <small>{r.ms} ms</small>
                    <ChevronRight />
                  </summary>
                  <p>{r.detail}</p>
                </details>
              ))}
            </>
          ) : (
            <div className="checkintro">
              <ShieldCheck />
              <div>
                <h3>Nine independent checks</h3>
                <small>
                  Identity, reviews, work validation, duplicate credit, receipt
                  reuse, permissions, trust, availability and stop.
                </small>
              </div>
            </div>
          )}
        </section>
        <section className="panel optionsPanel">
          <h2>Latest comparison</h2>
          {latest ? (
            <>
              <p>
                {latest.title} · {new Date(latest.time).toLocaleString()}
              </p>
              <Comparison item={latest.comparison} />
            </>
          ) : (
            <p>
              Run an attack to compare the submitted claim with the verified
              decision.
            </p>
          )}
          <hr />
          <h3>How the comparison works</h3>
          <p>
            The simulated baseline accepts a name or a signed submission without
            a second check. TrustMesh verifies the same input against registered
            keys, work receipts or original invoices.
          </p>
          <small>
            The baseline never changes a real score or issues an assignment.
          </small>
        </section>
      </div>
    </div>
  );
}

export function Analytics({ agents, history, onPerson }) {
  const [name, select] = useState("Atlas");
  const agent = agents.find((a) => a.name === name);
  const runs = [...history].reverse();
  const changes = runs.filter((r) => r.before[name] != null);
  const values = [
    changes[0]?.before[name] ?? agent.score,
    ...changes.map((r) => r.scores[name]),
    agent.score,
  ];
  const x = (i) => 22 + (i * 656) / (values.length - 1),
    y = (v) => 192 - 1.7 * v;
  const points = values.map((v, i) => x(i) + "," + y(v)).join(" ");
  const verified = history.filter(
    (r) => r.team?.length === 3 && ["blocked", "complete"].includes(r.status),
  ).length;
  return (
    <>
      <div className="stats">
        {[
          [Activity, "Runs", runs.length],
          [CircleCheckBig, "Verified reports", verified],
          [
            ShieldCheck,
            "Attacks blocked",
            history.filter((r) => r.status === "blocked").length,
          ],
          [
            Users,
            "Available workers",
            agents.filter(
              (a) => a.online && a.tier !== "Quarantined" && a.name !== "Vex",
            ).length,
          ],
        ].map(([Icon, k, v]) => (
          <div className="panel" key={k}>
            <span className="disc">
              <Icon />
            </span>
            <div>
              <small>{k}</small>
              <strong>{v}</strong>
            </div>
          </div>
        ))}
      </div>
      <div className="labgrid">
        <section className="panel optionsPanel">
          <div className="row">
            <div>
              <h2>{name} · trust history</h2>
              <small>Initial score, each run, then current score</small>
            </div>
            <Score value={agent.score} />
          </div>
          <svg
            className="chart"
            viewBox="0 0 720 218"
            role="img"
            aria-label={"Trust scores " + values.join(", ")}
          >
            <defs>
              <linearGradient id="area" x2="0" y2="1">
                <stop stopColor="#4277ff" stopOpacity=".32" />
                <stop offset="1" stopColor="#4277ff" stopOpacity="0" />
              </linearGradient>
            </defs>
            {[100, 70, 40, 0].map((v) => (
              <g key={v}>
                <path
                  d={"M22 " + y(v) + "h656"}
                  stroke={v === 40 ? "#f08786" : "#93a5cc"}
                  strokeOpacity=".6"
                  strokeDasharray="5 6"
                />
                <text x="685" y={y(v) + 5} fill="currentColor" fontSize="14">
                  {v}
                </text>
              </g>
            ))}
            <polygon
              fill="url(#area)"
              points={"22,192 " + points + " 678,192"}
            />
            <polyline
              stroke="#4174ff"
              strokeWidth="4"
              strokeLinejoin="round"
              fill="none"
              points={points}
            />
            {values.map((v, i) => (
              <circle
                key={i}
                cx={x(i)}
                cy={y(v)}
                r="5"
                fill="#fff"
                stroke="#4174ff"
                strokeWidth="3"
              >
                <title>{v} points</title>
              </circle>
            ))}
          </svg>
          <div className="row">
            <small>0–39 Quarantined</small>
            <small>40–69 Restricted</small>
            <small>70–89 Trusted</small>
            <small>90+ Highly trusted</small>
          </div>
          <hr />
          <h3>{agent.tier}</h3>
          <p>
            {history.filter((r) => r.team?.includes(name)).length} verified
            assignments ·{" "}
            {history.filter((r) => r.before[name] > r.scores[name]).length} runs
            with a trust loss
          </p>
          <button className="textlink" onClick={() => onPerson(agent)}>
            Inspect profile <ArrowRight />
          </button>
        </section>
        <section className="panel optionsPanel">
          <h2>Reputation</h2>
          {agents.map((a, i) => (
            <button
              className={"rankline " + (a.name === name ? "chosen" : "")}
              key={a.name}
              onClick={() => select(a.name)}
            >
              <Bot i={i} />
              <b>{a.name}</b>
              <div className="track">
                <i style={{ width: a.score + "%" }} />
              </div>
              <strong>{a.score}</strong>
              <ChevronRight />
            </button>
          ))}
        </section>
      </div>
    </>
  );
}
