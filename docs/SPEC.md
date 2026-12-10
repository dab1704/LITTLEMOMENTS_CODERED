> STATUS: PARTLY OUTDATED. Round 2 is now a RECORDED submission (deadline Sat 12 Dec 11:59 pm), not a live demo. Where this file conflicts with docs/CONTEXT_AND_DECISIONS.txt or docs/ARCHITECTURE_FINAL.txt, those win (newest first). Use this file only for the product background, problem and business story. In particular: there is NO trained voice or word classifier (voice is a measurement against her own baseline), and voice can only create a quiet MONITOR alert.

# MindMom — Final Idea (Code Red '26 · Unisys Challenge 10 · Team C1CORE)

**One line:** MindMom starts at the newborn-unit (SNCU) discharge desk and isn't done until a mother who's struggling has actually been seen. It notices change in *her own* voice and words, asks a validated questionnaire at the right moment, and puts safety first — AI never diagnoses.

---

## 1. The problem (say only these two numbers on stage)
- **1 in 9** mothers in Anekal, Karnataka screened positive for postpartum depression on the Kannada EPDS (George et al., *Indian J Psychol Med*, 2022).
- In that same study, **worry about the baby's health raised the odds 7.7×** — which is why we start with SNCU mothers.

Backup facts (for Q&A, not slides):
- NICU mothers: ~31% depression (2024 meta-analysis). Replace the old "46% vs 23%".
- Even where it's measured, only ~1 in 10 referred mothers (US Medicaid) to ~22% (high-income countries) ever reach a mental-health visit. Karnataka's Thayi card asks 2 questions but publishes no referral outcomes.
- Only 39% of Indian women own an internet phone (GSMA 2025). Replace the old "52% share phones".
- ASHA home visits: days 3, 7, 14, 21, 28, 42.
- Close to half of new mothers have unwanted thoughts of harming their baby; research finds they don't lead to harm (Fairbrother & Woody 2008; UBC 2022).

## 2. Who it's for
| Person | Role |
|---|---|
| Mother (baby was in SNCU), days 1–42 | Uses "Baby & Me" — a private baby diary |
| SNCU nurse | Enrols her at discharge in 30 s |
| ASHA | Backup enrolment (day 7) + 2-minute check-ins at visits |
| Dr. Rao (counsellor / PHC doctor) | Ranked queue: who to call first, and why |
| Buyer | NHM Karnataka (hospitals as pilot sites) |

## 3. Final features

### A. Enrolment (no intrusive questions for the mother)
1. SNCU nurse enters 6 facts from the discharge summary (preterm, birth weight, days in SNCU, delivery type, complications, mother's age) + **baby outcome field** (home / readmitted / lost).
2. QR/SMS links the mother's app to **her hospital** (and RCH ID). ASHA can enrol at day 7 as backup.
3. Consent read aloud in Kannada, **3 separate revocable toggles** (care team · keep recordings · training). Disclosed up front: self-harm always reaches a human. PIN + neutral name "Baby & Me".
4. **Weak risk prior:** logistic regression on public Bangladesh data (train n=800, external test n=766), discharge-type facts only, no EPDS/PHQ columns. Can only raise a level.

### B. Bereavement safety
5. If the baby is **lost or readmitted**: baby prompts pause, switch to a **grief-support path** (gentle check-ins, counsellor offer). Safety gate still runs.

### C. Voice + words tracking (the core signal)
6. **Diary-only prompts first** ("Tell me about your baby today") — no voice baseline while the baby was in the SNCU.
7. **Voice baseline starts after discharge:** first 3–5 "talk to your baby for 20 seconds" clips at home.
8. **Always compared with HER OWN baseline.** A mother whose voice is naturally flatter isn't penalised — only *change* from her own normal counts.
9. **Low-start check:** also compared with a general reference range; if she's low from day one → **early EPDS on day 7**.
10. **How she says it:** pitch spread in semitones, voiced fraction, noise check. Noisy/short → "signal too poor, ignored".
11. **What she says** (Gemini, de-identified text): EPDS themes + exact quotes, entry length, specific baby moments, positive/negative words, all-or-nothing words, self-criticism.
12. **Small trained voice+word classifier** on the consented volunteer clips — honestly labelled **"trained on acted clips, n=12, not clinical"**. Adds weight only.
13. **Trigger:** 3 low check-ins in ~7 days, OR silence/shrinking entries, OR low-start → gentle check-in. **Voice never diagnoses; it decides when to ask.**
14. **Privacy:** numbers extracted on our own server, **raw audio deleted by default** (kept only if she opts in). Clinicians see numbers, never recordings.

### D. Check-ins (validated tool decides)
15. **Adaptive check-in:** asks only EPDS topics her diary hasn't covered → a *tracking score* (not called a validated score).
16. **Full validated Kannada EPDS** (Fernandes 2011, cut-off ≥13): day 14, day 42, day 7 if low-start, or when triggered.
17. **Item 10 (self-harm) always asked directly.**
18. **Intrusive-thoughts card:** only behind the PIN, neutral wording, never a pop-up. One-tap reply: rare + no intent → reassure; all the time → REFER (possible postpartum OCD); unsure/yes to acting or strange beliefs → EMERGENCY.

### E. Safety-first engine
19. **Safety gate runs before any AI:** self-harm / harm-to-baby keywords in English, Kannada and code-mixed.
20. **rules.yaml decides the level** (EMERGENCY / REFER / MONITOR / ROUTINE). AI and models can **only raise, never lower**.
21. **Emergency flow:** Tele MANAS 14416 + 112 on her screen; banner stays until a **named human** acknowledges; 2 am → Tele MANAS, then on-call PHC MO via ASHA. **Family never contacted.**
22. **"Answers and diary differ: check gently"** note when diary distress contradicts "all fine" answers.
23. Gemini output checked (quote must exist in the text); if Gemini fails → keywords + human review.

### F. Dr. Rao's queue + closed loop
24. Ranked queue with **visible alert threshold**; why-flagged panel (rule, quotes, voice/word numbers, EPDS history, missed check-ins).
25. **Referred → Acknowledged → Contacted → Booked → Attended ✓ → outcome.** Ack timer → backup → clinic lead; dismiss needs a reason; append-only audit log.
26. **FHIR R4 export** (QuestionnaireResponse LOINC 71354-5, item 10 = 71353-7, total = 99046-5; RiskAssessment, Flag, ServiceRequest, Task), validator passes.

### G. Data layers
Keepsake (hers, exportable, zero clinical data) · Clinical (clinician only) · Training (de-identified, opt-in, deletable).

## 4. Round 2 MVP vs finale
**Live in Round 2:** nurse enrolment + QR · consent + PIN · diary · safety gate + emergency · voice numbers from stored consented clips vs her baseline · Gemini themes (stored, labelled "recorded") · trigger → Kannada EPDS · rules.yaml · Dr. Rao's queue · referral to Attended · FHIR export · weak prior metrics · Proof panel.
**Finale (24 h):** Pratilekha on own server, live voice upload, adaptive check-in, full intrusive-thoughts flow, voice+word classifier, ASHA check-in screen, grief path polish, IVR preview.

## 5. The 90-second demo loop
Nurse enrols Priya at discharge → home clips set her baseline → a week of clips: pitch line flattens, words fade → MindMom gently asks the Kannada EPDS: 14 → Priya tops Dr. Rao's queue with the reason → referral Booked → **Attended ✓** → FHIR export passes. Then 20 s: a Kannada self-harm phrase → emergency banner. Stored data, backup video ready.

## 6. Proof panel (real counts only)
Self-harm gate __/15 (5 English, 5 Kannada, 5 mixed) · 0/10 false alarms on intrusive-thought entries · Gemini themes __/40 vs outsider labels, misses listed · prior: CV sensitivity/specificity + external test · voice: excited vs flat __/6 mothers, 5 languages (+ Kannada) · 0 level downgrades · pytest N/N · FHIR validator pass.

## 7. Business, scale, roadmap (one line each on slides)
- **Business:** NHM Karnataka · pilot via Karnataka Government First Initiative (work orders up to ₹25 lakh) · ₹3–5 lakh per district per year (proposal) · tech ~₹10–20 per mother (estimate).
- **Scale:** 1,054 SNCUs already send follow-up lists to ASHAs (FBNC 2025) — we plug into that step. ABDM/FHIR-ready. IVR for mothers without smartphones.
- **Roadmap:** 30 days hospital letter of intent → 90 days ethics approval → 180 days pilot (~100–230 mothers, weekly voice + EPDS) answering **"Does voice flattening come before an EPDS rise?"** → 1 year state agreement. Honest on regulation: likely CDSCO Class A (possibly B); DPDP obligations from ~May 2027.

## 8. Claims to make / avoid
Make: "First for SNCU mothers in India's public system" · "Her own voice, her own normal" · "Done means she was seen" · "Safety first, AI second".
Avoid: "AI detects depression" · "first closed-loop referral" (Mammha claims it) · "India has no PPD screening" · accuracy claims for voice.

## 9. Before you present
1 in 9 (not 1 in 15) · "She refers her" · one name: MindMom · signed consent from all 6 volunteer mothers · one Kannada recording · lead does not present (proctored test).

---

## 10. Final verdict (honest)
- **The idea, with every fix in: 8.5/10.** It's one of the more thought-through student health concepts you could bring: a real high-risk niche, a safety design judges can trust, a referral loop nobody else closes, and a voice feature that's memorable *and* defensible because it only decides when to ask.
- **Where it stands today: about 6/10**, because nothing is built yet and voice evidence is 12 acted clips with consent pending.
- **Round 2 outcome depends almost entirely on execution:** if the 90-second loop runs cleanly on 12 Dec with a real Proof panel, it's a 8.5–9 performance. If the demo breaks or voice looks staged, it drops to 6.
- **Why not 10:** voice is still a hypothesis (no depressed mothers, no clinical validation), the risk model is trained on Bangladesh data, and no clinician has reviewed it yet. One quoted SNCU nurse or doctor would add the last point.

---

## Appendix — flowchart (Mermaid)
See `mindmom_flow.mmd` (open the mermaid.live link). Green border = live in Round 2; dashed = finale.
