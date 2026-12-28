import { Judge, Summary, initialChallenge } from "./Judge";
import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  FlaskConical,
  ShieldAlert,
  ChartNoAxesCombined,
  Moon,
  Sun,
  Maximize,
  Minimize,
  Pause,
  Check,
  Route,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  FileText,
  History,
  LayoutDashboard,
  Play,
  ShieldCheck,
  Square,
  Users,
  X,
} from "lucide-react";
import {
  Analytics,
  Candidates,
  Comparison,
  Lab,
  Playground,
  Roster,
} from "./Studio";
import { Attacks, MapPanel, Feed, Score, status, money } from "./Network";
import { Dialog, Challenge, Guide, Inputs, Profile, Replay } from "./Details";
import { Incident } from "./Incident";
import Demo from "./Demo";
import "./style.css";
import "./details.css";
import "./studio.css";
import "./judge.css";

const nav = [
  ["Overview", LayoutDashboard],
  ["Agents", Users],
  ["Attack Lab", ShieldAlert],
  ["Analytics", ChartNoAxesCombined],
  ["Run history", History],
  ["Playground", FlaskConical],
  ["Judge", ShieldCheck],
];
function App() {
  const [data, update] = useState(null);
  const [online, connect] = useState(false);
  const [page, go] = useState(0);
  const [batch, chooseBatch] = useState("studio");
  const [modal, show] = useState(null);
  const [enabled, enable] = useState(true);
  const [error, warn] = useState("");
  const [pending, busy] = useState(false);
  const [settings, setSettings] = useState({
    size: 10,
    duplicates: 3,
    altered: 1,
    seed: 401,
    accounts: 5,
    fault: false,
    approval: false,
  });
  const [results, setResults] = useState();
  const [dark, setDark] = useState(localStorage.getItem("theme") === "dark");
  const [present, presenting] = useState(false);
  const [experiment, editExperiment] = useState(null);
  const [review, reviewAll] = useState(false);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("theme", dark ? "dark" : "light");
  }, [dark]);
  useEffect(() => {
    const exit = (e) => {
      if (e.key === "Escape") presenting(false);
    };
    const change = () => {
      if (!document.fullscreenElement) presenting(false);
    };
    document.addEventListener("fullscreenchange", change);
    window.addEventListener("keydown", exit);
    return () => {
      document.removeEventListener("fullscreenchange", change);
      window.removeEventListener("keydown", exit);
    };
  }, []);
  function presentation() {
    if (present) {
      if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
      presenting(false);
    } else {
      goto(0);
      presenting(true);
      document.documentElement.requestFullscreen?.().catch(() => {});
    }
  }
  const close = () => show(null);
  useEffect(() => {
    const source = new EventSource("/api/events");
    source.onmessage = (e) => {
      update(JSON.parse(e.data));
      connect(true);
    };
    source.onerror = () => connect(false);
    return () => source.close();
  }, []);
  if (!data)
    return (
      <div className="loading">
        <img src="/mark.svg" />
        Connecting to TrustMesh…
      </div>
    );
  const { run, agents, batches, history, available } = data;
  const active = run?.status === "running";
  const locked = active || pending || !online;
  const view = (record, index) => show({ type: "replay", record, index });
  const onPerson = (a) => show({ type: "profile", name: a.name });
  const goto = (p) => {
    go(p);
    window.scrollTo(0, 0);
  };
  const post = async (path, body) => {
    if (path !== "preview") busy(true);
    warn("");
    try {
      const res = await fetch("/api/" + path, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mesh": "local" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw Error(await res.text());
      return await res.json();
    } catch (e) {
      warn(e.message);
    } finally {
      if (path !== "preview") busy(false);
    }
  };
  const configure = (name, action, permission) =>
    post("configure", { name, action, permission });
  const control = (action) =>
    post("control", { id: run.id, action, token: run.pending?.token });
  const challenge = (scenario) =>
    scenario === "insider"
      ? start("insider", "travel", {})
      : show({ type: "attack", scenario });
  const start = (
    scenario,
    key = batch,
    options = { accounts: settings.accounts, approval: review },
  ) => {
    if (locked) return;
    close();
    goto(0);
    post("run", { scenario, batch: key, ai: enabled, options });
  };
  const stop = () => {
    close();
    post("stop", { id: run.id });
  };
  const openRun = async (item) => {
    if (item.status === "running") {
      goto(0);
      return;
    }
    try {
      const res = await fetch("/api/runs/" + item.id);
      view(await res.json());
    } catch {
      warn("Could not retrieve run. Reconnect and try again.");
    }
  };
  const agent = agents.find((a) => a.name === modal?.name);
  const mode = enabled && available;
  return (
    <div className={"shell " + (present ? "present" : "")}>
      <header>
        <div className="wrap bar">
          <button className="brand" onClick={() => goto(0)}>
            <img src="/mark.svg" />
            TrustMesh
          </button>
          <nav>
            {nav.map(([label, Icon], i) => (
              <button
                key={i}
                className={page === i ? "selected" : ""}
                onClick={() => goto(i)}
              >
                <Icon />
                {label}
              </button>
            ))}
          </nav>
          <div className="tools">
            {active ? (
              <>
                <button
                  className="icon"
                  title={run.paused ? "Resume" : "Pause"}
                  aria-label={run.paused ? "Resume" : "Pause"}
                  onClick={() => control(run.paused ? "resume" : "pause")}
                >
                  {run.paused ? <Play /> : <Pause />}
                </button>
                <button className="stop" onClick={stop}>
                  <Square />
                  Stop run
                </button>
              </>
            ) : (
              <button className="model" onClick={() => show({ type: "guide" })}>
                <i className={online ? "" : "offline"} />
                {!online ? "Reconnecting" : mode ? "Qwen 2.5 3B" : "Rules only"}
                <ChevronDown />
              </button>
            )}
            <button
              className="icon theme"
              aria-label="Toggle theme"
              title="Toggle theme"
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun /> : <Moon />}
            </button>
            <button
              className="icon"
              aria-label="Presentation mode"
              title="Presentation mode"
              onClick={presentation}
            >
              {present ? <Minimize /> : <Maximize />}
            </button>
            <button
              className="icon"
              aria-label="Guide and settings"
              title="Guide and settings"
              onClick={() => show({ type: "guide" })}
            >
              <CircleHelp />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        {error && (
          <div className="notice">
            {error}
            <button onClick={() => warn("")}>
              <X />
            </button>
          </div>
        )}
        <div className="intro">
          <h1>
            {
              [
                "Network overview",
                "Agent marketplace",
                "Attack Lab",
                "Trust analytics",
                "Run history",
                "Playground",
                "Judge Challenge",
              ][page]
            }
          </h1>
          {!active ? (
            page === 0 || page === 4 ? (
              <div className="actions">
                <button
                  className="secondary"
                  disabled={locked}
                  onClick={() => show({ type: "inputs" })}
                >
                  <FileText />
                  {batch === "studio" ? "Invoice audit" : batches[batch][0]}
                  <ChevronDown />
                </button>
                <button
                  className="primary"
                  disabled={locked}
                  onClick={() => start("audit")}
                >
                  <Play />
                  Run task
                </button>
              </div>
            ) : (
              <button className="secondary backHome" onClick={() => goto(0)}>
                Overview <ArrowRight />
              </button>
            )
          ) : (
            <div className="actions running">
              <Activity />
              <button onClick={() => goto(0)}>
                {run.title} ·{" "}
                {run.paused
                  ? "Paused"
                  : run.pending
                    ? "Review needed"
                    : "Running"}
              </button>
            </div>
          )}
        </div>
        {active && run.pending && (
          <div className="panel decision">
            <div className="row">
              <div>
                <h2>
                  {run.pending.recovery
                    ? `Should ${run.pending.name} earn access again?`
                    : `Approve ${run.pending.name} for ${run.pending.role}?`}
                </h2>
                <small>
                  {run.pending.recovery
                    ? `${run.team[1]} completed the audit. A fresh signed test can restore access. The trust penalty stays.`
                    : `${run.pending.tier} · ${run.source.label} · expected hold ${money(run.source.expected.held)}`}
                </small>
              </div>
              <div className="actions">
                <button className="secondary" onClick={() => control("reject")}>
                  {run.pending.recovery ? "Keep isolated" : "Reject"}
                </button>
                <button className="primary" onClick={() => control("approve")}>
                  <Check />
                  {run.pending.recovery ? "Authorize test" : "Approve"}
                </button>
              </div>
            </div>
            <Candidates selection={run.pending} />
          </div>
        )}
        {page === 0 && (
          <>
            {run && !active && (
              <button
                className={"result " + run.status}
                onClick={() => view(run)}
              >
                <ShieldCheck />
                <strong>
                  {run.status === "blocked"
                    ? "Attack blocked"
                    : run.status === "complete"
                      ? "Audit complete"
                      : status[run.status]}
                </strong>
                <span>
                  {run.blocked &&
                    Object.keys(run.scores)
                      .filter((n) => run.scores[n] < run.before[n])
                      .map((n) => (
                        <React.Fragment key={n}>
                          {n} trust {run.before[n]} →{" "}
                          {run.scenario === "insider" &&
                            n === (run.insider || "Atlas") && (
                              <>
                                {
                                  run.events.findLast(
                                    (e) => e.kind === "practice",
                                  )?.scores[n]
                                }{" "}
                                →{" "}
                              </>
                            )}
                          {run.scores[n]} ·{" "}
                        </React.Fragment>
                      ))}
                  {run.result
                    ? money(run.result.approved) +
                      " approved · " +
                      money(run.result.held) +
                      " held"
                    : run.events.at(-1).detail}
                </span>
                <b>
                  View replay <ArrowRight />
                </b>
              </button>
            )}
            {run && (
              <Summary
                key={run.id}
                run={run}
                view={view}
                again={() => {
                  editExperiment(run.options);
                  goto(6);
                }}
              />
            )}
            {run?.scenario === "insider" && <Incident run={run} view={view} />}
            <div className="workspace">
              <MapPanel
                agents={agents}
                plan={data.plan}
                liveRestored={run?.isolated && !active}
                active={active}
                run={run}
                onPerson={onPerson}
                view={view}
              />
              <Feed
                run={run}
                boot={data.boot}
                active={active}
                view={view}
                history={() => goto(4)}
              />
            </div>
            {run?.comparison && (
              <div className="panel compareCard">
                <Comparison item={run.comparison} />
              </div>
            )}
            {run?.selection && !run?.pending && (
              <details
                className="panel routeCard"
                key={run.id + run.selection.role}
                open={active}
              >
                <summary>
                  <Route /> {run.selection.name} · {run.selection.role} ranking{" "}
                  <ChevronDown />
                </summary>
                <Candidates selection={run.selection} />
              </details>
            )}
            <Attacks active={locked} choose={challenge} />
          </>
        )}
        {active && run.isolated && page !== 0 && (
          <p className="panel optionsPanel">
            Showing temporary sandbox identities. Finish or stop the challenge
            to return to live profiles.
          </p>
        )}
        {page === 6 && (
          <Judge
            agents={agents}
            defaults={data.defaults}
            settings={experiment || initialChallenge(data.defaults)}
            setSettings={editExperiment}
            start={start}
            locked={locked}
            mode={mode}
          />
        )}
        {page === 1 && !(active && run.isolated) && (
          <Roster agents={agents} onPerson={onPerson} configure={configure} />
        )}
        {page === 2 && (
          <Lab
            choose={challenge}
            judge={() => goto(6)}
            locked={locked}
            post={post}
            latest={history.find((r) => r.comparison)}
            results={results}
            setResults={setResults}
          />
        )}
        {page === 3 && !(active && run.isolated) && (
          <Analytics
            agents={agents}
            history={history.filter(
              (r) => !["judge", "insider"].includes(r.scenario),
            )}
            onPerson={onPerson}
          />
        )}
        {page === 5 && !(active && run.isolated) && (
          <Playground
            {...{
              settings,
              setSettings,
              post,
              start,
              locked,
              agents,
              configure,
            }}
          />
        )}
        {page === 4 && (
          <section className="panel history">
            {!history.length ? (
              <div className="empty">
                <History />
                <h2>No runs yet</h2>
                <p>Run an audit or a challenge to record your first replay.</p>
              </div>
            ) : (
              history.map((r) => (
                <button key={r.id} onClick={() => openRun(r)}>
                  <span className="disc">
                    <History />
                  </span>
                  <div>
                    <b>
                      {r.title}
                      {["insider", "judge"].includes(r.scenario)
                        ? " · Sandbox"
                        : ""}
                    </b>
                    <small>
                      {r.label || batches[r.batch]?.[0]} ·{" "}
                      {new Date(r.time).toLocaleString()}
                    </small>
                  </div>
                  <span className={"state " + r.status}>
                    {status[r.status]}
                  </span>
                  <ChevronRight />
                </button>
              ))
            )}
          </section>
        )}
      </main>
      {modal && (
        <Dialog close={close} wide={modal.type === "replay"}>
          {active && (
            <button className="stop inline" onClick={stop}>
              <Square />
              Stop run
            </button>
          )}
          {error && <p className="red">{error}</p>}
          {modal.type === "profile" && (
            <Profile
              agent={agent}
              index={agents.indexOf(agent)}
              configure={active && run.isolated ? null : configure}
              active={active}
            />
          )}
          {modal.type === "inputs" && (
            <Inputs
              data={data}
              batch={batch}
              setBatch={chooseBatch}
              start={start}
            />
          )}
          {modal.type === "attack" && (
            <Challenge
              scenario={modal.scenario}
              vex={agents[3]}
              count={settings.accounts}
              setCount={(accounts) => setSettings({ ...settings, accounts })}
              start={start}
              batch={batches[batch][0]}
            />
          )}
          {modal.type === "guide" && (
            <>
              <Guide
                enabled={enabled}
                setEnabled={enable}
                available={available}
              />
              <label className="switchline">
                <input
                  type="checkbox"
                  checked={review}
                  onChange={(e) => reviewAll(e.target.checked)}
                />
                Review every standard assignment
              </label>
              <small>
                Restricted workers always require approval. Playground has a
                separate review switch.
              </small>
            </>
          )}
          {modal.type === "replay" && (
            <Replay
              run={modal.record}
              initial={modal.index}
              batches={batches}
            />
          )}
        </Dialog>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(
  window.TRUSTMESH_DEMO ? <Demo recording={window.TRUSTMESH_DEMO} /> : <App />,
);
