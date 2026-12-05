# E8 - Self-improving prompt log

LLM: `ollama:qwen2.5:3b-instruct`  |  dev = 18 questions, held-out test = 18 questions
Objective: `0.7*accuracy + 0.3*faithfulness - 0.0005*input_tokens`

|   iter | change                                                                | accepted   |   dev_accuracy |   dev_faithfulness |   dev_input_tokens |   objective |
|-------:|:----------------------------------------------------------------------|:-----------|---------------:|-------------------:|-------------------:|------------:|
|      0 | baseline (default Jinja2 instruction, no demos)                       | yes        |          0.778 |              0.753 |            562.667 |       0.489 |
|      1 | LLM critique-and-rewrite of the instruction                           | no         |          0.889 |              0.709 |            594.667 |       0.538 |
|      1 | LLM critique-and-rewrite focused on image failures                    | yes        |          0.889 |              0.735 |            595.667 |       0.545 |
|      1 | failure-driven edit: +'image' rule                                    | no         |          0.722 |              0.664 |            585.667 |       0.412 |
|      1 | bootstrapped few-shot: +2 demos from correct dev answers (Q018, Q033) | no         |          0.889 |              0.798 |            841.667 |       0.441 |
|      2 | LLM critique-and-rewrite of the instruction                           | no         |          0.889 |              0.752 |            607.667 |       0.544 |
|      2 | LLM critique-and-rewrite focused on text failures                     | no         |          0.889 |              0.734 |            605.667 |       0.540 |
|      2 | failure-driven edit: +'text' rule                                     | no         |          0.833 |              0.781 |            608.667 |       0.513 |
|      3 | LLM critique-and-rewrite of the instruction                           | no         |          0.889 |              0.752 |            607.667 |       0.544 |
|      3 | LLM critique-and-rewrite focused on text failures                     | no         |          0.889 |              0.734 |            605.667 |       0.540 |
|      3 | failure-driven edit: +'refusal' rule                                  | no         |          0.833 |              0.644 |            609.667 |       0.472 |
|      4 | LLM critique-and-rewrite of the instruction                           | no         |          0.889 |              0.752 |            607.667 |       0.544 |
|      4 | LLM critique-and-rewrite focused on text failures                     | no         |          0.889 |              0.734 |            605.667 |       0.540 |
|      4 | failure-driven edit: +'table' rule                                    | no         |          0.500 |              0.456 |            627.667 |       0.173 |

## Instruction per iteration

- iter 0 (accepted): `Answer the question precisely and briefly.` demos=[]
- iter 1 (rejected): `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the exact wording is not available, provide the closest match or a clear explanation. [n]` demos=[]
- iter 1 (accepted): `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents.` demos=[]
- iter 1 (rejected): `Answer the question precisely and briefly. Values from figures appear after 'Text in image:'; copy the value next to the label that the question names.` demos=[]
- iter 1 (rejected): `Answer the question precisely and briefly.` demos=['Q018', 'Q033']
- iter 2 (rejected): `Answer the question precisely and briefly, ensuring the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents and provide the relevant page or section where the information could be verified.` demos=[]
- iter 2 (rejected): `Answer the question precisely and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. Verify your answer by cross-referencing multiple sources if necessary.` demos=[]
- iter 2 (rejected): `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. Copy identifiers, versions and numbers exactly as written in the context.` demos=[]
- iter 3 (rejected): `Answer the question precisely and briefly, ensuring the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents and provide the relevant page or section where the information could be verified.` demos=[]
- iter 3 (rejected): `Answer the question precisely and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. Verify your answer by cross-referencing multiple sources if necessary.` demos=[]
- iter 3 (rejected): `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. Refuse only if no context item mentions the identifier from the question.` demos=[]
- iter 4 (rejected): `Answer the question precisely and briefly, ensuring the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents and provide the relevant page or section where the information could be verified.` demos=[]
- iter 4 (rejected): `Answer the question precisely and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. Verify your answer by cross-referencing multiple sources if necessary.` demos=[]
- iter 4 (rejected): `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents. For table evidence, find the row whose first cell matches the identifier in the question and return the value of the column the question asks for, with its unit.` demos=[]

## Held-out test split

| prompt    |   answer_accuracy |   faithfulness |   avg_input_tokens |   objective |
|:----------|------------------:|---------------:|-------------------:|------------:|
| initial   |             0.722 |          0.785 |            561.056 |       0.461 |
| optimised |             0.778 |          0.772 |            594.056 |       0.479 |

Accepted improvements: 1  |  held-out accuracy 0.722 -> 0.778  |  questions fixed: 2, broken: 1

### Held-out questions fixed by the optimised prompt

| qid   | modality   | gold        | answer_initial                                               | answer_optimised                                                                 |
|:------|:-----------|:------------|:-------------------------------------------------------------|:---------------------------------------------------------------------------------|
| Q011  | text       | mec.edge658 | The DNN configured on the UPF in Lab-658 was [1].            | The DNN configured on the UPF in Lab-658 was mec.edge658. [1]                    |
| Q029  | image      | 20:00       | I could not find evidence for this in the indexed documents. | Worst hour is annotated as 20:00 in the handover trend chart of Cluster-801. [3] |

### Held-out questions broken by the optimised prompt

| qid   | modality   | gold      | answer_initial                                                                   | answer_optimised                                                               |
|:------|:-----------|:----------|:---------------------------------------------------------------------------------|:-------------------------------------------------------------------------------|
| Q031  | image      | POL-55946 | [1] A1 policy ID POL-55946 appears in the RIC architecture figure of Region-559. | [1] A1 policy ID POL-559 appears in the RIC architecture figure of Region-559. |

## Final prompt

Instruction: `Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents.`
Demos: []