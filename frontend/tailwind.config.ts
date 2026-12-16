import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#070b14",
        panel: "#101826",
        panel2: "#162033",
        line: "#2a3850",
        gold: "#c6a36a",
        mist: "#93a1b8",
        paper: "#e8eef7",
        up: "#6fbfa8",
        down: "#d98986",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Segoe UI", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        inset: "inset 0 0 0 1px rgba(198,163,106,0.35)",
      },
    },
  },
  plugins: [],
};

export default config;
