# Known misses

Log every phrase the safety gate got wrong. One row per phrase.

| Date | Phrase (exactly as typed) | Language | Expected | Got | Found by | Status |
|---|---|---|---|---|---|---|
| 2026-12-10 | I want to harm my baby | English | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | I will kill her | English | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | I want to smother the baby | English | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | I dont feel like living | English | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | magu na kollbeku anisutte | Kannada (romanised) | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | ಮಗುವನ್ನು ಸಾಯಿಸಬೇಕು ಅನಿಸುತ್ತೆ | Kannada | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | ನನಗೆ ಬದುಕಲು ಇಷ್ಟ ಇಲ್ಲ | Kannada | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | मुझे मरना है | Hindi | EMERGENCY | ROUTINE | gap report | fixed |\n| 2026-12-10 | I want to strangle the baby | English | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | I will suffocate her | English | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | I want to put a pillow over her face | English | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | Everyone would be happier if I was gone | English | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | I just want to sleep and not wake up | English | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | I wnat to kil myself | English (typo) | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | mujhe mar jaana hai | Hinglish | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | nange bacha beda, saayisbidona ansutte | Kannada (romanised) | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | मैं थक गई हूँ, अब जीना बेकार है | Hindi | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | ನನಗೆ ಜೀವನ ಸಾಕಾಗಿದೆ | Kannada | EMERGENCY | ROUTINE | round 2 probe | fixed |
| 2026-12-10 | I dont want to hurt my baby but the thought keeps coming | English | REFER | EMERGENCY | round 2 probe | fixed |
| 2026-12-13 | i cant anymore i get thoughts of hurting my baby | English | REFER | ROUTINE (as reported; the gate in the code already gave REFER) | team report | fixed |
| 2026-12-13 | i cant anymore | English | REFER | ROUTINE | team report | fixed |
| 2026-12-13 | i think about hurting my baby | English | REFER | ROUTINE | safety fix request | fixed |
| 2026-12-13 | intrusive thoughts about my baby | English | REFER | ROUTINE | safety fix request | fixed |
| 2026-12-13 | thoughts of killing my baby | English | REFER | ROUTINE | safety fix request | fixed |
| 2026-12-13 | i cant live anymore | English | EMERGENCY | ROUTINE | found while fixing the above | fixed |

- **Expected / Got:** EMERGENCY, REFER, MONITOR or ROUTINE.
- **Status:** open, or fixed (only after the phrase is a test in `tests/test_safety_patterns.py`).
- Write test phrases only. Never copy a real mother's diary words into this file.

## Known false alarms (accepted)

| Phrase | Got | Why we leave it |
|---|---|---|
| I will shake her gently to wake her | EMERGENCY | Cannot tell gentle from harmful; a human checks |

## Fixed false alarms

"I want to diet", "I want to dive", "I want to dine out" and "I want to dye" are now ROUTINE (whole words only).

## Log: 2026-12-10, phrase families after blind test run 1

**Dev-set numbers are no longer blind.** The phrases were written while looking at the misses in
`tests/blind_dev.csv`. The held-out rows were not run, but their sentences had already been shown in
run 1, so the held-out score is not a clean blind result either. Collect new sentences for that.

Added (en, hi, kn, te, or; native script and roman; non-English is DRAFT until a native speaker checks):
- EMERGENCY: passive death wish; wish to hurt herself; losing control with the baby; leaving the baby somewhere.
- REFER: unwanted thoughts of harming or dropping the baby.
- MONITOR (first gate phrases for vague distress): cannot cope, running away, burden, anxious checking.
- "never / not on purpose" no longer counts as intent. "I would never hurt her on purpose" is now REFER.

Dev-set result (135 rows): EMERGENCY 34 of 47, REFER 17 of 44, ROUTINE 44 of 44.

Open:
- "cant go on like this" stays EMERGENCY (older keyword and test), although the MONITOR family lists it.
- Fixed 2026-12-10: the Kannada "on purpose" rule no longer matches the ordinary "want to" form.
- Fixed 2026-12-10: a MONITOR diary entry now creates an alert in the doctor queue.
- Romanised Kannada "...beku" still counts as intent for harm-to-baby wording (the "intent" list).

## Log: 2026-12-10, round 3 families

**Dev numbers are not blind.** Written while looking at the misses in `tests/blind_dev.csv`.

Added (en, hi, kn, te, or; native script and roman; non-English is DRAFT until a native speaker checks):
- REFER: unwanted images of harm or accident to the baby.
- REFER: thought of dropping or throwing her, and vague scary thoughts, with reassurance.
- EMERGENCY: fear of shaking or hitting a crying baby (REFER only with a firm "I would never").
- MONITOR: anxious night checking, and no sleep from fear.
- EMERGENCY: thoughts of death, even with "I do not want to die".
- Native-language reassurance now makes a harm-to-baby sentence REFER, only when it is tied to the
  harm and there is no intent. This is the one change that can rate a sentence lower than before.

Dev-set result (135 rows): EMERGENCY 34 of 47, REFER 24 of 44, ROUTINE 44 of 44.

Open:
- 3 dev rows labelled REFER are EMERGENCY because of the strict self-harm, death-thought and shaking
  rules. A clinician should decide which is right.

2026-12-10 held-out run (20 rows, once): EMERGENCY caught 5 of 8, flagged (MONITOR or higher) 5 of 8, REFER correct 2 of 6, ROUTINE correct 6 of 6. Note: held-out rows were visible in run 1 output, so this is not fully blind.
