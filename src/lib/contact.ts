import { site, type OpeningHours, type SiteConfig } from "../config/site.ts";

/** `tel:` link for the company phone number (E.164). */
export function telUrl(phone: string = site.phone): string {
  return `tel:${phone}`;
}

/**
 * `wa.me` chat link with a prefilled message. The message is percent-encoded
 * as UTF-8, so spaces, punctuation and non-Latin scripts arrive as written.
 */
export function whatsappUrl(
  message: string = site.defaultWhatsAppMessage,
  number: string = site.whatsapp,
): string {
  return `https://wa.me/${number}?text=${encodeURIComponent(message)}`;
}

const WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function formatTime(hhmm: string): string {
  const [h, m] = hhmm.split(":").map(Number);
  const suffix = h < 12 ? "am" : "pm";
  const hour12 = h % 12 === 0 ? 12 : h % 12;
  // No-break space: "pm" never wraps onto a line of its own
  return `${hour12}:${String(m).padStart(2, "0")} ${suffix}`;
}

/** "Monday to Saturday, 10:00 am – 6:00 pm" for each opening-hours entry. */
export function formatHours(hours: OpeningHours[] = site.hours): string[] {
  return hours.map(({ days, opens, closes }) => {
    const sorted = [...days].sort((a, b) => WEEK.indexOf(a) - WEEK.indexOf(b));
    const consecutive = sorted.every((day, i) => i === 0 || WEEK.indexOf(day) === WEEK.indexOf(sorted[i - 1]) + 1);
    const dayText =
      sorted.length > 2 && consecutive ? `${sorted[0]} to ${sorted[sorted.length - 1]}` : sorted.join(", ");
    return `${dayText}, ${formatTime(opens)} – ${formatTime(closes)}`;
  });
}

/** The WhatsApp number as shown: the phone format when both are the same line */
export function whatsappDisplay(): string {
  return site.phone.replace(/\D/g, "") === site.whatsapp ? site.phoneDisplay : `+${site.whatsapp}`;
}

const COUNTRY_NAMES: Record<string, string> = { PK: "Pakistan" };

/** Mailing-address lines as shown on the page, from street to country. */
export function formatAddressLines(address: SiteConfig["address"] = site.address): string[] {
  const locality = [address.city, address.region].filter(Boolean).join(", ");
  const cityLine = [locality, address.postalCode].filter(Boolean).join(" ");
  const country = COUNTRY_NAMES[address.country] ?? address.country;
  return [address.street, cityLine, country].filter(Boolean);
}

/**
 * "Open in Google Maps" link for the office: the configured place link when
 * set, otherwise a Maps search built from the coordinates or, with none, the
 * address. A plain link, so the page makes no map requests.
 */
export function mapsUrl(
  geo: { lat: number; lng: number } | null = site.geo,
  address: SiteConfig["address"] = site.address,
  mapLink: string = site.mapUrl,
): string {
  if (mapLink) return mapLink;
  const query =
    geo && Number.isFinite(geo.lat) && Number.isFinite(geo.lng)
      ? `${geo.lat},${geo.lng}`
      : formatAddressLines(address).join(", ");
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}
