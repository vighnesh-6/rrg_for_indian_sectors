"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, X } from "lucide-react";
import { formatSourceLabel, QUADRANT_META } from "../lib/rrgHelpers";

export default function SectorDrawer({
  sector,
  constituents,
  sourceKey,
  onClose,
}) {
  const [sortCol, setSortCol] = useState("pChange");
  const [sortAsc, setSortAsc] = useState(false);

  useEffect(() => {
    if (!sector) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [sector, onClose]);

  const sortedStocks = useMemo(() => {
    const list = [...(constituents || [])];
    list.sort((a, b) => {
      let cmp = 0;
      if (sortCol === "symbol") {
        cmp = a.symbol.localeCompare(b.symbol);
      } else if (sortCol === "lastPrice") {
        cmp = a.lastPrice - b.lastPrice;
      } else {
        cmp = a.pChange - b.pChange;
      }
      return sortAsc ? cmp : -cmp;
    });
    return list;
  }, [constituents, sortAsc, sortCol]);

  if (!sector) return null;

  const qName = sector.activeQuadrant || sector.quadrant;
  const qColor = QUADRANT_META[qName]?.color || "#64748B";
  const hasFfmc = sortedStocks.some((item) => item.ffmc > 0);
  const isPos = sector.day_chg_pct >= 0;

  const toggleSort = (col) => {
    if (sortCol === col) {
      setSortAsc((prev) => !prev);
    } else {
      setSortCol(col);
      setSortAsc(col === "symbol");
    }
  };

  return (
    <div
      className="drawer-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={`${sector.name} constituent details`}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside className="drawer-panel">
        <div className="drawer-header">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span className="color-dot" style={{ backgroundColor: sector.color, width: 10, height: 10 }} />
              <h2 style={{ fontSize: 16, fontWeight: 600 }}>{sector.name}</h2>
            </div>
            <div className="drawer-badges">
              <span className="meta-badge">{sector.macro_theme}</span>
              <span className="meta-badge" style={{ color: qColor, borderColor: qColor }}>
                {qName}
              </span>
              <span className="meta-badge">{formatSourceLabel(sourceKey)}</span>
            </div>
          </div>

          <button type="button" className="btn btn-icon" onClick={onClose} aria-label="Close drawer">
            <X size={16} />
          </button>
        </div>

        <div className="kpi-grid">
          <div className="kpi-cell">
            <div className="kpi-label">RS-Ratio</div>
            <div className="kpi-value tabular-nums">{sector.activeX.toFixed(2)}</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">RS-Momentum</div>
            <div className="kpi-value tabular-nums">{sector.activeY.toFixed(2)}</div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Heading & Velocity</div>
            <div className="kpi-value tabular-nums">
              {sector.activeHeading.toFixed(1)}° · {sector.activeVelocity.toFixed(3)}
            </div>
          </div>
          <div className="kpi-cell">
            <div className="kpi-label">Day Change %</div>
            <div className={`kpi-value tabular-nums ${isPos ? "chg-pos" : "chg-neg"}`}>
              {isPos ? "+" : ""}
              {sector.day_chg_pct.toFixed(2)}%
            </div>
          </div>
        </div>

        <div className="drawer-body">
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 10,
            }}
          >
            <h3 style={{ fontSize: 13, fontWeight: 600 }}>Top Constituent Stocks</h3>
            <span className="tabular-nums" style={{ fontSize: 11, color: "var(--text-muted)" }}>
              {sortedStocks.length} stocks
            </span>
          </div>

          {sortedStocks.length === 0 ? (
            <div style={{ padding: 20, fontSize: 12, color: "var(--text-muted)", textAlign: "center" }}>
              No constituent rows available for this sector.
            </div>
          ) : (
            <table className="q-table">
              <thead>
                <tr>
                  <th>
                    <button type="button" className="sort-btn" onClick={() => toggleSort("symbol")}>
                      Symbol <ArrowUpDown size={10} />
                    </button>
                  </th>
                  <th className="num">
                    <button type="button" className="sort-btn" onClick={() => toggleSort("lastPrice")}>
                      LTP <ArrowUpDown size={10} />
                    </button>
                  </th>
                  <th className="num">
                    <button type="button" className="sort-btn" onClick={() => toggleSort("pChange")}>
                      Day % <ArrowUpDown size={10} />
                    </button>
                  </th>
                  {hasFfmc && <th className="num">FFMC</th>}
                </tr>
              </thead>
              <tbody>
                {sortedStocks.map((stock) => {
                  const pos = stock.pChange >= 0;
                  return (
                    <tr key={stock.symbol}>
                      <td style={{ fontWeight: 600 }}>{stock.symbol}</td>
                      <td className="num tabular-nums">
                        ₹{Number(stock.lastPrice).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="num tabular-nums">
                        <span className={pos ? "pill-pos" : "pill-neg"}>
                          {pos ? "+" : ""}
                          {stock.pChange.toFixed(2)}%
                        </span>
                      </td>
                      {hasFfmc && (
                        <td className="num tabular-nums" style={{ color: "var(--text-secondary)" }}>
                          {stock.ffmc > 0 ? Number(stock.ffmc).toLocaleString("en-IN") : "—"}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </aside>
    </div>
  );
}
