const paths = {
  home: "M3 21V10L12 3l9 7v11h-6v-8H9v8z",
  heart: "M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78L12 21.23l8.84-8.84a5.5 5.5 0 0 0 0-7.78Z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  pin: "M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z",
  ai: "M5 18H3V5h18v13H11l-6 4zM7 10h10M7 13h6",
  diagonal: "M5 19 19 5M6 5h13v13",
  chevron: "m6 9 6 6 6-6",
  sliders: "M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Zm7 10a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0Z",
  back: "M20 12H4m6-6-6 6 6 6",
  area: "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5M8 16l8-8m-5 0h5v5",
  rooms: "M3 19V5m0 11h18v3m-18-7h18v4M7 12V8h10a4 4 0 0 1 4 4",
  floor: "m3 7 9-4 9 4-9 4zM3 12l9 4 9-4m-18 5 9 4 9-4",
  person: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 8 0 0 1 16 0",
  send: "M12 21V3m-7 7 7-7 7 7",
  stop: "M6 6h12v12H6z",
  refresh: "M20 5v5h-5m5 0a8.25 8.25 0 1 0-.8 6",
  trash: "M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15m-9 4v7m4-7v7",
  history: "M3 5v5h5m-5 0a9 9 0 1 1 1.2 7M12 7v5l3 2",
  book: "M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
  check: "m4 12 5 5L20 6",
  plus: "M4 12h16M12 4v16",
  close: "M6 6l12 12M18 6 6 18",
};

export function Icon({ name, size = 20, filled = false }: {
  name: keyof typeof paths; size?: number; filled?: boolean;
}) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24"
    stroke="currentColor" fill={filled ? "currentColor" : "none"} strokeWidth={1.7}
    strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}
