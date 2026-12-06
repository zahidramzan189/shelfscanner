import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./features/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#14213D", 900: "#0D1629", 800: "#14213D", 700: "#1E2D4F", 600: "#2B3D66", 300: "#8D9BB8" },
        charcoal: { DEFAULT: "#24272E", 600: "#3A3E48", 400: "#6B707C" },
        paper: { DEFAULT: "#F5F6F3", 50: "#FBFBF9", 200: "#E7E9E3", 300: "#D5D8D0" },
        cloth: { DEFAULT: "#1F6F5C", 600: "#185A4A", 100: "#DCEDE7" },
        brass: { DEFAULT: "#D4A63A", 600: "#B88B22", 100: "#F7EDD3" },
        danger: { DEFAULT: "#C2413A", 100: "#F8E1DF" },
      },
      fontFamily: {
        serif: ["Charter", "'Bitstream Charter'", "'Iowan Old Style'", "'Sitka Text'", "Georgia", "serif"],
        sans: ["system-ui", "-apple-system", "'Segoe UI'", "Roboto", "'Helvetica Neue'", "Arial", "sans-serif"],
      },
      borderRadius: { book: "3px 6px 6px 3px" },
      boxShadow: {
        book: "0 1px 1px rgba(20,33,61,.18), 0 6px 18px -6px rgba(20,33,61,.35)",
        panel: "0 1px 0 rgba(20,33,61,.06), 0 12px 32px -16px rgba(20,33,61,.25)",
      },
    },
  },
  plugins: [],
} satisfies Config;
