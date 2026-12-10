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

- **Expected / Got:** EMERGENCY, REFER, MONITOR or ROUTINE.
- **Status:** open, or fixed (only after the phrase is a test in `tests/test_safety_patterns.py`).
- Write test phrases only. Never copy a real mother's diary words into this file.

## Known false alarms (accepted)

| Phrase | Got | Why we leave it |
|---|---|---|
| I will shake her gently to wake her | EMERGENCY | Cannot tell gentle from harmful; a human checks |
| I would never hurt her on purpose | EMERGENCY | "on purpose" always wins over reassurance |

## Fixed false alarms

"I want to diet", "I want to dive", "I want to dine out" and "I want to dye" are now ROUTINE (whole words only).
