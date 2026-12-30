# 60-day posting test

Both TikTok accounts post one video a day, queued through Buffer each week by `python -m tiktok.buffer sync`. Each week ends with a report from `python -m tiktok.report`. The test changes one thing at a time.

| Weeks | Dates (Sydney) | What is tested | Posts per account a week |
| --- | --- | --- | --- |
| 1 to 2 | 24 Dec to 6 Jan | Posting time: alternate 7:30 AM and 7:30 PM. Afterwards keep the slot with the higher median views at 48 hours. | 7 |
| 3 to 4 | 7 to 20 Jan | The short loop format beside the usual explainers. | 7 |
| 5 to 8 | 21 Jan to 17 Feb | Two video styles per account, 14 posts each over the four weeks, plus one wild-card post a week. | 8 |
| 9 | 18 to 21 Feb | The winning slot, format and style. | 7 |

## Topics

From week 2, Mechanism Explainer covers how everyday mechanisms and everyday technology work, such as a fuel nozzle, a seatbelt or a dishwasher, not clockwork. Space Explainer times videos to sky events.

## Loop test, weeks 3 to 4

- Each account posts 4 explainers and 3 loops in week 3, then 3 explainers and 4 loops in week 4, so each format gets 7 posts per account.
- Week 3 runs explainer, explainer, loop, loop, explainer, explainer, loop. With the two posting times still alternating, each format then lands in both.
- A loop is 7 to 10 seconds with no voice. Mechanism Explainer shows a power tool working; Space Explainer shows one comparison in real time or at real rates.
- A topic file marks a loop with `"format": "loop"`.
- Every claim is quoted from two websites (`"min_sources": 2`).

## Style test, weeks 5 to 8

- Mechanism Explainer: 3D studio cutaways (`3d-studio`) against 3D low-poly (`3d-lowpoly`).
- Space Explainer: flat diagrams over real space images (`flat-real-images`) against 3D planets (`3d-planets`).
- Wild card: one extra post a week per account, in a rotating quirky style. Week 5 has anime characters, in rooms made with ComfyUI (`wildcard-comfyui`) or drawn in code (`wildcard-anime`). From week 6 the pictures lead instead of characters, in a new format each week. Week 6 is a weather forecast in cut paper (`wildcard-forecast`), week 7 an 8-bit arcade game (`wildcard-arcade`), and week 8 a hushed wildlife documentary in felt (`wildcard-documentary`).
- Styles are judged on likes and saves per 1,000 views. Views at 48 hours and the share of the video watched are reported beside them.

A topic names its style in its `style` field, and a wild card also sets `"wildcard": true`. Topics without a style are the original 2D look (`2d`). Each week's 7 regular posts alternate the account's two styles. The wild card goes 12 hours after the middle day's post, so it adds a post without taking a day.

## Measures

- From Buffer, kept in `out/buffer/ledger.json` on every sync: views, average time watched, shares, comments, reactions. Buffer's free plan keeps them for only 31 days.
- From TikTok's public pages, every 6 hours, in `out/buffer/public-stats.jsonl`: followers, and each video's plays, likes, shares, saves, comments and length.
- Rival medians per 1,000 plays, for comparison: how-it-works videos 1.5 shares and 3.8 saves; space videos 2.6 shares and 8.2 saves.
