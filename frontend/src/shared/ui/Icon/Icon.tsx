const paths = {
  income: "M5 5l14 14 M6 19h13V6",
  expense: "M5 19L19 5 M6 5h13v13",
  balance: "M4 5h14V3L4 5q-1 0-1 2v12q0 1 1 1h17V7H4 M21 11h-5a2.5 2.5 0 0 0 0 5h5",
  dashboard: "M3 3h7v8H3z M14 3h7v5h-7z M3 15h7v6H3z M14 12h7v9h-7z",
  datasets: "M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0 M4 6v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0",
  transactions: "M3 7h17l-4-4 M21 17H4l4 4 M20 7l-4 4 M4 17l4-4",
  analytics: "M4 3v17h17 M8 15v-4 M13 15V5 M18 15V8",
  experiments: "M9 3h6 M10 3v6L4 19q-1 2 2 2h12q3 0 2-2L14 9V3 M8 13h8",
  reports: "M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6 M9 17h4",
  team: "M2 20v-1a6 5 0 0 1 12 0v1 M8 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8 M16 4a3.5 3.5 0 0 1 0 7 M17 14q5 1 5 6",
  settings: "M4 7h8 M18 7h2 M4 17h2 M12 17h8 M12 7a3 3 0 1 0 6 0a3 3 0 1 0-6 0 M6 17a3 3 0 1 0 6 0a3 3 0 1 0-6 0",
  profile: "M12 12a4.5 4.5 0 1 0 0-9a4.5 4.5 0 1 0 0 9 M4 21a8 6 0 0 1 16 0",
  logout: "M10 4H4v16h6 M9 12h12 M16 7l5 5-5 5",
  organization: "M3 21h18 M5 21V4h9v17 M14 10h5v11 M8 8h3 M8 12h3 M8 16h3",
  search: "M10.5 18a7.5 7.5 0 1 0 0-15a7.5 7.5 0 1 0 0 15 M16 16l5 5",
  sun: "M12 17a5 5 0 1 0 0-10a5 5 0 1 0 0 10 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5L19 19 M5 19l1.5-1.5 M17.5 6.5L19 5",
  moon: "M20.5 14a9 9 0 1 1-10.5-10a7.5 7.5 0 0 0 10.5 10Z",
  plus: "M5 12h14 M12 5v14",
  close: "M6 6l12 12 M6 18L18 6",
  menu: "M3 6h18 M3 12h18 M3 18h18",
  down: "M6 9l6 6 6-6",
  next: "M9 6l6 6-6 6",
  back: "M15 6l-6 6 6 6",
  upload: "M4 15v5h16v-5 M12 15V3 M7 8l5-5 5 5",
  download: "M4 16v4h16v-4 M12 3v12 M7 10l5 5 5-5",
  refresh: "M20 5v6h-6 M20 11a8 8 0 1 0-2 7",
  check: "M4 12l5 5L20 6",
  info: "M12 21a9 9 0 1 0 0-18a9 9 0 1 0 0 18 M12 11v5 M12 8v.1",
  clock: "M12 21a9 9 0 1 0 0-18a9 9 0 1 0 0 18 M12 7v5l3 2",
  rows: "M4 4h16v16H4z M4 9h16 M4 14h16 M10 9v11",
  file: "M5 3h9l5 5v13H5z M14 3v6h5 M9 13h6v4H9z",
} as const;

export type IconName = keyof typeof paths;

export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
