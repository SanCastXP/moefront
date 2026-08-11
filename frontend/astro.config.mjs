import { defineConfig } from 'astro/config';

export default defineConfig({
  output: 'static',
  site: 'https://moefront.com',
  vite: {
    build: {
      cssMinify: true,
    },
  },
});
