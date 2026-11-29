const plain = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });

/** A value with its unit: currency codes (e.g. USD) as money, anything else as "35 minutes". */
export function formatValue(value: number, unit: string): string {
  if (/^[A-Z]{3}$/.test(unit)) {
    try {
      return new Intl.NumberFormat(undefined, { style: "currency", currency: unit }).format(value);
    } catch {
      // Not a known currency; fall through.
    }
  }
  return `${plain.format(value)} ${unit}`;
}

export const plural = (count: number, word: string, many = `${word}s`) => `${count} ${count === 1 ? word : many}`;

/** Empty text becomes null (cleared on update). */
export const orNull = (text: string) => (text.trim() === "" ? null : text.trim());

/** Drop empty values so a create request leaves them to the server's defaults. */
export function compact<T extends Record<string, unknown>>(body: T): T {
  return Object.fromEntries(
    Object.entries(body).filter(([, v]) => v !== null && v !== undefined && v !== "" && !(Array.isArray(v) && !v.length)),
  ) as T;
}
