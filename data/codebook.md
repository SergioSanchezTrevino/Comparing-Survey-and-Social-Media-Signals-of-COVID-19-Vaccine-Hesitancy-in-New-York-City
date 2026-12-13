# Codebook

Every Reddit comment gets the fields below. Gemini returned them under the prompt in `code/reddit/prompt.txt`, and the 200 hand labels use the same categories.

The middle stance class is Unsure: intent 3-5 on the BRFSS 1-7 scale, the same cut points BRFSS uses.

| Intent (1-7) | Class |
|---|---|
| 1-2 certain / very likely to get vaccinated (incl. already vaccinated) | Willing |
| 3-5 somewhat likely / equally likely and unlikely / somewhat unlikely | Unsure |
| 6-7 very unlikely / certain not to | Unwilling |

`A_vaccine_stance`: `Willing` · `Unsure` · `Unwilling` · `None`

`B_policy`: `Access/rollout frustration` · `Supports mandates/NPIs` · `Opposes mandates/NPIs` · `None`

`C_stance_holder`: `Self` · `Others` · `General`

`reason_vaccine_stance`: `never gets vaccines` · `safety` · `COVID not that bad` · `not high risk` · `little COVID locally` · `development speed` · `wait-and-see` · `distrust of manufacturers` · `other`

`reason_policy`: `distrust of government` · `Convenience/ Urgency/Desire return to normal` · `other`

## Reason definitions

| Reason | Definition |
|---|---|
| `never gets vaccines` | never gets vaccines / doesn't believe in vaccines, including saying the vaccine doesn't work, doesn't stop spread or is pointless |
| `safety` | worried about the safety of the vaccine |
| `COVID not that bad` | doesn't think COVID-19 is that bad |
| `not high risk` | says they are not at high risk |
| `little COVID locally` | very little COVID-19 in their area |
| `development speed` | worried about how fast the vaccines were developed |
| `wait-and-see` | doesn't want to be first / waiting to see how it works for others |
| `distrust of manufacturers` | doesn't trust vaccine manufacturers |
| `distrust of government` | doesn't trust the government/officials; sees the mandate as overreach or control |
| `Convenience/ Urgency/Desire return to normal` | fed up with restrictions, 'enough is enough', wants life back to normal (e.g. already vaccinated but still restricted), or says the pandemic is over. NOT scheduling difficulty -- that is B_policy "Access/rollout frustration" |
| `other` | a reason is stated but none of the above fits |

`reason_vaccine_stance` is filled only when the stance is Unsure or Unwilling, and `reason_policy` only when `B_policy` is `Opposes mandates/NPIs`. The hand labels have one reason column (`D_reason`), which is compared with either Gemini reason field.

`VH_scale` is filled only when the author states their own vaccination status or intent (`C_stance_holder` = Self); 9 = refused.

## Stance rules

The prompt ends with an "ADDITIONAL RULES for A_vaccine_stance" block, which wins where it conflicts with the text above it:

* Opposing a mandate, defending others' right to refuse, or sympathy for unvaccinated workers, with no claim about the vaccine itself = `None` (policy view only).
* Arguing the vaccine does not stop infection or transmission, or that natural immunity is as good or better, as pushback against vaccination = `Unwilling`.
* Safety or speed worries, waiting to see, or planning to get it later, without rejecting it = `Unsure`; claiming it does not work or is dangerous, or refusing it = `Unwilling`.
* Saying one would rather lose or change a job than be vaccinated = `Unwilling`.
* Mockery aimed at vaccinated, boosted or masked people = `Unwilling`; aimed at unvaccinated people = `Willing`.
* A question, neutral fact or logistics request alone = `None`.
* A limit of the vaccine for a specific group, or in a prioritization debate, without arguing against vaccination = `None`.
* A stance that can only be guessed from something not visible (image, video, deleted parent, link) = `None`.
