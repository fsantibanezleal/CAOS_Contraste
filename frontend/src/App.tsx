// The six routes on the shared shell (ADR-0016, ADR-0057 as amended 2026-10-04, shell 0.13.1), in the header order
// App, Introduction, Methodology, Implementation, Experiments, Benchmark: the root lands on the Introduction's executive
// view (the landing never moves the tabs), every documentation route is full width, /app is the workbench (old root links with ?case= are forwarded there), the five
// documentation routes are DocPages. Identity, licence and visibility come from product.json (one source,
// written by scripts/instantiate.py); the version is VERSION, injected at build.
import { lazy, Suspense } from 'react';
import { AppShell, CitationsProvider, Landing, LinkedViewProvider, STANDARD_ROUTES, useShellLang, type ShellConfig } from '@fasl-work/caos-app-shell';
import { Route, Routes } from 'react-router';
import product from '../../product.json';
import { architecture } from './architecture';
import { citationsIn } from './content/citations';

// Keep the shared shell as the small route-independent entry; the five documentation pages and the workbench have different
// dependencies and are fetched only when opened (template 0.11.001).
const Benchmark = lazy(() => import('./pages/Benchmark').then((module) => ({ default: module.Benchmark })));
const Experiments = lazy(() => import('./pages/Experiments').then((module) => ({ default: module.Experiments })));
const Implementation = lazy(() => import('./pages/Implementation').then((module) => ({ default: module.Implementation })));
const Introduction = lazy(() => import('./pages/Introduction').then((module) => ({ default: module.Introduction })));
const Methodology = lazy(() => import('./pages/Methodology').then((module) => ({ default: module.Methodology })));
const Workbench = lazy(() => import('./workbench/Workbench').then((module) => ({ default: module.Workbench })));
// The guided story (ADR-0082, SHOW-1): /story/<step>, full viewport (immersiveRoutes), over the same artifacts as the App.
const Story = lazy(() => import('./pages/Story').then((module) => ({ default: module.Story })));

const config: ShellConfig = {
  product: { name: product.name },
  routes: STANDARD_ROUTES,
  links: { github: product.repo },
  version: __APP_VERSION__,
  build: __BUILD_ID__,
  license: { en: `${product.license} licence`, es: `Licencia ${product.license}` },
  visibility: product.visibility === 'private' ? 'private' : 'public',
  contain: true,
  immersiveRoutes: ['/story'],
  architecture,
};

export function App() {
  // the reference list of the language in use: Spanish writes "y" between authors (E13 ruling 3)
  const lang = useShellLang();
  return (
    <CitationsProvider items={citationsIn(lang)}>
      <AppShell config={config}>
        <LinkedViewProvider>
        <Suspense fallback={<p className="caos-pending" data-state="loading" role="status" aria-label="Loading / Cargando">…</p>}>
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/app" element={<Workbench />} />
            <Route path="/story/:step" element={<Story />} />
            <Route path="/introduction" element={<Introduction />} />
            <Route path="/methodology" element={<Methodology />} />
            <Route path="/implementation" element={<Implementation />} />
            <Route path="/experiments" element={<Experiments />} />
            <Route path="/benchmark" element={<Benchmark />} />
            <Route path="*" element={<Landing />} />
          </Routes>
        </Suspense>
        </LinkedViewProvider>
      </AppShell>
    </CitationsProvider>
  );
}
