/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#101B2D',
          50: '#F0F3F7',
          100: '#D9E1EC',
          200: '#B3C3D9',
          300: '#8CA5C6',
          400: '#6687B3',
          500: '#4069A0',
          600: '#2A4B78',
          700: '#1B3252',
          800: '#101B2D',
          900: '#09101C',
        },
        gold: {
          DEFAULT: '#C6A15B',
          50: '#FBF8F1',
          100: '#F5EEDB',
          200: '#EADCB7',
          300: '#DFCA93',
          400: '#D3B677',
          500: '#C6A15B',
          600: '#A8823D',
          700: '#82632E',
          800: '#5C4620',
          900: '#362912',
        },
        ivory: {
          DEFAULT: '#F7F6F2',
          50: '#FDFDFB',
          100: '#F7F6F2',
          200: '#ECEAE1',
          300: '#DFDDD0',
        },
        charcoal: '#1F2937',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        serif: ['Playfair Display', 'Georgia', 'serif'],
      },
    },
  },
  plugins: [],
}
