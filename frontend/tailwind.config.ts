import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#090B0E",
        surface: {
          DEFAULT: "#101318",
          elevated: "#161A22",
          muted: "#0C0F14",
        },
        navy: {
          950: "#090B0E",
          900: "#0D1015",
          850: "#101318",
          800: "#161A22",
          700: "#202631",
          600: "#2E3646",
        },
        accent: {
          DEFAULT: "#2563EB",
          light: "#93C5FD",
          dim: "#1D4ED8",
        },
        cyan: {
          DEFAULT: "#38BDF8",
          light: "#7DD3FC",
        },
        violet: {
          DEFAULT: "#94A3B8",
          light: "#CBD5E1",
        },
        bull: "#10B981",
        bear: "#EF4444",
        neutral: "#94A3B8",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "Inter", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        mono: ["var(--font-mono)", "JetBrains Mono", "Cascadia Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
