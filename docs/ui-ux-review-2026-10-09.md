# WeaveRAG UI/UX review

Date: 2026-10-09
Scope: current React interface; source inspection and running Docker frontend at 1440×1000 and 390×844. Guidance: `.agents/skills/ui-ux-pro-max/SKILL.md`, targeted UX searches for contrast and touch targets, React stack guidance, and web quick-reference rules. This is a focused review, not a comprehensive accessibility certification.

Preserve the forest-green sidebar, pale surfaces, restrained cards, typography pairing, and evidence-first layout. The current design is coherent. The earlier React refactor used the React best-practices skill and preserved this visual design; UI/UX Pro Max was first applied in this review.

## Recommended changes, in priority order

1. **Readability and contrast.** Welcome supporting text measures about 3.28:1, starter-card descriptions 3.16:1, and source-filter text 3.72:1 against their effective backgrounds. Darken normal secondary text toward the skill's 4.5:1 guidance using semantic tokens. Keep muted decoration distinct from essential labels. Disabled send-button contrast is not treated as an active-control failure.
2. **Mobile typography and controls.** The question input is 11px and filter labels are 8px on mobile. Increase input text toward 16px, supporting text toward 14px, and compact labels to a readable scale. The send button is 32×32, new-chat button 38×38, and source filter 96×19 CSS pixels. Prefer comfortable approximately 44px control heights for this mobile experience while allowing the composer to wrap. The skill distinguishes web's 24px target criterion and exceptions from native 44pt/48dp conventions; these are comfort recommendations, not a blanket native-unit compliance claim.
3. **Mobile conversation access.** CSS hides the entire recent-conversation list on narrow screens, without another history control. Add an accessible history drawer/disclosure so existing conversations remain reachable on mobile. Keep its trigger and contents keyboard-operable and preserve existing fresh permission checks.
4. **Keyboard navigation and focus.** General focus rings exist, but the textarea suppresses its outline with `!important`; its enclosing composer only gains a subtle border/shadow. Strengthen the focused composer indicator. Expose selected navigation state with `aria-current` or an appropriate equivalent, provide explicit labels/tooltips for the mobile icon rail, and add a skip-to-main control.
5. **Consistent component sizing.** Establish semantic text/surface/border/focus tokens and a small spacing/type scale. Apply them to source cards, pills, table text, and modal controls so usability improvements remain consistent across pages.

Preserve existing keyboard containment/focus return in citations, loading feedback, reduced-motion behavior, escaped answer text, and working desktop/mobile layouts. No redesign, theme toggle, new animation library, or backend change is needed for this pass.

Implementation acceptance should include desktop/mobile screenshot comparison, 320/390/768/1440 widths, long labels, keyboard focus paths, mobile history opening/closing, contrast checks, and existing browser workflows. No product UI files were changed during this review. The existing local Docker stack was started to inspect the built interface.

## Implementation and acceptance

Implemented after user approval: semantic contrast tokens, readable text and controls, polished cards/composer/settings, mobile history with fresh conversation reads, modal focus containment/Escape/focus return, navigation state/labels, and skip-to-main. The drawer closes when switching to desktop. Original green visual direction retained.

29 distinct browser tests passed: 25 lifecycle/UI scenarios against source, plus four real-backend workflows against Docker. The seven UI scenarios also passed against the built Docker frontend (11 tests in that run including the four workflows). 63 backend tests, Ruff and production build passed. Fresh independent review found a drawer focus-color defect, now corrected. Keyboard containment was reproduced and fixed through acceptance testing. Desktop/mobile/source settings/drawer captures inspected. This is not a comprehensive accessibility certification.

Screenshots: [desktop](screenshots/ui-polish-desktop.png), [mobile](screenshots/ui-polish-mobile.png), [history](screenshots/ui-polish-history.png), [sources](screenshots/ui-polish-sources.png).
