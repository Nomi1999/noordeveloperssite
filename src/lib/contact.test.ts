import { describe, expect, it } from "vitest";
import { site } from "../config/site.ts";
import { formatAddressLines, mapsUrl, telUrl, whatsappDisplay, whatsappUrl } from "./contact.ts";

describe("site contact details", () => {
  it("uses the confirmed phone and WhatsApp number", () => {
    expect(telUrl()).toBe("tel:+923228666650");

    const url = new URL(whatsappUrl("Hello & welcome"));
    expect(url.origin).toBe("https://wa.me");
    expect(url.pathname).toBe("/923228666650");
    expect(url.searchParams.get("text")).toBe("Hello & welcome");
    expect(whatsappDisplay()).toBe("+92 322 8666650");
  });

  it("shows the full office address", () => {
    expect(formatAddressLines()).toEqual([
      "20-F, Wapda City Commercial",
      "Faisalabad, Punjab 38000",
      "Pakistan",
    ]);
  });

  it("links to the Google Maps place with its pin coordinates", () => {
    expect(site.geo).toEqual({ lat: 31.5028287, lng: 73.2150028 });
    expect(site.mapUrl).toContain("https://www.google.com/maps/place/Noor+Mall/");
    expect(mapsUrl()).toBe(site.mapUrl);
  });
});

describe("mapsUrl fallbacks", () => {
  it("searches by coordinates when no place link is set", () => {
    const url = new URL(mapsUrl({ lat: 31.5, lng: 73.2 }, site.address, ""));
    expect(url.origin + url.pathname).toBe("https://www.google.com/maps/search/");
    expect(url.searchParams.get("api")).toBe("1");
    expect(url.searchParams.get("query")).toBe("31.5,73.2");
  });

  it("searches by the full address when there are no coordinates or place link", () => {
    const address = {
      street: "12 Test Street",
      city: "Lahore",
      region: "Punjab",
      postalCode: "54000",
      country: "PK",
    };
    const url = new URL(mapsUrl(null, address, ""));
    expect(url.searchParams.get("query")).toBe("12 Test Street, Lahore, Punjab 54000, Pakistan");
  });
});
