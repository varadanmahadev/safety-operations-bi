# Why did more removals get overturned?

**Short answer:** model version 4.1 started removing harmless posts in German and Polish that it took for harassment. Two groups out of 72 explain the whole rise.

## What I saw first

A removal is overturned when a creator appeals and wins. The rate went up in the middle of September and stayed up for about five weeks. Version 4.1 went live on 14 September, so the timing pointed to the release. Timing alone is not proof.

## Finding where it came from

I compared the five weeks before the release with the five weeks after, and worked out how much each language and policy added to the overall rate (`sql/14_overturn_drivers.sql`).

| Group | Removals before | Removals after | Overturned before | Overturned after |
|---|---|---|---|---|
| German harassment | 434 | 589 | 8 | 56 |
| Polish harassment | 222 | 281 | 8 | 24 |

These two add up to more than the whole rise. Everything else together fell slightly.

## Was it the model or the reviewers?

I looked only at removals made by the model and used the quality checks (`sql/15_release_check.sql`). For German and Polish harassment, the share that was right went from 94% to 69%, then back up in version 4.2. The other six languages did not drop at the same time.

There were only 29 checks for these cases in version 4.1. That is too few to stand alone, but it agrees with the appeals.

## What creators said

I grouped the comments that people wrote when they appealed (`sql/21_appeal_themes.sql`). In the affected group, 64% of those who won said they were joking with friends. Elsewhere it was 13%. It looks as if the model took friendly teasing for bullying.

## What I would recommend

1. Check at least 100 automatic removals per language and policy before a full release.
2. Go back to the German and Polish removals that nobody appealed. My estimate is that about 190 posts were wrongly removed in that group, and most people do not appeal.
3. Use the appeal comments as examples when the model is next trained.

## What I am less sure about

The estimate of 190 comes from 9 wrong decisions in 29 checks, so the real number could be well above or below it.
