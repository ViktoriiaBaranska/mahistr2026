/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        "main-color": "#8E3E63",
        bgcol: "#1F2937",
        "dark-gray": "#333333",
        "light-gray": "#505050",
        "light-pink": "#F7EAEA",
        orange: "#FFB000",
        "pale-yellow": "#FACE6B",
        cream: "#FBF8F5",
        plum: { 950: "#16060f", 900: "#240a19", 800: "#3a1029", 700: "#561a3f", 600: "#742a55", 500: "#8E3E63", 300: "#d39bb6", 100: "#f6e4ec" },
      },
    },
  },
  plugins: [],
};
