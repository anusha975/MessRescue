/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          orange: '#E85D04',
          'orange-hover': '#D04E00',
          'orange-soft': '#FFF3EB',
          'orange-border': '#FED7AA',
        },
        charcoal: {
          DEFAULT: '#1C1917',
          800: '#292524',
          700: '#44403C',
          600: '#57534E',
          400: '#A8A29E',
        },
        warm: {
          bg: '#FAF8F5',
          card: '#FFFFFF',
          surface: '#F4F0EA',
          border: '#E7E2DA',
        },
        savings: {
          DEFAULT: '#15803D',
          light: '#DCFCE7',
          border: '#86EFAC',
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      boxShadow: {
        card: '0 2px 12px -2px rgba(28, 25, 23, 0.06), 0 1px 3px 0 rgba(28, 25, 23, 0.04)',
        elevated: '0 12px 32px -8px rgba(28, 25, 23, 0.12), 0 4px 10px -2px rgba(28, 25, 23, 0.05)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'pulse-soft': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.65' },
        },
      },
      animation: {
        'fade-up': 'fade-up 0.28s ease-out forwards',
        'pulse-soft': 'pulse-soft 2.2s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};
