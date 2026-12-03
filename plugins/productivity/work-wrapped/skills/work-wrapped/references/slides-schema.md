# slides.json schema

```json
{
  "title": "<First name>'s <Company> Wrapped <YEAR>",
  "brand": { "name": "<Company>", "accent": "#RRGGBB" },
  "slides": [ { "type": "cover", "theme": "brand", ... } ]
}
```

`brand.name` shows in the top bar when there is no logo (max 40 characters). `brand.accent` is
optional; when it is a valid `#RRGGBB` the deck gains two extra themes, `brand` (accent
background) and `brand-dark` (dark background, accent highlights), and the default rotation
starts with them. Pass a logo file to `build.py --logo` rather than putting a path in this file.

Every slide: `type`, optional `theme` (`brand brand-dark green mint blue sky amber sand red lilac dark light`; defaults rotate, keep neighbours different), optional `kicker` (small mono label), optional `joke`, optional `duration` (seconds; default 7, top5/summary 9, suspense 10).

| type | fields | notes |
|---|---|---|
| `cover` | `title`, `sub` | opener |
| `stat` | `value` (number counts up, or string), `prefix`, `suffix`, `label` | one huge number |
| `top5` | `title`, `items: [{name, value, note}]` | reveals 5 to 1 |
| `suspense` | `setup`, `reveal`, `label` | drumroll, reveals on tap or after 4s |
| `bars` | `title`, `labels[]`, `values[]`, `highlight` (index), `axis` (3 labels) | e.g. 24 hours, 12 months |
| `quote` | `quote`, `meta` | most-reacted message etc. |
| `persona` | `name`, `monogram` (1-2 chars), `tagline`, `traits[]` | personality reveal |
| `meme` | `template`, `texts[]`, optional `title`, `fontScale` | a real meme template image with your captions (see below) |
| `feed` | `title`, `posts:[{text, meta}]` (max 4) | stacked quotes or highlights |
| `versus` | `title`, `left:{value,label}`, `right:{value,label}` | head to head |
| `summary` | `title`, `stats:[{value,label}]` (6), `top:{title, items[5]}`, `footer` | final share card |

Keep strings short: titles under ~45 chars, notes under ~40, jokes under ~25 words. Numbers as numbers so they format and count up.

`build.py` refuses to build when any string looks like an email address, token, key or other
secret, and names the field. Rewrite that field rather than working around the check.

## Meme templates (`assets/memes/`, from imgflip)

| template | texts, in order |
|---|---|
| `drake` | [rejected, preferred] |
| `expanding-brain` | [4 ideas, smallest brain first] |
| `distracted-boyfriend` | [the new shiny thing, the person, the neglected thing] |
| `two-buttons` | [left button, right button, sweating person] |
| `gru-plan` | [step 1, step 2, step 3, the bad realisation] (4th panel shown once) |
| `change-my-mind` | [the hot take on the sign] |

Never draw a meme yourself; only use these images. To add one, save the imgflip jpg into `assets/memes/<name>.jpg` and add its text boxes to `MEMES` in `assets/template.html`.

Style rules: use the template's colour tokens and the brand accent only, no emoji anywhere in slide text.
