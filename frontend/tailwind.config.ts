import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0B0E14",
        surface: {
          DEFAULT: "#111620",
          elevated: "#161D2B",
          muted: "#0D1119",
        },
        navy: {
          950: "#0B0E14",
          900: "#0E131D",
          850: "#111620",
          800: "#161D2B",
          700: "#1E2738",
          600: "#2A364D",
        },
        accent: {
          DEFAULT: "#3B82F6",
          light: "#60A5FA",
          dim: "#1D4ED8",
        },
        cyan: {
          DEFAULT: "#38BDF8",
          light: "#7DD3FC",
        },
        violet: {
          DEFAULT: "#8B5CF6",
          light: "#A78BFA",
        },
        bull: "#10B981",
        bear: "#EF4444",
        neutral: "#94A3B8",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "-apple-system", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
