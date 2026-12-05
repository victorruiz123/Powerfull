const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const one = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });
const two = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const LONG_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

// Values that round to zero are printed as 0, never "-0".
const unsigned = (text: string) => (/^-0$/.test(text) ? "0" : text);

export const num = (v: number | null | undefined) =>
  v == null ? "–" : unsigned(Math.abs(v) < 10 ? one.format(v) : whole.format(v));
//   keeps a figure and its unit on the same line
export const kw = (v: number | null | undefined) => (v == null ? "–" : `${num(v)} kW`);
/** Measured values, where the user compares digits with their own files. */
export const exact = (v: number | null | undefined) => (v == null ? "–" : unsigned(two.format(v)));

/** Money is an estimate: three significant figures, so it does not look exact. */
export const sek = (v: number | null | undefined) => {
  if (v == null) return "–";
  const step = 10 ** Math.max(0, Math.floor(Math.log10(Math.abs(v) || 1)) - 2);
  const text = unsigned(whole.format(Math.round(v / step) * step));
  return text.startsWith("-") ? `−SEK ${text.slice(1)}` : `SEK ${text}`;
};
export const energy = (kwh: number) => (kwh >= 100_000 ? `${whole.format(kwh / 1000)} MWh` : `${whole.format(kwh)} kWh`);

/** Local time as written by the server, without converting to the viewer's time zone. */
const parts = (iso: string) => iso.slice(0, 10).split("-").map(Number);
export const day = (iso: string) => {
  const [y, m, d] = parts(iso);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
/** "Tuesday 13 January 2026" */
export const longDay = (iso: string) => {
  const [y, m, d] = parts(iso);
  return `${WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]} ${d} ${LONG_MONTHS[m - 1]} ${y}`;
};
export const dayTime = (iso: string) => `${day(iso)} at ${iso.slice(11, 16)}`;
export const month = (key: string) => `${MONTHS[Number(key.slice(5, 7)) - 1]} ’${key.slice(2, 4)}`;
export const longMonth = (key: string) => `${LONG_MONTHS[Number(key.slice(5, 7)) - 1]} ${key.slice(0, 4)}`;
export const clock = (h: number) => `${String(h % 24).padStart(2, "0")}:00`;
export const shortName = (column: string) => column.replace(/\s*[([](kW|kWh|MWh|Wh)[)\]]\s*$/i, "");

/** A typed number: "80.5", "80,5" and "1,200" (thousands) are all understood. NaN if it is not a number. */
export function parseNumber(text: string): number {
  let t = text.replace(/\s/g, "");
  t = /^[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(t) ? t.replace(/,/g, "") : t.replace(",", ".");
  return /^\d+(\.\d+)?$/.test(t) ? Number(t) : NaN;
}
