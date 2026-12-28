import { workerName } from "./Judge";
import React, { useState, useEffect } from "react";
import { Pause, Play, SkipBack, SkipForward, RotateCcw } from "lucide-react";
import { Feed, MapPanel, money } from "./Network";
import { Dialog, Profile, Replay } from "./Details";
import { Comparison } from "./Studio";

// Replay a real recorded session without connecting to a server or changing trust.
export default function Demo({ recording }) {
  const { initial, runs } = recording;
  const [chapter, setChapter] = useState(0);
  const [idx, seek] = useState(0);
  const [playing, play] = useState(true);
  const [modal, show] = useState(null);
  const run = runs[chapter];
  const end = idx === run.events.length - 1;
  const last = end && chapter === runs.length - 1;
  const e = run.events[idx];
  const offline = e.profiles?.filter((a) => !a.online).map((a) => a.name) || [];
  const agents =
    e.profiles ||
    initial.agents.map((a) => ({
      ...a,
      online: !offline.includes(a.name),
      score: e.scores[a.name],
      tier:
        e.scores[a.name] < 40
          ? "Quarantined"
          : e.scores[a.name] < 70
            ? "Restricted"
            : e.scores[a.name] < 90
              ? "Trusted"
              : "Highly trusted",
    }));
  const visible = run.events.slice(0, idx + 1);
  const lastRoute = visible.filter((x) => x.kind === "route").at(-1);
  const partial = {
    ...run,
    events: visible,
    blocked: visible.some((x) => x.kind === "block"),
    team: visible.filter((x) => x.kind === "pass").map((x) => x.actor),
    selection: lastRoute
      ? {
          role: lastRoute.evidence.role,
          name: workerName(lastRoute),
        }
      : null,
  };
  const change = run.events.find((x) => x.kind === "block");
  const open = (what) => {
    play(false);
    show(what);
  };
  const jump = (i) => {
    seek(0);
    setChapter(i);
  };
  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(
      () => {
        if (last) play(false);
        else if (end) jump(chapter + 1);
        else seek(idx + 1);
      },
      end ? 4600 : e.kind === "block" ? 3500 : 1550,
    );
    return () => clearTimeout(timer);
  }, [chapter, idx, playing]);
  return (
    <div className="demo">
      <header>
        <div className="wrap bar">
          <span className="brand">
            <img src="/mark.svg" />
            TrustMesh
          </span>
          <div className="tools">
            <strong>Recorded demo</strong>
            {offline.length > 0 && (
              <span className="tag">{offline.join(", ")} offline</span>
            )}
            <span className="online">
              {run.ai ? "Local Qwen 2.5 3B" : "Local rules"}
            </span>
          </div>
        </div>
      </header>
      <main className="wrap">
        <div className="chapters">
          {runs.map((r, i) => (
            <button
              key={i}
              onClick={() => jump(i)}
              className={chapter === i ? "chosen" : ""}
            >
              {i + 1} · {r.title}
            </button>
          ))}
        </div>
        <div className="workspace">
          <MapPanel
            agents={agents}
            plan={
              run.isolated
                ? initial.plan
                : run.team.length === 3
                  ? run.team
                  : initial.plan
            }
            active={!end}
            run={partial}
            onPerson={(a) => open({ a })}
            view={() => open({ replay: true })}
          />
          <Feed
            run={partial}
            active={!end}
            view={(_, index) => open({ replay: true, index })}
            history={() => open({ replay: true, index: idx })}
            recorded
          />
        </div>
        {end && run.comparison && (
          <div className="panel compareCard">
            <Comparison item={run.comparison} />
          </div>
        )}
        <div className="controller">
          <div className="demoButtons">
            <button
              className="icon"
              aria-label="Previous chapter"
              onClick={() => jump(Math.max(0, chapter - 1))}
            >
              <SkipBack />
            </button>
            <button
              className="icon play"
              aria-label={playing ? "Pause" : "Play"}
              onClick={() => {
                if (last) jump(0);
                play(!playing);
              }}
            >
              {last ? <RotateCcw /> : playing ? <Pause /> : <Play />}
            </button>
            <button
              className="icon"
              aria-label="Next chapter"
              onClick={() => jump((chapter + 1) % runs.length)}
            >
              <SkipForward />
            </button>
          </div>
          <div>
            <b>{end && change ? change.title : e.title}</b>
            <small>
              {end
                ? (change ? change.detail + " " : "") +
                  (run.result
                    ? money(run.result.approved) +
                      " approved · " +
                      money(run.result.held) +
                      " held."
                    : "No unauthorized credit granted.")
                : e.detail}
            </small>
          </div>
        </div>
        <input
          type="range"
          aria-label="Event"
          value={idx}
          min={0}
          max={run.events.length - 1}
          onChange={(ev) => {
            play(false);
            seek(Number(ev.target.value));
          }}
        />
      </main>
      {modal && (
        <Dialog close={() => show(null)} wide={modal.replay}>
          {modal.a ? (
            <Profile agent={modal.a} index={agents.indexOf(modal.a)} />
          ) : (
            <Replay run={run} initial={modal.index} batches={initial.batches} />
          )}
        </Dialog>
      )}
    </div>
  );
}
