import React, { useState } from "react";
import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  BadgeCheck,
  CircleCheckBig,
  FileText,
  History,
  Maximize2,
  Minimize2,
  Minus,
  Plus,
  Route,
  ScanFace,
  ShieldAlert,
  ShieldCheck,
  ShieldX,
  Star,
  CircleStop,
  Fingerprint,
  Radio,
  FileWarning,
  Zap,
} from "lucide-react";
import Bot from "./Bot";

export const attacks = [
  [
    "impersonation",
    "Impersonation",
    "Forge another agent’s identity.",
    ScanFace,
    "Vex signs a challenge while claiming to be Atlas. The network checks it against the public key registered for Atlas.",
    "Reject the request and deduct 15 trust points.",
  ],
  [
    "reviews",
    "Fake reviews",
    "Inflate trust with fake accounts.",
    Star,
    "Extra test accounts submit signed five-star reviews for Vex without completing any work together.",
    "Reject the ratings and deduct 10 trust points.",
  ],
  [
    "bad",
    "Bad work",
    "Submit a false audit result.",
    FileWarning,
    "Vex accepts an isolated audit assignment and signs a false duplicate list. A separate check reads the original invoices.",
    "Deduct 25 trust points, then discover a replacement and finish the audit.",
  ],
];
export const money = (n) => "₹" + n.toLocaleString("en-IN");
export const time = (t) => new Date(t).toLocaleTimeString("en-GB");
export const icons = {
  practice: ShieldCheck,
  control: ShieldAlert,
  identity: Fingerprint,
  ready: Radio,
  work: Activity,
  pass: ShieldCheck,
  block: ShieldX,
  attack: ShieldAlert,
  route: Route,
  start: Zap,
  stop: CircleStop,
  finish: CircleCheckBig,
};
export const status = {
  complete: "Complete",
  blocked: "Blocked",
  stopped: "Stopped",
  failed: "Failed",
  running: "Running",
};
export function Score({ value }) {
  return (
    <span className="score" title="Trust score out of 100">
      <ShieldCheck size={15} />
      {value}
    </span>
  );
}

export function MapPanel({
  agents,
  active,
  onPerson,
  run,
  view,
  plan,
  liveRestored,
}) {
  const [expanded, setExpanded] = useState(false);
  const [zoom, setZoom] = useState(1);
  const head = run?.events.at(-1);
  const danger =
    active &&
    (head?.actor === "Vex" ||
      head?.kind === "attack" ||
      head?.kind === "block" ||
      (head?.kind === "work" &&
        (run.faults?.[head.actor] === "armed" ||
          (run.faults?.["selected auditor"] === "armed" &&
            head.evidence?.role === "audit") ||
          (run.scenario === "insider" &&
            head.actor === run.insider &&
            !run.blocked))));
  const defaults = plan || agents.slice(0, 3).map((a) => a.name);
  const roles = ["extract", "audit", "report"];
  const choices = roles.map((r, i) => {
    let name = liveRestored ? defaults[i] : run?.team?.[i] || defaults[i];
    if (active && run.selection?.role === r) name = run.selection.name;
    if (
      i === 1 &&
      active &&
      (head.actor === "Vex" ||
        (head.kind === "block" && head.actor === "System"))
    )
      name = "Vex";
    return agents.find((a) => a.name === name);
  });
  const count = agents.filter(
    (a) => a.name !== "Vex" && a.online !== false && a.tier !== "Quarantined",
  ).length;
  React.useEffect(() => {
    const cancel = (e) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", cancel);
    return () => window.removeEventListener("keydown", cancel);
  }, []);
  return (
    <section
      className={
        "panel map " +
        (expanded ? "expanded" : "") +
        (danger ? " danger" : "") +
        (active ? " flowing" : "")
      }
    >
      <div className="panelhead">
        <h2>
          {liveRestored
            ? "Live network"
            : !active && run?.result
              ? "Completed team"
              : "Agent network"}
        </h2>
        <span className="online">
          <i />
          {active
            ? run.paused
              ? "Paused"
              : run.pending
                ? "Awaiting review"
                : "In session"
            : count + " available"}
        </span>
        <button
          className="icon edge"
          aria-label={expanded ? "Collapse map" : "Expand map"}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? <Minimize2 /> : <Maximize2 />}
        </button>
      </div>
      <div className="field">
        <div className="plane" style={{ "--zoom": zoom }}>
          <svg
            className="links"
            viewBox="0 0 1000 400"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            {[
              "M174 204 C270 204 323 107 500 107",
              "M500 107 C677 107 730 204 826 204",
            ].map((p, j) => (
              <g key={p}>
                <path
                  d={p}
                  fill="none"
                  stroke={active ? "#5078f9" : "#92aefb"}
                  strokeDasharray="5 6"
                  strokeWidth="2"
                  strokeLinecap="round"
                  vectorEffect="non-scaling-stroke"
                />
                <circle r={active ? 6 : 4} fill="#6187ff">
                  <animateMotion
                    dur={active ? "1.6s" : "6s"}
                    repeatCount="indefinite"
                    path={p}
                  />
                </circle>
              </g>
            ))}
          </svg>
          <span className="packet one">
            <FileText />
          </span>
          <span className="packet two">
            <ShieldCheck />
          </span>
          {choices.map((actor, i) => {
            if (!actor)
              return (
                <div className={"node n" + i} key={i}>
                  <span className="vacant">
                    <ShieldX />
                    No {roles[i]} route
                  </span>
                </div>
              );
            const working = active && head.actor === actor.name;
            const art = agents.findIndex((a) => a.name === actor.name);
            const quarantined = actor.tier === "Quarantined";
            return (
              <button
                className={
                  "node n" +
                  i +
                  " art" +
                  art +
                  (working ? " working" : "") +
                  (quarantined ? " quarantined" : "")
                }
                key={actor.name + i}
                onClick={() => onPerson(actor)}
                aria-label={actor.name + " profile"}
              >
                <div className="figure">
                  <div className="halo" />
                  <Bot i={art} />
                </div>
                <b>
                  {actor.name}
                  {quarantined || art === 3 ? (
                    <ShieldAlert size={17} />
                  ) : (
                    <BadgeCheck size={17} />
                  )}
                </b>
                <span className="role">
                  {working
                    ? head.kind === "route"
                      ? "Delegating"
                      : danger
                        ? "Testing"
                        : "Working"
                    : art === 3
                      ? "Adversary"
                      : !actor.online
                        ? "Offline"
                        : quarantined
                          ? "Quarantined"
                          : ["Extractor", "Auditor", "Reporter"][i]}
                </span>
                <Score value={actor.score} />
              </button>
            );
          })}
        </div>
      </div>
      <div className="mapfoot">
        <div className="zoom">
          <button
            aria-label="Zoom out"
            disabled={zoom <= 0.8}
            onClick={() => setZoom(Math.max(0.8, zoom - 0.1))}
          >
            <Minus />
          </button>
          <button aria-label="Reset zoom" onClick={() => setZoom(1)}>
            {Math.round(zoom * 100)}%
          </button>
          <button
            aria-label="Zoom in"
            disabled={zoom >= 1.2}
            onClick={() => setZoom(Math.min(1.2, zoom + 0.1))}
          >
            <Plus />
          </button>
        </div>
        {run && !active ? (
          <button className="textlink" onClick={() => view(run)}>
            <History /> {run.result ? "View audit" : "Trust Replay"}{" "}
            <ArrowRight />
          </button>
        ) : (
          <span className="legend">
            <ShieldCheck /> Trust score
          </span>
        )}
      </div>
    </section>
  );
}

export function Feed({ run, boot, active, view, history, recorded }) {
  const events = run ? [...run.events].reverse() : boot;
  return (
    <section className="panel feed">
      <div className="panelhead">
        <h2>Activity feed</h2>
        <span className="live">
          <Radio />
          {recorded ? "Replay" : "Live"}
        </span>
      </div>
      <div className="timeline" key={run?.events.length || 0}>
        {events.map((e, i) => {
          const Icon = icons[e.kind] || Activity;
          const content = (
            <>
              <span className={"disc " + e.kind + " " + e.actor}>
                <Icon />
              </span>
              <div className="txt">
                <b>{e.title}</b>
                <small>{e.detail}</small>
              </div>
              <time>{time(e.time)}</time>
            </>
          );
          return run ? (
            <button
              className="event"
              key={i}
              disabled={active}
              onClick={() => view(run, events.length - i - 1)}
            >
              {content}
            </button>
          ) : (
            <div key={i} className="event">
              {content}
            </div>
          );
        })}
      </div>
      <button
        className="footlink"
        onClick={() => (run && !active ? view(run) : history())}
      >
        {recorded || (run && !active)
          ? "Open Trust Replay"
          : "View run history"}{" "}
        <ArrowRight />
      </button>
    </section>
  );
}

export function Attacks({ choose, active }) {
  return (
    <section className="attacks">
      <div className="sectiontitle">
        <h2>Attack lab</h2>
        <span className="tag">
          <ShieldCheck />
          Sandbox
        </span>
      </div>
      <div className="cards">
        {attacks.map(([id, title, sub, Icon], i) => (
          <button
            key={id}
            className={"attackcard c" + i}
            disabled={active}
            onClick={() => choose(id)}
          >
            <span className="symbol">
              <Icon />
            </span>
            <div>
              <h3>{title}</h3>
              <small>{sub}</small>
            </div>
            <ArrowUpRight className="arr" />
          </button>
        ))}
      </div>
    </section>
  );
}
