# NASA data census deck

"Two surveys of whether NASA's archive can be virtualized": a five-minute
overview of two projects, written for people planning a census of NASA data.
It is a [Slidev](https://sli.dev) deck in the same style as
`../coda-presentation/`.

- [EarthDataVirtualizabilityScore](https://github.com/alex-s-gardner/EarthDataVirtualizabilityScore)
  grades 86 collections on the layout of their bytes.
- [virtual-zarr-coverage](https://github.com/NASA-IMPACT/virtual-zarr-coverage)
  surveys every cloud-hosted collection and records which features each one
  requires.

Each slide has a one-sentence title that states its point, one figure or
table, and a sentence or two under it.

```sh
npm ci
npm run dev        # http://localhost:3030
npm run build      # static site in dist/
npm run export     # slides.pdf, needs `npx playwright install chromium` once
```

## What is where

| File | What |
|---|---|
| `slides.md` | Every slide, with speaker notes in HTML comments. The notes say which file each number comes from. |
| `scripts/figures.py` | Draws the four figures. The numbers are written out at the top, each with its source. |
| `public/figures/` | The figures the script writes. |
| `styles/index.css` | The look. The first part is a copy of `../coda-presentation/styles/index.css`; the rules at the end size tables, titles and figures. |
| `components/Figure.vue` | An image from `public/`. A copy of the one in `../coda-presentation/`. |
| `package.json`, `package-lock.json` | The same dependencies as `../coda-presentation/`. Only the package name differs. |

## Changing a number

The numbers were copied by hand from the two repositories on 4 December 2026:
EarthDataVirtualizabilityScore at commit `2ff85e8`, and virtual-zarr-coverage
as of its Earthdata authentication change, which was not merged when the
deck was written. The two slides that draw on it mark the project's name with
an asterisk; remove the asterisks and their footnotes once it is merged.

For a number in a figure, edit it at the top of `scripts/figures.py` and run,
from the repository root:

```sh
uv run python decks/nasa-data-census/scripts/figures.py
```

Then change the figure's alt text, the sentence under it and the speaker note
in `slides.md` to match.

The table on the fourth slide is the example in the virtual-zarr-coverage
README. It is from a small test and is not a survey result. Replace it when
that project publishes results for all collections.

To use a screenshot in place of a figure, put the image in `public/figures/`
and name it in the slide's `<Figure src="figures/...">`.
