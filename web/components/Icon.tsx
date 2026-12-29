const PATHS = {
  inbox: "M4 13h4l2 3h4l2-3h4M4 13l3-8h10l3 8v6H4z",
  upload: "M12 16V4m0 0L7 9m5-5 5 5M4 16v4h16v-4",
  logout: "M10 4H4v16h6M9 12h11m0 0-4-4m4 4-4 4",
  check: "m5 13 4 4L19 7",
  alert: "M12 8v5m0 3.5v.01M12 3 2.5 20h19z",
  cross: "M6 6l12 12M18 6 6 18",
  left: "M19 12H5m0 0 6-6m-6 6 6 6",
  right: "M5 12h14m0 0-6-6m6 6-6 6",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  file: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
};

export function Icon({ name, size = 20 }: { name: keyof typeof PATHS; size?: number }) {
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} />
    </svg>
  );
}
