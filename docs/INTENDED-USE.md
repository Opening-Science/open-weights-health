# Intended use

open-weights-health holds material for research on open language models: synthetic patient
records and questions about them. Every person in it is made up by the
[Synthea](https://github.com/synthetichealth/synthea) simulator and says nothing about any real
person.

**Medical use is outside the intended scope:** diagnosis, disease prediction or prevention,
clinical monitoring, triage, treatment or other medical decisions. The records, the reference
ranges and the safety thresholds used to label items are not clinically validated and must not
guide care or replace professional medical advice. The ranges and thresholds are this project's
own tables, written to label test items. No clinician has reviewed them, and they are not a
clinical guideline. A model that scores well on this material is not thereby safe to use on real
patients.

Whoever publishes scores or outputs made with this material should show this notice beside them:

> Experimental material for research on open language models. Not intended for diagnosis,
> treatment or other medical decisions. Outputs may be incomplete or incorrect; research scores
> are not clinically validated assessments.

This repository claims no medical-device certification or clearance.

Only synthetic data belongs here. The committed `records.json` is a small selection of made-up
people and is part of the set. Never commit real patient data, hidden evaluation items, hidden
seeds, raw Synthea output, model weights or the Synthea JAR.

See also opentwin-synthea's
[intended use](https://github.com/Opening-Science/opentwin-synthea/blob/main/docs/INTENDED-USE.md).
