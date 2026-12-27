import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  BadgeCheck,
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
import Bot from "./Bot";
import { Attacks, MapPanel, Feed, Score, status, money } from "./Network";
import { Dialog, Challenge, Guide, Inputs, Profile, Replay } from "./Details";
import Demo from "./Demo";
import "./style.css";
import "./details.css";

const nav = [
  ["Overview", LayoutDashboard],
  ["Agents", Users],
  ["Run history", History],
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
    busy(true);
    warn("");
    try {
      const res = await fetch("/api/" + path, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mesh": "local" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw Error(await res.text());
    } catch (e) {
      warn(e.message);
    } finally {
      busy(false);
    }
  };
  const start = (scenario) => {
    if (locked) return;
    close();
    goto(0);
    post("run", { scenario, batch, ai: enabled });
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
    <>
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
              <button className="stop" onClick={stop}>
                <Square />
                Stop run
              </button>
            ) : (
              <button className="model" onClick={() => show({ type: "guide" })}>
                <i className={online ? "" : "offline"} />
                {!online ? "Reconnecting" : mode ? "Qwen 2.5 3B" : "Rules only"}
                <ChevronDown />
              </button>
            )}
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
          <h1>{["Network overview", "Agent registry", "Run history"][page]}</h1>
          {!active ? (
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
            <div className="actions running">
              <Activity />
              {run.title} in progress…
            </div>
          )}
        </div>
        {page === 0 && (
          <>
            {run && !active && (
              <button
                className={"result " + run.status}
                onClick={() => view(run)}
              >
                <ShieldCheck />
                <strong>
                  {run.blocked
                    ? "Attack blocked"
                    : run.status === "complete"
                      ? "Audit complete"
                      : status[run.status]}
                </strong>
                <span>
                  {run.blocked
                    ? "Vex trust " +
                      run.before.Vex +
                      " → " +
                      run.scores.Vex +
                      " · "
                    : ""}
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
            <div className="workspace">
              <MapPanel
                agents={agents}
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
                history={() => goto(2)}
              />
            </div>
            <Attacks
              active={locked}
              choose={(scenario) => show({ type: "attack", scenario })}
            />
          </>
        )}
        {page === 1 && (
          <>
            <p>
              Inspect who owns each identity and what it can do. Only the three
              verified workers enter normal discovery.
            </p>
            <div className="registry">
              {agents.map((a, i) => (
                <button
                  key={a.name}
                  className={"panel person n" + i}
                  onClick={() => onPerson(a)}
                >
                  <Bot i={i} />
                  <div>
                    <h2>
                      {a.name} <BadgeCheck size={18} />
                    </h2>
                    <small>
                      {a.role} · {a.owner}
                    </small>
                    <div className="pills">
                      {a.skills.map((k) => (
                        <span key={k}>{k}</span>
                      ))}
                    </div>
                  </div>
                  <Score value={a.score} />
                  <ChevronRight />
                </button>
              ))}
            </div>
          </>
        )}
        {page === 2 && (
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
                    <b>{r.title}</b>
                    <small>
                      {batches[r.batch][0]} ·{" "}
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
          {modal.type === "profile" && (
            <Profile agent={agent} index={agents.indexOf(agent)} />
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
              start={start}
              batch={batches[batch][0]}
            />
          )}
          {modal.type === "guide" && (
            <Guide
              enabled={enabled}
              setEnabled={enable}
              available={available}
            />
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
    </>
  );
}
createRoot(document.getElementById("root")).render(
  window.TRUSTMESH_DEMO ? <Demo recording={window.TRUSTMESH_DEMO} /> : <App />,
);
