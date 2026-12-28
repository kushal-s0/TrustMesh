import { Verification, Inspector, Summary, workerName } from "./Judge";
import { MessageInspector, IncidentDownload } from "./Incident";
import React, { useEffect, useState, useRef } from "react";
import {
  ArrowRight,
  ArrowLeft,
  Check,
  CirclePlay,
  Cpu,
  History,
  Pause,
  Play,
  ShieldCheck,
  X,
  BadgeCheck,
  Download,
} from "lucide-react";
import { attacks, icons, money, time, status, Score } from "./Network";
import { Candidates, Comparison, Controls, Accounts } from "./Studio";
import Bot from "./Bot";

export function Dialog({ close, children, wide = false }) {
  const ref = useRef(null);
  useEffect(() => {
    const d = ref.current;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      className={wide ? "wide" : ""}
      onCancel={close}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="inside">
        <button aria-label="Close" className="icon close" onClick={close}>
          <X />
        </button>
        {children}
      </div>
    </dialog>
  );
}

function Rows({ rows, flag = false }) {
  const seen = new Set();
  return (
    <div className="rows">
      {rows.map(({ id, amount, vendor }, i) => {
        const repeat = flag && seen.has(id);
        seen.add(id);
        return (
          <div key={i} className={repeat ? "duplicate" : ""}>
            <code>{id}</code>
            <span>{vendor}</span>
            {repeat && <em>Held</em>}
            <strong>{money(amount)}</strong>
          </div>
        );
      })}
    </div>
  );
}

export function Inputs({ data, batch, setBatch, start }) {
  return (
    <>
      <h2>Invoice audit</h2>
      <p>
        Pick a synthetic batch. Keep the first occurrence of each invoice ID and
        hold later copies.
      </p>
      <div className="options">
        {Object.entries(data.batches).map(([k, [label, lines]]) => (
          <button
            className={batch === k ? "chosen" : ""}
            key={k}
            onClick={() => setBatch(k)}
          >
            {label}
            <small>{lines.length} invoices</small>
          </button>
        ))}
      </div>
      <Rows
        rows={data.batches[batch][1].map((l) => {
          let [id, vendor, amount] = l.split(" | ");
          return { id, vendor, amount: Number(amount) };
        })}
      />
      <button className="primary full" onClick={() => start("audit")}>
        <Play />
        Run task
      </button>
    </>
  );
}

export function Challenge({ scenario, start, batch, vex, count, setCount }) {
  const [id, title, , Icon, desc, rule] = attacks.find(
    (a) => a[0] === scenario,
  );
  return (
    <>
      <div className={"symbol c" + attacks.findIndex((a) => a[0] === id)}>
        <Icon />
      </div>
      <h2>{title}</h2>
      <p>{desc}</p>
      <div className="adversary">
        <Bot i={3} />
        <div>
          <b>Vex</b>
          <small>Test adversary · Sandbox Lab</small>
        </div>
        <Score value={vex.score} />
      </div>
      {id === "reviews" && <Accounts count={count} set={setCount} />}
      <h4>Expected response</h4>
      <p>{rule} Scores stop at zero.</p>
      {id === "bad" && <p>Input batch · {batch}</p>}
      <button className="primary full" onClick={() => start(scenario)}>
        <Play />
        Run attack
      </button>
    </>
  );
}

export function Profile({ agent: a, index, configure, active }) {
  return (
    <>
      <div className={"profile n" + index}>
        <Bot i={index} />
        <div>
          <h2>
            {a.name} <BadgeCheck size={20} />
          </h2>
          <small>
            {a.role} · Owned by {a.owner}
          </small>
        </div>
        <Score value={a.score} />
      </div>
      <h4>Trust by capability</h4>
      <div className="pills">
        {a.skills.map((s) => (
          <span key={s}>
            {s} · {a.reputation?.[s] ?? a.score}/100 · {a.corrections?.[s] || 0}{" "}
            corrections
          </span>
        ))}
      </div>
      {configure && <Controls a={a} configure={configure} active={active} />}
      <h4>Allowed actions</h4>
      <div className="pills">
        {a.permissions.map((s) => (
          <span key={s}>
            <Check />
            {s}
          </span>
        ))}
      </div>
      <h4>Ed25519 key fingerprint · SHA-256</h4>
      <code className="key">{a.fingerprint}</code>
      <p>
        {index === 3
          ? "Isolated from normal discovery. Only included in attack simulations."
          : "Verified on startup. Eligible for discovery at 40 trust or higher. Distinct verified work earns up to 2 points. Corrected drafts earn none. Repeated corrections lower trust for that skill."}
      </p>
    </>
  );
}

export function Guide({ enabled, setEnabled, available }) {
  return (
    <>
      <h2>How TrustMesh works</h2>
      <p>
        Run an invoice audit to watch three independent agent identities share
        work on this computer.
      </p>
      <h4>1 · Discover</h4>
      <p>
        Intake finds an extractor, who selects an auditor. The auditor finds a
        reporter. Agents rank permitted partners by 60% skill and 40% trust in
        that particular skill.
      </p>
      <h4>2 · Verify</h4>
      <p>
        Every result needs a valid signature and an independent check against
        the source. Only a signed review backed by a work receipt earns credit.
      </p>
      <h4>3 · Challenge</h4>
      <p>
        Run each Attack lab scenario. Open Trust Replay to inspect the
        decisions, signed outputs and score changes. Stop any active task from
        the top bar.
      </p>
      <a
        className="textlink"
        href="/demo.html"
        target="_blank"
        rel="noreferrer"
      >
        <CirclePlay />
        Watch the recorded demo
      </a>
      <div className="setting">
        <Cpu />
        <div>
          <b>Local Qwen 2.5 3B</b>
          <small>
            {available
              ? "Shared via Ollama · no cloud calls"
              : "Ollama or model unavailable · using rules"}
          </small>
        </div>
        <input
          aria-label="Use local model"
          type="checkbox"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
        />
      </div>
      <small>
        Applies to the next run. Invalid model output is recomputed locally and
        labeled in the feed.
      </small>
    </>
  );
}

export function Replay({ run, initial, batches }) {
  const n = run.events.length;
  const [idx, jump] = useState(initial ?? n - 1);
  const [playing, play] = useState(false);
  const e = run.events[idx];
  const Icon = icons[e.kind] || History;
  useEffect(() => {
    if (!playing) return;
    if (idx === n - 1) {
      play(false);
      return;
    }
    const timer = setTimeout(() => jump(idx + 1), 1600);
    return () => clearTimeout(timer);
  }, [playing, idx, n]);
  const r = run.result;
  const done = idx === n - 1;
  const change = run.events.find((a) => a.kind === "block");
  const move = (i) => {
    play(false);
    jump(i);
  };
  return (
    <>
      <div className="eyebrow">
        <History /> Trust Replay
      </div>
      <h2>
        {run.title}{" "}
        <span className={"state " + run.status}>{status[run.status]}</span>
      </h2>
      <small>
        {run.source?.label || batches[run.batch]?.[0]} ·{" "}
        {new Date(run.time).toLocaleString()} ·{" "}
        {run.ai ? "Local AI enabled" : "Rules only"}
      </small>
      <div className="scrub">
        <button
          className="icon"
          aria-label="Previous event"
          disabled={!idx}
          onClick={() => move(idx - 1)}
        >
          <ArrowLeft />
        </button>
        <button
          className="icon play"
          aria-label={playing ? "Pause replay" : "Play replay"}
          onClick={() => {
            if (done) jump(0);
            play(!playing);
          }}
        >
          {playing ? <Pause /> : <Play />}
        </button>
        <button
          className="icon"
          aria-label="Next event"
          disabled={done}
          onClick={() => move(idx + 1)}
        >
          <ArrowRight />
        </button>
        <input
          aria-label="Replay position"
          type="range"
          min="0"
          max={n - 1}
          value={idx}
          onChange={(ev) => move(Number(ev.target.value))}
        />
        <code>
          {idx + 1}/{n}
        </code>
      </div>
      <div className="evidence">
        <span className={"disc " + e.kind}>
          <Icon />
        </span>
        <div>
          <b>{e.title}</b>
          <small>
            {e.actor} · {time(e.time)}
          </small>
          <p>{e.detail}</p>
        </div>
      </div>
      <div className="pills scores">
        {Object.entries(e.scores || run.scores).map(
          ([k, v]) =>
            (k !== "Vex" || run.scenario !== "audit") && (
              <span key={k}>
                {k} <b>{v}</b>
              </span>
            ),
        )}
      </div>
      {e.evidence?.candidates && (
        <Candidates selection={{ ...e.evidence, name: workerName(e) }} />
      )}
      {done && run.scenario === "judge" ? (
        <Summary run={run} />
      ) : (
        done && <Verification run={run} />
      )}
      {done && <Inspector run={run} />}
      <MessageInspector run={run} idx={idx} move={move} />
      {done && <Comparison item={run.comparison} />}
      {e.evidence && Object.keys(e.evidence).length > 0 && (
        <details key={idx}>
          <summary>Inspect evidence</summary>
          <pre>{JSON.stringify(e.evidence, null, 2)}</pre>
        </details>
      )}
      {done && change && (
        <div className="blockedbox">
          <b>
            <ShieldCheck size={18} />
            {change.title}
          </b>
          <p>{change.detail}</p>
          <button
            className="textlink"
            onClick={() => move(run.events.indexOf(change))}
          >
            Inspect decision <ArrowRight />
          </button>
        </div>
      )}
      {done && r && (
        <>
          <h4>Verified expense report</h4>
          {run.source && (
            <small>
              Expected {money(run.source.expected.approved)} · Actual{" "}
              {money(r.approved)} · {run.source.conflicts.length} amount
              conflicts
            </small>
          )}
          <div className="totals">
            {[
              ["Submitted", r.submitted],
              ["Held", r.held],
              ["Approved", r.approved],
            ].map(([label, val]) => (
              <div key={label}>
                <small>{label}</small>
                <strong>{money(val)}</strong>
              </div>
            ))}
          </div>
          <Rows rows={r.rows} flag />
        </>
      )}
      {run.blocked && <IncidentDownload run={run} />}
      <a
        className="textlink download"
        href={
          "data:application/json;charset=utf-8," +
          encodeURIComponent(JSON.stringify(run, null, 2))
        }
        download={"trustmesh-" + run.id.slice(0, 8) + ".json"}
      >
        <Download />
        Export run evidence
      </a>
    </>
  );
}
