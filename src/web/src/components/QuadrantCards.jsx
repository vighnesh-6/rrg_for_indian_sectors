"use client";

import { useMemo, useState } from "react";
import { ArrowRight, ArrowUpDown } from "lucide-react";
import { QUADRANT_META } from "../lib/rrgHelpers";

const QUADRANT_ORDER = ["Leading", "Improving", "Weakening", "Lagging"];

export default function QuadrantCards({
  sectors,
  onHoverSector,
  onSelectSector,
}) {
  const [sortBy, setSortBy] = useState("rs_ratio");

  const grouped = useMemo(() => {
    const map = {
      Leading: [],
      Improving: [],
      Weakening: [],
      Lagging: [],
    };
    for (const s of sectors) {
      const q = s.activeQuadrant || s.quadrant || "Lagging";
      if (map[q]) map[q].push(s);
    }
    for (const q of QUADRANT_ORDER) {
      map[q].sort((a, b) => {
        if (sortBy === "velocity") return b.activeVelocity - a.activeVelocity;
        if (sortBy === "day_chg_pct") return b.day_chg_pct - a.day_chg_pct;
        return b.activeX - a.activeX;
      });
    }
    return map;
  }, [sectors, sortBy]);

  return (
    <section id="quadrant-breakdown" aria-label="Quadrant breakdown">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 10,
        }}
      >
        <h2 style={{ fontSize: 14, fontWeight: 600 }}>Quadrant Breakdown</h2>
        <div className="control-group">
          <span className="control-label">Sort</span>
          <div className="segmented">
            {[
              { key: "rs_ratio", label: "RS-Ratio" },
              { key: "velocity", label: "Velocity" },
              { key: "day_chg_pct", label: "Day %" },
            ].map((opt) => (
              <button
                key={opt.key}
                type="button"
                className={`seg-btn ${sortBy === opt.key ? "active" : ""}`}
                onClick={() => setSortBy(opt.key)}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="quadrants-grid">
        {QUADRANT_ORDER.map((quadrant) => {
          const items = grouped[quadrant];
          const qColor = QUADRANT_META[quadrant].color;
          return (
            <div key={quadrant} className="panel q-card">
              <div className="q-card-bar" style={{ backgroundColor: qColor }} />
              <div className="q-card-header">
                <div className="q-card-title">
                  <span>{quadrant}</span>
                </div>
                <span className="count-badge tabular-nums">{items.length}</span>
              </div>

              <div className="q-table-wrap">
                {items.length === 0 ? (
                  <div style={{ padding: 20, fontSize: 12, color: "var(--text-muted)", textAlign: "center" }}>
                    No sectors in {quadrant}
                  </div>
                ) : (
                  <table className="q-table">
                    <thead>
                      <tr>
                        <th>Sector</th>
                        <th className="num">RS-R / M</th>
                        <th className="num">
                          <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                            Heading <ArrowUpDown size={10} />
                          </span>
                        </th>
                        <th className="num">Day %</th>
                      </tr>
                    </thead>
                    <tbody>
                      {items.map((s) => {
                        const isPos = s.day_chg_pct >= 0;
                        return (
                          <tr
                            key={s.id}
                            className="q-row"
                            onMouseEnter={() => onHoverSector(s.id)}
                            onMouseLeave={() => onHoverSector(null)}
                            onClick={() => onSelectSector(s.id)}
                          >
                            <td>
                              <div className="sector-cell">
                                <span
                                  className="color-dot"
                                  style={{ backgroundColor: s.color }}
                                />
                                <span>{s.name.replace(/^NIFTY\s+/i, "")}</span>
                              </div>
                            </td>
                            <td className="num tabular-nums">
                              {s.activeX.toFixed(1)} / {s.activeY.toFixed(1)}
                            </td>
                            <td className="num tabular-nums">
                              <span
                                style={{
                                  display: "inline-flex",
                                  alignItems: "center",
                                  gap: 4,
                                  color: "var(--text-secondary)",
                                }}
                              >
                                <ArrowRight
                                  size={12}
                                  style={{
                                    transform: `rotate(${-s.activeHeading}deg)`,
                                    color: qColor,
                                  }}
                                />
                                <span>{Math.round(s.activeHeading)}°</span>
                                <span style={{ color: "var(--text-muted)" }}>
                                  ({s.activeVelocity.toFixed(2)})
                                </span>
                              </span>
                            </td>
                            <td className={`num tabular-nums ${isPos ? "chg-pos" : "chg-neg"}`}>
                              {isPos ? "+" : ""}
                              {s.day_chg_pct.toFixed(2)}%
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
