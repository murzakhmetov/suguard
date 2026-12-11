# Fonts for the painted textures

The texture scripts draw their labels with these files only (`common.font()`), so the
textures do not depend on the fonts installed on the build machine.

| File | Used for | Source | Licence |
|---|---|---|---|
| `LiberationSans-Regular.ttf`, `LiberationSans-Bold.ttf` | silkscreen, chip markings, sensor and battery labels | Liberation Fonts 2.1.5, unmodified | OFL 1.1, `LICENSE-Liberation.txt` |
| `DejaVuSansMono.ttf` | battery label | DejaVu 2.37, unmodified | Bitstream Vera / public domain, `LICENSE-DejaVu.txt` |
| `Inter-{Regular,Medium,SemiBold,Bold}-subset.otf` | ESP32 module marking | Inter 4.0, subset to printable ASCII | OFL 1.1, `LICENSE-Inter.txt` |
| `WenQuanYiZenHei-subset.ttf` | Chinese line of the ESP32 marking | WenQuanYi Zen Hei 0.9.45 (`wqy-zenhei.ttc`, face 0), subset | GPL 2 with font embedding exception, `LICENSE-WenQuanYi.txt` |

Liberation is kept whole: its licence reserves the name "Liberation", which a subset could
not keep. The subsets were made with fontTools 4.69 and render pixel-identically to the
full fonts for the characters they hold:

```bash
for w in Regular Medium SemiBold Bold; do
  pyftsubset Inter-$w.otf --unicodes=U+0020-007E --name-IDs='*' --name-languages='*' \
    --name-legacy --notdef-outline --output-file=Inter-$w-subset.otf
done
# the marking, plus the reference characters FreeType's auto-hinter measures for Han
# (the font has no hinting of its own; without them the hinting of the marking changes)
pyftsubset wqy-zenhei.ttc --font-number=0 --layout-features='*' --name-IDs='*' \
  --name-languages='*' --name-legacy --notdef-outline --output-file=WenQuanYiZenHei-subset.ttf \
  --text='乐鑫信息科技（上海）股份有限公司田囗他们你來們到和地对對就席我时時會来為能舰說说这這齊军同已愿既星是景民照现現理用置要軍那配里開雷露面顾个为人以個大有主些因它想意生當看着者自著裡过还进進過道還'
```

A character outside a subset renders as a box: add it to the subset when a marking changes.
