/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        serif: ['"Newsreader"', 'Georgia', 'serif'],
        sans: [
          '"Inter"',
          '"Noto Sans Devanagari"',
          '"Noto Sans Kannada"',
          '"Noto Sans Tamil"',
          '"Noto Sans Telugu"',
          '"Noto Sans Malayalam"',
          'system-ui',
          '-apple-system',
          'sans-serif',
        ],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        paper: '#F8F7F4',
        surface: '#FFFFFF',
        stone: '#F1EFEA',
        ink: '#141413',
        muted: '#5E5C56',
        cobalt: {
          DEFAULT: '#1A4B84',
          hover: '#133863',
          soft: '#EEF4FB',
        },
        statute: {
          emerald: '#166534',
          amber: '#92400E',
          crimson: '#991B1B',
          slate: '#334155',
        },
      },
    },
  },
  plugins: [],
};
