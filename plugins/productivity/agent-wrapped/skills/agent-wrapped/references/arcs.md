# Deck arcs

Pick the arc for the role the user gave in the quiz, then drop any slide you have no data for.
Every arc opens with a `cover` and a tenure `stat` (from HR, or the first activity of the year)
and closes with a `summary` share card. Spread 4-6 `meme` slides and at least 3 `suspense`
reveals through the middle, and alternate themes so no two neighbours share a colour.

Aim for 20-36 slides depending on how many sources returned data. A deck of 20 strong slides
beats 36 thin ones.

## Agent mode

For an "Agent Wrapped" built from local Claude Code and Pi history (plus `gh` if signed in):
cover naming the harnesses, total prompts `stat`, fresh tokens `suspense` with a comparison
(about 780k tokens per copy of War and Peace), Claude Code vs Pi `versus` or
`distracted-boyfriend` meme if both were used, top models `top5`, top tools, subagents and
projects `top5`, prompts by hour `bars`, a "thanks" vs "please" `drake` meme, prompter
`persona`, prompting age `suspense`, shortest prompts `top5`, optional GitHub slides, summary.
At least 3 memes and 2 suspense reveals; 15-30 slides.

## Shared slides (any role, work mode)

- Chat: messages sent `stat`, top channels `top5`, most-reacted message `quote`, top emojis
  `top5`, "quick question" count `suspense`, banter channel features `feed`.
- Calendar: hours in meetings `suspense` with a comparison ("that's 9 Lord of the Rings
  extended editions"), most recurring meeting, meetings by weekday `bars`, biggest meeting.
- Meetings: filler word `suspense`, catchphrases `top5`, talking speed, "overheard" `feed`.
- Agent history: prompts `stat`, tokens `suspense`, prompts by hour `bars`, prompter `persona`,
  prompting age `suspense`.

## Engineering
Tickets closed `stat`, longest-open ticket `suspense` ("you took your time with this one"),
fastest close, top projects `top5`, PRs merged `stat`, top repos `top5`, `versus` (lines the
agent wrote vs PRs merged), funny PR titles `feed`, merge-time `meme`.

## Sales
Deals won `stat` (counts, not amounts, unless the user says amounts are fine), calls logged,
longest sales cycle `suspense`, busiest month `bars`, meetings by hour, "per my last email"
count, catchphrases from calls `top5`.

## Support and customer success
Tickets solved `stat`, first-response median, busiest day, top tags `top5`, longest-running
ticket `suspense`, CSAT `stat` if present, "have you tried turning it off" style quotes `feed`.

## Product and design
Docs written `stat`, top spaces `top5`, Figma files touched, comments left, oldest file still
in use `suspense`, tickets created vs closed `versus`, funniest doc or frame names `feed`.

## Marketing
Docs and briefs shipped, campaigns or projects `top5`, meetings vs focus time `versus`,
busiest launch week, chat reactions received, funniest doc titles `feed`.

## People, ops, finance, leadership
Meetings `suspense`, one-to-ones count, biggest meeting, docs written, chat channels `top5`,
calendar Tetris `meme`, "quick question" count, most recurring meeting.

## Humour rules
- Funny beats analytical: about two funny slides (quotes, memes, absurd stats, roast top 5s)
  for every plain-numbers slide. Between two stats, pick the one with a story.
- Every slide gets a `joke` or caption that references the data on it, under ~25 words.
- Punch at habits and tools, never at people. Never mock a colleague by name.
- No emoji in slide text.
