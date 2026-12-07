# Language packs

A language pack adds a map language to RE1 HD Annotated Map without changing the mod. It is one file,
`RE1HD.AnnotatedMap.<code>.lang`, that players put in `scripts/` next to the mod and choose with `Language=<code>` in
`scripts/RE1HD.AnnotatedMap.ini`. In game, the `\` key switches between English and the pack. The official Korean pack (`ko`) is made the same way:
`python tools/langpack.py export -o RE1HD.AnnotatedMap.ko.lang`.

The map text is drawn as images ahead of time, so the pack holds images that you render with your font. The tool
renders them for you, so you only need to provide the translated text and a font.

## Compatibility

- Each text is matched by its English wording and place, not by its position in the mod's tables. A pack keeps
  working with later versions of the mod.
- A text that is new in a later version, or whose English changed, shows in English until you rebuild the pack.
- The mod checks the file when the game starts. A damaged file, or a pack in a format newer than the mod can read, is
  ignored and the reason is written to `scripts/RE1HD.AnnotatedMap.log`. The map then shows English.

## What you need

- This repository (Code → Download ZIP, or `git clone`) and Python 3.10 or newer.
- Pillow with **raqm** (complex text layout). Without raqm, marks above and below letters (Thai vowels and tone
  marks, for example) are placed wrongly, so the tool refuses to build unless you pass `--allow-basic-layout`.
  Pillow's own wheels include raqm, but it only works when the FriBiDi library is installed
  ([Pillow installation notes](https://pillow.readthedocs.io/en/stable/installation/building-from-source.html)).
  - Linux or WSL on Windows (simplest on Windows): `sudo apt install libfribidi0`, then `pip install pillow`.
  - macOS: `brew install fribidi`, then `pip install pillow`.
  - Windows without WSL: `fribidi.dll` (or `libfribidi-0.dll`) must be in a folder Windows searches for DLLs, such as
    the Python folder.
  - Check: `python -c "from PIL import features; print(features.check('raqm'))"` must print `True`.
- A font that covers your language and allows embedding in rendered images (for example an OFL font such as Sarabun
  or Noto Sans Thai). A bold weight is optional; it is used for the key names in the legend.

## Steps

```
pip install pillow
python tools/langpack.py template --language th -o th.json
```

1. Translate the values in `th.json`. Leave a value empty to keep that text in English.
   - Keep `[0]`–`[9]`, `[H]`, `[~]`, `[\]` and `%` out of your text. The tool adds them back.
   - Room and item names wrap at a space when they are long. To choose the line break yourself, put `\n` in the
     value. Languages that do not separate words with spaces usually need this for long names.
   - `LANGUAGE: ENGLISH` is the legend row that names the current language, for example `ภาษา: ไทย`.
2. Build the pack:
   ```
   python tools/langpack.py build th.json --font Sarabun-Medium.ttf --bold-font Sarabun-Bold.ttf -o RE1HD.AnnotatedMap.th.lang
   ```
   `--scale 1.1` draws the text 10% larger than English if your script looks small at the same size. The tool lists
   any strings it does not know (left over from another version).
3. Test it: copy the file into the game's `scripts/` folder, set `Language=th`, start the game and open the map. Check
   the log for the `language pack th:` line, then check the room names (all floors), the legend, item names (`H`) and
   key items.

Room names are placed again for your text, so they avoid each other in your language too. If a room name does not
fit, shorten it or add a `\n`.

## Sharing a pack

You may publish your pack yourself (the mod's MIT license applies to the tool). Include your font's license if it
requires one for rendered images. Tell players which mod version you tested.

## File format

Described at the top of `tools/langpack.py`, and read by `src/langpack.h`.
