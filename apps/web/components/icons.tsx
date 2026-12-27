const PATHS = {
  wallet: "M14 4H4.500A1.500 1.500 0 0 0 3 5.500V14.500A1.500 1.500 0 0 0 4.500 16H17V7H4.500A1.500 1.500 0 0 1 3 5.500M14 4v3M13.500 11.500h.01",
  cart: "M2.500 3.500h2l1.800 9h8.700l1.700-6.500H5M7.500 16.200h.01M14 16.200h.01",
  inbox: "M3 11 5 4h10l2 7v5H3v-5Zm0 0h4l1 2h4l1-2h4",
  pie: "M10 3a7 7 0 1 0 7 7h-7V3ZM13 3.700A7 7 0 0 1 16.300 7H13V3.700Z",
  shield: "M10 2.500 4 5v4.500c0 3.700 2.500 6.500 6 8 3.500-1.500 6-4.300 6-8V5l-6-2.500Z",
  key: "M10.500 13a3.500 3.500 0 1 1-7 0 3.500 3.500 0 0 1 7 0ZM9.500 10.500l7-7M13.500 6.500l2 2",
  list: "M7.500 5H17M7.500 10H17M7.500 15H17M3.500 5h.01M3.500 10h.01M3.500 15h.01",
  flask: "M7.500 3h5M8.500 3v5L4 15.500A1 1 0 0 0 4.900 17h10.200a1 1 0 0 0 .9-1.500L11.500 8V3M6.300 12h7.400",
  info: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM10 9.500v4M10 6.800h.01",
  alert: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM10 6.500v4M10 13.200h.01",
  check: "m4.500 10.500 3.500 3.500 7.500-8",
  passed: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM7 10.300l2.100 2.100L13.200 8",
  denied: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM7.600 7.600l4.800 4.800M12.400 7.600l-4.800 4.800",
  clock: "M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM10 6v4.300l2.600 1.700",
  close: "m5.500 5.500 9 9M14.500 5.500l-9 9",
  down: "m6 8 4 4 4-4",
  right: "m8 6 4 4-4 4",
  menu: "M3.500 5.500h13M3.500 10h13M3.500 14.500h13",
  model: "M3 4.500h14v9H9.500L6 16.500v-3H3v-9ZM6.500 9h.01M10 9h.01M13.500 9h.01",
  code: "m6.500 6-4 4 4 4M13.500 6l4 4-4 4M11.300 4.500l-2.600 11",
  person: "M13 6.500a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM4 16.500c.6-3 3-4.500 6-4.500s5.400 1.500 6 4.500",
  plus: "M10 4.500v11M4.500 10h11",
  trash: "M4 5.500h12M8 5.500v-2h4v2M5.500 5.500l.7 11h7.600l.7-11M8.500 8.500v5M11.500 8.500v5",
  copy: "M7.500 7.500h9v9h-9zM12.500 7.500v-4h-9v9h4",
  refresh: "M16 8.500A6.300 6.300 0 0 0 4.600 7M4 11.500A6.300 6.300 0 0 0 15.400 13M4.500 3.500V7H8M15.500 16.500V13H12",
  book: "M10 5.500C8.500 4.300 6.500 4 3 4v11.500c3.500 0 5.500.3 7 1.500 1.500-1.200 3.500-1.500 7-1.500V4c-3.500 0-5.500.3-7 1.500ZM10 5.500V17",
  signout: "M8 3.500H4v13h4M8.500 10H17M13.500 6.500 17 10l-3.500 3.500",
} as const;

export type IconName = keyof typeof PATHS;

/** One set of drawn icons. Hidden from screen readers unless it has a label. */
export function Icon({ name, className = "size-5", label }: { name: IconName; className?: string; label?: string }) {
  return (
    <svg
      viewBox="0 0 20 20"
      className={`shrink-0 ${className}`}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
