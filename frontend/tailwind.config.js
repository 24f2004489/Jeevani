/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '"Noto Sans Malayalam"', '"Noto Sans Devanagari"', '"Noto Sans Tamil"', "system-ui", "sans-serif"],
      },
      colors: {
        ink: "#1c1917",
        leaf: { 50: "#f0fdf6", 100: "#dcfce9", 500: "#16a34a", 600: "#15803d", 700: "#166534", 900: "#0f3d24" },
        clay: { 50: "#fff7ed", 100: "#ffedd5", 400: "#fb923c", 500: "#f97316", 600: "#ea580c" },
      },
    },
  },
  plugins: [],
};
