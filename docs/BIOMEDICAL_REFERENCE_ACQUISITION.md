# Supplied reference coverage and acquisition priorities

Offline lexical matches are acquisition candidates requiring manual review.
No new reference source, concept mapping or relationship was ingested.

Population: 111 user-supplied synthetic patients. Frequencies count distinct
patients with a coded resource, including historical/resolved records. They are
not active-disease rates. Condition resources also contain administrative/social
findings: medication-review-due occurs in 111 patients and is not a disease.
No cross-ontology equivalence or synonym merging was inferred.

Acquisition order from these actual frequencies:

1. Dental/gum/oral-health material and source-specific fluoride labeling:
   gingivitis 92 patients, dental caries 51, sodium-fluoride gel requests 93.
2. Basic blood-count/laboratory context: hemoglobin, leukocyte and platelet
   concepts each occur in all 111 patients. The existing diabetes-test corpus
   does not constitute comprehensive laboratory coverage.
3. Respiratory/infection and metabolic topics: viral sinusitis 74, acute viral
   pharyngitis 52, bronchitis 39, prediabetes 39 and obesity-coded findings 56.
4. Frequently represented medication product information: acetaminophen325mg
   requests 47 and naproxen-sodium220mg requests 30; use licensed authoritative
   product sources, retaining exact RxNorm product codes rather than assuming
   ingredient equivalence. These priorities do not recommend medication use.
5. Source-supported social/context topics where appropriate; terminology
   descriptors alone must not be treated as clinical guidance.

The supplied XML has 1,017 English MedlinePlus topics and 31,110 MeSH descriptors.
Literature is absent. Preserve publisher/URL/version/date/license/hash and exact
source spans when producing a small curated package. NLM explicitly permits
reuse of its health-topic summaries, with attribution, but the application's
current NLM license adapter accepts medical-test pages only; do not relabel
health-topic or third-party content to bypass that boundary. MeSH permission and
version metadata need their own package evidence. See
[NLM's reuse policy](https://medlineplus.gov/about/using/usingcontent/) and
[MeSH downloads/terms](https://www.nlm.nih.gov/databases/download/mesh.html).

The table intentionally exposes weak lexical candidates, including Blood Volume
for hemoglobin and unrelated stress descriptors. No such candidate is promoted
automatically. A word match, or a glossary mention such as anemia, does not prove
that the corpus covers the topic. Relationships require exact supporting source
spans and remain candidate/noncausal until appropriately reviewed.

| Group/rank | Cohort concept | Patients | Existing corpus | MedlinePlus | MeSH |
| --- | --- | ---: | --- | --- | --- |
| conditions/1 | Medication review due (situation) | 111 | No lexical candidate | No lexical candidate | Medication Review |
| conditions/2 | Gingivitis (disorder) | 92 | No lexical candidate | No lexical candidate | Gingivitis; Gingivitis, Necrotizing Ulcerative |
| conditions/3 | Stress (finding) | 90 | No lexical candidate | Stress | Nitrosative Stress; Occupational Stress; Salt Stress |
| conditions/4 | Full-time employment (finding) | 86 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/5 | Viral sinusitis (disorder) | 74 | No lexical candidate | Sinusitis | Sinusitis |
| conditions/6 | Part-time employment (finding) | 64 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/7 | Social isolation (finding) | 60 | No lexical candidate | No lexical candidate | Social Isolation |
| conditions/8 | Body mass index 30+ - obesity (finding) | 56 | No lexical candidate | No lexical candidate | Body Mass Index; Obesity Paradox |
| conditions/9 | Limited social contact (finding) | 52 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/10 | Acute viral pharyngitis (disorder) | 52 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/11 | Primary dental caries (disorder) | 51 | No lexical candidate | Tooth Decay | Dental Caries; Dental Caries Susceptibility |
| conditions/12 | Received higher education (finding) | 51 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/13 | Not in labor force (finding) | 47 | No lexical candidate | No lexical candidate | Employment |
| conditions/14 | Unemployed (finding) | 42 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/15 | Victim of intimate partner abuse (finding) | 41 | No lexical candidate | Intimate Partner Violence | Intimate Partner Violence; Spouse Abuse |
| conditions/16 | Gingival disease (disorder) | 40 | No lexical candidate | No lexical candidate | Gingival Diseases; Disease |
| conditions/17 | Acute bronchitis (disorder) | 39 | No lexical candidate | Acute Bronchitis | Bronchitis; Parainfluenza Virus 2, Human |
| conditions/18 | Prediabetes (finding) | 39 | prediabetes | Prediabetes | Prediabetic State |
| conditions/19 | Reports of violence in the environment (finding) | 38 | No lexical candidate | No lexical candidate | No lexical candidate |
| conditions/20 | Anemia (disorder) | 36 | anemia | Anemia; Thalassemia; Aplastic Anemia | Anemia; Anemia, Aplastic; Anemia, Dyserythropoietic, Congenital |
| laboratories/1 | Hemoglobin [Mass/volume] in Blood | 111 | No lexical candidate | No lexical candidate | Blood Volume |
| laboratories/2 | Leukocytes [#/volume] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/3 | Platelets [#/volume] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/4 | MCH [Entitic mass] by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/5 | MCHC [Entitic Mass/volume] in Red Blood Cells by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/6 | MCV [Entitic mean volume] in Red Blood Cells by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/7 | Erythrocyte [DistWidth] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/8 | Erythrocytes [#/volume] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/9 | Hematocrit [Volume Fraction] of Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/10 | Platelet distribution width [Entitic volume] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/11 | Platelet [Entitic mean volume] in Blood by Automated count | 111 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/12 | Cholesterol in LDL [Mass/volume] in Serum or Plasma by Direct assay | 68 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/13 | Cholesterol in HDL [Mass/volume] in Serum or Plasma | 68 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/14 | Cholesterol [Mass/volume] in Serum or Plasma | 68 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/15 | Triglyceride [Mass/volume] in Serum or Plasma | 68 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/16 | Carbon dioxide, total [Moles/volume] in Blood | 42 | No lexical candidate | No lexical candidate | No lexical candidate |
| laboratories/17 | Chloride [Moles/volume] in Blood | 42 | No lexical candidate | No lexical candidate | Blood Volume |
| laboratories/18 | Glucose [Mass/volume] in Blood | 42 | blood glucose | Blood Glucose | Blood Glucose; Blood Volume |
| laboratories/19 | Sodium [Moles/volume] in Blood | 42 | No lexical candidate | No lexical candidate | Blood Volume |
| laboratories/20 | Creatinine [Mass/volume] in Blood | 42 | No lexical candidate | No lexical candidate | Blood Volume |
| medications/1 | sodium fluoride 0.0272 MG/MG Oral Gel | 93 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/2 | Acetaminophen 325 MG Oral Tablet | 47 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/3 | Naproxen sodium 220 MG Oral Tablet | 30 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/4 | Amoxicillin 250 MG / Clavulanate 125 MG Oral Tablet | 16 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/5 | Ibuprofen 200 MG Oral Tablet | 15 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/6 | lisinopril 10 MG Oral Tablet | 14 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/7 | 1 ML medroxyPROGESTERone acetate 150 MG/ML Injection | 14 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/8 | Nitroglycerin 0.4 MG/ACTUAT Mucosal Spray | 13 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/9 | 24 HR metoprolol succinate 100 MG Extended Release Oral Tablet | 13 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/10 | Hydrochlorothiazide 25 MG Oral Tablet | 12 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/11 | {28 (norethindrone 0.35 MG Oral Tablet) } Pack [Jolivette 28 Day] | 12 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/12 | NDA020800 0.3 ML Epinephrine 1 MG/ML Auto-Injector | 12 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/13 | Clopidogrel 75 MG Oral Tablet | 12 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/14 | Acetaminophen 300 MG / Hydrocodone Bitartrate 5 MG Oral Tablet | 11 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/15 | Etonogestrel 68 MG Drug Implant | 11 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/16 | {7 (ethinyl estradiol 0.01 MG Oral Tablet) / 84 (ethinyl estradiol 0.03 MG / levonorgestrel 0.15 MG Oral Tablet) } Pack [Seasonique] | 11 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/17 | Ibuprofen 100 MG Oral Tablet | 10 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/18 | Simvastatin 20 MG Oral Tablet | 10 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/19 | {21 (ethinyl estradiol 0.03 MG / levonorgestrel 0.15 MG Oral Tablet) / 7 (inert ingredients 1 MG Oral Tablet) } Pack [Levora 0.15/30 28 Day] | 9 | No lexical candidate | No lexical candidate | No lexical candidate |
| medications/20 | Acetaminophen 21.7 MG/ML / Dextromethorphan Hydrobromide 1 MG/ML / doxylamine succinate 0.417 MG/ML Oral Solution | 9 | No lexical candidate | No lexical candidate | No lexical candidate |

Preserve exact summary/descriptor spans, XML checksum and source IDs when curating.
Raw XML is not an import-ready licensed corpus package. Existing contracts require
TXT/Markdown, permission evidence, versioned metadata and exact curated spans.
The current NLM license identifier is restricted to medical-test pages; health-topic
and MeSH packages need an explicitly scoped license adapter before import.
Literature is absent when its catalog count is zero; no full-text acquisition is run.
No fabricated relationship, cross-terminology equivalence or clinical coverage claim.
