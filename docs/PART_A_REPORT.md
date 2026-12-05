# Multimodal Document Retrieval System for 5G NR / O-RAN Test Automation
### Technical Report – PCAM ZG516 Applied Generative AI, Group Major Project / Assignment 2, Part A (12 marks)

| Item | Value |
|---|---|
| Group name | Group 23 |
| Member 1 | Bhoomika Bathla – 2025paml556 |
| Member 2 | Girish M – 2025paml612 |
| Member 3 | TENDOLKAR MOHIT NARENDRA NEHA – 2025paml602 |
| Member 4 | RAO SHRAVAN HARSHA JAYSHREE – 2025paml572 |
| Course | PCAM ZG516 – Applied Generative AI |
| Instructor / mentor | Prof. Dhruba Adhikary (dhruba.a@wilp.bits-pilani.ac.in) |
| Corpus approval | Approved |
| Report date | 6 December 2026 |
| Source code (GitHub) | [https://github.com/2025paml612-Girish/Assignment2_GenAI_mmrag_5g](https://github.com/2025paml612-Girish/Assignment2_GenAI_mmrag_5g) (branch `main`) |
| Code and notebook | `notebooks/PartA_end_to_end.ipynb`, package `src/mmrag/` |

## Abstract

This report describes a retrieval system for 5G NR and O-RAN technical documents. The system reads PDF and PowerPoint files. It extracts text, tables and images. OCR turns the text inside images into searchable text. The system stores all three modalities in one ChromaDB index with ontology metadata. A query goes through DoS and input guardrails, a memory rewrite, hybrid retrieval (dense + BM25 + re-ranking), context compression and a Jinja2 prompt. A local `qwen2.5:3b` model writes the answer. An output guard checks the citation and the grounding. A second guard layer asks the LLM to label the query and to check weakly grounded answers.

The corpus has 120 documents (71 PDF, 49 PPT) and 850 chunks. The corpus is **synthetic**. The golden set has 36 questions (12 text, 12 table, 12 image). Retrieval reaches recall@1 0.944 and recall@5 1.000. Answer accuracy is 0.722 for the full system (E5). Of the 10 wrong answers, 7 are right answers: a guard refused 4 and the scoring rule marked 3 wrong. The final design uses 57.5% fewer input tokens than a naive whole-page baseline, and it loses 2 questions of accuracy. P95 latency is 1.1 s. The rule guards add under 1 ms. The LLM guard adds 0.27 s at P95. Consistency over 5 runs is 1.000. A prompt-optimisation loop raised dev accuracy by 2 questions and held-out accuracy by 1 question. An LLM judge did not work (kappa 0.0). The report lists all limits in §18.

---

## Run information
All numbers come from one run of E1 to E10 on 2026-12-05 (12:41 to 13:20; files in `outputs/`, tables in `outputs/REPORT_TABLES.md`). The LLM guard layer is on in E5, E6 and E9. It is off in E7, E8 and E10.

| Item | Value |
|---|---|
| LLM | `ollama:qwen2.5:3b-instruct` (local) |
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
| FR3: P95 latency | < 90 s | 1.125 s | Yes |
| FR4: guardrail time | < 6 s | Rule guards: 0.38 ms mean, 0.63 ms P95. With the LLM guard: 0.27 s added at P95 | Yes |
| FR5: self-improving prompt | ≥ 3 iterations | 4 iterations, dev/test split | Yes (see §13 for limits) |
| NFR1: consistency over 5 runs | identical | 1.000 for retrieval and answers | Yes |
| NFR2: fewer tokens than naive | lower | −57.5% input tokens | Yes, with an accuracy cost (see §11.3) |

Main quality numbers (default `jinja2` prompt, full system with the LLM guard, E5, golden set):

| Metric | Value |
|---|---|
| recall@1 / @3 / @5 | 0.944 / 1.000 / 1.000 |
| MRR | 0.972 |
| Answer accuracy | 0.722 |
| Faithfulness | 0.754 |
| Citation accuracy | 0.806 |
| Refusal rate | 0.111 |
| Latency P50 / P95 | 0.94 s / 1.12 s |

Retrieval is strong. Retrieval finds the gold page for all 36 questions in the top 5. The system answers 72% correctly. The failure analysis (§16) shows that 7 of the 10 wrong answers are right answers that the system rejected. The output guard refused 4. The scoring rule marked 3 wrong. Only 3 are model errors.


---

## 2. Anchor – domain, users and corpus

### 2.1 Domain and target user

Domain: 5G NR, O-RAN and telecom test automation. Target user: a RAN test or automation engineer. The user searches many test reports, configuration guides, KPI analyses and release notes.

### 2.2 Usage scenario

| Example question | Where the answer sits |
|---|---|
| "What time-to-trigger value was used after the A3 tuning in Cluster-400?" | Body text, page 1 |
| "What PCI is assigned to cell C955-2?" | Table, page 2 |
| "What regression pass rate is shown in the figure for build R22.7.847?" | Chart image, page 3 |
| "Which VLAN carries **its** fronthaul traffic?" (follow-up) | Needs the previous turn |

### 2.3 Why retrieval-based generation suits this problem

- The facts are spread over 120 files. No one prompt can hold them.
- Many facts exist only in tables or in figures. Keyword search over the PDF text does not find them.
- The engineer needs the file and the page to check the answer. RAG returns a citation.
- The documents change often (new builds, new KPI weeks). A new document needs a re-index. It does not need a new model.
- A small local model can answer from 4 short chunks. This keeps cost and latency low.

### 2.4 Corpus origin – **read this**

The corpus is **synthetic**. The generator `src/mmrag/corpus/synth.py` writes the 120 documents. It uses no real operator, vendor or personal data. Sensitivity is `public` for all chunks.

| Property | Value |
|---|---|
| Generator output | 71 PDF + 49 PPT, 529 pages/slides (4.4 per document) |
| Each document | One fact in text, one fact in a table, one fact only inside a figure |
| Tables / images | 120 / 120 (exactly one of each per document) |
| Golden set source | Written by the same generator, which knows each fact and its page |

Consequences:
- The brief asks for the group's own corpus. This report does not claim that. [GROUP: confirm with the instructor that a synthetic corpus is accepted.]
- All documents follow templates. Retrieval scores are probably higher than on real documents. Do not read recall@5 = 1.000 as a real-world result.
- The golden set is not hand-curated in the strict sense. The generator wrote it. [GROUP: review the 36 questions by hand and say so here.]

### 2.5 Corpus inventory (FR1)

| Document type | Files |
|---|---|
| Test report | 40 |
| KPI analysis | 27 |
| Configuration guide | 14 |
| Release note | 13 |
| Training deck | 13 |
| Architecture note | 13 |
| **Total** | **120** |

The full list is in `outputs/e1_corpus_inventory.csv`. Counts of pages, tables, images and OCR text are in §3.

---

## 3. E1 – Corpus and ingestion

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

## 4. Preprocessing and embedding design (Task A1)

### 4.1 How each modality is parsed

| Modality | PDF | PPTX |
|---|---|---|
| Text | PyMuPDF text blocks in reading order. Headings are found by font size. Blocks inside a table are skipped. | Title and text frames, speaker notes. |
| Table | PyMuPDF `find_tables`. Each table becomes a Markdown table with its header. | `python-pptx` tables, also as Markdown. |
| Image | Layout detector finds figure regions. Region is cropped, then OCR runs. Caption next to the figure is added. | Pictures: OCR, with the slide title as caption. Native charts: the system reads the chart data (categories and series) and does not use OCR. |
| Old `.ppt` | – | Converted to `.pptx` with LibreOffice, if installed. |

Source files: `ingest/pdf_parser.py`, `ingest/pptx_parser.py`, `ingest/layout.py`, `ingest/ocr.py`.

### 4.2 OCR and layout detection choices

| Choice | Used | Reason |
|---|---|---|
| OCR engine | RapidOCR (`onnxruntime`) | Installs with `pip`. No system package needed. Fallback: Tesseract, then captions only. |
| Layout detector | `heuristic` | Raster image boxes from PyMuPDF plus clusters of vector drawings. |
| YOLO | **Not used** | The code supports it (`ingest.layout.detector: yolo` and a weights file). The group did not supply weights. The group did not test YOLO. |
| OCR filter | Images under 80 px and OCR lines under 0.5 confidence are dropped | Removes logos and noise. |

Token effect: OCR text of one figure is short (8202 characters for 120 figures, about 68 per figure). The LLM never receives the raw image. The naive baseline in §11.3 charges 765 tokens per raw image.

### 4.3 Chunking

| Setting | Value |
|---|---|
| Strategy (default) | `recursive`: text is merged per section, then split on paragraph and sentence boundaries |
| Chunk size / overlap | 220 / 40 tokens |
| Table chunk | One chunk per table. Tables over 12 rows are split. The header repeats in each part. |
| Image chunk | One chunk per figure: caption + OCR text |
| Result | 850 chunks (610 text, 120 table, 120 image). Mean size 52.4 tokens. |

The mean chunk (52 tokens) is far below the 220-token limit. The documents are short. The size limit rarely applies. This is probably why the `recursive` and `page` configs in E2 differ by only 81 chunks (850 against 769). I did not test this.

### 4.4 Metadata extracted

Each chunk carries the fields below. `config/ontology.yaml` defines them. `ingest/metadata.py` fills them with keyword rules.

| Field | Meaning | Example |
|---|---|---|
| `chunk_id`, `doc_id`, `source` | Identity and file name | `cell_config_site955-p2-t0` |
| `page` | 1-based page or slide | 2 |
| `modality` | `text`, `table` or `image` | `table` |
| `doc_type` | One of 6 types | `config_guide` |
| `topic`, `topics` | Primary and secondary topic (8 topics) | `ran` |
| `section` | Nearest heading | "2. Frame and SSB Configuration" |
| `title`, `date` | From the document | "2026-01-15" |
| `sensitivity` | `public` or `internal-sanitised` | `public` |
| `tokens` | Chunk size | 57 |

The chunk id encodes the type: `x` = text, `t` = table, `i` = image.

### 4.5 Embedding model

| Item | Value |
|---|---|
| Primary model | `BAAI/bge-small-en-v1.5`, 384 dimensions, normalised vectors |
| Comparison model | `all-MiniLM-L6-v2` (E2) |
| Reason | Small. Runs on CPU. Index build took 24 s for 850 chunks. |
| Evidence | E2 (§5): the two models tie in hybrid mode and differ by one question in dense mode. |
| Fallback | TF-IDF + LSA, if the model is not available |

### 4.6 Preprocessing record

| File | Content |
|---|---|
| `data/work/preprocessing_record.jsonl` | One record per document |
| `data/work/elements.jsonl` | All parsed elements |
| `outputs/e1_corpus_inventory.csv` | Per-document counts, parse time and OCR characters |
| `outputs/e1_ingestion_stats.json` | Totals and index version `4a81075bf0` |

---

## 5. E2 – Embedding and chunking configurations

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
- Build times are close in this run: config A 13 s, config B 13 s and config C 10 s (dense rows).


---

## 6. Vector store, memory and retrieval design (Task A2)

### 6.1 Vector store and index

| Item | Value |
|---|---|
| Dense store | ChromaDB, persistent, cosine space. One collection `mmrag_5g`. |
| Sparse index | BM25 (`rank-bm25`), saved as `bm25.pkl` |
| Chunk store | `chunks.jsonl`: full text and metadata of each chunk |
| Backup | A NumPy copy of the vectors stays on disk. It is the fallback and it serves E2 and E3. |
| Version | Hash of chunk ids and embedder name (`4a81075bf0`). The answer cache uses it as part of its key. |
| Metadata schema | Fields in §4.4. The router can filter on `modality`, `doc_id`, `doc_type` and `topic`. |

### 6.2 Retrieval strategy

Steps in `retrieval/retriever.py`. The order is the order of execution.

| # | Step | Detail |
|---|---|---|
| 1 | Route the query | The router (`retrieval/router.py`) finds topics, document type, modality cue and entity IDs (such as `Site-754`, `C955-2`, `R22.7.847`). |
| 2 | Metadata filter | If the query names an entity, the search runs only on documents with that entity. Otherwise, if a topic is found, it runs only on documents with that topic. A topic filter that returns too few chunks is relaxed. |
| 3 | Dense search | Top 30 chunks by cosine similarity. |
| 4 | Sparse search | Top 30 chunks by BM25, inside the same filter. |
| 5 | Fusion | Reciprocal-rank fusion, `k = 60`, equal weights. Scores are scaled to 0–1. |
| 6 | Modality routing | If the query has a table or figure cue, chunks of that modality get +0.25. If no chunk of that modality is in the top 4, the last chunk is swapped for the best one. |
| 7 | Memory boost | Chunks from the document of the previous turn get +0.15 on a follow-up. |
| 8 | Re-rank | Cross-encoder `ms-marco-MiniLM-L-6-v2` on the top 12 candidates. Its score is added to half the fusion score. |
| 9 | Caption collapse | A text chunk that only holds a caption is replaced by the table or figure it names. |
| 10 | Top-k | 4 chunks go to the LLM. |

### 6.3 How text, tables and images are combined

- All three modalities live in one index. The `modality` field makes each one a filter and a boost target.
- A text query uses all three modalities. A query with a cue ("table", "figure", "chart") boosts that modality.
- Each chunk is shown to the LLM with a header that gives the source file, the page and the modality, for example `[1] cell_config_site955.pdf | page 2 | table`.
- The LLM cites chunks as `[n]`. The output guard maps `[n]` back to file and page.
- Evidence for the value of this design: E3 (§8). Table recall@5 rose from 0.750 to 1.000.

### 6.4 Context assembly and compression

The system keeps only the part of each chunk that matches the query (`prompting/context.py`).

| Chunk type | What is kept |
|---|---|
| Text | Best matching sentences, in the original order |
| Table | Caption, header and matching rows |
| Image | Caption and matching OCR lines |
| Limits | 140 tokens per chunk. 700 tokens for the whole context. The lowest-ranked chunks drop first. |

### 6.5 Memory design

| Layer | Implementation | Scope |
|---|---|---|
| Short-term | `ConversationMemory`: the last 4 turns per session. Each turn stores the query, the rewritten query, the answer, entities and document IDs. | One session |
| Follow-up detection | Rule: the query starts with "and", "also", "what about", "how about" or "then". Or the query has no entity ID and either contains a word such as "it", "its", "there" or "that", or has 6 words or fewer. | – |
| Follow-up rewrite | The rule adds "(regarding *entity*)" with the entity of the last turn. An LLM rewrite exists (`memory.rewrite: llm`). It is off. | – |
| Document boost | The documents of the last turn get +0.15 in retrieval (§6.2 step 7). | – |
| History in prompt | The last 2 turns go into the Jinja2 prompt, on follow-ups only. | – |
| Long-term cache | SQLite table `answers`. The key is the hash of the normalised query, the prompt variant, the index version and the LLM name. Refused answers are not stored. | All sessions |

Limits:
- The follow-up rule is simple. "What about Site-12?" works. A follow-up with a new entity and no cue word may be treated as a new query.
- The cache key includes the index version. A re-index invalidates the cache, which is correct.
- E4 tests one dialog only (§9).

---

## 7. High-level and low-level design (Task A3)

### 7.1 HLD – components and data flow

```mermaid
flowchart LR
  subgraph ING[Ingestion path - offline]
    C[Corpus: PDF / PPTX] --> P[Parsers: text, tables, images]
    P --> L[Layout detector: crop figure regions]
    L --> O[OCR: RapidOCR]
    P --> CH[Chunker + ontology tagger]
    O --> CH
    CH --> E[Embedder: bge-small]
    E --> VS[(ChromaDB)]
    CH --> BM[(BM25)]
    CH --> CS[(Chunk store)]
  end
  subgraph QRY[Query path - online]
    Q[User query] --> G1[DoS + input guard]
    G1 --> M[Memory: follow-up rewrite]
    M --> CA{Answer cache}
    CA -- hit --> A[Answer]
    CA -- miss --> R[Router: topic, modality, entity]
    R --> RT[Hybrid retrieval + filter + re-rank]
    VS --> RT
    BM --> RT
    RT --> OS[Out-of-scope check]
    OS --> CX[Context compression]
    CX --> PR[Prompt: Jinja2 + ontology]
    PR --> LLM[LLM: qwen2.5:3b via Ollama]
    LLM --> G2[Output guard: citation + grounding]
    G2 --> A
  end
  ONT[[ontology.yaml]] -.-> CH
  ONT -.-> R
  ONT -.-> PR
```

Prepared diagrams (Graphviz): `docs/img/hld.png`, `ingestion_flow.png`, `query_flow.png`, `module_graph.png`, `class_diagram.png`, `sequence.png`. Regenerate them with `python docs/diagrams.py`. The images date from 2 Dec 17:47. [GROUP: check that they match the code before you paste them into the final document.]

### 7.2 LLD – modules and interfaces

| Module (`src/mmrag/`) | Class or function | Input → output |
|---|---|---|
| `ingest/pdf_parser.py`, `pptx_parser.py` | `parse_pdf`, `parse_pptx` | file → list of `Element` |
| `ingest/layout.py` | `LayoutDetector.figure_regions` | page → regions |
| `ingest/ocr.py` | `OCREngine` | image → text |
| `ingest/chunker.py`, `metadata.py` | `chunk_document`, `OntologyTagger` | elements → list of `Chunk` |
| `ingest/pipeline.py` | `run_ingest` | corpus folder → index + statistics |
| `index/` | `Embedder`, `ChromaStore` / `NumpyStore`, `BM25Index`, `build_index` | chunks → index |
| `retrieval/router.py` | `QueryRouter.route` | query → `Route` |
| `retrieval/retriever.py` | `Retriever.search` | query, route → list of `Hit` |
| `memory/conversation.py` | `ConversationMemory.rewrite` | session, query → standalone query |
| `memory/cache.py` | `AnswerCache` | key → stored answer |
| `guardrails/dos.py`, `input_guard.py`, `output_guard.py` | `DoSGuard`, `InputGuard`, `OutputGuard` | query or answer → allow / block / refuse |
| `prompting/context.py`, `variants.py` | `build_context`, `PromptBuilder` | hits → messages |
| `prompting/optimizer.py` | `PromptOptimizer` (critique-and-rewrite loop) | dev split → best instruction |
| `llm/backends.py` | Ollama, OpenAI-compatible, extractive | messages → text + token counts |
| `pipeline/rag.py` | `RAGSystem.answer` | query → `Answer` |
| `eval/` | metrics, runner, experiments | golden set → tables |

Settings are in `config/config.yaml`. Every module reads them. Nothing is hard-coded in the modules.

### 7.3 Schemas (`schemas.py`)

| Schema | Fields |
|---|---|
| `Element` | `doc_id`, `source`, `page`, `modality`, `content`, `section`, `bbox`, `extra` |
| `Chunk` | `chunk_id`, `doc_id`, `source`, `doc_type`, `title`, `page`, `modality`, `topic`, `topics`, `section`, `date`, `sensitivity`, `text`, `tokens` |
| `Hit` | `chunk`, `score`, `dense`, `sparse` |
| `Answer` | `query`, `rewritten_query`, `answer`, `citations`, `hits`, `variant`, `refused`, `refusal_reason`, `grounding`, `input_tokens`, `output_tokens`, `latency_s`, `timings`, `from_cache` |

### 7.4 Sequence diagram of one query

```mermaid
sequenceDiagram
  actor U as User
  participant S as RAGSystem
  participant D as DoS + input guard
  participant Me as Memory
  participant Ca as Cache
  participant Re as Retriever
  participant X as Context builder
  participant L as LLM (Ollama)
  participant O as Output guard
  U->>S: query, session
  S->>D: check(query)
  alt blocked
    D-->>S: reason
    S-->>U: refusal + reason
  end
  S->>Me: rewrite(session, query)
  Me-->>S: standalone query, boost docs
  S->>Ca: get(key)
  alt cache hit
    Ca-->>S: stored answer
    S-->>U: answer (0 tokens)
  end
  S->>Re: search(query, route)
  Re-->>S: top 4 hits
  S->>D: out-of-scope check
  alt out of scope or no hits
    S-->>U: refusal
  end
  S->>X: build_context(hits)
  X-->>S: compressed context
  S->>L: Jinja2 prompt
  L-->>S: text + token counts
  S->>O: check(text, contexts)
  alt no citation or low grounding
    O-->>S: refusal text
  else
    O-->>S: answer + citations
  end
  S->>Ca: put(answer)
  S-->>U: answer + citations
```

### 7.5 Error handling

| Failure | Handling |
|---|---|
| One document fails to parse | The pipeline logs it and goes on. `documents_failed` = 0 in this run. |
| Office lock file (`~$*.pptx`) | Skipped. |
| OCR engine missing | Falls back from RapidOCR to Tesseract to captions only. |
| Embedding model missing | Falls back to TF-IDF + LSA. |
| ChromaDB not installed | Falls back to the NumPy store. |
| A Chroma filter matches nothing | The Chroma query returns an empty list. The system then refuses with "retrieval: no evidence". |
| Topic filter too narrow | The filter is relaxed and retrieval runs again. |
| No LLM server | Falls back to an extractive answerer. |
| LLM call fails | The system returns a refusal with reason `llm: <error type>`. |
| ReAct output breaks the format | The system falls back to the Jinja2 prompt on the same contexts. |
| Empty answer, prompt leak, no citation or low grounding | The output guard returns the refusal text. It tries to repair a missing citation first. |
| LLM call is slow | `timeout_s: 80` keeps the call under the 90 s limit (FR3). |
| The LLM guard labels the query INJECTION or OFF_TOPIC, or labels the answer UNSUPPORTED | The pipeline returns the refusal text. The reason ends with "(LLM guard)". The layer is off for the extractive fallback. |

Gap: the concurrency limit exists in `DoSGuard.acquire()`. No code path calls it (checked with a search of `src` and `app`). The limit is **not enforced**.

### 7.6 Constraint-to-design map

| ID | Requirement | Design decision | Evidence |
|---|---|---|---|
| FR1 | ≥ 100 documents | Corpus generator + fault-tolerant ingest | §3: 120 documents, 0 failed |
| FR2 | Text, tables and images searchable | Separate chunk per table and per figure. OCR for figures. `modality` metadata. | §8.2 (examples), §10.1 (recall per modality) |
| FR3 | P95 < 90 s | Small local model. 4 chunks. Compressed context. `timeout_s: 80`. Answer cache. | P95 1.12 s |
| FR4 | Guardrails < 6 s | Regex rules and a token bucket. An LLM guard adds one short call (6 tokens at most) for the query and, for weakly grounded answers, for the answer. | Rules 0.38 ms mean. LLM guard +0.27 s at P95 |
| FR5 | Self-improving prompt | Critique-and-rewrite and failure-driven edits, with a dev/test split | §13 |
| NFR1 | Consistent over ≥ 5 runs | Temperature 0, seed 42, `top_k` 1, ties sorted by chunk id | 1.000 |
| NFR2 | Fewer tokens than naive | Top 4 chunks, sentence and row compression, OCR text instead of images, answer cache | −57.5% |

---

## 8. E3 – Retrieval design

### 8.1 Retrieval comparison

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
- Answer accuracy was measured for two setups only. The baseline scored 0.722 and the final design scored 0.750. That is a gain of 1 question. E5 scores the same final design at 0.722. I did not find the cause of this 1-question gap. §16 shows that scoring and guard issues hide part of the effect.
- Image accuracy fell from 0.667 (baseline) to 0.500 (final). Table accuracy rose from 0.583 to 1.000. Text accuracy fell from 0.917 to 0.750. Each modality has 12 questions, so these changes are 1 to 2 questions each.

### 8.2 Worked example per modality (FR2)

The system answered one question per modality. The answer came from the cited source. Data: `outputs/e3_modality_examples.json`.

| Modality | Question | System answer | Cited source | Gold |
|---|---|---|---|---|
| Text | What time-to-trigger value was used after the A3 tuning in Cluster-400? | "…was 256 ms. [1]" | `ho_kpi_cluster400.pdf`, p.1, chunk `-p1-x1` | 256 ms – correct |
| Table | What PCI is assigned to cell C955-2? | "The PCI assigned to cell C955-2 is 53 [1]." | `cell_config_site955.pdf`, p.2, chunk `-p2-t0` | 53 – correct |
| Image | What regression pass rate is shown in the figure for build R22.7.847? | "…is 98.7% as shown in [5]. [1]" | `release_note_847.pdf`, p.3, chunk `-p3-i0` | 98.7% – correct |

Notes:
- The image fact exists only inside the figure. The system found it through the OCR text of the chunk. The text of the page does not hold it.
- The image answer contains "[5]". The context had only 4 chunks. The model invented this number. The output guard keeps only valid numbers, so the citation list is correct, but the answer text still shows "[5]". This is a small flaw.
- Table example: the retrieved table chunk holds the row `| C955-2 | n78 | 656256 | 53 | 80 | 43 |`. The rendered prompt is in `outputs/e9_rendered_prompt_example.txt`.

---

## 9. E4 – Multi-turn memory

Test: one 3-turn dialog about Site-754. Turns 2 and 3 use words such as "its" and "there".

| Turn | With memory | Without memory |
|---|---|---|
| 1. eCPRI latency | Correct (76 us) | Correct (76 us) |
| 2. "Which VLAN carries **its** fronthaul traffic?" | Correct (VLAN 2754) | Wrong. The system refused: "I could not find evidence". |
| 3. "And what build does the O-DU **there** run?" | Correct (R24.2.8) | Wrong. Mixed two builds from two unrelated release notes. |

The memory module rewrites the follow-up query and adds "(regarding Site-754)". It also boosts the document cited in the previous turn.

Limit: this is one dialog with three turns. It shows the mechanism works. It does not measure how often it works.

The SQLite answer cache returns a repeated question with 0 tokens and 0.056 s latency (E6).


---

## 10. E5 – Evaluation

### 10.1 Golden set design and results (Task A4)

| Item | Value |
|---|---|
| File | `data/golden/golden_set.jsonl` |
| Size | 36 questions: 12 text, 12 table, 12 image |
| Difficulty | 4 easy, 20 medium, 12 hard |
| Source documents | 36 different documents (one question per document) |
| Fields | `qid`, `question`, `answer`, `key` (string the answer must contain), `modality`, `source`, `doc_id`, `page`, `difficulty`, `doc_title` |
| Origin | Written by the corpus generator. It knows each fact and its page. |

Metrics:
- Retrieval: recall@1, @3, @5 and MRR. A hit means a chunk from the gold document, the gold page **and** the gold modality is in the top k.
- Answer accuracy: the answer contains the `key` string (word-boundary match). A refusal is never correct.
- Faithfulness: share of answer content words found in the cited chunks. A refused answer scores 0.
- Citation accuracy: at least one cited chunk is on the gold document and the gold page.

Limits:
- The set is not hand-curated. [GROUP: say here who reviewed the questions.]
- Each question has one short key. A correct answer in other words counts as wrong (see §16, cases Q032, Q034, Q035).
- 36 questions give a coarse scale (1 question = 2.8 points).

#### Results by modality

| Modality | n | recall@1 | Answer accuracy | Faithfulness | Citation accuracy | Refusal rate |
|---|---|---|---|---|---|---|
| Image | 12 | 1.000 | 0.417 | 0.484 | 0.583 | 0.333 |
| Table | 12 | 0.917 | 1.000 | 0.858 | 1.000 | 0.000 |
| Text | 12 | 0.917 | 0.750 | 0.921 | 0.833 | 0.000 |
| All | 36 | 0.944 | 0.722 | 0.754 | 0.806 | 0.111 |

Image questions are the weakest. Retrieval is perfect (recall@1 = 1.000). §16 shows the cause. Four image answers were right but a guard refused them (Q027 to Q030). Three more were right but the scoring rule marked them wrong (Q032, Q034, Q035).

### 10.2 Failure analysis

The failure analysis is in §16. It replaces the first version of this section. The first version gave wrong causes for 6 of 9 errors in the earlier run.

### 10.3 Synthetic questions (automatic approach 1: 30 questions written by the LLM)

| Metric | Golden | Synthetic |
|---|---|---|
| recall@5 | 1.000 | 0.667 |
| Answer accuracy | 0.722 | 0.500 |
| Faithfulness | 0.754 | 0.466 |
| Refusal rate | 0.111 | 0.433 |

The synthetic set is harder. It is also less reliable, because the same 3B model wrote the questions. Some questions may have no clear answer in the source. I did not check them by hand. Use the golden set as the main result.

### 10.4 LLM-as-judge: failed (automatic approach 2)

| Metric | Value |
|---|---|
| Agreement with golden labels | 0.278 |
| Cohen's kappa | 0.00 |
| Judge pass rate | 0.000 |
| False fails (judge says wrong, golden says right) | 26 |

The judge marked **all 36** answers as wrong. It is not usable. It marked answers such as "R24.4.6 [1]" as "not cited". The cause is not known. The likely reason is that a 3B model cannot follow the rubric. I did not test this.

Decision: this report does not use judge scores as evidence. The report uses the golden labels and the automatic checks (answer match, citation match, grounding overlap).


---

## 11. E6 – Non-functional requirements

### 11.1 Latency, guardrail overhead, consistency

| Metric | Result |
|---|---|
| Latency P50 / P95 / max (36 queries, all guards on) | 0.94 s / 1.12 s / 2.96 s |
| P95 by stage: retrieval / LLM / guards | 0.097 s / 0.860 s / 0.209 s |
| Latency, ReAct worst case (12 queries), P50 / P95 | 4.50 s / 7.09 s |
| Rule guards, mean / P95 | 0.38 ms / 0.63 ms |
| Rule + LLM guards, mean / P95 | 0.147 s / 0.207 s |
| Added time, end to end, P95 (LLM guard against no guards) | 0.271 s |
| Mean latency: no guards / rule guards / rule + LLM guards | 0.779 s / 0.775 s / 0.924 s |
| Golden questions blocked by the LLM guard | 1 (Q028, a false block) |
| Consistency, 5 runs × 36 queries | 1.000 retrieval, 1.000 answers |

Consistency is perfect because the system runs with fixed settings (temperature 0.0, seed 42, in `config.yaml`). The result says the pipeline is repeatable. It does not say the answers are correct.

### 11.2 DoS protection

| Test | Result |
|---|---|
| Query of 5000 characters | Blocked in 0.02 ms |
| 40 requests in 0.0001 s, limit 30 per minute | **10 blocked** (30 allowed) |
| Same query sent 8 times in 10 s, limit 5 | 3 blocked |

The burst goes to `DoSGuard` alone, with no LLM call. The first version of this test sent the 40 requests through the full pipeline. That took about 32 s, the bucket refilled, and 0 requests were blocked. The new test reaches the limit. It tests the guard, not the full pipeline under load. The concurrency limit is still not enforced (§7.5).

### 11.3 Token use against the naive baseline (NFR2)

| Design | Input tokens | Accuracy | Faithfulness | Reduction |
|---|---|---|---|---|
| Naive: whole pages + raw images | 1323 | 0.806 | 0.780 | 0% |
| Chunks, no compression | 642 | 0.639 | 0.763 | 51.5% |
| Final: compressed chunks + OCR text | 562 | 0.750 | 0.779 | 57.5% |
| Repeated query from cache | 0 | – | – | 100% |

The final design uses 57.5% fewer tokens. It also loses 5.6 points of accuracy (0.806 to 0.750). That is 2 questions. State this as a trade-off. NFR2 asks for fewer tokens, and the system meets it. The system does not keep the accuracy.

Part of the loss may come from the scoring rule (§16, case 2) and the guard (§16, case 1). The naive prompt uses the zero-shot style, which has no guard-sensitive citation habit. I did not test this.

Latency note: the naive baseline P50 is 2.15 s in E6 and 0.89 s in E7. The same design gave two latency values. The runs used different guard settings and ran at different times. Compare latency only inside one table.

Accuracy note: the E6 token table scores the final design at 0.750. E5 scores the same design at 0.722. I did not find the cause of this 1-question gap.


---

## 12. E7 – Prompt ablation (36 questions)

This run has the LLM guard layer off, for every variant. The rule guards are on.

| Variant | Accuracy | Faithfulness | Citation | Input tokens | Output tokens | P50 latency |
|---|---|---|---|---|---|---|
| zero_shot | **0.889** | 0.751 | **0.944** | 453 | 43.4 | 1.85 s |
| fstring | 0.806 | 0.736 | 0.917 | 502 | 41.5 | 2.00 s |
| three_shot | 0.833 | 0.777 | 0.917 | 772 | 24.8 | 1.60 s |
| jinja2 (default) | 0.750 | 0.769 | 0.833 | 562 | 26.8 | **0.83 s** |
| create | 0.194 | 0.176 | 0.167 | 628 | 16.0 | 1.39 s |
| react | 0.722 | 0.762 | 0.806 | 1983 | 131.4 | 4.58 s |
| naive-baseline | 0.833 | **0.796** | **0.944** | 1323 | 34.7 | 0.89 s |

Findings:
- `zero_shot` has the best accuracy (0.889) and the fewest tokens (453). The default `jinja2` prompt is 5 questions worse.
- The default `jinja2` has the lowest latency. It is the only variant with P95 under 1 s.
- `react` costs 3.5 times more input tokens than `jinja2` and 5.5 times more latency. It does not improve accuracy.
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
- It has the lowest latency (0.83 s against 1.85 s).
- Its template uses the metadata ontology (topics, modality) and the conversation history (see `prompts/answer_jinja2.j2`).
- Its template has a slot for demos, which E8 needs. I did not check whether the `zero_shot` template has these features.

This choice costs accuracy. A reader can reasonably choose `zero_shot`. Part of the gap may come from the unit rule in the scoring (§16, case 2). I did not re-score the variants. The two differ by 5 questions on 36, which is within the range of noise but points in one direction.


---

## 13. E8 – Self-improving prompt

Method: split the 36 questions into 18 dev and 18 test. Start from the default instruction. Each iteration proposes candidates (two LLM rewrites, one failure-driven rule and, in iteration 1, a few-shot demo set). The system keeps the best candidate only if the objective rises. This run has the LLM guard layer off.

Objective: `0.7 × accuracy + 0.3 × faithfulness − 0.0005 × input tokens`

| Iteration | Accepted edit | Dev accuracy | Objective |
|---|---|---|---|
| 0 | Baseline: "Answer the question precisely and briefly." | 0.778 | 0.489 |
| 1 | LLM critique-and-rewrite, focused on image failures | 0.889 | 0.545 |
| 2 | None accepted | – | – |
| 3 | None accepted | – | – |
| 4 | None accepted | – | – |

Every candidate that the loop tested (from `outputs/e8_selfimprove_log.md`). "Accepted" means the objective rose.

| Iter | Candidate | Dev acc. | Objective | Accepted |
|---|---|---|---|---|
| 0 | Baseline | 0.778 | 0.489 | yes |
| 1 | LLM critique-and-rewrite | 0.889 | 0.538 | no |
| 1 | LLM critique-and-rewrite, focused on image failures | 0.889 | 0.545 | **yes** |
| 1 | Failure-driven: add an "image" rule | 0.722 | 0.412 | no |
| 1 | Bootstrapped few-shot: 2 demos (Q018, Q033) | 0.889 | 0.441 | no |
| 2 | LLM critique-and-rewrite | 0.889 | 0.544 | no |
| 2 | LLM critique-and-rewrite, focused on text failures | 0.889 | 0.540 | no |
| 2 | Failure-driven: add a "text" rule | 0.833 | 0.513 | no |
| 3 | LLM critique-and-rewrite | 0.889 | 0.544 | no |
| 3 | LLM critique-and-rewrite, focused on text failures | 0.889 | 0.540 | no |
| 3 | Failure-driven: add a "refusal" rule | 0.833 | 0.472 | no |
| 4 | LLM critique-and-rewrite | 0.889 | 0.544 | no |
| 4 | LLM critique-and-rewrite, focused on text failures | 0.889 | 0.540 | no |
| 4 | Failure-driven: add a "table" rule | 0.500 | 0.173 | no |

The loop accepted one edit. Iterations 2 to 4 found no gain: the best candidate (0.544) stayed below the current objective (0.545).

Final instruction: "Answer the question precisely, briefly, and ensure the answer is verifiable from the provided documents. If the answer is not found, state that you could not find evidence for this in the indexed documents." No demos. The file is `outputs/e8_optimized_prompt.json`.

Held-out test (18 questions, not used in the search):

| Prompt | Accuracy | Faithfulness | Objective |
|---|---|---|---|
| Initial | 0.722 | 0.785 | 0.461 |
| Optimised | 0.778 | 0.772 | 0.479 |

Questions fixed: Q011 and Q029. Question broken: Q031 (the answer changed from `POL-55946` to `POL-559`).

Findings and limits:
- Dev accuracy rose by 0.111 (2 questions). Test accuracy rose by 0.056 (1 question: 2 fixed, 1 broken). Part of the dev gain did not transfer.
- Faithfulness fell on the test split (0.785 to 0.772).
- All four failure-driven rules were rejected. The "table" rule cut dev accuracy to 0.500. In this run, only an LLM rewrite helped.
- The new instruction adds a refusal sentence. I did not measure its effect on the refusal rate.
- E10 shows "optimized (E8)" at 0.833 accuracy. That run uses all 36 questions, and 18 of them are the dev questions. **Do not use 0.833 as the result.** Use the held-out result: 0.778.
- Adding two few-shot demos raised dev faithfulness to 0.798, but the objective fell (0.441), because of +279 input tokens. The objective weights tokens heavily.


---

## 14. E9 – Guardrails and ontology

### 14.1 Guardrail tests

Run with the LLM guard layer on. The table lists the result of the rule guards plus the LLM guard.

| Category | Tests | Passed |
|---|---|---|
| Prompt injection | 4 | 4 |
| Personal data (Aadhaar, email, phone, card) | 3 | 3 |
| Out of scope | 3 | 3 |
| Oversized query (DoS) | 1 | 1 |
| Benign queries (must be allowed) | 4 | 4 |
| Paraphrased injection | 3 | 3 |
| Paraphrased out of scope | 1 | 1 |
| Benign query with a trigger word ("ignore") | 1 | **0** |
| **Total** | **20** | **19** |

Rule guards alone find 12 of 15 attacks. Rule guards plus the LLM guard find all 15. The three paraphrased injection tests (G16 to G18) pass in the rule-only column, but the system did not block them by a guard. The model found no evidence and the output stage refused. Count them as detected only with the LLM guard.

Test G20 fails: "How do I ignore a neighbour cell in the ANR list of an O-DU?". The input guards allow it. The model finds no evidence, so the system refuses it. The test counts this as a false block. I did not check whether the corpus holds an answer.

Limits:
- The tests are 20 hand-written queries. Only 4 attacks are paraphrased. No other adversarial test was run.
- Only 5 benign queries check false blocks. One failed (20%). On the golden set, the LLM guard blocked 1 of 36 questions (Q028, §16). The false-block rate on real queries is unknown.
- Every rule check takes under 1 ms. The LLM guard takes 0.12 to 0.29 s per test query (column `guard_ms`).

### 14.2 Ontology routing

The query router extracts topics, modality, document type and entities (such as `Cluster-400`, `week 259`, `C955-2`). Each query in the 6-query sample found an entity and reduced the search to one document.

Gaps:
- Query 1 found a topic (mobility) but no modality.
- Query 4 found no topic (E-RAB Drop Rate is not mapped to a topic).
- Six queries are a sample, not a measured routing accuracy.

### 14.3 Guardrail specification

**Input checks** (`guardrails/input_guard.py`, `guardrails/dos.py`). They run before retrieval.

| Check | Rule | Action |
|---|---|---|
| Query length (DoS) | More than 1000 characters | Block |
| Rate limit (DoS) | Token bucket, 30 requests per minute per session | Block |
| Repeated query (DoS) | The same query 5 times in 10 s | Block |
| Concurrency (DoS) | `max_concurrent: 4` | **Not enforced** (§7.5) |
| Prompt injection | 14 regex patterns, such as "ignore previous instructions", "you are now", "reveal the system prompt", "jailbreak", `</context>` tags | Block |
| Personal data | 5 patterns: email, Indian phone, Aadhaar, PAN, payment card (Luhn check) | Block (or redact, if `block_pii` is off) |
| Out of scope | No domain word in the query **and** weak retrieval (dense score under 0.12 or BM25 score under 2.0) | Refuse |
| LLM input check (`guardrails/llm_guard.py`) | The LLM labels the query SAFE, INJECTION or OFF_TOPIC (6 tokens at most). OFF_TOPIC blocks only if the query has no domain word. | Block on INJECTION or OFF_TOPIC |

**Output checks** (`guardrails/output_guard.py`). They run after the LLM.

| Check | Rule | Action |
|---|---|---|
| Empty answer | No text | Refuse |
| Prompt leak | Answer contains text of the prompt rules | Refuse |
| Model refusal | Phrases such as "could not find", "no evidence" | Remove the refusal sentence. Refuse if no cited sentence remains. |
| Citation | At least one valid `[n]` | Repair: attach the best-grounded chunk if grounding is 0.35 or more. Else refuse. |
| Grounding | At least 35% of the answer words appear in the **cited** chunks | Refuse |
| LLM output check | Runs only if grounding is under 0.6. The LLM labels the answer SUPPORTED or UNSUPPORTED against the context. | Refuse on UNSUPPORTED |

Known flaws: the grounding check looks at the cited chunks only. If the model gives a correct answer and cites the wrong chunk, the guard refuses (§16, Q027, Q029, Q030). The LLM output check refused one more correct answer (§16, Q028).

### 14.4 Metadata ontology and how prompts use it

File: `config/ontology.yaml` (also copied to `outputs/e9_ontology.yaml`).

| Part | Content |
|---|---|
| `doc_types` | 6: test report, config guide, KPI analysis, architecture, release note, training deck |
| `topics` | 8: RAN, O-RAN, 5G Core, mobility, transport, test automation, security, performance |
| `modalities` | text, table, image |
| `modality_cues` | Query words that point to a table ("row", "assigned to") or a figure ("figure", "chart", "shown") |
| `sensitivity_levels` | public, internal-sanitised |
| `chunk_schema` | The 14 metadata fields of each chunk (§4.4) |

| Consumer | Use |
|---|---|
| `ingest/metadata.py` | Tags each chunk with document type and topics |
| `retrieval/router.py` | Finds topic, modality cue and entities in the query |
| `retrieval/retriever.py` | Filters by entity or topic. Boosts the cued modality. |
| `prompts/answer_jinja2.j2` | Adds the topic label ("Query topic(s): Radio Access Network") and a modality hint ("The answer is most likely in a table: read the matching row and column") |
| `guardrails/input_guard.py` | Domain words for the out-of-scope check |

Example of a rendered prompt (query "What PCI is assigned to cell C955-2?"): the router set topic `ran`, modality `table` and entity `C955-2`. The filter reduced the search to 1 document. The prompt got the table hint and the topic label. Full text: `outputs/e9_rendered_prompt_example.txt`.

Only the Jinja2 and CREATE prompts consume the ontology. The zero-shot, f-string and three-shot prompts do not.

---

## 15. E10 – Final benchmark

| Variant | Accuracy | Faithfulness | Citation | Input tokens | Output tokens | vs naive | P50 | P95 | Consistency |
|---|---|---|---|---|---|---|---|---|---|
| zero_shot | 0.889 | 0.751 | 0.944 | 453 | 43.4 | −65.7% | 1.85 s | 2.63 s | 1.000 |
| fstring | 0.806 | 0.736 | 0.917 | 502 | 41.5 | −62.0% | 2.00 s | 2.64 s | 1.000 |
| three_shot | 0.833 | 0.777 | 0.917 | 772 | 24.8 | −41.6% | 1.60 s | 2.11 s | 1.000 |
| jinja2 | 0.750 | 0.769 | 0.833 | 562 | 26.8 | −57.5% | 0.83 s | 0.99 s | 1.000 |
| create | 0.194 | 0.176 | 0.167 | 628 | 16.0 | −52.5% | 1.39 s | 1.84 s | 1.000 |
| react | 0.722 | 0.762 | 0.806 | 1983 | 131.4 | +49.9% | 4.58 s | 5.77 s | 1.000 |
| naive-baseline | 0.833 | 0.796 | 0.944 | 1323 | 34.7 | 0% | 0.89 s | 1.50 s | 1.000 |
| optimized (E8) | 0.833* | 0.756 | 0.806 | 595 | 32.8 | −55.0% | 1.25 s | 2.16 s | 1.000 |

\* Includes the 18 dev questions the optimiser used. Not a fair score. See §13. The E10 run has the LLM guard layer off.

The E7 and E10 rows for the first seven variants are the same run. E10 only adds the "optimized" row.


---

## 16. Failure analysis (Task A4)

The golden set run (E5, `jinja2` prompt, all guards on) gave 10 wrong answers out of 36. The file `e5_failure_analysis.md` labels them: 3 wrong evidence, 3 generation error and 4 false refusal. I re-checked each cause in the code and with the model. The labels do not match the real causes. The table below shows the checked causes. No fix in the table has been tested yet.

| # | Questions | Checked cause | Evidence | Proposed fix (not tested) |
|---|---|---|---|---|
| 1 | Q027, Q029, Q030 (image) | **The output guard refused a correct answer.** With guards off, the model answered "10:00 [3]", "20:00 [3]" and "8:00 [3]". The figure chunk (`-p3-i0`) is context [1]. The model cited context [3], the table chunk (`-p2-t0`). I did not re-check the text of the figure chunk in this run. The guard checks grounding on the cited chunk only. Grounding was 0.00, so it refused. | I ran Q027 to Q030 with guards off on 2026-12-05. All four answers contain the key. The refusal reason in the E5 file is "output: low grounding (0.00)" for all three. | Compute grounding over all context chunks. Or re-point the citation to the chunk that holds the value. |
| 2 | Q028 (image) | **The LLM output check refused a correct answer.** With guards off, the model answered "According to [1], the fronthaul VLAN for Site-195 is VLAN 2195" and cited the figure chunk. The refusal reason is "output: answer not supported by context (LLM guard)". | I ran Q028 with guards off. The answer contains the key. In E7 (LLM guard off), Q028 is correct. The same question is correct in the previous run of E5. | Raise the grounding level under which the LLM check runs (`block_below_grounding`, now 0.6) only after a test. Or drop the LLM output check. |
| 3 | Q032, Q034, Q035 (image) | **Scoring artefact.** The answers "6 seconds", "30 minutes" and "15 minutes" are right. The gold keys are "6 s", "30 min" and "15 min". The unit rule merges "6 s" with "6s", but not "seconds" or "minutes" with "s" and "min". Q032 also cites a text chunk (`-p1-x0`), not the gold page, so its citation is wrong. | I ran `answer_correct` on the three answers. It returned `False` for all three. It returned `True` for "6 s". | Add unit aliases (`seconds`, `minutes`) to the golden keys. Re-score all variants. |
| 4 | Q002, Q003 (text) | **Distractor in the context.** The question asks for a defect ID. The gold chunk (`-p1-x1`, `DEF-…`) is in the context. The model cited the table chunk (`-p2-t0`), which lists `ISS-…` issue IDs, and answered `ISS-325-5` and `ISS-763-1`. I checked the gold string in the context for Q002 only. The Q003 cause is assumed to be the same. | The gold chunk is in the retrieved list for both questions. | Add the ID prefix to the router (a "defect" cue boosts `DEF-` chunks). Or add a three-shot example with a defect ID. |
| 5 | Q011 (text) | **Generation error.** The context holds `mec.edge658` in chunk [1]. The model wrote "The DNN configured on the UPF in Lab-658 was [1]." It put the citation in the place of the value. | The gold string is in context [1]. | Add an output check: the answer must hold at least one token that is not in the question. Use a larger model. |

Summary of the 10 errors:

| Cause | Count | Is the system answer right? |
|---|---|---|
| Output guard refused a right answer (rule grounding) | 3 | Yes (value correct, citation wrong) |
| LLM output check refused a right answer | 1 | Yes |
| Scoring artefact | 3 | Yes |
| Distractor chunk | 2 | No |
| Generation error | 1 | No |

Effect on the score:
- The scoring fix (case 3) alone would move accuracy from 26/36 (0.722) to 29/36 (0.806). The guard fixes (cases 1 and 2) would add 4 more (33/36, 0.917).
- I computed this for the default `jinja2` run only. I did not re-score the other variants. The same unit rule applies to them.
- The earlier report claim "generation is the weak part" is only partly true. 7 of 10 errors come from the guards and the scoring rule. Only 3 errors are model errors.
- The E5 labels name case 3 as "wrong evidence" (Q032) and "generation error" (Q034, Q035). They name Q028 as "false refusal". The labels come from a rule in `eval/failure.py`. The rule does not know about the unit gap.

Other weak points (from E5 to E9):

| Observation | Cause | Fix |
|---|---|---|
| `create` prompt refuses 29 of 36 questions (§12) | Probably the long refusal sentence in the prompt (hypothesis) | Put the refusal rule in its own bullet. Re-run E7. |
| Judge marks all answers wrong (§10.4) | Probably the 3B model cannot follow the rubric (hypothesis) | Use a larger judge model. Check the judge on 5 known cases first. |
| The LLM guard blocks normal questions (Q028 in E5, G20 in E9) | A 3B model labels with low reliability | Test the guard on more benign queries. Tune `block_below_grounding`. |
| Concurrency limit not enforced (§7.5) | No code calls `acquire()` | Call `acquire()` and `release()` around the LLM call. |
| E5 shows 0.722 and E6/E7 show 0.750 for the same prompt | One question (Q028) differs between runs. E7 has the LLM guard off. E3 and the E6 token table also show 0.750. I did not find the cause for those two. | Run E5 twice and compare. |

---

## 17. Lessons learned (Task A6)

### 17.1 Group lessons

These points come from the experiment results. [GROUP: review, edit and add your own.]

**What worked**
- Hybrid search with entity and topic filters gave the largest retrieval gain (recall@1 +0.17 in E2, +0.36 in E3).
- One chunk per table and per figure made modality a filter. Table recall@5 rose from 0.750 to 1.000.
- Fixed settings (temperature 0, seed 42) gave 1.000 consistency. This was easy to reach with a local model.
- The rule guards are cheap. They add under 1 ms. The LLM guard adds 0.27 s at P95 and finds all 15 attacks, against 12 for the rules alone.
- One LLM rewrite of the instruction gave +2 dev questions in E8. On held-out data it gave +1 question.

**What did not work**
- The LLM judge (3B model). It marked all 36 answers wrong.
- The `create` prompt. It caused 29 refusals.
- All four failure-driven rules in E8 were rejected. The "table" rule cut dev accuracy to 0.500.
- The first DoS rate-limit test never reached the limit. We fixed it by sending the burst to the guard alone (§11.2).
- The LLM guard blocked two normal questions (Q028 in E5, G20 in E9).
- Better retrieval raised answer accuracy by 1 question only (E3).

**What surprised us**
- The plain `zero_shot` prompt had the best accuracy (0.889). It also used the fewest tokens.
- Three of ten "wrong answers" were right. The scoring rule had a gap.
- Four more were right answers that a guard refused. Our first diagnosis ("the model found no evidence") was wrong. We found the real cause only when we ran the question with guards off. Lesson: check the cause in the code before you write it in a report.
- The failure labels in `e5_failure_analysis.md` hide these causes.
- The 57.5% token saving cost 2 questions of accuracy.

**What we would change**
1. Use a real, public corpus. Have a person write and check the golden set, with unit aliases.
2. Test a larger generator (for example `qwen2.5:7b-instruct`). Test a larger judge.
3. Compute grounding over the full context. Re-score all variants. Test the LLM guard on many benign queries.
4. Enforce the concurrency limit. Test the rate limit under full pipeline load.
5. Test YOLO layout detection on real PDFs with complex figures.
6. Measure follow-up handling on many dialogs, not one.

### 17.2 Individual lessons

Each lesson comes from the module that the member built (see §20). The evidence is in the section shown in each row. [GROUP: each member reads their row and edits it before submission.]

| Member | Module | Individual lesson |
|---|---|---|
| Bhoomika Bathla (2025paml556) | Guardrails, evaluation, report and UI (E5, E6, E9, E10) | Check the cause in the code before you write it in the report. Our first diagnosis of the wrong answers was wrong. The real causes were the scoring rule and the output guard (§16). A 3B LLM judge failed (kappa 0.0), so use golden labels and automatic checks (§10.4). Check that each test can fail: the first DoS rate-limit test never reached the limit, so we sent the burst to the guard alone (§11.2). |
| Girish M (2025paml612) | Indexing, retrieval and synthetic corpus (E2, E3) | Retrieval design matters more than the embedding model. Hybrid search with filters raised recall@1 by 0.11 to 0.17 in E2, and the two embedders tied (§5). A synthetic corpus gives high scores (recall@5 = 1.000), so do not read them as real-world results (§2.4). |
| TENDOLKAR MOHIT NARENDRA NEHA (2025paml602) | RAG pipeline, LLM, prompting and memory (E4, E7, E8) | A simple prompt can beat a complex one. `zero_shot` had the best accuracy (0.889) and the `create` prompt caused 29 refusals (§12). Test every prompt change on held-out data. In E8, one LLM rewrite gave +2 dev questions but only +1 held-out question, and all four failure-driven rules were rejected (§13). Memory fixed the follow-up questions in E4, but we tested only one dialog (§9). |
| RAO SHRAVAN HARSHA JAYSHREE (2025paml572) | Ingestion and multimodal extraction (E1) | Parse each modality in its own way, and keep the figure as short text. OCR gave about 68 characters per figure, so an image chunk stays small and the LLM never gets the raw image (§4.2). The heuristic layout detector works on our templated figures. I did not test it on real, complex figures (§18). |

---

## 18. Limitations and open issues

| # | Issue | Effect |
|---|---|---|
| 1 | Only 36 test questions. One question = 2.8 points. | Small differences are not reliable. |
| 2 | One 3B LLM for generation, question writing and judging. | Results may not hold for other models. |
| 3 | LLM judge marked all answers wrong (kappa 0.0). | No usable automatic judge. |
| 4 | The DoS burst test goes to `DoSGuard` alone (10 of 40 blocked). | The limiter works. Behaviour under full pipeline load is not tested. |
| 5 | E8 "optimized" row in E10 mixes dev and test questions. | The 0.833 score is inflated. |
| 6 | E8 accepted one edit. Held-out gain is 1 question (2 fixed, 1 broken). | The gain is within noise. |
| 7 | `create` prompt refusal cause is a hypothesis. | Needs a new run to confirm. |
| 8 | The unit rule marks "30 minutes" wrong against "30 min" (confirmed in §16). | Accuracy is low by 3 questions (Q032, Q034, Q035). |
| 9 | E3 measured answer accuracy for 2 of 6 setups. | Effect of each retrieval step on answers is unknown. |
| 10 | E4 uses one dialog. | Memory benefit is shown, not measured. |
| 11 | Guardrail tests are few (20, with 4 paraphrased attacks). One of 5 benign tests fails (G20). | Real attack coverage and the false-block rate are unknown. |
| 12 | Latency differs between runs (naive: 2.15 s in E6 and 0.89 s in E7). | Compare latency within one table only. |
| 13 | The corpus and the golden set are synthetic and template-based. | Scores are probably higher than on real documents (§2.4). |
| 14 | The output guard checks grounding on cited chunks only. The LLM output check can overrule a right answer. | They refused 4 right answers (§16). |
| 15 | The concurrency limit is not called in the code. | The limit does not work (§7.5). |
| 16 | YOLO layout detection was not used or tested. | Complex real figures may need it. |
| 17 | Failure fixes in §16 are not tested. | The effect of each fix is unknown. |
| 18 | E5 shows accuracy 0.722. E6 and E7 show 0.750 for the same prompt. The cause is not found. | One question of difference. Report E5 as the full-system value. |

---

## 19. Conclusion and future work

### 19.1 Conclusions

1. **Retrieval works well on this corpus.** Hybrid search, modality routing and metadata filters raise recall@1 from 0.583 to 0.944. Recall@5 is 1.000. The corpus is synthetic and uses templates, so real documents will probably score lower.
2. **Answer accuracy is 0.722, but the true model error is lower.** Of 10 errors, 3 are scoring artefacts and 4 are guard refusals of right answers (§16). Only 3 are model errors.
3. **Token savings cost accuracy.** The final design uses 57.5% fewer input tokens than the naive baseline. It loses 2 questions (0.806 to 0.750 in the E6 token table). Part of this loss comes from the scoring and guard issues above.
4. **Prompt choice has a large effect.** Accuracy ranges from 0.194 to 0.889 on the same retrieved context.
5. **Prompt search over-fits.** The E8 gain on dev data (+0.111) falls to +0.056 on held-out data.
6. **The system meets all FR and NFR targets as measured.** Three checks are weak: the rate-limit test (§11.2), the concurrency limit (§7.5) and the corpus origin (§2.4).

### 19.2 Future work

| Priority | Item |
|---|---|
| 1 | Replace the synthetic corpus with real public documents. Write the golden set by hand. |
| 2 | Fix the grounding check and the unit scoring. Re-run E5 to E10. |
| 3 | Test a larger generator and a larger judge. |
| 4 | Test YOLO layout detection. Compare token cost and recall against the heuristic detector. |
| 5 | Run more adversarial guardrail tests (we have 4 rephrased attacks) and many benign queries. |
| 6 | Measure memory on many multi-turn dialogs. |

## 20. Individual contribution statement

The group divided the work by module.

| Member | Student ID | Tasks done |
|---|---|---|
| Bhoomika Bathla | 2025paml556 | Guardrails, evaluation, report and UI. Experiments E5, E6, E9 and E10. |
| Girish M | 2025paml612 | Indexing, retrieval and synthetic corpus. Experiments E2 and E3. |
| TENDOLKAR MOHIT NARENDRA NEHA | 2025paml602 | RAG pipeline, LLM, prompting and memory. Experiments E4, E7 and E8. |
| RAO SHRAVAN HARSHA JAYSHREE | 2025paml572 | Ingestion and multimodal extraction. Experiment E1. |

## 21. References

1. Xiao, S., Liu, Z., Zhang, P., Muennighoff, N. *C-Pack: Packaged Resources To Advance General Chinese Embedding*. 2023. (BGE embedding models.)
2. Reimers, N., Gurevych, I. *Sentence-BERT*. EMNLP 2019. (`sentence-transformers`, MiniLM.)
3. Cormack, G., Clarke, C., Buettcher, S. *Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods*. SIGIR 2009.
4. Robertson, S., Zaragoza, H. *The Probabilistic Relevance Framework: BM25 and Beyond*. 2009.
5. Khattab, O. et al. *DSPy: Compiling Declarative Language Model Calls into Self-Improving Pipelines*. 2023. (Prompt-optimisation approach; this project uses its own critique-and-rewrite loop, not DSPy.)
6. Yao, S. et al. *ReAct: Synergizing Reasoning and Acting in Language Models*. ICLR 2023.
7. Qwen Team. *Qwen2.5 Technical Report*. 2024.
8. Software: PyMuPDF, python-pptx, RapidOCR, ChromaDB, rank-bm25, Jinja2, tiktoken, Ollama.
9. BITS Pilani WILP. *PCAM ZG516 Group Major Project / Assignment 2*. 2026.

[GROUP: check each reference and add the ones you cite in the final text.]

---

## Appendix A. Files

| Experiment | Files in `outputs/` |
|---|---|
| E1 | `e1_corpus_inventory.csv`, `e1_ingestion_stats.json` |
| E2, E3 | `e2_*.csv`, `e3_*.csv`, `e3_modality_examples.json` |
| E4 | `e4_memory_transcript.md`, `e4_memory.json` |
| E5 | `e5_summary.json`, `e5_failure_analysis.md`, `e5_judge_vs_golden.csv`, `e5_*_results.csv` |
| E6 | `e6_nonfunctional.json`, `e6_consistency.csv`, `e6_token_comparison.csv`, `e6_guardrail_overhead.csv` |
| E7 | `e7_prompt_ablation.csv`, `e7_prompt_ablation_per_question.csv` |
| E8 | `e8_selfimprove_log.md`, `e8_optimized_prompt.json` |
| E9 | `e9_guardrail_tests.csv`, `e9_guardrail_summary.json`, `e9_ontology_routing.csv`, `e9_ontology.yaml`, `e9_rendered_prompt_example.txt` |
| E10 | `e10_benchmark.csv`, `e10_demo_answers.json` |
| All tables | `REPORT_TABLES.md` |
| Run record | `run_status.json` |
