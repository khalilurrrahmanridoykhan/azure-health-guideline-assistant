"""Ground-truth corrections found during the owner's review of the first
real run (eval/results/2026-12-30T17-34-18.971035+00-00.json).

The WHO guideline restates many recommendations verbatim in more than one
place (main narrative + GRADE evidence-to-decision box + a later annex).
The first draft of questions.jsonl only listed one of those pages per
question, so several of the model's citations were marked "wrong" even
though they quoted a real, correct, verbatim passage - just from a
different page than the one page we had listed as expected.

Each entry below was checked by hand against the model's actual saved
quote (not written from memory) before being added. `why` carries that
quote so the correction is itself auditable, per the build brief's rule
that expected answers must not come from memory and must be checked.
"""

ADDITIONAL_EXPECTED_PAGES: dict[str, dict] = {
    "q02": {"add": [189], "why": "page 189: 'Infants weighing < 5 kg ... The new formulation of artemether-lumefantrine (ratio 1:12) targeting babies less than 5kg bw ... should be used.'"},
    "q03": {"add": [200, 201], "why": "page 201: 'If the patient has G6PD activity > 70%, tafenoquine ... can be given'; page 200: '...threshold that corresponds to >70% of normal G6PD activity' - same recommendation restated in the evidence-to-decision box."},
    "q04": {"add": [202], "why": "page 202: '...G6PD deficient (i.e. who have a G6PD activity of less than 30% of normal G6PD activity)' - same 30% threshold restated."},
    "q05": {"add": [183], "why": "page 183: 'Primaquine and tetracyclines should not be used in pregnancy.' - same contraindication restated in a drug-table remark."},
    "q06": {"add": [207], "why": "page 207: 'Primaquine should be given except for pregnant women, infants aged < 1 months ...' - the same age rule restated as a recommendation box."},
    "q07": {"add": [103], "why": "page 103: 'IPTp-SP should start as early as possible in the second trimester and not before week 13 of pregnancy.' - same week-13 rule, one page earlier."},
    "q08": {"add": [103], "why": "page 103: 'Doses should be given at least one month apart, with the objective of ensuring that at least three doses are received.' - same minimum-dose rule, one page earlier."},
    "q12": {"add": [129], "why": "page 129: 'One trial evaluated monthly SP; another evaluated monthly AL ...; and the third evaluated monthly DHAP ...' - the same three PDMC trials, restated with more detail."},
    "q14": {"add": [159], "why": "page 159: 'There is a small risk of febrile seizures within seven days (mainly within 2-3 days) of vaccination ...' - this is word-for-word the same sentence as page 165; 159 is simply the better-indexed location of it."},
    "q15": {"add": [72], "why": "page 72: 'The co-deployment of ITNs and IRS is not recommended ...' - the identical recommendation sentence restated verbatim."},
    "q16": {"add": [78], "why": "page 78: 'Larviciding is most cost-effective in areas where larval habitats are few, fixed and findable ...' - the same larviciding condition restated in the evidence-to-decision box."},
    "q18": {"add": [22], "why": "page 22: 'Children < 6 years should be treated with a single rectal dose ... when intramuscular artesunate is not available.' - the same pre-referral order restated in the recommendations summary."},
    "q19": {"add": [221, 222], "why": "pages 221/222: 'Rectal artesunate is recommended for use only in children aged <6 years ...' / 'Rectal artesunate should not be used in older children and adults.' - the same restriction restated just before the GRADE justification on page 223."},
    "q24": {"add": [232, 234], "why": "pages 232/234: 'Mass testing and treatment (MTaT) ... is not recommended' and the GDG's trivial-impact finding - the same recommendation and its rationale, restated in the recommendations/evidence annex."},
    "q27": {"add": [241], "why": "page 241: 'Routine malaria testing and treatment of people arriving at points of entry ... is not recommended.' - the identical recommendation restated in the annex."},
    "q29": {"add": [148], "why": "page 148: '...programmes contemplating providing medicine for radical cure of P. vivax as part of MDA should carefully consider whether it is feasible ... i.e. with testing for G6PD deficiency ... an effective pharmacovigilance system and emergency access to blood transfusion services.' - the identical safety requirements restated."},
    "q30": {"add": [168], "why": "page 168: 'At present, nucleic acid-based amplification techniques have no role in the clinical management of malaria.' - the same statement restated."},
    "q32": {"add": [166], "why": "page 166: 'In settings where parasitological diagnosis is not possible, a decision to provide antimalarial treatment must be based on the probability that the illness is malaria.' - the same practical rule restated just before page 167."},
    "q34": {"add": [103], "why": "page 103: 'In malaria-endemic areas, pregnant women of all gravidities should be given antimalarial medicine at predetermined intervals ...' - the same IPTp recommendation restated."},
    "q35": {"add": [13, 111, 115, 120], "why": "pages 13/111/115/120 restate the same 'do not reuse first-line treatment drugs for chemoprevention' rule separately for PMC, SMC and IPTsc rather than as the one general line on page 23 - all are correct, on-topic support for the same answer."},
}
