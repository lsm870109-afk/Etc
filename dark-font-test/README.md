# NBA Live 06 dark font test

This folder contains experimental dark charcoal copies of the supported FFN files.

- Source copies are kept unchanged in `common/` and `korean/`.
- Only the BGRA texture RGB channels were changed to (24, 24, 24) for pixels with non-zero alpha.
- Alpha values, glyph metrics, character tables, headers, and file sizes were preserved.
- The two Body12 source files were byte-identical and produce the same dark variant.
- `HelvMd17.ffn`, TTF files, and PFR files are not included; they use formats not yet processed in this pass.

These files are experimental and have not been tested in-game. Back up the game's original font files before replacing anything.
