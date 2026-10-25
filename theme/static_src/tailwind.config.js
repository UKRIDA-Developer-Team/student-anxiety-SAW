/** Ganti file ini di theme/static_src/ (hasil `tailwind init`). Setelah diubah, restart `tailwind start` / jalankan `tailwind build`. */
module.exports = {
  darkMode: "class",
  content: [
    "../../templates/**/*.html",
    "../../apps/**/templates/**/*.html",
    "../../static/js/**/*.js", // kelas Tailwind yang ditulis di dalam JS harus ikut dipindai
  ],
  theme: {
    extend: {
      // Warna membaca CSS variable (didefinisikan di templates/base.html) agar tema gelap
      // cukup mengganti variabel, tanpa menambah varian dark: di setiap elemen.
      colors: {
        brand: {
          50: "rgb(var(--c-50) / <alpha-value>)",
          100: "rgb(var(--c-100) / <alpha-value>)",
          300: "rgb(var(--c-300) / <alpha-value>)",
          500: "rgb(var(--c-500) / <alpha-value>)",
          700: "rgb(var(--c-700) / <alpha-value>)",
          800: "rgb(var(--c-800) / <alpha-value>)",
          900: "rgb(var(--c-900) / <alpha-value>)",
        },
        surface: "rgb(var(--surface) / <alpha-value>)",
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        soft: "0 1px 2px rgb(var(--shadow) / 0.05), 0 10px 28px -8px rgb(var(--shadow) / 0.14)",
        lift: "0 2px 4px rgb(var(--shadow) / 0.06), 0 24px 48px -12px rgb(var(--shadow) / 0.28)",
      },
      keyframes: {
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        breathe: {
          "0%,100%": { transform: "scale(1)", opacity: "0.9" },
          "50%": { transform: "scale(1.3)", opacity: "0.5" },
        },
        sway: { "0%,100%": { left: "28%" }, "50%": { left: "70%" } },
      },
      animation: {
        float: "float 6s ease-in-out infinite",
        breathe: "breathe 4s ease-in-out infinite",
        sway: "sway 7s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
