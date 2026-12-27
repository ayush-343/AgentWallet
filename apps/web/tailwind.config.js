/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.ts"],
  theme: {
    // These replace Tailwind's own values, so a screen can only use the design system.
    colors: {
      transparent: "transparent",
      current: "currentColor",
      white: "#FFFFFF",
      ink: "#111827",
      body: "#374151",
      mute: "#4B5563",
      line: "#E5E7EB",
      field: "#8A92A0",
      page: "#F9FAFB",
      hover: "#F3F4F6",
      blue: { DEFAULT: "#2563EB", dark: "#1D4ED8", tint: "#EFF4FF", line: "#C7D7FE" },
      green: { DEFAULT: "#15803D", tint: "#F0FDF4", line: "#BBF0CE" },
      amber: { DEFAULT: "#92400E", icon: "#B45309", tint: "#FFFBEB", line: "#FDE9B8" },
      red: { DEFAULT: "#B91C1C", tint: "#FEF2F2", line: "#FBCFCF" },
    },
    fontSize: {
      xs: ["0.8125rem", "1.125rem"],
      sm: ["0.875rem", "1.25rem"],
      base: ["0.9375rem", "1.375rem"],
      lg: ["1.0625rem", "1.5rem"],
      xl: ["1.25rem", "1.75rem"],
      "2xl": ["1.625rem", "2rem"],
      "3xl": ["2.125rem", "2.5rem"],
      "4xl": ["2.75rem", "3rem"],
    },
    borderRadius: { none: "0", sm: "4px", DEFAULT: "6px", lg: "10px", full: "9999px" },
    boxShadow: {
      none: "none",
      panel: "0 1px 2px rgba(17, 24, 39, 0.05)",
      dialog: "0 12px 32px -8px rgba(17, 24, 39, 0.28)",
    },
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "Helvetica", "Arial", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
      letterSpacing: { heading: "-0.012em", display: "-0.022em" },
      transitionTimingFunction: { DEFAULT: "cubic-bezier(0.16, 1, 0.3, 1)" },
    },
  },
  plugins: [],
};
