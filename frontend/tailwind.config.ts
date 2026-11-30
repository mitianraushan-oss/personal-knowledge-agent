import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17211b",
        cream: "#f6f7f2",
        accent: "#d8ff56",
        forest: "#204d39"
      },
      boxShadow: { soft: "0 12px 40px rgba(23, 33, 27, 0.08)" }
    }
  },
  plugins: []
};
export default config;
