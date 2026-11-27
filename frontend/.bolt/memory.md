# Project memory

## Product intent & audience

- Dashboard UI for managing non-human identities (service accounts, machine credentials, certificates).
- Core workflow surfaces: orphan queue, owner review, certificate provenance.
- Audience is internal operators/admins reviewing identity ownership and certificate lifecycle.
- Existing app described as server-rendered Jinja2 templates, but current polish work targets a React/Vite + TypeScript + Tailwind implementation layer.

## Brand personality & voice

- Polished, "editorial" restraint over decorative UI.
- Confident and deliberate; interface should feel intentional, not static or template-generated.

## Visual design & UX direction

- Black/monochrome editorial aesthetic as the reference visual language.
- Strong visual hierarchy: tightened spacing, calmer monochrome action states.
- Hero navigation buttons that smooth-scroll to registry sections.
- Improved hover and focus states across actions and list rows for tactile feedback.
- Consistent visual language applied across dashboard, orphan queue, owners list, review pages, and provenance pages.
- Lucide icons used for logos/iconography (per global prompt conventions).

## Decisions, constraints & rationale

- Framework: vite-react + TypeScript + Tailwind CSS; components under `src/components/`, shared helpers in `src/lib/ui.ts`.
- Path alias `@/` maps to `src/`; prefer it over deep relative imports (global instruction, not restated here).
- No new UI theme/icon packages introduced; stick to Tailwind + lucide-react.
- Polish pass kept existing feature wiring intact (queue actions, owner list, review, provenance) while refining styling and interaction.
- Build and typecheck pass after changes.

## Open questions & assumptions

- Assuming React/Vite implementation is the active surface to polish, despite summary mentioning Jinja2 server-rendered templates; relationship between Jinja2 backend and React frontend not clarified.
- No explicit color palette tokens, typography scale, or spacing system documented yet; current "black editorial" direction inferred from the polish result rather than a design spec.
- Responsive/accessibility requirements not explicitly stated; assumed standard desktop-first dashboard behavior with keyboard focus support.
- No data shape or API contract captured; component behavior is mocked/local until backend integration details are provided.