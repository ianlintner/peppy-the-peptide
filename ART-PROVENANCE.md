# Artwork production record

The original Peppy reference was supplied by Ian Lintner. The selected course illustrations were generated using fal `google/nano-banana-2.1/edit` with the original and an approved classroom image as references, 1K output, 4:3 aspect ratio, one output per request, and editable dialogue kept outside the pixels. Peppy's fixed traits: seven linked colored spheres including a sky-blue winking head, white lab coat and gloves, and red sneakers.

- Foundation: three selected from four outputs. The first sequence comparison changed bead *composition* instead of only the order; a targeted correction made the same colors appear in two orders.
- Signal cast: two selected from two outputs. The two-envelope art is symbolic; a doorway and motion lines do not describe actual hormone entry or transport direction.
- Endogenous GLP-1: two selected from two outputs. The green envelope and receptor are symbols, not structures.
- Hormone ≠ medicine: two selected from three outputs. The first comparison placed the receptor closer to one envelope and was rejected; a targeted edit centered the fixed receptor between both.

**Nine selected panels from eleven outputs** overall. The six new panels used seven outputs; fal's published representative 1K/two-reference rate is around $0.044 per output before thinking-token variation, so this is an estimate rather than a statement of actual billed spend. The current production key cannot read fal's Admin usage API (HTTP 403). The private prompt/QA manifest stays outside Git in `.art-drafts/`, and the key is never in public source or client code. New lessons get a storyboard and exact controlled variable before any paid call. One initial generation plus at most one targeted correction per panel; otherwise substitute a deterministic diagram or defer. See [PLAN.md](PLAN.md).

## Vector Peppy (`site/assets/peppy.svg`, `site/games/ui/`)

The layered SVG Peppy used by the games is a **hand-built vector derivative** of the supplied reference (`peppy-original.jpg`) and the approved classroom image. It was drawn as code by a human-directed coding agent session under Ian Lintner's direction: no image generation was used, no pixels were traced or copied from the AI-generated panels, and every shape is a hand-written path or primitive in `site/games/ui/peppy-svg.js` (`scripts/build-peppy-svg.mjs` regenerates the standalone file). Like the other Peppy art, it is **excluded from the MIT code license** and reserved by its rights holder. Final wording of this record and of `site/rights.html` is **pending Ian's review**; nothing here is a legal conclusion about authorship or protectability.

Only optimized selected WebP files and the user-supplied source image are published. Code is MIT; art is excluded and reserved subject to applicable rights. AI-generated imagery can have limits on copyright protection.

## Observatory models and posters (`site/observatory/models/`, `site/observatory/posters/`)

Three GLB models and three WebP posters of GLP-1 structures, produced by the Peppy studio molecule pipeline (PP-STUDIO1, handoff checksums verified before import) from public coordinates in the RCSB Protein Data Bank: 1D0R (peptide alone), 3IOL (peptide with the receptor's outer domain) and 6X18 (peptide in the full receptor; partner proteins hidden). Colors and the dark grid background are symbolic styling, not data. Camera poses come from the studio's `observatory_cameras.json`. Per-stop credit and a link to each RCSB entry are on the page. The studio render has no embedded textures; model sizes are 0.15, 0.29 and 0.74 MB. The licensing wording for the derived models and posters awaits the site owner's review; until then they follow the same "art reserved" stance as the other Peppy visuals.
