# Frontend UI Analysis — Jeevani

**Scope and evidence.** The original project was inspected on 2026-11-29, then its UI was adapted on 2026-11-30 to the user-supplied `C:\Users\hp\Downloads\Jeevani.html` design reference. The reference HTML was treated as design material; its localStorage seed data and simulated-call behavior were not copied. The React app was built successfully with Vite and opened in the browser; home, patient list/detail, check-in selector, and About routes were observed. The repository's pre-existing `frontend/review-shots/` remain static QA screenshots of the original call interface.

## 1. Project Overview

Jeevani is a single-page React application for patient check-ins and clinician-facing history. Its adapted frontend has a home overview, searchable patient split view, patient workspace with voice interaction and diagnostic-support panels, a check-in patient selector, an informational page, and a printable doctor brief. It communicates with a Python backend through JSON/form-data HTTP requests under `/api`.

The visual system is deliberately lightweight: one global stylesheet contains both design tokens and page/component rules, with a few Tailwind utility classes in JSX. There is no separate component library, icon package, router package, or animation package in the frontend dependencies. Most UI pieces are ordinary React components and semantic HTML.

Verified project-level setup: Vite development proxies `/api` to `http://localhost:8000` (`frontend/vite.config.js`). The README documents Docker as the simplest full-stack run path (`docker compose up --build`, then `http://localhost:8000`); local development uses Uvicorn for the backend and Vite for the frontend.

## 2. Technologies, Libraries, and Tools Used

| Area | Verified implementation | Evidence |
|---|---|---|
| Framework / language | React 18.3.1 with JavaScript ES modules and JSX | `frontend/package.json`; `src/*.jsx` |
| DOM bootstrap | `react-dom` 18.3.1 `createRoot` | `frontend/src/main.jsx` |
| Build / dev server | Vite 6.0.7 with `@vitejs/plugin-react` 4.3.4 | `frontend/vite.config.js`, package scripts |
| Styling | Plain global CSS in `src/index.css`, processed with Tailwind CSS 3.4.17 directives/utilities; PostCSS 8.4.49 and Autoprefixer 10.4.20 | `src/index.css`, `tailwind.config.js`, `postcss.config.js` |
| UI/component library | None in declared dependencies; project components are local React functions | `package.json`, `src/components/` |
| Icons | No icon library or icon component found. UI mostly uses text labels and Unicode arrows/characters. `public/favicon.svg` is the favicon asset. | `package.json`, JSX, `public/` |
| Animation | CSS keyframes/transitions; no animation dependency | `src/index.css` |
| Routing | Small custom hash router (`useHashRoute`) using `window.location.hash` and `hashchange`; no React Router | `src/App.jsx` |
| State | Local React `useState`, `useEffect`, `useCallback`, and `useRef`; no global state package | `src/App.jsx`, `src/components/*` |
| Network | Browser `fetch` wrapped by local API helpers | `src/api.js` |
| Voice | Web Audio / MediaDevices, `SpeechRecognition` fallback, `speechSynthesis`, and backend audio requests implemented directly | `src/voice.js`, `src/components/CallPanel.jsx` |
| Fonts | Google Fonts loaded in HTML: DM Sans for the wordmark, Inter, Noto Sans Devanagari, Malayalam, and Tamil. CSS falls back to `system-ui`, sans-serif. | `frontend/index.html`, `src/index.css` |
| Test/build commands | `npm run dev`, `npm run build`, `npm run preview`, `npm test` (`node --test`) | `frontend/package.json` |

Tailwind configuration extends the theme with `ink`, `leaf`, and `clay` colors and a multilingual sans stack. Most layout/styling is nevertheless authored in CSS classes, not Tailwind utility strings. The code references no Bootstrap, SCSS, CSS Modules, Framer Motion, Lucide, or other frontend UI packages. This is verified from the package manifest and searched frontend source, rather than inferred from appearance.

## 3. Frontend Folder Structure

Relevant source structure (excluding the lockfile and unrelated screenshot files):

```text
frontend/
├── index.html                 # HTML shell, font links, favicon, root mount
├── package.json               # scripts and dependency versions
├── vite.config.js             # React plugin and /api development proxy
├── tailwind.config.js         # Tailwind content paths and theme extensions
├── postcss.config.js          # Tailwind + Autoprefixer processing
├── public/
│   ├── favicon.svg
│   ├── jeevani-favicon.svg       # supplied brand favicon, used by index.html
│   ├── jeevani-logo-lockup.svg   # supplied wordmark, used by App.jsx Logo
│   ├── jeevani-logo-mark.svg     # supplied standalone mark
│   └── images/                 # family-call.png, clinical-patterns.png, doctor-child.png
├── review-shots/              # Static visual QA screenshots at 390/768/1440 widths
└── src/
    ├── main.jsx               # React createRoot entry point
    ├── App.jsx                # app shell, header/footer, status, hash routes
    ├── index.css              # global tokens and all app styles/responsive/print rules
    ├── api.js                 # API fetch methods and date helpers
    ├── voice.js               # voice capture/playback/recognition utilities
    └── components/
        ├── About.jsx           # explainer page
        ├── Brief.jsx           # printable clinician brief page
        ├── CallPanel.jsx       # voice check-in interaction panel
        ├── CheckIn.jsx         # patient selector for real voice workflow
        ├── Differential.jsx    # phenotype findings and ranked candidates
        ├── Home.jsx            # home overview and live knowledge-base stats
        ├── PatientView.jsx     # patient workspace and check-in history
        └── Patients.jsx        # split-pane directory, summary, enrolment dialog
```

The API/business logic lives primarily outside the frontend in `backend/app/` (notably `main.py`, `dialogue.py`, `extract.py`, `kb.py`, `brief.py`, `providers.py`, and `db.py`). Those backend modules are not UI styling targets.

## 4. Pages and Routes

`App.jsx` parses the hash after `#`, splits it into segments, listens for the browser `hashchange` event, and chooses a page. Direct links in the UI use anchors such as `#/patient/123`.

| Route | Page component | What it renders |
|---|---|---|
| `#/` (also default/unknown route) | `Home` | Intro, live knowledge-base facts, static connecting-dot illustration |
| `#/patients` | `Patients` | Searchable sidebar, patient summary, enrolment dialog |
| `#/patients/:id` | `Patients` | Same split view with that patient's findings/history/candidates selected |
| `#/checkin` | `CheckIn` | Choose a patient, then open the existing voice workspace; call begins only after pressing its voice control |
| `#/about` | `About` | Six-step explanation and safety notes |
| `#/patient/:id` | `PatientView` | Patient metadata/actions, phone-call status, emergency flags, `CallPanel`, `Differential`, history |
| `#/patient/:id/brief` | `Brief` | Doctor-facing pre-visit brief with browser print/PDF action |

Shared shell around these routes: `App` renders the header and logo/navigation/status indicators, then the selected page in `<main>`, then a medical decision-support disclaimer footer. The header shows provider status when `/api/config` has loaded. A config-fetch error is shown in an app-level banner.

## 5. Reusable Components

| Component | Actual path | Purpose and composition | Styling / dependencies |
|---|---|---|---|
| `App` | `frontend/src/App.jsx` | Shell, config fetch, route selection, nav, provider status, global error and disclaimer | `index.css`; `api.js`; page components |
| `Logo` | `frontend/src/App.jsx` | Reusable supplied Jeevani logo lockup with optional compact mode; imported by `Brief` | `/jeevani-logo-lockup.svg`; `.wordmark*`, `.brand-mark` in `index.css` |
| `StatusPill` | `frontend/src/App.jsx` | Shows active provider or fallback status in header | `.status-label*` in `index.css` |
| `Home` | `frontend/src/components/Home.jsx` | Home overview; loads patient count and shows config-driven language/disease/phenotype stats | `api.patients`; `.home-*` CSS; inline static SVG illustration |
| `CheckIn` | `frontend/src/components/CheckIn.jsx` | Loads/selects patient and links to the real patient/voice workspace | `api.patients`; `.checkin-*` CSS |
| `Patients` | `frontend/src/components/Patients.jsx` | Searchable split-pane directory, selected patient summary, enrolment dialog | `api.js`, `timeAgo`, `fmtDate`; `.directory-*`, `.mform`, `.box`, `.chip` CSS |
| `EnrolForm` | nested in `Patients.jsx` | Controlled patient/caregiver/language form submitted through `api.createPatient` | React state and native `<dialog>`; `.mform`, `.form-two`, `.modal-*`; no external form library |
| `PatientView` | `frontend/src/components/PatientView.jsx` | Fetches patient record, supports real phone call status polling, composes check-in view and history | `api.js`, `CallPanel`, `Differential`, `PhenoChip`; `.patient-*`, `.history-*` CSS |
| `CallPanel` | `frontend/src/components/CallPanel.jsx` | Voice/text check-in state machine UI: greeting, listen, think, speak, readback, error, emergency | `VoiceIO`, browser recognition and API methods; `.call-*`, `.voice-*`, `.pill-*` CSS |
| `Wave` | nested in `CallPanel.jsx` | Renders 19 microphone level bars from live audio level | Inline bar heights + `listening`/`speaking` CSS keyframes |
| `Differential` | `frontend/src/components/Differential.jsx` | Displays latest phenotype observations, why-next-question explanation, ranked candidates and match bars | `.differential-*`, `.phenotype-*`, `.candidate-*`, `.why-*` CSS |
| `PhenoChip` | exported from `Differential.jsx` | Shows present/absent phenotype and source quote in hover `title`; can mark fresh results | `.phenotype-chip*`, `.chip-in` CSS |
| `Brief` | `frontend/src/components/Brief.jsx` | Fetches and renders doctor brief; invokes `window.print()` | `Logo`, `api.js`, print CSS in `index.css` |
| `About` | `frontend/src/components/About.jsx` | Three illustrated, unnumbered sections summarize the six ideas in concise paragraphs: familiar conversation (call/listen), patterns over time (understand/reason), and useful visit (ask/brief); also shows safety behavior and optional backend knowledge-base details | `.reference-feature*`, `.about-safety`, `.knowledge-note` CSS |

The UI does not contain a separate layout folder. It uses a header/main/footer shell and now has an explicit patient sidebar in the directory route; the patient workspace keeps its live voice and differential panels.

## 6. Styling Approach and Design System

Global CSS is centralized in `frontend/src/index.css`; there are no per-component stylesheet files. CSS custom properties at the top define core design values:

```css
:root {
  --ground: #f5f3ee;
  --ink: #1a1a18;
  --muted: #55605b;
  --line: #e4e0d6;
  --accent: #1f6f5b;
  --emergency: #c93c3c;
}
```

Changing these tokens is the fastest way to adjust the shared palette. The stylesheet then uses named classes for actual structures (for example `.app-header-inner`, `.patient-row`, `.call-stage`, `.candidate-row`, `.brief-document`). Layouts use flexbox and CSS Grid; sizing uses `min()`, `clamp()`, `vw`, and `vh` where fluid behavior is useful. Borders and whitespace are preferred over elevated card shadows; the main voice control is a high-contrast dark pill with an accent action.

Tailwind is loaded through `@tailwind base/components/utilities`, and a few JSX strings use utility classes such as `font-semibold`, `text-stone-500`, `mt-1`, `mr-2`, and `sm:col-span-3`. `index.css` contains compatibility overrides for some utility colors/hover color. For a consistent redesign, prefer the existing named classes/tokens, or deliberately migrate a whole component to utility classes rather than mixing ad hoc approaches.

There is no configured dark theme or theme switch. `color-scheme: light` is explicit. Focus-visible controls have an accent outline. Print rules hide `.no-print` content and format the doctor brief for A4. Emergency state uses `:has(.emergency-notice)` selectors to turn the notice into a full-screen alert and hide the rest of the workspace; treat this as safety-critical presentation logic.

## 7. Icons, Images, Fonts, and Assets

- `frontend/public/jeevani-favicon.svg` is the supplied app favicon linked by `frontend/index.html`; the original `favicon.svg` remains in the public folder.
- `frontend/public/jeevani-logo-lockup.svg` is the supplied brand lockup used by the reusable `Logo` component. `frontend/public/jeevani-logo-mark.svg` is also available as a standalone mark for future icon-only surfaces.
- No icon package was found. Arrows and other small indicators are text characters in JSX; there are no icon sprites or image imports in the core UI.
- Fonts are remotely loaded from Google Fonts in `frontend/index.html`: DM Sans, Inter, and Noto Sans for Devanagari, Malayalam, and Tamil. The CSS multilingual stack uses these faces, then system fonts. `.native` changes the stack/order and line-height for native-script content.
- `frontend/public/images/family-call.png`, `clinical-patterns.png`, and `doctor-child.png` are the three illustrations extracted from the supplied design reference and used in `About.jsx`.
- `frontend/review-shots/` contains pre-rendered review images; these are QA artifacts rather than runtime assets.
- Project `docs/images/` contains README/project-story images, but they are not imported by the frontend pages inspected.

## 8. Animations and Interactions

There is no animation framework. Interaction details are split between React event/state logic and CSS:

| Behavior | Implementation |
|---|---|
| Navigation | Hash links; `useHashRoute` in `App.jsx` updates on `hashchange` |
| Enrolment form | `Patients.jsx` opens a native dialog, controls inputs, submits, handles busy/error state, and navigates on success |
| Patient loading | Page components fetch on mount/ID changes and render loading/error/empty states |
| Voice conversation | `CallPanel.jsx` owns `idle`, `connecting`, `speaking`, `listening`, `thinking`, `ended` states and switches among mic/browser speech/typed input based on configuration and user choice |
| Voice capture/playback | `voice.js` uses `getUserMedia`, Web Audio analysis, voice-activity detection, WAV encoding, browser `SpeechRecognition`, `speechSynthesis`, and barge-in interruption |
| Live phone call | `PatientView.jsx` starts an API phone call and polls `/sync` every five seconds (up to ten minutes) until a terminal status |
| Differential updates | `PatientView` receives call turns and merges new observations; candidate bars are scaled with inline `transform: scaleX(...)` in `Differential.jsx` |
| Hover/focus | CSS color changes, candidate underline, patient row accent, and explicit `:focus-visible` outlines |
| Loading/feedback | Text states such as “Loading patients…”, “Preparing the brief…”, “Saving…”, status labels, thinking dots, and form/API errors |
| Emergency | `CallPanel` renders `role="alert"`; CSS `:has()` displays full-screen red alert and suppresses other controls/content |
| Doctor PDF | `Brief.jsx` calls `window.print()`; print media CSS removes navigation/actions and adjusts A4 layout |
| Dialog/modal | Enrolment uses a native `<dialog>` in `Patients.jsx`; `window.print()` opens the browser print UI. |

CSS `transition` rules animate button/candidate-bar changes. Keyframes `listening`, `speaking`, `dot-pulse`, and `enter` are in `index.css` (the `.chip-in` class applies the entry animation). `prefers-reduced-motion: reduce` nearly disables transitions/animations and replaces the animated voice bars with a static level label.

## 9. Responsive Design Implementation

Responsive behavior is implemented with CSS media queries in `frontend/src/index.css`, not a responsive component library. Original 760px and 420px breakpoints remain; the reference skin adds 900px and 620px adjustments.

- At `max-width: 900px`, header/status, home illustration, patient sidebar, check-in layout, and patient workspace adapt; the workspace becomes one column.
- At `max-width: 620px`, navigation wraps below the logo, the patient split view stacks sidebar above summary, actions expand to available width, and About illustrations/brief sections reflow.
- At inherited `max-width: 760px` and `420px`, call controls, brief/timeline, and history layouts receive further adjustments.
- Base CSS enforces `min-width: 320px`; the call controls account for `env(safe-area-inset-bottom)`.
- Static visual artifacts provide direct references: `frontend/review-shots/call-idle-390.png`, `call-idle-768.png`, `call-idle-1440.png`, and corresponding state screenshots. Filenames cover idle/listening/speaking/thinking/readback/emergency/error.

These rules affect element order and control placement, not just dimensions. Keep keyboard focus, status visibility, emergency visibility, and voice controls usable when changing the responsive layout.

## 10. File-by-File Customization Guide

| Goal | Start here | Practical guidance |
|---|---|---|
| Palette, type scale, global page width, base typography | `frontend/src/index.css` | Edit `:root` custom properties and body typography first. Update page/container widths and shared spacing there. Keep native script stack intact if multilingual UI remains. |
| Add/remove fonts or change page title/favicon | `frontend/index.html` | Change Google Fonts links/title/favicon reference. Ensure CSS names match loaded family names and retain sensible local fallbacks. |
| Header, logo, top navigation, status indicators, footer | `frontend/src/App.jsx` + `.app-*`, `.app-nav`, `.brand-mark` rules in `index.css` | `Logo` includes the reference SVG wordmark. Preserve route anchors and provider status. Footer carries the clinical-use disclaimer and knowledge-base attribution. |
| Home hero, connected-dot illustration, statistics | `frontend/src/components/Home.jsx` + `.home-*` rules | The connected nodes are a static illustration; stats and patient count are API/config-driven. |
| Patient directory, selected summary, enrolment dialog | `frontend/src/components/Patients.jsx` + `.directory-*`, `.mform`, `.modal-*` rules | Preserve search, `api.patient`, `api.createPatient`, error/busy states, and navigation. |
| Check-in patient selector | `frontend/src/components/CheckIn.jsx` + `.checkin-*` rules | Selection opens the existing voice workspace. It intentionally does not reproduce the standalone HTML's simulated call timer. |
| Patient page composition and actions | `frontend/src/components/PatientView.jsx` + `.patient-*`, `.history-*`, `.phone-status`, `.emergency-flag` rules | Page composition happens here. Keep `CallPanel`, `Differential`, and the historical observations connected to their existing props unless intentionally replacing their behavior too. |
| Call experience controls and conversation display | `frontend/src/components/CallPanel.jsx` + `.call-*`, `.voice-*`, `.pill-*` rules | Safe visual entry points include labels, layout wrappers, and CSS. Avoid altering call sequencing, state transitions, abort/hang-up, emergency handling, or typed fallback when only redesigning. |
| Findings, candidate list, bars, question rationale | `frontend/src/components/Differential.jsx` + `.differential-*`, `.phenotype-*`, `.candidate-*`, `.why-*` rules | Change the visual representation while retaining observation status, quote provenance, candidate ranking fields, and meaning of shares. |
| Printable clinician report | `frontend/src/components/Brief.jsx` + `.brief-*` rules and `@media print` | Update report layout in JSX/CSS. Retain clinical evidence fields and check print output; keep `no-print` and A4 rules coherent with PDF action. |
| Explainer page | `frontend/src/components/About.jsx` + `.about-*` rules | Static step copy is in `STEPS`; the knowledge note is config-driven. |
| API endpoints/serialization | `frontend/src/api.js` | UI labels do not belong here. Preserve URLs, HTTP methods, multipart field names, and response expectations when changing backend-facing behavior. |
| Voice capture/recognition mechanics | `frontend/src/voice.js` | Modify only when changing audio behavior; coordinate with the call loop and backend audio format expectations. |
| Tailwind utilities and theme extensions | `frontend/tailwind.config.js`, `frontend/postcss.config.js` | Update content globs when adding source locations; define coherent tokens if using utility classes more heavily. |
| Development routing/proxy | `frontend/vite.config.js` | Keep `/api` proxy aligned with backend dev port. Production routing is controlled by the top-level Docker/server setup. |

The adapted home uses `.btn`, `.home-art`, `.connection-flow`, and `.home-node*`; the directory uses `.directory-*` and `.box`. The original voice workspace still uses `.quiet-button`, `.patient-input`, `.language-chip`, and `.phenotype-chip`. The patient directory sidebar and native enrolment dialog are in `Patients.jsx`.

## 11. Components and Functionality to Preserve

To reskin the interface without breaking core capabilities, treat these boundaries as contracts:

1. **Routes and identity:** `App.jsx` route parser handles `#/`, `#/patients/:id`, `#/checkin`, `#/patient/:id`, and `#/patient/:id/brief`. Keep route parsing aligned with links.
2. **API contract:** `api.js` owns endpoint URLs and request shapes. `Patients`, `PatientView`, `Brief`, and `CallPanel` depend on its response fields. A visual redesign should not silently change them.
3. **Patient form semantics:** `Patients.jsx` controls field values, required patient name, language radio selection, busy/error feedback, and creation navigation.
4. **Call state machine and safety:** `CallPanel.jsx` plus `voice.js` handle mic permissions, typing fallback, consent/dialogue turns, audio playback, interruption, hang-up, low-confidence confirmation, and call errors. Keep the emergency alert prominent and accessible; do not hide/obscure `role="alert"` behavior.
5. **Clinical support data:** `Differential.jsx` displays present vs absent status, source quotations, fresh findings, candidate shares, and next-question rationale. Preserve these distinctions and the note that candidate ranking is for the doctor.
6. **Real phone workflow:** `PatientView.jsx` handles starting and polling phone calls, resolving an emergency flag, and refreshes patient data when a call is complete.
7. **Doctor brief / print:** `Brief.jsx` uses fetched brief data and browser print. Keep the disclaimer, red flags, timeline, reported absences, candidate evidence, and tests represented when rearranging the page.
8. **Backend-driven configuration:** `App.jsx` and pages consume `/api/config` for languages, provider status, and knowledge-base labels. Avoid hardcoding dynamic values unless intentionally changing product behavior.

The business and reasoning behavior lives primarily in `backend/app/`; frontend visual changes should normally leave those modules and `src/api.js` request contracts untouched.

## 12. Recommended Workflow for Building My Own UI

1. Run the full-stack app using the README’s Docker instructions, or run the backend and Vite separately for hot reload; the Vite proxy expects the backend on port 8000.
2. Compare the app with the supplied design reference and existing static call-state references under `frontend/review-shots/`, then inspect each route and interaction state in a browser. Check desktop/mobile widths, especially voice and emergency states.
3. Make a small design-system pass in `src/index.css`: palette tokens, typography, page/container widths, spacing, borders, controls, and focus styles.
4. Restructure one page at a time in its component JSX while preserving existing props, event handlers, route links, loading/error states, and accessible labels/roles.
5. Keep `api.js`, `voice.js`, and backend endpoint contracts stable while only changing visual layout. If behavior must change, make it as a separate explicit change and inspect the dependent page flows.
6. Verify patient creation, route navigation, patient loading, typed and voice call paths where supported, live phone status if configured, emergency presentation, and print output after the visual changes.
7. Update static review captures if the repository’s QA workflow uses them. The checked-in screenshots are useful checkpoints but do not replace a live app review.

## 13. Key Findings and Summary

- The UI is a small React 18 + Vite 6 JavaScript/JSX application with a custom hash router and local component state.
- Styling is primarily authored in one global CSS file, with Tailwind 3 utilities and a small custom Tailwind theme. No component, icon, routing, state, or animation package is declared.
- Main page implementations are `Home.jsx`, `Patients.jsx`, `CheckIn.jsx`, `PatientView.jsx`, `Brief.jsx`, and `About.jsx`; reusable interaction/data pieces are `CallPanel.jsx`, `Differential.jsx`/`PhenoChip`, and `Logo`.
- The header, page content, patient workflow, voice interface, responsive layouts, and print report are all controlled by identifiable frontend files, listed above.
- The most important code to preserve during a visual redesign is `api.js` request shape, the call flow in `CallPanel.jsx`/`voice.js`, route contracts, emergency handling, data mapping in `Differential.jsx`, and the print/clinical data in `Brief.jsx`.
- The adapted frontend built successfully and the home, patient summary, check-in selector, and About page rendered in the browser against the backend. The reference illustrations are now in `frontend/public/images/`.
