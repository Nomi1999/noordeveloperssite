import { describe, expect, it } from "vitest";
import { cardFacts, keyFacts, pageFacts } from "./display.ts";
import { designs, getDesign } from "./index.ts";

describe("design facts on the site", () => {
  const kanal = getDesign("1-kanal");

  it("says which bathrooms are which on the 1 Kanal page", () => {
    const facts = pageFacts(kanal);
    expect(facts.map((f) => f.label)).toEqual(["Plot", "Covered area", "Storeys", "Bedrooms", "Powder washroom"]);
    expect(facts.slice(-2)).toEqual([
      { label: "Bedrooms", value: "5", detail: "with attached bathrooms" },
      { label: "Powder washroom", value: "1", detail: "(plus 1 servant washroom)" },
    ]);
  });

  it("states the 1 Kanal's covered area as 6,700 sq ft", () => {
    expect(pageFacts(kanal)).toContainEqual({ label: "Covered area", value: "6,700 sq ft" });
    expect(keyFacts(kanal)).toContainEqual({ label: "Covered area", value: "6,700 sq ft" });
  });

  it("counts six bathrooms elsewhere, without the servant washroom", () => {
    expect(keyFacts(kanal)).toContainEqual({ label: "Bathrooms", value: "6" });
    expect(cardFacts(kanal)).toEqual(["5 bedrooms", "6 bathrooms", "2 storeys"]);
  });

  it("keeps one bathroom total on the other design pages", () => {
    const others = designs.filter(({ design }) => design.slug !== "1-kanal");
    for (const entry of others) expect(pageFacts(entry), entry.design.slug).toEqual(keyFacts(entry));
    expect(keyFacts(getDesign("2-kanal"))).toContainEqual({ label: "Bathrooms", value: "9" });
  });
});
