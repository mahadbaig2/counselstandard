# SAK OS Brand Kit and Interface Design System

Version: 1.0  
Prepared: 12 October 2026  
Product: SAK OS CRM  
Companions: PRD.md, ANTIGRAVITY.md, TASKS.md  
Intended destination: `C:\Mahad\sak_os\DESIGN.md`

## 1 Design direction

SAK OS should feel like a composed professional workspace: warm neutral canvas, clean white panels, deep plum actions, clear information hierarchy and restrained rounded corners. The supplied references determine layout and visual restraint. The SAK staging homepage determines brand colours and font families.

The result is a legal and operations CRM, not a marketing landing page. Preserve the site's brand while adapting scale and density to repeated daily work. Users must quickly identify a record, its owner, its state and the next action. Claude and ChatGPT are operational access points from the first release, and their actions must be visible in the same record history as web actions.

Use this document as the visual implementation baseline. Values labelled **observed** are extracted from the staging homepage's delivered source. Values labelled **CRM adaptation** are proposed application rules based on that source and the references. No redesign or write to WordPress was performed to prepare this kit.

## 2 Evidence and source precedence

### Sources inspected

| Source | What was inspected | Scope |
| --- | --- | --- |
| Staging homepage | Rendered HTML head and main content, current custom CSS, Elementor kit 54 settings | https://1293466.eu13.myftpupload.com/ |
| Reference A | `image(20261012-114029).png` | Operational sidebar, metrics, record cards, filters and calendar |
| Reference B | `image(20261012-114047).png` | Landing composition and dashboard hierarchy |
| Reference C | `image(20261012-114150).png` | Dashboard arrangement, table/chart relationship and tablet presentation |

All three attachments were opened successfully. The staging source was available through the connected WordPress read interface, although public retrieval was inconsistent. Colour/font values below are source declarations, not a pixel-sampled screenshot or a completed browser computed-style/font-loading audit.

### Resolve the site's competing style layers

The homepage custom CSS declares primary `#2F1926`, primary container `#462E3C`, canvas `#FBF9F4`, Inter body/UI and Newsreader display/headline fonts. The homepage markup uses those named utilities, and later CSS corrections explicitly reinforce Newsreader headings and Inter navigation/body styles.

Elementor kit 54 also contains older settings: plum `#462E3C`, background `#F8F6F1`, Inter global typography, and direct Lato/Karla fields. Some older service templates mention Manrope. These coexistence details are not instructions to load five font families into the CRM.

**Decision:** use the current homepage system: Newsreader plus Inter, deep plum plus warm neutral surfaces. Preserve `#462E3C` as the action/container colour. Do not adopt legacy Lato/Karla/Manrope or the screenshots' sage palette. Verify actual font files and computed styles when implementing the app.

Source precedence: explicit user direction; current homepage-specific declarations/markup; current shared homepage tokens; relevant global settings; legacy templates. Future brand changes require a token update and visual review, not scattered colour edits.

## 3 Reference analysis and translation

### Reference A operational workspace

**Keep:** persistent left navigation; small workspace identity at the top; search above navigation; active-section emphasis; page title and description; actions aligned at the top right; compact metric row; filters immediately above content; light borders; repeatable card anatomy; user/account control at the bottom.

**Adapt:** use warm ivory and plum instead of sage; table view as the default for enquiry queues; optional cards for contacts; calendar as a dedicated meeting view. Use generous spacing at section level and denser, readable rows inside data areas.

**Correct:** the reference highlights Clients while naming the page Case Management. Navigation, page heading and data type must agree. Avoid invented satisfaction scores or total values. Do not repeat email/phone action buttons on every card if they do not perform an implemented authorised action. Remove subscription upgrade panels from the internal firm workspace.

### Reference B marketing composition

**Keep:** clear heading hierarchy, restrained action grouping and dashboard panels with purposeful spacing.

**Do not copy into operational screens:** large promotional hero, blurred ambient background, tilted dashboard, marketing navigation or unverified endorsement text. Use an unrotated workspace and immediately useful data. A separate future product introduction may borrow the composition; the CRM should not.

### Reference C dashboard composition

**Keep:** summary row above detailed work; wide main panel with a narrower supporting column; a table directly under the important operational view; consistent chart legends and panel borders.

**Adapt:** lead with waiting work and decisions. Revenue charts only appear once verified finance data exists. Use a labelled horizontal bar chart for source comparison rather than a decorative semicircular gauge when exact comparison matters.

**Do not copy:** landscape background, hardware frame, perspective rotation, gradient-faded bars or tiny table labels. The tablet image is a presentation mockup, not evidence of a responsive product design.

### Combined interface grammar

1. One consistent application shell.
2. Calm brand-coloured canvas with white work surfaces.
3. One obvious primary action per view.
4. Clear summary, filters, then work content.
5. Evidence and next actions near the record they explain.
6. Reusable components across every module.
7. No decorative gradients, glass blur, stock courtroom imagery or oversized rounded panels in routine work.

## 4 Brand identity and voice

Product name: **SAK OS**. Parent identity: **SAK Law Chamber**. Use the existing authorised SAK logo asset when supplied; this kit does not create or approve a replacement logo. Until an approved asset is available, use a plain SAK OS text lockup, not an invented crest or monogram.

Brand characteristics: measured, dependable, clear and professional. Explain state and action with plain language. Use UK English: enquiry, authorised, organisation and cancelled. Keep legal/commercial assurances grounded in approved records.

Examples: “Awaiting documents”; “Payment verification required”; “Task creation failed”; “Saved to CRM”; “Pending lawyer review”. Avoid “AI has handled everything”, “Guaranteed success”, unexplained technical error codes and vague “Something went wrong” without a next step.

Logo placement: compact top-left shell lockup; normal aspect ratio; no stretching/recolouring without an authorised variant. Proposed minimum wordmark width 120px, clear space 12px. These are CRM adaptations, not extracted logo guidelines. Do not place the logo in every content card.

## 5 Colour system

### Observed staging tokens

| Token | Hex | Role |
| --- | --- | --- |
| Brand primary | `#2F1926` | Deep plum; key text, selected navigation and primary action |
| Brand container | `#462E3C` | Plum action/container and secondary dark surface |
| Brand secondary | `#6D5866` | Secondary brand emphasis |
| Brand soft | `#F3D8E8` | Soft brand tint; selection/review context |
| Canvas | `#FBF9F4` | Warm ivory application background |
| Surface lowest | `#FFFFFF` | Main work panels and fields |
| Surface low | `#F5F3EE` | Sidebar and quiet nested areas |
| Surface container | `#F0EEE9` | Table header, subdued group surface |
| Surface high | `#EAE8E3` | Raised neutral emphasis |
| Surface subtle | `#EAE7E1` | Alternate quiet surface |
| Main text | `#1B1C19` | Primary content and numbers |
| Secondary text | `#4E4449` | Metadata and supporting explanations |
| Outline | `#7F7479` | Functional input/control boundary |
| Outline variant | `#D1C3C8` | Decorative panel separators |
| On primary | `#FFFFFF` | Text/icons on deep plum |
| Error | `#BA1A1A` | Error/destructive meaning |
| Error container | `#FFDAD6` | Error background |
| On error container | `#93000A` | Error text on tinted surface |
| Tertiary container | `#2D3922` | Dark olive; functional positive accent |
| Tertiary fixed | `#D9E8C6` | Positive-state tint |
| On tertiary fixed | `#141F0A` | Positive text |
| Focus from later custom CSS | `#8B5A74` | Keyboard focus emphasis |

WordPress default preset colours are not the SAK palette. Do not import the generic vivid purple/orange presets merely because they appear in the page head.

### CRM semantic mapping

| Application meaning | Foreground | Background | Provenance |
| --- | --- | --- | --- |
| Primary button/active navigation | White | `#2F1926` | Observed colours, proposed app mapping |
| Primary hover | White | `#462E3C` | Observed colours, proposed state mapping |
| Secondary action | `#2F1926` | White | Observed colours, proposed mapping |
| Selected row | `#1B1C19` | `#F3D8E8` | Observed soft colour, proposed mapping |
| Neutral status | `#4E4449` | `#F0EEE9` | Observed colours |
| Success/verified | `#2D3922` | `#D9E8C6` | Observed tertiary colours, proposed meaning |
| Error/failed | `#93000A` | `#FFDAD6` | Observed semantic colours |
| Warning/needs attention | `#7A4B00` | `#FFF1D6` | Proposed accessible operational extension |
| Information | `#24496C` | `#EAF1F8` | Proposed operational extension |
| Focus | `#8B5A74` | White or warm neutral | Observed focus colour |

Semantic olive/amber/blue indicate status only. They do not replace plum as the identity colour or copy the screenshots' green branding. Use icon plus text, not colour alone. A positive state must correspond to confirmed evidence, not simply a message received.

### Colour proportions and accessibility

Prefer 80–90% neutral surfaces. Reserve dark plum for navigation selection, primary actions, important headings and small emphases. Avoid an entirely dark sidebar in the default light theme.

Body text pairs must achieve at least 4.5:1; large text at least 3:1; functional boundaries/focus indicators at least 3:1 where required. Decorative panel borders may be softer if grouping does not rely on them alone. Use `#7F7479` for critical field boundaries instead of assuming `#D1C3C8` has adequate functional contrast. Validate every rendered combination, including hover, disabled, chart and overlay states.

Never use white text on the soft plum tint. Do not lower supporting-text opacity until it becomes unreadable. Do not reuse the website's transparent button hover on a light surface with white text.

## 6 Typography

### Families

- **Newsreader**, Georgia, serif: page-level titles, major overview headings and occasional approved brand statements. Use normal weight 400, with 500 only where verified font assets support it.
- **Inter**, Arial, sans-serif: navigation, body text, cards, tables, forms, labels, controls and numeric indicators. Use 400, 500, 600 and selectively 700.
- **System monospace**: technical IDs/debug output only, not everyday enquiry references.

Do not load screenshot fonts or legacy website families. Verify Newsreader is genuinely loaded rather than silently displaying Georgia. Prefer approved locally hosted font assets, font-display swap and only required weights. Source declarations establish the chosen families; font licensing/files must be confirmed before packaging third-party assets. Font files are not included in this kit.

### Observed website scale and CRM adaptation

| Role | Current website source | CRM specification |
| --- | --- | --- |
| Display | Newsreader token 56/64; later homepage display rule clamps up to 64 with 1.08 line height | Reserve 40/48 for rare welcome/overview use; no large display in work queues |
| Main section heading | Newsreader 40/48 with later responsive clamp | Page title Newsreader 32/40 desktop, 28/36 mobile |
| Secondary headline | Newsreader 28/36 | Major section Newsreader 24/32 |
| Small headline | Newsreader 22/30 | Record/section title Inter 18/26, 600 |
| Body | Inter tokens 15/24 and 17/28; later website classes use 16/1.65 and 18/1.65 | Default Inter 15/24; record content 16/26 where longer |
| Small body | Inter token 13/20; later website 14/1.6 | Metadata/table text 14/20 |
| Labels | Inter 11/14 and 13/18 | Field/navigation/control label 14/20; quiet section eyebrow 12/16 |

The family and hierarchy come from SAK. The application scale is a deliberate adaptation, not a claim that the website uses a 32px CRM page title. Do not shrink essential mobile text to legacy 0.7rem values.

### Application type tokens

| Name | Family | Size / line height | Weight | Tracking |
| --- | --- | --- | --- | --- |
| page-title | Newsreader | 32 / 40px | 400 | -0.01em |
| page-title-mobile | Newsreader | 28 / 36px | 400 | -0.01em |
| section-title | Newsreader | 24 / 32px | 400 | 0 |
| panel-title | Inter | 18 / 26px | 600 | -0.01em |
| body | Inter | 15 / 24px | 400 | 0 |
| body-long | Inter | 16 / 26px | 400 | 0 |
| table | Inter | 14 / 20px | 400 | 0 |
| control | Inter | 14 / 20px | 500 | 0 |
| label | Inter | 14 / 20px | 500 | 0 |
| metadata | Inter | 13 / 20px | 400 | 0 |
| eyebrow | Inter | 12 / 16px | 600 | 0.06em |
| metric | Inter | 28 / 36px | 600 | -0.02em |

Use tabular numbers for metrics, financial values and aligned columns. Show currency explicitly, and do not combine PKR and GBP totals. Body and control labels use sentence case. Uppercase is limited to brief eyebrows; no uppercase paragraph text or universally tracked buttons.

## 7 Layout and application shell

### Desktop

- Sidebar: 240px expanded; 72px compact with tooltips and accessible names.
- Canvas: `#FBF9F4`; sidebar: `#F5F3EE`; workspace: white panels.
- App viewport fills the browser. No giant exterior screenshot frame.
- Header: approximately 64px with breadcrumbs/context, search, notifications and account controls as relevant.
- Main padding: 32px at 1280px and above; 24px at intermediate desktop widths.
- Content fills available width up to a proposed 1600px readable workspace. Tables can use full available width; long text remains around 65–75 characters per line.
- Twelve-column desktop grid with 24px gutters. Common detail composition: eight columns for the record and four for next actions/evidence.
- Shell navigates once; inner tabs change the record's content, not the selected top-level module incorrectly.

### Navigation

Recommended groups: Overview; Relationships (Contacts, Enquiries, Clients); Delivery (Matters, Documents, Meetings); Operations (Tasks, Property, Accounts, Staff); Oversight (Decisions, Reports, System health). Show only launched, permitted items; do not fill first release with dead destinations.

AI access is a compact persistent control/status in the header or account area plus a dedicated connection/settings view. Do not add a decorative AI menu with no useful implementation.

Expanded sidebar anatomy: approved product lockup/entity switcher; quick search; grouped navigation; optional actual incident count; account/settings at bottom. No trial countdown, sales upsell or fake plan controls.

### Page anatomy

1. Breadcrumb when it aids context.
2. Page title and one useful explanatory sentence.
3. One primary action and necessary secondary actions.
4. Optional metric row only if it helps the current decision.
5. Search/filter/view controls.
6. Primary work list or record content.
7. Relevant side panel or pagination, not unrelated widgets.

Metric cards should not push the work list below the fold on every page. Contextual record pages usually do not need four global KPI cards.

## 8 Spacing, shape, elevation and motion

### Spacing tokens

Use a 4px base scale: 4, 8, 12, 16, 20, 24, 32, 40 and 48px. Item internals use 8–16px; panel padding 20–24px; section gaps 24–32px. Avoid arbitrary small differences between modules.

### Shape and elevation

| Element | Radius | Boundary/elevation |
| --- | --- | --- |
| Button/input | 6px | Functional boundary or filled primary |
| Small icon container | 6px | Quiet tint |
| Panel/card | 12px | 1px outline variant; usually no shadow |
| Dialog | 12px | Raised surface and subtle overlay shadow |
| Badge/avatar | Pill/circle | Compact shape only |
| Sidebar active item | 6px | Filled plum, no glow |

Application radius values are CRM adaptations. The website includes mixed 4/8/16px and 12px image cards; consolidate them rather than importing every utility. Never nest several large rounded containers around the same table.

Suggested shadows: subtle `0 1px 2px rgb(47 25 38 / 0.04)`; popover `0 8px 24px rgb(47 25 38 / 0.12)`; modal `0 16px 48px rgb(47 25 38 / 0.16)`. Do not use heavy shadow on every card.

Transitions: 120ms colour, 160ms overlay, 200ms drawer. Respect reduced motion. Do not animate charts, numbers or generated text simply to make the system seem busy. Stable layout and honest loading are the priorities.

## 9 Core component specification

| Component | Required design and behaviour |
| --- | --- |
| Primary button | Plum fill, white label, 40px desktop height; clear hover/focus/pending/disabled state; one dominant action per area |
| Secondary button | White/transparent, plum text, visible border; not visually indistinguishable from disabled |
| Destructive action | Error meaning, explicit verb; confirmation/approval follows business authority |
| Icon button | Accessible name, 40px target desktop and 44px touch; tooltip supplementary only |
| Search | Visible label or accessible name; useful scope placeholder; clear/reset; no misleading shortcut hint unless implemented |
| Form field | Persistent label, hint/error association, 40–44px control; 16px mobile input text; required meaning in text |
| Select/combobox | Keyboard usable, clear chosen value, searchable for long staff/service lists |
| Badge | 12–13px readable label, tint plus text/icon; no uppercase-only colour coding |
| Metric card | Short label, 28px numeric value, meaningful period/source/as-of state; click only if it opens a relevant filter |
| Table | 44px header, 52–56px default rows; sticky header where helpful, right-aligned amounts, readable overflow and pagination |
| Contact card | Name/type, essential channels, related matter count and next action; no invented commercial value or satisfaction |
| Tabs | Underline or subtle segmented style; proper selected state/keyboard behaviour; concise count only when real |
| Filter bar | Search, relevant filters, clear-all and visible active filters; wrap at narrower widths |
| Timeline | Actor/source, factual action, timestamp, linked evidence and status; distinguish web/Claude/ChatGPT/background actions |
| Drawer | 480–560px desktop width, title/context and explicit close; full-width mobile; does not hide unsaved-state warnings |
| Modal | 480–640px normal width; labelled heading, focus trap/restore, clear safe exit; explicit sensitive action details |
| Toast | Brief confirmation with action reference; not the sole location of an error or important approval |
| Inline notice | Explain what happened, what is affected and the permitted next step; preserve record content |
| Document row | Type/name/version/readiness, source and permitted open/download; distinguish receipt from acceptance |
| Calendar event | Legible meeting name, time/timezone and proposed/confirmed state; accessible list alternative |

Clickable rows must have an accessible link/action; nested controls must not accidentally open the record. Selected items need a visible selection count and scoped batch actions. No bulk send/closure default in the first release.

## 10 View recipes for the full CRM

### Overview and management

Prioritise actionable counts: needs assignment, awaiting response, overdue follow-up, decisions needed. Then show the exception/work queue. A secondary column may show confirmed upcoming meetings and integration coverage. Avoid revenue widgets until financial evidence is available.

### Enquiries

Default table columns: reference, contact/service, stage, owner, next action/due, source and integration status. Search/filter above it. Create enquiry opens a concise form/drawer. Detail shows original request, confirmed information, next action and audit/evidence. Avoid a three-column contact-card wall for hundreds of enquiries.

### Contacts and clients

Offer table and optional card views. Distinguish contact identity from instructed client relationship. Display useful channels and related enquiries/matters with permissions. Use initials where no genuine profile photo is available; do not generate client faces.

### Communications

Conversation list, selected message thread, related-record context panel. Show original message chronology and captured coverage. Draft composer explicitly says Draft. Send controls exist only under the approved permission/workflow. Staff assignment prevents conflicting ownership; delivery states are factual.

### Documents

Checklist/readiness at record level, file rows with version/source and a preview panel. Long filenames wrap or have explicit access to full text. A successful upload is not legal acceptance or filing. Failed uploads remain visible with recovery actions.

### Meetings

Calendar plus agenda list. Proposed availability and confirmed bookings have distinct labels. Timezone always visible in a meeting context. Avoid importing the reference's GMT+6 example; use the user's selected timezone and show calendar source.

### Agreements and finance

Versioned proposal/agreement table; approval panel with exact scope/version. Financial views separate claimed, expected, verified and unmatched states. Amounts use correct currency/entity and no mixed-currency summary. A screenshot or chat claim must not produce a green Verified badge.

### Matters

Matter header: reference, client/service, owner, supervisor, stage and confirmed deadline. Tabs: overview, documents, work, communications, agreements/payments when permitted, review and history. Side panel: next action, readiness and pending decisions. Draft/legal-review status is explicit.

### Decisions and system health

Decision list with evidence, authority and version. Health view shows provider connection, last successful sync, pending/failed work and monitored scope. Disconnected, unauthorised, stale and failed are different states. Do not represent an installed connector as a successful live connection.

### Property, staff and external portal

Reuse the same shell and record patterns, with domain-specific fields and permissions. Restricted HR/financial fields are absent for unauthorised viewers. External portal uses a smaller navigation scope and approved fields; never mirror internal notes or management actions.

## 11 Claude and ChatGPT interface rules

AI clients keep their own native conversation styling. SAK branding applies to any SAK-provided app widget, result card or linked web view; do not attempt to recolour Claude/ChatGPT itself. A text/tool integration remains complete even without a custom embedded widget.

Every action result should identify: operation; affected record/reference; actor/source; succeeded/pending/failed/needs review; what changed; next action; supporting evidence link. Use exact business states. Display no artificial “AI confidence” meter unless its definition and reliability have been accepted.

In the CRM history, show “Updated through Claude”, “Updated through ChatGPT”, “Updated by staff” and “Background check”, with factual timestamps and actor identity. Do not make a chat transcript the authoritative audit record.

Sensitive approval presentation shows the exact proposal, relevant version, evidence and authorised action. Suggested content is visibly marked Draft or Proposed. A connection badge includes actual verified state and last successful use/check; avoid fake green online dots.

## 12 Charts and data presentation

Choose charts only for a defined management question. Bars compare service/source volume; lines show trends over a stated period. Provide labels, units, legend, accessible table and missing-data state. Use consistent categorical assignments, not red/green success meanings for arbitrary sources.

Suggested categorical colours: primary plum `#462E3C`, secondary `#6D5866`, dark olive `#2D3922`, approved info blue `#24496C`, warning amber `#7A4B00`. Test colour distinction and use labels. Do not use gradients that fade values away, fictitious trend percentages or gauge segments with no defined denominator.

Show “No data captured” or “Source unavailable”, not zero when data is unknown. Exclude test records from real conversion statistics. Charts may appear only when their underlying module/source exists.

## 13 Responsive and accessible behaviour

| Width | Shell | Content adaptation |
| --- | --- | --- |
| 1280px and above | Expanded 240px sidebar | Four metric columns; main/supporting split where useful |
| 1024–1279px | Expanded or compact by available work width | Two/four metrics as space allows; avoid cramped tables |
| 768–1023px | Compact sidebar or accessible navigation drawer | Two metric columns; stack detail side panel |
| Below 768px | Navigation drawer, compact header | Single/two summary cards, stacked forms; essential columns or list alternative |

Test at 1440, 1280, 1024, 768 and 390px, plus 200% text zoom. Breakpoints are proposed application rules, not an exact copy of Elementor settings. Do not disable zoom or globally hide scrollbars as the staging stylesheet does.

On mobile, preserve identity, owner, stage, next action and accessible actions. Secondary table columns may be configurable or available in details. Use a bounded horizontal table scroll when comparison needs it; do not squeeze all columns to unreadable text. Show an accessible label/cue that more columns exist.

Use visible focus, semantic headings, labelled fields, properly associated errors, keyboard-accessible menus/tabs and focus restoration. Do not put essential content only in hover tooltips. Provide reduced-motion support and enough touch target spacing. Announce saved/failed results appropriately without excessive live-region chatter.

Urdu/RTL is a future deliberate extension, not automatic from English Inter. When enabled, choose an approved Urdu-capable family, logical spacing and RTL layouts; do not silently add an unrelated typography system now.

## 14 Empty, loading, error and trust states

| State | Presentation |
| --- | --- |
| Empty module | Explain what is not present and one permitted next action |
| Empty filtered result | Explain no matches, preserve filters and offer clear/reset |
| Loading | Stable-size skeleton or local progress; no fake numeric content |
| Saving | Disable repeated submission appropriately; preserve user input |
| Queued integration | Show queued/pending state and operation reference |
| Failed integration | Show affected action, safe retry/review and original record |
| Unknown external outcome | Show needs reconciliation; do not encourage duplicate recreation |
| Restricted access | Explain access boundary without leaking record details |
| Stale record | Show last checked/as-of timestamp and reconciliation option |
| Draft/AI extraction | Identify origin and review state; corrections remain traceable |
| Verified/approved | Display only with supporting authority/evidence |

## 15 Implementation kit and reuse

The accompanying `brand/tokens.css` and `brand/tokens.json` contain the observed core colours plus explicitly identified CRM extensions and sizing rules. They are a portable starting point, not a wholesale copy of WordPress CSS.

Use CSS variables/component variants rather than raw hex values scattered through JSX. Choose one accessible component foundation and style it consistently. Core primitives should support buttons, fields, navigation, tables, badges, panels, drawers and dialogs. Add domain recipes without duplicating the primitives.

Token categories: brand, surface, text, border, semantic status, focus, typography, spacing, shape, elevation and motion. Prefix app variables with `sak-` to avoid clashing with WordPress or vendor widgets. Do not import the staging utility bundle, legacy CSS, invisible scrollbars, all Elementor fonts or JavaScript into SAK OS.

Create an internal component showcase with real font-loading checks and examples of all states. No unsupported production capability may be made to look functional through a mock display.

## 16 Antigravity implementation instructions

Read DESIGN.md alongside the existing project instructions before UI work. Treat it as the visual authority; PRD.md remains the business authority and TASKS.md the release-gate authority. Do not mark manual acceptance on the owner's behalf.

1. Load tokens and actual approved fonts before designing new pages.
2. Implement shell and reusable primitives for the current milestone only.
3. Build list/detail/form states with fictional fixtures, then connect actual backend operations.
4. Ensure Claude/GPT-originated changes render identically in the UI and audit history.
5. Test empty/loading/failure/restricted/stale states, not only a filled dashboard.
6. Test responsive behaviour and keyboard navigation.
7. Compare against the reference layout principles and the SAK token system, not screenshot green/font values.
8. Record visual/manual review evidence and remaining limitations.

Do not modify the staging or live website to implement this CRM design. Existing source inspection here is read-only. Never edit barristerchamber.co.uk as part of the kit.

## 17 Design acceptance gates

### Automated checks

- [ ] Token definitions have unique names and expected values; JSON/CSS source mapping stays consistent.
- [ ] Font-loading and font-family tests detect unintended fallback in the tested browser.
- [ ] Text/functional contrast checks cover actual state combinations.
- [ ] Accessibility checks cover labels, keyboard focus, dialogs, tabs and tables.
- [ ] Responsive screenshots cover representative list/detail/form/decision views at agreed widths.
- [ ] UI journey tests cover successful, pending, failed and restricted operations.
- [ ] No fabricated metrics, inaccessible placeholder actions or unapproved real client imagery enters fixtures.

### Manual checks

- [ ] Mahad confirms SAK plum/ivory and Newsreader/Inter match the chosen source direction.
- [ ] A staff user identifies owner, state, next action and source evidence without explanation.
- [ ] Navigation selected item, heading and content agree.
- [ ] Essential content works at 200% zoom and 390px width.
- [ ] Keyboard-only user completes intake, record update and a permitted review journey.
- [ ] Long names/references/filenames and PKR/GBP/timezone values remain understandable.
- [ ] Claude/GPT actions are visible with accurate state and provenance.
- [ ] Every claimed verified/approved/sent/connected state has supporting system evidence.

## 18 Non-negotiable visual exclusions

No screenshot sage branding. No substituted typography. No arbitrary purple/blue gradients, glass panels, dramatic hero images, huge greeting sections, fake online dots, decorative AI sparkles, tilted operational screens, oversized pill cards or unexplained statistics. No subscription upsells in the internal CRM. No hidden navigation destinations pretending unbuilt modules exist.

The first release should look like a deliberate part of the full SAK OS: a coherent shell, useful enquiry list, clear detail view, concise form, honest AI connection state and activity history. Future modules reuse those decisions.

## 19 Calculated token contrast verification

The following ratios were calculated from the exact opaque hex values in this kit. These are token checks, not certification of a rendered application. Font loading, opacity, image backgrounds, overlays and every component state still require browser validation.

| Foreground | Background | Contrast | Minimum | Result |
| --- | --- | --- | --- | --- |
| text | surface | 17.12:1 | 4.5:1 | Pass |
| text-secondary | surface | 9.35:1 | 4.5:1 | Pass |
| text-secondary | canvas | 8.88:1 | 4.5:1 | Pass |
| on-primary | brand-primary | 16.31:1 | 4.5:1 | Pass |
| on-primary | brand-container | 12.23:1 | 4.5:1 | Pass |
| text | brand-soft | 12.88:1 | 4.5:1 | Pass |
| success | success-bg | 9.48:1 | 4.5:1 | Pass |
| error-text | error-bg | 7.24:1 | 4.5:1 | Pass |
| warning | warning-bg | 6.64:1 | 4.5:1 | Pass |
| info | info-bg | 8.21:1 | 4.5:1 | Pass |
| focus | surface | 5.51:1 | 3:1 | Pass |
| focus | canvas | 5.24:1 | 3:1 | Pass |
| border-control | surface | 4.49:1 | 3:1 | Pass |

The decorative border `#D1C3C8` on white is approximately 1.70:1. It must not serve as the only essential interactive boundary.
