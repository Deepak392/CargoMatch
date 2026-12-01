import {describe, expect, it} from "vitest";
import {ageDays, claimsByProvider, codeLabel, factorLabel, freshness, parseCompareIds, pct, reasonLabel, toggleSelection} from "../lib/format";

const NOW = new Date("2026-12-01T00:00:00Z");

describe("labels", () => {
  it("codeLabel", () => { expect(codeLabel("SHOCK_PROTECTION")).toBe("Shock protection"); expect(codeLabel(null)).toBe("—"); });
  it("reasonLabel with argument", () => expect(reasonLabel("CAPABILITY_UNDOCUMENTED:SHOCK_PROTECTION")).toBe("No evidence of shock protection"));
  it("reasonLabel plain", () => expect(reasonLabel("AREA_NOT_SERVED")).toBe("Does not serve the pickup or delivery area"));
  it("reasonLabel unknown code falls back", () => expect(reasonLabel("SOMETHING_NEW")).toBe("Something new"));
  it("factorLabel", () => expect(factorLabel("graph_corroboration")).toBe("Document corroboration"));
  it("pct", () => { expect(pct(0.705)).toBe("71%"); expect(pct(null)).toBe("n/a"); });
});

describe("freshness (180-day rule)", () => {
  it("fresh", () => expect(freshness("2026-11-28T05:30:00+05:30", NOW)).toEqual({label: "3 days ago", stale: false}));
  it("boundary 180 is fresh, 181 stale", () => {
    expect(freshness("2026-06-04T00:00:00Z", NOW).stale).toBe(false);
    expect(freshness("2026-06-03T00:00:00Z", NOW).stale).toBe(true);
  });
  it("missing date is treated as stale", () => expect(freshness(null, NOW)).toEqual({label: "date unknown", stale: true}));
  it("invalid date", () => expect(ageDays("nope", NOW)).toBeNull());
  it("future dates clamp to 0", () => expect(ageDays("2027-01-01", NOW)).toBe(0));
});

describe("compare selection", () => {
  it("accepts 2–3 unique valid ids", () => {
    expect(parseCompareIds("PRV-S-0051,PRV-S-0079")).toEqual(["PRV-S-0051", "PRV-S-0079"]);
    expect(parseCompareIds("PRV-S-0051,PRV-S-0051")).toEqual([]);
    expect(parseCompareIds("PRV-S-0001,PRV-S-0002,PRV-S-0003,PRV-S-0004")).toEqual([]);
    expect(parseCompareIds("PRV-S-0001,<script>")).toEqual([]);
    expect(parseCompareIds(null)).toEqual([]);
  });
  it("toggle caps at 3", () => {
    const three = ["a", "b", "c"];
    expect(toggleSelection(three, "d")).toBe(three);
    expect(toggleSelection(three, "b")).toEqual(["a", "c"]);
    expect(toggleSelection([], "a")).toEqual(["a"]);
  });
});

it("claimsByProvider keeps order", () => {
  const g = claimsByProvider([{provider_id: "A", n: 1}, {provider_id: "B", n: 2}, {provider_id: "A", n: 3}]);
  expect(g.A.map(c => c.n)).toEqual([1, 3]); expect(g.B.map(c => c.n)).toEqual([2]);
});
