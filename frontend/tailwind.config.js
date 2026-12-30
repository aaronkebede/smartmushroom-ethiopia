/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          50: "#EEF5F1",
          100: "#D7E8DE",
          200: "#B1D1BF",
          500: "#2D6A4F",
          600: "#245740",
          700: "#1F4E3D",
          800: "#183C2F",
          900: "#112B22",
        },
        coffee: {
          50: "#FAF5EF",
          100: "#F2E4D2",
          200: "#E3C8A8",
          500: "#A36B38",
          600: "#8B5A2B",
          700: "#6F451F",
        },
        stone: {
          canvas: "#F6F4EE",
          border: "#E5E2D9",
          muted: "#64706A",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

