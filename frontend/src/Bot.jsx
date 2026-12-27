import React, { useId } from "react";

const palettes = [
  ["#aeeaff", "#589cff", "#2565f4", "#1535aa", "#62e6ff"],
  ["#ecd7ff", "#b093ff", "#8556ed", "#4a259e", "#ddadff"],
  ["#ffedaa", "#ffbd52", "#ff8719", "#bd4412", "#ffd778"],
  ["#ffd3d9", "#ff829b", "#f43f67", "#9f1239", "#fb7185"],
  ["#bafff5", "#5cdbd3", "#00a3b3", "#006082", "#56ffe7"],
  ["#ffd4fb", "#fc98ce", "#e5489f", "#871658", "#ffa9eb"],
  ["#e1ffba", "#b7ec71", "#64b138", "#276248", "#c5ff70"],
];

// Each shell and visor uses its own light and edge reflections.
export default function Bot({ i = 0 }) {
  const id = useId().replaceAll(":", "");
  const [pale, light, mid, dark, led] = palettes[i];
  const g = (name) => "url(#" + id + name + ")";
  const linear = (name, colors, x2 = "0%", y2 = "100%") => (
    <linearGradient id={id + name} x2={x2} y2={y2}>
      {colors.map((c, n) => (
        <stop key={n} offset={n / (colors.length - 1)} stopColor={c} />
      ))}
    </linearGradient>
  );
  const radial = (name, colors) => (
    <radialGradient id={id + name} cx=".35" cy=".17" r=".84">
      {colors.map((c, n) => (
        <stop key={n} offset={n / (colors.length - 1)} stopColor={c} />
      ))}
    </radialGradient>
  );
  const paint = (name) => ({ fill: g(name) });
  return (
    <svg className="bot" viewBox="0 0 200 188" aria-hidden="true">
      <defs>
        {radial("shell", ["#ffffff", pale, light, mid, dark])}
        {radial("glass", ["#425276", "#18223b", "#0a1023", "#171f37"])}
        {linear("chrome", [dark, mid, "#fff", light, mid, dark], "100%", "10%")}
        {linear("rim", [dark, mid, light, pale])}
        {linear("eye", ["white", led, led])}
        {linear("shade", [dark, mid, light, mid, dark], "100%", "60%")}
        {linear("gleam", ["#fff", "#d8e1ff"])}
        <filter id={id + "glow"} x="-100%" y="-100%" width="300%" height="300%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
      </defs>
      <g
        transform={
          i === 2 || i === 6 ? "translate(200) scale(-1 1)" : undefined
        }
      >
        <g transform={i === 1 ? "translate(-6 0)" : undefined}>
          {[0, 1].map((n) => (
            <g
              key={n}
              transform={n ? "translate(205 0) scale(-1 1)" : undefined}
            >
              <rect
                x="68"
                y="146"
                width="28"
                height="30"
                rx="14"
                fill={g("shade")}
                transform="rotate(12 82 160)"
              />
              <ellipse cx="78" cy="166" rx="15" ry="11" {...paint("shell")} />
              <ellipse
                cx="54"
                cy="139"
                rx="11"
                ry="21"
                transform="rotate(25 54 139)"
                {...paint("shell")}
              />
            </g>
          ))}
          <path
            d="M66 117 Q59 128 69 151 Q76 166 106 165 Q140 166 142 134 L137 113Z"
            fill={g("shell")}
          />
          <ellipse
            cx="104"
            cy="122"
            rx="37"
            ry="12"
            fill={dark}
            opacity=".48"
          />
          <rect x="94" y="133" width="30" height="18" rx="8" fill={g("rim")} />
          <rect
            x="96"
            y="134"
            width="26"
            height="15"
            rx="7"
            fill={g("glass")}
          />
          <path
            d="M104 142h10"
            stroke={led}
            strokeWidth="3"
            strokeLinecap="round"
          />
        </g>
        <g
          transform={
            i === 0
              ? "rotate(-6 100 85)"
              : i === 2
                ? "rotate(-5 100 85)"
                : "rotate(2 100 85)"
          }
        >
          {i === 1 || i === 3 || i === 6 ? (
            [0, 1].map((n) => (
              <g
                key={n}
                transform={n ? "translate(200 0) scale(-1 1)" : undefined}
              >
                <path d="M39 63 Q31 6 44 8 Q72 19 84 42Z" fill={g("shell")} />
                <path d="M46 44 Q40 14 48 20 L72 39Z" fill={g("shade")} />
              </g>
            ))
          ) : (
            <g>
              <path
                d={i === 0 ? "M75 39 L59 12" : "M99 38 L99 14"}
                stroke={dark}
                strokeWidth="6"
                strokeLinecap="round"
              />
              <circle cx={i === 0 ? 59 : 99} cy="13" r="10" fill={g("shell")} />
            </g>
          )}
          <rect
            x="149"
            y="57"
            width="35"
            height="49"
            rx="17"
            fill={g("chrome")}
          />
          <rect
            x="28"
            y="29"
            width="145"
            height="99"
            rx={i === 2 ? 47 : 40}
            fill={g("shell")}
          />
          <path
            d="M48 49 Q59 29 106 34"
            stroke="white"
            strokeWidth="4"
            opacity=".52"
            fill="none"
            strokeLinecap="round"
          />
          <rect
            x="16"
            y="54"
            width="35"
            height="51"
            rx="16"
            fill={g("chrome")}
          />
          <rect
            x="15"
            y="58"
            width="24"
            height="43"
            rx="12"
            fill={g("shell")}
          />
          <rect x="20" y="67" width="8" height="25" rx="4" fill={g("rim")} />
          <g transform={i === 1 || i === 3 ? "translate(-10 0)" : undefined}>
            <rect
              x="50"
              y="44"
              width="119"
              height="74"
              rx="33"
              fill={g("rim")}
            />
            <rect
              x="53"
              y="47"
              width="113"
              height="67"
              rx="30"
              fill="#071428"
            />
            <rect
              x="55"
              y="49"
              width="109"
              height="63"
              rx="29"
              fill={g("glass")}
            />
            <path
              d="M62 72 Q65 51 89 52 H133 Q158 53 160 73 Q130 53 62 72"
              fill={g("gleam")}
              opacity=".14"
            />
            {[88, 133].map((x) => (
              <g key={x}>
                <rect
                  x={x - 7}
                  y="69"
                  width="14"
                  height="24"
                  rx="7"
                  fill={led}
                  filter={g("glow")}
                  opacity=".65"
                />
                <rect
                  x={x - 6}
                  y="68"
                  width="12"
                  height="23"
                  rx="6"
                  fill={g("eye")}
                />
              </g>
            ))}
            {i !== 3 && (
              <path
                d="M104 89 Q110 96 116 89"
                stroke={led}
                fill="none"
                strokeWidth="3.6"
                strokeLinecap="round"
              />
            )}
            {i === 3 && (
              <path
                d="M75 65l22 9m46-9-22 9"
                stroke="#ff3960"
                strokeWidth="6"
                strokeLinecap="round"
              />
            )}
          </g>
        </g>
      </g>
    </svg>
  );
}
