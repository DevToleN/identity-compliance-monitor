/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#172333",
        muted: "#6d7888",
        canvas: "#f4f6f9",
        brand: "#2563eb",
      },
      boxShadow: {
        card: "0 2px 12px rgba(27, 44, 71, 0.045)",
      },
    },
  },
  plugins: [],
};
