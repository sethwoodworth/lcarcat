# LCARS References

What outside sources say about LCARS, where they disagree, and which way
lcarcat went. Collected 2026-12-11 while choosing the shapes in the dashboard
shape epic (`lcarcat-2cc.9`).

The rules live in `docs/lcars-design.md`. The visual target for each shape is
`docs/lcars-gallery.html`. Measured numbers from canon props come from
`docs/elbow-measurement.md`. This file records the evidence behind those
choices, so the next decision does not start from a web search.

**There is no canonical LCARS spec.** Michael Okuda never published design
rules. Every source below is a fan or developer reading the screen, and they
disagree. Where they conflict, our own measurements of production references
(`references/`) win. Where there are none, a source's claim is a starting
point, not a rule.

---

## Sources

| Source | What it is | Good for |
|--------|------------|----------|
| [Nishargo/lcars-web-design](https://github.com/Nishargo/lcars-web-design), especially [`references/design-system.md`](https://github.com/Nishargo/lcars-web-design/blob/main/references/design-system.md) | A CSS implementation that sets out "Okuda's design grammar" | Button columns, half-pills, two-tone bars, the palette-by-year list |
| [LCARS-ESP32 design guide](https://github.com/dorofino/LCARS-ESP32/blob/main/LCARS_DESIGN_GUIDE.md) | Rules for a 320×170 embedded display | Exact pixel proportions at small size, data cascade, progress bar, gauges |
| [LCARS Rules (like.audio)](https://like.audio/20260708/lcars-rules/) | A vocabulary essay | Names: arm, hand, wrist, fingers, spine, foot, seam, armpit, elbow pit; a ladder of radii |
| [dlcars issue #53](https://github.com/adejong5/dlcars/issues/53) | A feature proposal for an LCARS dashboard | The bracket frame around an image |
| [CRAN `lcars` package](https://cran.r-project.org/web/packages/lcars/lcars.pdf) | R/Shiny LCARS widgets | "Sweep" as an S of two elbows (from the search summary only; the PDF did not extract) |
| [Okudagrams, part II (wrathofdhanprops)](https://wrathofdhanprops.blogspot.com/2018/06/okudagrams-part-ii-creating-24th.html?m=1) and the rest of that series | A prop maker's history of the TNG panels | How the physical panels were built and lit |
| [/Film on Picard's tech](https://www.slashfilm.com/1326188/star-trek-picard-historical-approach-updating-the-next-generations-tech), [Dave Blass on updating LCARS](https://dailystartreknews.com/read/production-designer-dave-blass-talks-about-designing-the-titan-and-updating-lcars) | Production interviews | Picard-era differences (colour and display, not geometry) |
| [ha-lcars](https://github.com/th3jesta/ha-lcars) | A Home Assistant theme | Credits thelcars.com for colours and Antonio for type; includes a Lower Decks theme |
| [Wikipedia: LCARS](https://en.wikipedia.org/wiki/LCARS) | Overview | Origin: Roddenberry asked for panels without much activity |

---

## Their words and ours

The sources name the same shapes differently. Use the lcarcat term in code and
docs; this table exists so a source can be read without guessing.

| Source term | Source | lcarcat term | Notes |
|-------------|--------|--------------|-------|
| arm | like.audio | bar | |
| hand | like.audio | cap | A bar end rounded on its outer side only |
| armpit | like.audio | — | A square, unrounded join between two pieces. Not adopted; see rule 4, no T junctions |
| elbow pit | like.audio | inner fillet | The concave inside curve of an elbow |
| spine | like.audio | stem / rail | |
| foot | like.audio | foot | Adopted |
| wrist | like.audio | wrist | Adopted |
| seams | like.audio | seam | Adopted. Theirs is 10px; ours is one whole cell |
| fingers | like.audio | — | A tab row, rounded at the outer end. Considered and skipped (gallery B1) |
| free-standing pill | like.audio | pill | Theirs is a non-interactive label, and so is ours when it stands free |
| button column | Nishargo | button column | Adopted |
| pill-l / pill-r, half-pill | Nishargo | half-pill | Adopted |
| sweep | CRAN `lcars` | sweep | ESP32 uses "sweep" for a bar-extending animation instead |
| bracket | dlcars #53 | bracket frame | CRAN uses "bracket" for a content card instead |
| data cascade | ESP32 | data cascade | |

---

## Proportions the sources give

These are pixel figures for browsers and small displays, not cell figures. They
are useful as ratios. They do not override our measurements.

| Source | Figures |
|--------|---------|
| ESP32 (320×170 screen) | sidebar 34px, elbow radius 16px, top bar 18px, bottom bar 16px, gap 3px; content area 264×130 |
| Nishargo | bar height 90px (min 48), column width 150px (min 96), gap 8px; elbow outer 70/50px elliptical, cutout about half |
| like.audio | radius ladder 44/40/30/25/16/15/12/10/8px; seams 10px; spine 45px; wrist 45→26px |

What we measured instead, on five elbows from production references:
`R_outer` = the thick arm's width and `R_inner` = 0.48 × `R_outer`, always
circular (`docs/lcars-design.md` rule 3; method in `docs/elbow-measurement.md`).

---

## Where they disagree, and what lcarcat does

1. **Pill radius.** Nishargo and ESP32 use half the height. like.audio uses a
   fixed ladder. *lcarcat:* a cap is a half-height semicircle (`make_cap`).
2. **Inner corner radius.** like.audio and Nishargo put it at about half the
   outer. ESP32 makes it equal to the outer. *lcarcat:* 0.48 × outer, measured.
   The half-outer camp is closer.
3. **How a bar ends.** ESP32 says every bar ends in a semicircle, but also draws
   flat ends where bars meet elbows. Nishargo rounds one end. like.audio joins
   pieces square. *lcarcat:* each end is a cap, an elbow or flat (`End` in
   `dashboard/segments.py`), and never a T junction.
4. **Are pills buttons?** like.audio: the free-standing pill is a label, and
   clickable things are fingers. Nishargo: pills are buttons. *lcarcat:* a
   free-standing pill is a label. Clicks go to rail blocks, chips and button
   columns that carry an `action`.
5. **Motion.** Nishargo says panels snap and never ease. ESP32 staggers eased
   reveals. *lcarcat:* no tweening; the screen redraws on a tick.
6. **Red.** Nishargo keeps red for alerts only. Its own design system also uses a
   red family as the Operations department colour. *lcarcat:* `RED_ALERT` means
   something needs a person (e.g. a PR with changes requested).
7. **Era palettes.** The sources disagree on hue: Lower Decks is vivid purple and
   magenta to ESP32, but orange-forward to Nishargo. *lcarcat:* undecided.
   `lcarcat-2cc.9.4` should take sampled values (thelcars.com, via ha-lcars)
   over either description.

---

## Eras

- **TNG.** The panels were static backlit film negatives and gels behind
  plexiglass, under a quarter-inch sheet of smoked plexi that darkened the
  colours. Most apparent motion was "faux animation": polarised film over a
  rotating disc. Real animation was added in post-production, or on CRTs in the
  films, which was too costly for the series. Practical upshot: the canon look
  is mostly still. Motion should be rare and small.
- **Palette by year** (Nishargo): 2357 sparse and golden; 2369 adds blue and
  purple for data; 2375 and 2379 cooler and denser. lcarcat's palette is roughly
  2369.
- **DS9** is Cardassian (ovals, copper), not LCARS. **Voyager** is bluer.
  **Nemesis** is cool blue.
- **Picard.** Graphics were animated on HD monitors. For season two, Okuda and
  Doug Drexler supplied original 1990s assets, and some green was added so they
  matched how the old panels looked on TV. No source describes Picard-era
  geometry, only colour and medium.
- **Lower Decks** has its own palette, which the sources disagree on (above).

---

## Gaps

- No source gives sweep geometry. Our sweep is defined by its parts (two of our
  elbows and a bar), not by a reference.
- No source describes the double elbow as a named shape; the bracket frame is
  the nearest.
- The CRAN `lcars` PDF could not be read; only its search summary was used.
- thelcars.com itself was not reached. Colour values credited to it come second
  hand, via ha-lcars and a GitLab project.
