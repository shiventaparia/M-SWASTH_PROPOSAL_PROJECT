# What the two gait models can tell us

**Recommendation for M-Swasth.** Use this build to investigate movement measurement and model disagreement. Keep it out of referral decisions. The second model improved ranking in a small study. In the original five-fold split both models still missed six cases and flagged three controls. Agreement cannot confirm or exclude osteoarthritis (OA).

## What changed

The original foot classifier uses the mean and absolute left–right difference of loading intensity in three bands. The new classifier uses each mean divided by the sum of the three means, plus each absolute difference divided by its band mean. This makes the six inputs invariant to a common gain applied to both sensors. It cannot correct different gain errors on the two sides. Both models use the same L2 logistic regression, equal class and participant weights, and zero decision threshold. A separate training scaler fits inside each fold.

In the dashboard, select **Gait ML demo**. The two synthetic signals give a relative margin around −0.256 and an original margin around +0.244. The signs differ, so the app explicitly shows disagreement. The numbers are uncalibrated scores. The application does not vote, diagnose or clear a patient. Missing or invalid inputs withhold a result. Each model checks its own feature ranges separately.

## Comparison on matched walking trials

[Source data and placement](SCREENING.md). We evaluated 96 trials from 24 people, 15 with a knee OA cohort label and nine healthy controls. All trials used the 8.5 m outbound walk, turn and return. Each person stayed entirely inside one fold. Within a fold we averaged each held-out participant’s trial margins before applying zero as the threshold. The table reports mean results across 20 stratified five-fold partitions. Each repeat uses the same people.

| Candidate | Mean ROC AUC | Sensitivity | Specificity |
| --- | ---: | ---: | ---: |
| Original bands | 0.651 | 55.7% | 71.1% |
| Speed alone | 0.692 | 50.0% | 75.6% |
| Original bands plus speed | 0.651 | 56.3% | 69.4% |
| Relative bands | 0.819 | 67.0% | 76.7% |
| Radial-basis support vector machine | 0.704 | 59.0% | 65.6% |

The speed comparators use the table’s recorded speed, which depends on the exact course and recording interval. The support vector machine uses the original six inputs. The dashboard ships only the two band models.

**Selection bias matters.** Choosing the highest value in the table favours a lucky result. We repeated the comparison with three inner folds for candidate selection by AUC, then evaluated the selected algorithm on the untouched outer fold. Across 100 outer training folds the procedure selected relative bands 66 times. Mean outer AUC was **0.711**, sensitivity **62.0%** and specificity **63.9%**. These numbers describe the selection procedure. There is no independent site validation. The five candidates and distance restriction were exploratory. The 20 partitions do not create 480 independent people.

## Where performance breaks down

- **Single recordings.** Using only the first listed test trial per participant gave relative-model AUC 0.772 and original-model AUC 0.639. The dashboard processes one session at a time.
- **Threshold errors.** With the original seed 42 the relative model improved AUC from 0.644 to 0.800 but both made nine errors out of 24 at zero. Better ranking does not guarantee fewer missed cases.
- **Different condition.** The trained models also scored six of nine separate hip OA participants above zero using all 49 matching hip trials averaged per person. Applying the relative model’s range check before averaging gave five of nine. Hip cohort membership does not prove the absence of knee OA. These observations raise a specificity concern rather than establishing a false-positive rate.
- **Other distances.** We excluded everyone with any matched trial before checking 67 additional people from the same source. Both models scored two of three knee cases above zero. The relative model scored 11 of 64 controls above zero versus eight for the original. Only three cases and differing protocols make generalisation uncertain.
- **Coverage.** Before applying the range check the matched comparison includes every participant. Using only in-range trials, the relative model accepted an average of 74 of 96 trials and retained at least one trial for 23.05 of 24 people per repeat. That check does not guarantee device compatibility. The source contains precomputed features, so raw packet quality could not be assessed.

## How to reproduce

Use the pinned CSV in [SCREENING.md](SCREENING.md) and the existing Python environment. Keep data outside Git. The following commands run from KneeMotion.

    python benchmark.py ../private/features_dataset_final_with_speed.csv
    python train.py relative ../private/features_dataset_final_with_speed.csv ../private/relative-model.js
    python tests/screening.py

[Aggregate results](benchmark-results.json) contain seeds, first-trial statistics, range checks and transfer counts. Each three-number performance array lists AUC, sensitivity and specificity in that order. The minimum and maximum AUC across partitions describe split variability, not confidence intervals.

## Evidence and next experiment

- The [underlying gait study](https://doi.org/10.1038/s41597-025-05959-w) and [analysis across pathologies](https://doi.org/10.1038/s41598-026-84041-w) motivate checking protocol and other causes of impaired gait.
- A [shoe IMU study](https://pubmed.ncbi.nlm.nih.gov/38901396/) reports separate sensitivity and specificity. Its population and protocol differ, so the published results cannot serve as performance estimates for this build.
- [Leg-mounted motion validation](https://zenodo.org/records/20548127) concerns knee angle estimation in healthy volunteers. [Calibration research](https://pubmed.ncbi.nlm.nih.gov/40446544/) highlights the importance of reference measurements. Neither source establishes a thigh/shin OA classifier.
- Following the distinction between development and validation in [BMJ guidance](https://www.bmj.com/content/384/bmj-2023-074819), lock the algorithm and protocol before a separate study. Use independent clinical reference assessments and include symptomatic participants with other diagnoses. Compare against simple timing and report failures alongside sensitivity and specificity. No patient use with a tethered rig.

For the thigh/shin bench jig, start with five rotations about the shared Y axis. Repeat after removing and remounting both sensors. Record peak angles and cycle times against a known reference. The dashboard reports the percentage of bias-corrected relative gyro energy along Y. With RMS relative speed above 5°/s, a share below 80% withholds the measurement. These are provisional bench limits. The cycle variation metric is the population standard deviation of completed cycle durations divided by the mean, expressed as a percentage. It does not assess disease.
