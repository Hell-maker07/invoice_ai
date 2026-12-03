/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          50: "#ecfdf5",
          100: "#d1fae5",
          600: "#166534",
          700: "#14532D",
          800: "#0f3f22",
          900: "#0a2c17",
        },
      },
    },
  },
  plugins: [],
};
