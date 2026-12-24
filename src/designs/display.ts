/**
 * How a design's computed facts are shown on the site. Every value comes from
 * facts.ts, so changing a design's data changes the page after a rebuild.
 */
import type { DesignEntry } from "./index.ts";
import { plotDimensions, sqft } from "./units.ts";

export interface Fact {
  label: string;
  value: string;
  /** Secondary line, e.g. the plot dimensions */
  detail?: string;
}

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** "house" → "House", "mixed-use" → "Mixed use" */
export function kindLabel(kind: string): string {
  const text = kind.replace(/-/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Stated covered areas, where the figure shown differs from the drawings */
const COVERED_AREA: Record<string, number> = { "1-kanal": 6700 };

/** A design's key facts, as on the home page */
export function keyFacts({ design, facts }: DesignEntry): Fact[] {
  const list: Fact[] = [
    { label: "Plot", value: facts.plot.size, detail: plotDimensions(facts.plot) },
    { label: "Covered area", value: sqft(COVERED_AREA[design.slug] ?? facts.coveredArea) },
    { label: "Storeys", value: String(facts.storeys) },
  ];
  if (facts.bedrooms > 0) {
    list.push({ label: "Bedrooms", value: String(facts.bedrooms) }, { label: "Bathrooms", value: String(facts.bathrooms) });
  }
  if (facts.shops > 0) list.push({ label: "Shops", value: String(facts.shops) });
  if (facts.officeArea > 0) list.push({ label: "Office area", value: sqft(facts.officeArea) });
  return list;
}

/** Designs whose page says which bathrooms are which, instead of giving one total */
const BATHROOM_SPLIT = new Set(["1-kanal"]);

/** The key facts panel on a design's own page */
export function pageFacts(entry: DesignEntry): Fact[] {
  const list = keyFacts(entry);
  if (!BATHROOM_SPLIT.has(entry.design.slug)) return list;
  const { roomCounts } = entry.facts;
  const powder = roomCounts["powder-room"] ?? 0;
  const servant = roomCounts.washroom ?? 0;
  return list.map((fact) => {
    if (fact.label === "Bedrooms") return { ...fact, detail: "with attached bathrooms" };
    if (fact.label !== "Bathrooms") return fact;
    return {
      label: powder === 1 ? "Powder washroom" : "Powder washrooms",
      value: String(powder),
      ...(servant > 0 ? { detail: `(plus ${count(servant, "servant washroom")})` } : {}),
    };
  });
}

/** Two or three short facts for a design card, e.g. "5 bedrooms" */
export function cardFacts({ facts }: DesignEntry): string[] {
  if (facts.bedrooms > 0) {
    return [count(facts.bedrooms, "bedroom"), count(facts.bathrooms, "bathroom"), count(facts.storeys, "storey")];
  }
  const list = [count(facts.storeys, "storey")];
  if (facts.shops > 0) list.push(count(facts.shops, "shop"));
  if (facts.officeArea > 0) list.push(`${sqft(facts.officeArea)} of offices`);
  return list;
}
