import { defineConfig } from 'vite-plus';

// Vite doesn't watch Django templates: reload the page when one changes
const reloadOnTemplateChange = {
    name: 'reload-on-template-change',
    configureServer(server) {
        server.watcher.add('**/templates/**/*.html');
        server.watcher.on('change', (file) => {
            if (/\/templates\/.*\.html$/.test(file)) {
                server.ws.send({ type: 'full-reload' });
            }
        });
    },
};

// Django serves the build through STATICFILES_DIRS; django-vite reads the manifest
export default defineConfig({
    fmt: {
        printWidth: 80,
        tabWidth: 4,
        semi: true,
        singleQuote: true,
        sortImports: {},
        overrides: [
            {
                files: ['**/*.yml', '**/*.yaml'],
                options: { tabWidth: 2 },
            },
        ],
    },
    plugins: [reloadOnTemplateChange],
    base: '/static/',
    build: {
        outDir: 'frontend/dist',
        emptyOutDir: true,
        manifest: true,
        rollupOptions: {
            // the stylesheet is its own entry: base.html links it, so pages are styled before any script runs
            input: ['frontend/app.js', 'frontend/app.css'],
        },
    },
});
