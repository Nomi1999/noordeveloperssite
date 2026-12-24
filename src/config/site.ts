/**
 * Company contact details: the single source for every page, CTA and
 * structured-data block. Values marked PLACEHOLDER(client) are stand-ins until
 * the client supplies real details: review builds warn for each one, and launch
 * builds (NOOR_LAUNCH=1) fail. A value not known yet is an empty string, and
 * pages leave it out instead of printing stand-in text.
 */

export type DayOfWeek =
  | "Monday"
  | "Tuesday"
  | "Wednesday"
  | "Thursday"
  | "Friday"
  | "Saturday"
  | "Sunday";

export interface OpeningHours {
  days: DayOfWeek[];
  /** 24-hour "HH:MM" */
  opens: string;
  /** 24-hour "HH:MM" */
  closes: string;
}

export interface SiteConfig {
  name: string;
  tagline: string;
  url: string;
  /** E.164, used for tel: links and structured data */
  phone: string;
  /** As shown on the page */
  phoneDisplay: string;
  /** Digits only, country code first, for wa.me links */
  whatsapp: string;
  email: string;
  address: {
    street: string;
    city: string;
    region: string;
    postalCode: string;
    /** ISO 3166-1 alpha-2 */
    country: string;
  };
  hours: OpeningHours[];
  geo: {
    lat: number;
    lng: number;
  };
  /** Google Maps place link for the office */
  mapUrl: string;
  defaultWhatsAppMessage: string;
  /**
   * What a visitor can expect when they get in touch, shown next to the Call
   * and WhatsApp actions. Only statements the client has confirmed as true:
   * delete one here and it disappears everywhere.
   */
  promises: string[];
}

export const site: SiteConfig = {
  name: "Noor Developers",
  tagline: "Building the Future",
  url: "https://noordevelopers.pk",
  phone: "+923228666650",
  phoneDisplay: "+92 322 8666650",
  whatsapp: "923228666650",
  email: "info@noordevelopers.pk", // PLACEHOLDER(client)
  address: {
    street: "20-F, Wapda City Commercial",
    city: "Faisalabad",
    region: "Punjab",
    postalCode: "38000",
    country: "PK",
  },
  hours: [
    // PLACEHOLDER(client)
    {
      days: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"],
      opens: "10:00",
      closes: "18:00",
    },
  ],
  geo: {
    lat: 31.5028287,
    lng: 73.2150028,
  },
  mapUrl:
    "https://www.google.com/maps/place/Noor+Mall/@31.5028287,73.2124279,17z/data=!3m1!4b1!4m6!3m5!1s0x39226f606759a995:0xda1da3479f9c0d6c!8m2!3d31.5028287!4d73.2150028!16s%2Fg%2F11svq_vyn4?entry=ttu&g_ep=EgoyMDI2MTIxNi4wIKXMDSoASAFQAw%3D%3D",
  defaultWhatsAppMessage: "Hello Noor Developers, I would like to know more about building with you.",
  // Confirmed by the maintainer on 2026-11-01
  promises: [
    "The first conversation is free, with no obligation.",
    "We reply to WhatsApp messages the same working day.",
    "You are welcome to visit our office in Faisalabad.",
  ],
};
