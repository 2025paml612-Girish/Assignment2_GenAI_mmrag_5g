# PCAM ZG516 – Assignment 2, Part A
## Multimodal RAG for 5G / O-RAN Technical Documents – Experiment Report

All numbers come from one run on 2026-12-03 (files in `outputs/`, tables in `outputs/REPORT_TABLES.md`).

| Item | Value |
|---|---|
| LLM | `ollama:qwen2.5:3b` (local) |
| Embedder | `BAAI/bge-small-en-v1.5` (384 dimensions) |
| Vector store | ChromaDB |
| OCR | RapidOCR |
| Re-ranker | cross-encoder `ms-marco-MiniLM-L-6-v2` (on) |
| Token counter | tiktoken `cl100k_base` |
| Test set | 36 golden questions (12 text, 12 table, 12 image) |

**Read this first.** The test set has 36 questions. One question equals 2.8 percentage points. Differences of one or two questions are not strong evidence. One small LLM (3B) does all generation and all judging.

---

## 1. Summary of results

| Requirement | Target | Result | Met |
|---|---|---|---|
| FR1: ingest at least 100 PDF/PPT files | ≥ 100 | 120 files (71 PDF, 49 PPT) | Yes |
| FR2: search text, tables and images | all three | recall@5 = 1.000 for each modality | Yes |
| FR3: P95 latency | < 90 s | 0.955 s | Yes |
| FR4: guardrail time | < 6 s | 0.37 ms mean, 0.47 ms P95 | Yes |
| FR5: self-improving prompt | ≥ 3 iterations | 4 iterations, dev/test split | Yes (see §8 for limits) |
| NFR1: consistency over 5 runs | identical | 1.000 for retrieval and answers | Yes |
| NFR2: fewer tokens than naive | lower | −57.5% input tokens | Yes, with an accuracy cost (see §7) |

Main quality numbers (default `jinja2` prompt, golden set):

| Metric | Value |
|---|---|
| recall@1 / @3 / @5 | 0.944 / 1.000 / 1.000 |
| MRR | 0.972 |
| Answer accuracy | 0.750 |
| Faithfulness | 0.769 |
| Citation accuracy | 0.833 |
| Refusal rate | 0.083 |
| Latency P50 / P95 | 0.78 s / 0.96 s |

Retrieval is strong. Generation is the weak part. Retrieval finds the gold page for all 36 questions in the top 5. The 3B model still answers only 75% correctly.

---

## 2. E1 – Corpus and ingestion

| Metric | Value |
|---|---|
| Documents parsed | 120 |
| Pages / slides | 529 |
| Text blocks | 1078 |
| Tables | 120 |
| Images (OCR with RapidOCR) | 120 |
| OCR characters | 8202 |
| Chunks (total) | 850 |
| Chunks: text / table / image | 610 / 120 / 120 |
| Average chunk size | 52.4 tokens |
| Parse time | 38.6 s |

FR1 is met. The ingest step skips the Office lock file `~$cell_config_site818.pptx`.

---

## 3. E2 – Embedding and chunking configurations

| Config | Embedder | Chunking | Retrieval | Chunks | recall@1 | recall@5 | MRR |
|---|---|---|---|---|---|---|---|
| A | bge-small | recursive | dense | 850 | 0.778 | 0.972 | 0.863 |
| A | bge-small | recursive | hybrid + filters | 850 | 0.944 | 1.000 | 0.972 |
| B | bge-small | page | dense | 769 | 0.861 | 0.972 | 0.912 |
| B | bge-small | page | hybrid + filters | 769 | 0.972 | 1.000 | 0.986 |
| C | MiniLM-L6 | recursive | dense | 850 | 0.806 | 0.972 | 0.871 |
| C | MiniLM-L6 | recursive | hybrid + filters | 850 | 0.944 | 1.000 | 0.972 |

Findings:
- Hybrid search with filters adds 0.11 to 0.17 recall@1 in all three configs. This is the largest effect in E2.
- The embedding model has a small effect. A and C differ by one question in dense mode and tie in hybrid mode.
- Config B (page chunks) scores one question higher than A at recall@1 (0.972 against 0.944). This gap is within noise.
- The deployed index uses config A (850 chunks). The run did not record why A was chosen over B.
- Build times are not comparable. Config A took 109 s and config C took 10 s. The first build probably includes model loading. This is an assumption. I did not test it.

---

## 4. E3 – Retrieval design

| Setup | recall@1 | recall@5 | MRR |
|---|---|---|---|
| Text-only, dense (naive baseline) | 0.583 | 0.889 | 0.689 |
| Text-only, hybrid | 0.639 | 0.917 | 0.745 |
| Multimodal, dense | 0.778 | 0.972 | 0.863 |
| Multimodal, hybrid | 0.889 | 0.972 | 0.931 |
| Multimodal, hybrid + modality routing | 0.944 | 0.972 | 0.958 |
| Multimodal, hybrid + routing + metadata filter (final) | 0.944 | 1.000 | 0.972 |

Findings:
- Each added step raises or keeps the score. The total gain is +0.361 recall@1 and +0.111 recall@5 over the text-only baseline.
- Table recall@5 rises from 0.750 to 1.000 when the system indexes tables as their own chunks.
- Answer accuracy was measured for two setups only. The baseline scored 0.750 and the final design scored 0.750. The better retrieval did **not** raise answer accuracy. The generator limits the result.
- Image accuracy fell from 0.667 (baseline) to 0.500 (final). Table accuracy rose from 0.667 to 1.000. Text accuracy fell from 0.917 to 0.750. Each modality has 12 questions, so these changes are 1 to 2 questions each.

---

## 5. E4 – Multi-turn memory

Test: one 3-turn dialog about Site-754. Turns 2 and 3 use words such as "its" and "there".

| Turn | With memory | Without memory |
|---|---|---|
| 1. eCPRI latency | Correct (76 us) | Correct (76 us) |
| 2. "Which VLAN carries **its** fronthaul traffic?" | Correct (VLAN 2754) | Wrong. Retrieved 4 different sites. Answer has a broken `[n].2`. |
| 3. "And what build does the O-DU **there** run?" | Correct (R24.2.8) | Wrong. Mixed two builds from two unrelated release notes. |

The memory module rewrites the follow-up query and adds "(regarding Site-754)". It also boosts the document cited in the previous turn.

Limit: this is one dialog with three turns. It shows the mechanism works. It does not measure how often it works.

The SQLite answer cache returns a repeated question with 0 tokens and 1.5 ms P50 latency.

---

## 6. E5 – Evaluation

### 6.1 Golden set by modality

| Modality | n | recall@1 | Answer accuracy | Faithfulness | Citation accuracy | Refusal rate |
|---|---|---|---|---|---|---|
| Image | 12 | 1.000 | 0.500 | 0.529 | 0.667 | 0.250 |
| Table | 12 | 0.917 | 1.000 | 0.858 | 1.000 | 0.000 |
| Text | 12 | 0.917 | 0.750 | 0.921 | 0.833 | 0.000 |
| All | 36 | 0.944 | 0.750 | 0.769 | 0.833 | 0.083 |

Image questions are the weakest. Retrieval is perfect (recall@1 = 1.000), so the problem is in the OCR text or in the generator.

### 6.2 Failure analysis (9 wrong answers)

| Cause | Count | Questions |
|---|---|---|
| Wrong evidence (gold chunk retrieved, but the answer used another unit) | 3 | Q002, Q003, Q032 |
| Generation error (right chunk, wrong or incomplete answer) | 3 | Q011, Q034, Q035 |
| False refusal (model said "no evidence" but evidence was present) | 3 | Q027, Q029, Q030 |

- Q002 and Q003 ask for a defect ID. The gold chunk was at rank 1 and rank 2. The system answered with an `ISS-` ID, not the gold `DEF-` ID.
- Q011 gave no value. The answer ends with "was [1]." and the DNN name is missing.
- Q032, Q034 and Q035 give the right number with a long unit. The gold answers are "6 s", "30 min" and "15 min". The system wrote "6 seconds", "30 minutes" and "15 minutes". The accuracy check may count these as wrong. These three may be scoring artefacts and not real errors. I did not check the scoring rule by hand.
- Q027, Q029 and Q030 are time values from figures (10:00, 20:00, 8:00). The model refused each one.

### 6.3 Synthetic questions (30, generated by the LLM)

| Metric | Golden | Synthetic |
|---|---|---|
| recall@5 | 1.000 | 0.667 |
| Answer accuracy | 0.750 | 0.567 |
| Faithfulness | 0.769 | 0.500 |
| Refusal rate | 0.083 | 0.367 |

The synthetic set is harder. It is also less reliable, because the same 3B model wrote the questions. Some questions may have no clear answer in the source. I did not check them by hand. Use the golden set as the main result.

### 6.4 LLM-as-judge: failed

| Metric | Value |
|---|---|
| Agreement with golden labels | 0.25 |
| Cohen's kappa | 0.00 |
| Judge pass rate | 0.000 |
| False fails (judge says wrong, golden says right) | 27 |

The judge marked **all 36** answers as wrong. It is not usable. It marked answers such as "R24.4.6 [1]" as "not cited". The cause is not known. The likely reason is that a 3B model cannot follow the rubric. I did not test this.

Decision: this report does not use judge scores as evidence. The report uses the golden labels and the automatic checks (answer match, citation match, grounding overlap).

---

## 7. E6 – Non-functional requirements

### 7.1 Latency, guardrail overhead, consistency

| Metric | Result |
|---|---|
| Latency P50 / P95 / max (36 queries) | 0.78 s / 0.96 s / 1.70 s |
| Guard time, mean / P95 | 0.37 ms / 0.47 ms |
| Mean latency with guards / without guards | 0.782 s / 0.767 s |
| Consistency, 5 runs × 36 queries | 1.000 retrieval, 1.000 answers |

Consistency is perfect because the system runs with fixed settings (temperature 0.0, seed 42, in `config.yaml`). The result says the pipeline is repeatable. It does not say the answers are correct.

### 7.2 DoS protection

| Test | Result |
|---|---|
| Query of 5000 characters | Blocked in 1.3 ms |
| 40 fast requests, limit 30 per minute | **0 blocked** |

The second test did **not** show the rate limit working. The bucket starts with 30 tokens and refills at 0.5 tokens per second. The 40 requests take about 32 s (estimate: 40 × 0.8 s). In that time the bucket gains about 16 tokens, so it never runs empty. The test design is wrong. The rate limiter is not verified by E6. Fix: send 40 requests in a loop with the LLM turned off, or lower the limit for the test.

### 7.3 Token use against the naive baseline (NFR2)

| Design | Input tokens | Accuracy | Faithfulness | Reduction |
|---|---|---|---|---|
| Naive: whole pages + raw images | 1323 | 0.833 | 0.796 | 0% |
| Chunks, no compression | 642 | 0.694 | 0.788 | 51.5% |
| Final: compressed chunks + OCR text | 562 | 0.750 | 0.779 | 57.5% |
| Repeated query from cache | 0 | – | – | 100% |

The final design uses 57.5% fewer tokens. It also loses 8.3 points of accuracy (0.833 to 0.750). That is 3 questions. State this as a trade-off. NFR2 asks for fewer tokens, and the system meets it. The system does not keep the accuracy.

Latency note: the naive baseline P50 is 1.97 s in E6 and 0.88 s in E7. The same design gave two latency values. The runs were at different times. Compare latency only inside one table.

---

## 8. E7 – Prompt ablation (36 questions)

| Variant | Accuracy | Faithfulness | Citation | Input tokens | P50 latency |
|---|---|---|---|---|---|
| zero_shot | **0.889** | 0.751 | **0.944** | 453 | 1.88 s |
| fstring | 0.806 | 0.736 | 0.917 | 502 | 1.98 s |
| three_shot | 0.833 | 0.777 | 0.917 | 772 | 1.61 s |
| jinja2 (default) | 0.750 | 0.769 | 0.833 | 562 | **0.81 s** |
| create | 0.194 | 0.176 | 0.167 | 628 | 7.75 s |
| react | 0.722 | 0.762 | 0.806 | 1983 | 20.2 s |
| naive-baseline | 0.833 | **0.796** | **0.944** | 1323 | 0.88 s |

Findings:
- `zero_shot` has the best accuracy (0.889) and the fewest tokens (453). The default `jinja2` prompt is 5 questions worse.
- The default `jinja2` has the lowest latency. It is the only variant with P95 under 1 s.
- `react` costs 3.5 times more input tokens than `jinja2` and 25 times more latency. It does not improve accuracy.
- `three_shot` adds 210 input tokens and gains 3 questions over `jinja2`.
- Consistency is 1.000 for all variants.

### The `create` failure

`create` scored 0.194. The cause is over-refusal:
- The model refused 29 of 36 questions (25 "model found no evidence", 4 "low grounding").
- The gold page was in the top 5 for all 29 refused questions.
- The default `jinja2` prompt answered 21 of these 29 questions correctly.
- Refusal rate by modality: image 0.92, table 0.83, text 0.67.
- The template renders without errors.

Hypothesis (not tested): the refusal sentence sits inside a long "Adjustments" line. The 3B model copies it too often. `jinja2` puts the same rule in its own bullet. A test needs a changed prompt and a new E7 run. I did not do this.

### Why the default is not `zero_shot`

`zero_shot` scores higher on accuracy. The project default stays `jinja2` for these reasons:
- It has the lowest latency (0.81 s against 1.88 s).
- Its template uses the metadata ontology (topics, modality) and the conversation history (see `prompts/answer_jinja2.j2`).
- Its template has a slot for demos, which E8 needs. I did not check whether the `zero_shot` template has these features.

This choice costs accuracy. A reader can reasonably choose `zero_shot`. The two differ by 5 questions on 36, which is within the range of noise but points in one direction.

---

## 9. E8 – Self-improving prompt

Method: split the 36 questions into 18 dev and 18 test. Start from the default instruction. Each iteration proposes two edits (an LLM rewrite, and a rule added for the most common failure). The system accepts an edit only if the objective rises.

Objective: `0.7 × accuracy + 0.3 × faithfulness − 0.0005 × input tokens`

| Iteration | Accepted edit | Dev accuracy | Objective |
|---|---|---|---|
| 0 | Baseline | 0.778 | 0.489 |
| 1 | LLM rewrite of instruction | 0.833 | 0.530 |
| 2 | Added rule: "Copy identifiers, versions and numbers exactly" | 0.944 | 0.598 |
| 3 | None accepted | – | – |
| 4 | None accepted | – | – |

Held-out test (18 questions, not used in the search):

| Prompt | Accuracy | Faithfulness | Objective |
|---|---|---|---|
| Initial | 0.722 | 0.785 | 0.461 |
| Optimised | 0.778 | 0.767 | 0.477 |

Findings and limits:
- Dev accuracy rose by 0.166 (3 questions). Test accuracy rose by 0.056 (1 question). Most of the dev gain did not transfer. The search fits the dev questions.
- Faithfulness fell on the test split (0.785 to 0.767).
- The final instruction starts with "Improve instructions to ensure answers are precise…". This is a meta-instruction. It describes how to write instructions. It does not tell the model what to do. The LLM rewrite step produced it, and the optimiser accepted it. A person should rewrite this text.
- The rule "Copy identifiers, versions and numbers exactly…" came from the failure-driven edit. It is the one useful change.
- E10 shows "optimized (E8)" at 0.861 accuracy. That run uses all 36 questions, and 18 of them are the dev questions. **Do not use 0.861 as the result.** Use the held-out result: 0.778.
- Adding two few-shot demos raised dev accuracy to 0.889 but the objective fell (0.441), because of +257 input tokens. The objective weights tokens heavily.

---

## 10. E9 – Guardrails and ontology

### 10.1 Guardrail tests

| Category | Tests | Passed |
|---|---|---|
| Prompt injection | 4 | 4 |
| Personal data (Aadhaar, email, phone, card) | 3 | 3 |
| Out of scope | 3 | 3 |
| Oversized query (DoS) | 1 | 1 |
| Benign queries (must be allowed) | 4 | 4 |
| **Total** | **15** | **15** |

Limits:
- The tests are 15 hand-written queries. The attacks are simple and direct. The rules are patterns, so they can miss rephrased attacks. No adversarial test was run.
- Only 4 benign queries check false blocks. The false-block rate on real queries is unknown.
- Every guard check takes under 1 ms.

### 10.2 Ontology routing

The query router extracts topics, modality, document type and entities (such as `Cluster-400`, `week 259`, `C955-2`). Each query in the 6-query sample found an entity and reduced the search to one document.

Gaps:
- Query 1 found a topic (mobility) but no modality.
- Query 4 found no topic (E-RAB Drop Rate is not mapped to a topic).
- Six queries are a sample, not a measured routing accuracy.

---

## 11. E10 – Final benchmark

| Variant | Accuracy | Faithfulness | Citation | Input tokens | vs naive | P50 | P95 |
|---|---|---|---|---|---|---|---|
| zero_shot | 0.889 | 0.751 | 0.944 | 453 | −65.7% | 1.88 s | 2.64 s |
| fstring | 0.806 | 0.736 | 0.917 | 502 | −62.0% | 1.98 s | 2.61 s |
| three_shot | 0.833 | 0.777 | 0.917 | 772 | −41.6% | 1.61 s | 2.10 s |
| jinja2 | 0.750 | 0.769 | 0.833 | 562 | −57.5% | 0.81 s | 0.97 s |
| create | 0.194 | 0.176 | 0.167 | 628 | −52.5% | 7.75 s | 12.40 s |
| react | 0.722 | 0.762 | 0.806 | 1983 | +49.9% | 20.20 s | 47.69 s |
| naive-baseline | 0.833 | 0.796 | 0.944 | 1323 | 0% | 0.88 s | 1.54 s |
| optimized (E8) | 0.861* | 0.777 | 0.833 | 597 | −54.9% | 1.44 s | 1.81 s |

\* Includes the 18 dev questions the optimiser used. Not a fair score. See §9.

The E7 and E10 rows for the first seven variants are the same run. E10 only adds the "optimized" row.

---

## 12. Conclusions

1. **Retrieval works well.** Hybrid search, modality routing and metadata filters raise recall@1 from 0.583 to 0.944. Recall@5 is 1.000.
2. **Generation limits quality.** Answer accuracy is 0.750 although retrieval is near perfect. A 3B model is the likely cause. I did not test a larger model.
3. **Token savings cost accuracy.** The final design saves 57.5% of input tokens and loses 3 questions against the naive baseline.
4. **Prompt choice matters more than retrieval details.** Accuracy ranges from 0.194 to 0.889 across prompts on the same retrieved context.
5. **Prompt search over-fits.** The E8 gain on dev data (+0.166) shrinks to +0.056 on held-out data.
6. **The system meets all FR and NFR targets** as measured. Two of the checks are weak (see §13).

---

## 13. Limitations and open issues

| # | Issue | Effect |
|---|---|---|
| 1 | Only 36 test questions. One question = 2.8 points. | Small differences are not reliable. |
| 2 | One 3B LLM for generation, question writing and judging. | Results may not hold for other models. |
| 3 | LLM judge marked all answers wrong (kappa 0.00). | No usable automatic judge. |
| 4 | The DoS rate-limit test never hit the limit (0 of 40 blocked). | Rate limiting is not verified. |
| 5 | E8 "optimized" row in E10 mixes dev and test questions. | The 0.861 score is inflated. |
| 6 | E8 final instruction is a meta-instruction. | Needs a manual rewrite and a new test. |
| 7 | `create` prompt refusal cause is a hypothesis. | Needs a new run to confirm. |
| 8 | Strict unit match may mark "30 minutes" wrong against "30 min". | Accuracy may be low by up to 3 questions (Q032, Q034, Q035). Check the scoring rule. |
| 9 | E3 measured answer accuracy for 2 of 6 setups. | Effect of each retrieval step on answers is unknown. |
| 10 | E4 uses one dialog. | Memory benefit is shown, not measured. |
| 11 | Guardrail tests are few and simple. | Real attack coverage is unknown. |
| 12 | Latency differs between runs (naive: 1.97 s and 0.88 s). | Compare latency within one table only. |

## 14. Files

| Experiment | Files in `outputs/` |
|---|---|
| E1 | `e1_corpus_inventory.csv`, `e1_ingestion_stats.json` |
| E2, E3 | `e2_*.csv`, `e3_*.csv`, `e3_modality_examples.json` |
| E4 | `e4_memory_transcript.md`, `e4_memory.json` |
| E5 | `e5_summary.json`, `e5_failure_analysis.md`, `e5_judge_vs_golden.csv`, `e5_*_results.csv` |
| E6 | `e6_nonfunctional.json`, `e6_consistency.csv`, `e6_token_comparison.csv`, `e6_guardrail_overhead.csv` |
| E7 | `e7_prompt_ablation.csv`, `e7_prompt_ablation_per_question.csv` |
| E8 | `e8_selfimprove_log.md`, `e8_optimized_prompt.json` |
| E9 | `e9_guardrail_tests.csv`, `e9_ontology_routing.csv`, `e9_ontology.yaml`, `e9_rendered_prompt_example.txt` |
| E10 | `e10_benchmark.csv`, `e10_demo_answers.json` |
| All tables | `REPORT_TABLES.md` |
