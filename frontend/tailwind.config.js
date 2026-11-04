/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        caldim: {
          bg: '#F7F7F4',
          surface: '#FFFFFF',
          muted: '#F0F2EF',
          border: '#DDE2DE',
          'border-subtle': '#EAEFED',
          text: '#191D1B',
          'text-secondary': '#68716D',
          'text-muted': '#939D98',
          teal: '#126D65',
          'teal-dark': '#104E49',
          'teal-light': '#E8F2F0',
          'teal-subtle': '#F2F8F7',
          success: '#237A52',
          warning: '#A66A18',
          error: '#B94242',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        'subtle': '0 1px 3px 0 rgba(25, 29, 27, 0.05), 0 1px 2px -1px rgba(25, 29, 27, 0.05)',
        'card': '0 2px 6px -1px rgba(25, 29, 27, 0.06), 0 1px 4px -2px rgba(25, 29, 27, 0.04)',
        'elevated': '0 10px 25px -5px rgba(25, 29, 27, 0.08), 0 8px 10px -6px rgba(25, 29, 27, 0.04)',
      }
    },
  },
  plugins: [],
}
