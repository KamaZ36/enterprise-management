export interface WorkingHourInterval {
  days: number[];
  opens: string;
  closes: string;
}

export interface PublicLocationUnit {
  id: string;
  type: string;
  code: string;
  name: string;
  phone_number: string | null;
  working_hours: WorkingHourInterval[];
  status: "open" | "coming_soon";
  opening_date: string | null;
}

export interface PublicLocation {
  key: string;
  name: string;
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  units: PublicLocationUnit[];
}

const DAY_LABELS = ["", "пн", "вт", "ср", "чт", "пт", "сб", "вс"];

const UNIT_TYPE_LABELS: Record<string, string> = {
  shop: "Магазин",
  cafe: "Кафе",
};

export function unitTypeLabel(type: string): string {
  return UNIT_TYPE_LABELS[type] ?? type;
}

export function formatDays(days: number[]): string {
  const sorted = [...new Set(days)]
    .filter((day) => day >= 1 && day <= 7)
    .sort((a, b) => a - b);

  if (!sorted.length) {
    return "";
  }
  if (sorted.length === 7) {
    return "ежедневно";
  }

  const parts: string[] = [];
  let start = sorted[0]!;
  let previous = start;

  for (let index = 1; index < sorted.length; index += 1) {
    const day = sorted[index]!;
    if (day === previous + 1) {
      previous = day;
      continue;
    }

    parts.push(
      start === previous
        ? DAY_LABELS[start]!
        : `${DAY_LABELS[start]}–${DAY_LABELS[previous]}`,
    );
    start = day;
    previous = day;
  }

  parts.push(
    start === previous
      ? DAY_LABELS[start]!
      : `${DAY_LABELS[start]}–${DAY_LABELS[previous]}`,
  );

  return parts.join(", ");
}

export function formatWorkingHours(hours: WorkingHourInterval[]): string {
  if (!hours.length) {
    return "Часы работы уточняются";
  }

  return hours
    .map((interval) => {
      const days = formatDays(interval.days);
      return `${days} ${interval.opens}–${interval.closes}`;
    })
    .join("; ");
}

export function formatOpeningDate(value: string | null): string {
  if (!value) {
    return "";
  }

  const date = new Date(`${value}T00:00:00`);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("ru-RU", {
        day: "numeric",
        month: "long",
        year: "numeric",
      });
}

export function locationHasOpenUnit(location: PublicLocation): boolean {
  return location.units.some((unit) => unit.status === "open");
}

export function locationAllComingSoon(location: PublicLocation): boolean {
  return (
    location.units.length > 0 &&
    location.units.every((unit) => unit.status === "coming_soon")
  );
}

export function locationMapUrl(location: PublicLocation): string {
  if (location.latitude != null && location.longitude != null) {
    return `https://yandex.ru/maps/?rtext=~${location.latitude}%2C${location.longitude}&rtt=auto`;
  }

  if (location.address) {
    return `https://yandex.ru/maps/?text=${encodeURIComponent(location.address)}`;
  }

  return "";
}
