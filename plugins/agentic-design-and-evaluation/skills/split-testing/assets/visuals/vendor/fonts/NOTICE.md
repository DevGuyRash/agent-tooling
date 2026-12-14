# AV Sans (embedded report typeface)

Every report embeds `av-sans.woff2`, a subset of **Adwaita Sans 4.001** (git 9221beed3), which is derived from **Inter** and published by the GNOME project.

| Item | Details |
| --- | --- |
| Upstream | https://gitlab.gnome.org/GNOME/adwaita-fonts (Adwaita Sans), https://github.com/rsms/inter (Inter) |
| Copyright | Copyright (c) 2016 The Inter Project Authors; Copyright (c) 2015-2025 Renzhi Li; Copyright (c) 2025 Jamie Gravendeel; Copyright (c) 2025 Florian Müllner |
| License | SIL Open Font License 1.1, in `LICENSE` beside this file. No Reserved Font Name is declared. |
| What was kept | The roman variable font with its optical-size axis (14–32) and weights 400–700; Latin, Latin-1 and the punctuation, arrows, currency and maths signs reports print; the features `tnum`, `pnum`, `zero`, `case`, `frac`, `ss01`, `cv11`, kerning and ligatures. |
| How it was made | `python3 -I make-font.py AdwaitaSans-Regular.ttf`, recorded with both digests in `integrity.json`. |

The subset keeps the font's copyright and license records (name table entries 0, 13 and 14). The embedded stylesheet includes the full copyright notice and license. The reader's system fonts supply characters outside the subset, including CJK, Arabic, Hebrew and emoji.
