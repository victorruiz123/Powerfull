const whole = new Intl.NumberFormat("sv-SE", { maximumFractionDigits: 0 });
const one = new Intl.NumberFormat("sv-SE", { maximumFractionDigits: 1 });
const MONTHS = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"];

// Values that round to zero are printed as 0, never "-0".
const unsigned = (text: string) => (/^[-−]0$/.test(text) ? "0" : text);
export const num = (v: number | null | undefined) =>
  v == null ? "–" : unsigned(Math.abs(v) < 10 ? one.format(v) : whole.format(v));
export const kw = (v: number | null | undefined) => (v == null ? "–" : `${num(v)} kW`);

const two = new Intl.NumberFormat("sv-SE", { maximumFractionDigits: 2 });
/** Measured values, where the user compares digits with their own files. */
export const exact = (v: number | null | undefined) => (v == null ? "–" : unsigned(two.format(v)));

/** Money is an estimate: three significant figures, so it does not look exact. */
export const kr = (v: number | null | undefined) => {
  if (v == null) return "–";
  const step = 10 ** Math.max(0, Math.floor(Math.log10(Math.abs(v) || 1)) - 2);
  return `${unsigned(whole.format(Math.round(v / step) * step))} kr`;
};
export const energy = (kwh: number) => (kwh >= 100_000 ? `${whole.format(kwh / 1000)} MWh` : `${whole.format(kwh)} kWh`);

/** Local time as written by the server, without converting to the viewer's time zone. */
export const day = (iso: string) => {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return `${d} ${MONTHS[m - 1]} ${y}`;
};
export const dayTime = (iso: string) => `${day(iso)} kl. ${iso.slice(11, 16)}`;
export const month = (key: string) => `${MONTHS[Number(key.slice(5, 7)) - 1]} ${key.slice(2, 4)}`;
export const clock = (h: number) => `${String(h % 24).padStart(2, "0")}:00`;
export const shortName = (column: string) => column.replace(/\s*[([](kW|kWh|MWh|Wh)[)\]]\s*$/i, "");
